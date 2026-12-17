#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Transcribe the roneat ek excerpt that Other_Tunings.html plays, for notation in 7-edo with MeloPresto's solfa names.

Input: roneat_excerpt_analysis.wav and roneat_excerpt.json, written by prepare_roneat_video.py into other_tunings/roneat/
of the third-party media folder (--media or MELO_INTRO_MEDIA). Output, in the same folder:

- transcription.json: the excerpt's span and fades, the tonic, the bars of the instrument that sound in it, the measured
  steps between them, the tempo, and every note (onset, duration, Hz, cents above the tonic, 7-edo note name, line);
- roneat_excerpt_resynth.wav: every transcribed note re-synthesised as a decaying sine;
- roneat_excerpt_compare.wav: the original on the left channel and the sines on the right, for listening;
- check_transcription.png: the excerpt's spectrogram with the transcribed notes drawn over it.

Method. A xylophone's notes are short and percussive, so each note is found at its attack, not by continuous tracking:

1. onsets: spectral flux of the log spectrum between 200 Hz and 3 kHz (librosa), one stroke per peak;
2. at each onset, the spectrum of the 12 to 102 ms after it less the spectrum of the 45 ms before it (amplitude, Hann,
   zero-padded): what rose at the stroke. Its peaks between 220 and 1450 Hz are the candidate notes, each with its level
   relative to the stroke's loudest and its rise over the 45 ms before;
3. the instrument's bars: the loudest new peak of each stroke and its octave partner, clustered within 35 cents. A
   cluster is a bar if it is some stroke's loudest peak twice, or a clear octave partner (rise 15 dB or more) once;
4. the notes of a stroke, at most two (the player holds two mallets): its loudest bar; the bar an octave above or below
   it if that rose by 8 dB or more and lies within 25 dB of the loudest; and any other bar that rose by 6 dB or more and
   lies within 8 dB of the loudest, unless its frequency is a partial (a higher mode of vibration) of the stroke's lowest
   bar or a sideband (within 90 cents of a louder peak). A partial is a ratio to the lowest bar that recurs in at least
   half of that bar's strokes; a stroke with three or more unrelated peaks within 6 dB of its loudest is a knock
   (the mallet's noise on a ringing bar, in the tremolo) and holds no note;
5. each note's frequency: the peak nearest its bar in a longer window (15 ms after the onset, up to 200 ms, ending before
   the next stroke), Hann, zero-padded, interpolated; checked with Praat's autocorrelation pitch (parselmouth) on the
   same window, band-passed within 8% of the bar. A bar's frequency is the median of its notes' measured over 120 ms or
   more. A note measured more than 30 cents from its bar, or on which Praat and the spectrum disagree by more than
   40 cents, is dropped as a misdetection (the mallet's knock on a ringing bar);
6. the solfa degrees: bars an octave apart (within 60 cents) share a degree; the degrees, in order within the octave,
   are the instrument's seven notes. A degree no bar sounds is placed in the widest gap between the others;
7. the tonic, Do: the degree the music rests on, from the time each degree sounds, the notes held for two strokes or
   more, the notes that end the bars (the phrase ends), and the first and last notes. Every bar takes the solfa name of its degree above the tonic, in MeloPresto's
   default solfa names. Octave 0 is the octave whose Do lies between 262 and 523 Hz (middle C and the C above it), the
   octave that holds Do₀ in the Canon in D on the same page;
8. the lines: the player strikes most notes with both mallets an octave apart. Two notes in a stroke go to the lower and
   the upper line; a single note goes to the line whose last note is nearer. Runs of strokes on one degree faster than
   two-thirds of a stroke apart are the roneat's tremolo, the mallets alternating;
9. the rhythm: each regular stroke's place on a grid of whole strokes, and each fast stroke (the tremolo) on quarter-
   strokes, counted from the last regular stroke, the stroke-length taken from the nine strokes around it (the music
   speeds up a little);
10. the check: the notes are re-synthesised as sines; the same detector, run on the sines, must find the same notes at the
   same times and pitches; and the original's new-energy spectrum at every stroke is compared with the sines'.

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 -I \
        Lessons/other_tunings/roneat_video/transcribe_roneat.py
"""
import argparse
import collections
import json
import math
import os
import pathlib
import sys

import librosa
import numpy
import parselmouth
import scipy.io.wavfile
import scipy.signal

SR = 44100
HOP = 128
NFFT_PAD = 1 << 16
SOLFA = ["Do", "Re", "Mi", "Fa", "So", "La", "Ti"]
SUBSCRIPT = str.maketrans("-0123456789", "₋₀₁₂₃₄₅₆₇₈₉")
EDO7_STEP = 1200.0 / 7.0
LOW_HZ, HIGH_HZ = 220.0, 1450.0
BAR_TOLERANCE_CENTS = 35.0
OCTAVE_TOLERANCE_CENTS = 60.0
SIDEBAND_CENTS = 90.0
PARTNER_RISE_DB, PARTNER_FLOOR_DB = 8.0, -25.0
EXTRA_RISE_DB, EXTRA_WITHIN_DB = 6.0, 8.0
CANDIDATE_FLOOR_DB = -26.0
MEASURE_DROP_CENTS = 30.0
PRAAT_DROP_CENTS = 40.0
DO0_RANGE_HZ = (261.63, 523.25)
STROKES_PER_BAR = 4
KNOCK_DB = 6.0


def cents(a: float, b: float) -> float:
    return 1200.0 * math.log2(a / b)


def name(step: int) -> str:
    return f"{SOLFA[step % 7]}{str(step // 7).translate(SUBSCRIPT)}"


def amplitude_spectrum(y: numpy.ndarray, a: float, b: float, n: int = NFFT_PAD) -> numpy.ndarray:
    i0, i1 = max(0, int(round(a * SR))), min(len(y), int(round(b * SR)))
    seg = y[i0:i1]
    if seg.size < 32:
        return numpy.zeros(n // 2 + 1)
    window = numpy.hanning(seg.size)
    return numpy.abs(numpy.fft.rfft(seg * window, n)) * 2.0 / window.sum()


def onsets(y: numpy.ndarray) -> numpy.ndarray:
    spectrum = numpy.abs(librosa.stft(y, n_fft=2048, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=SR, n_fft=2048)
    band = (freqs > 200) & (freqs < 3000)
    envelope = librosa.onset.onset_strength(S=librosa.amplitude_to_db(spectrum[band], ref=numpy.max), sr=SR,
                                            hop_length=HOP, lag=2, max_size=3)
    return librosa.onset.onset_detect(onset_envelope=envelope, sr=SR, hop_length=HOP, units="time",
                                      wait=int(0.025 * SR / HOP), delta=0.07)


def stroke_candidates(y: numpy.ndarray, times: numpy.ndarray) -> list:
    """For each onset, the spectral peaks that rose at it: Hz, level in dB relative to the stroke's loudest, rise in dB."""
    freqs = numpy.fft.rfftfreq(NFFT_PAD, 1 / SR)
    band = (freqs > LOW_HZ) & (freqs < HIGH_HZ)
    strokes = []
    for i, t in enumerate(times):
        following = times[i + 1] if i + 1 < len(times) else t + 0.3
        length = float(numpy.clip(following - t - 0.015, 0.03, 0.09))
        pre = amplitude_spectrum(y, t - 0.045, t - 0.003)
        post = amplitude_spectrum(y, t + 0.012, t + 0.012 + length)
        new = numpy.maximum(post - pre, 0.0)
        level = 20 * numpy.log10(new + 1e-9)
        top = level[band].max()
        peaks, _ = scipy.signal.find_peaks(numpy.where(band, level, -400.0), distance=int(20 / (SR / NFFT_PAD)))
        found = []
        for p in peaks:
            if level[p] >= top + CANDIDATE_FLOOR_DB:
                found.append({"hz": float(freqs[p]), "db": float(level[p] - top),
                              "rise_db": float(20 * math.log10((post[p] + 1e-9) / (pre[p] + 1e-9)))})
        strokes.append({"t": float(t), "peaks": found})
    return strokes


def cluster(values: list, tolerance: float) -> list:
    """Group sorted values whose neighbours lie within tolerance cents; return the groups."""
    values = sorted(values, key=lambda v: v[0] if isinstance(v, tuple) else v)
    key = (lambda v: v[0]) if values and isinstance(values[0], tuple) else (lambda v: v)
    groups, current = [], [values[0]]
    for v in values[1:]:
        if cents(key(v), key(current[-1])) <= tolerance:
            current.append(v)
        else:
            groups.append(current)
            current = [v]
    groups.append(current)
    return groups


def is_octave(a: float, b: float) -> bool:
    return abs(abs(cents(a, b)) - 1200) <= OCTAVE_TOLERANCE_CENTS


def find_bars(strokes: list) -> list:
    seeds = []  # (Hz, kind)
    for s in strokes:
        if not s["peaks"]:
            continue
        loudest = max(s["peaks"], key=lambda p: p["db"])
        seeds.append((loudest["hz"], "loudest"))
        for p in s["peaks"]:
            if p is not loudest and p["rise_db"] >= 15 and p["db"] >= PARTNER_FLOOR_DB and is_octave(p["hz"], loudest["hz"]):
                seeds.append((p["hz"], "partner"))
    bars = []
    for group in cluster(seeds, BAR_TOLERANCE_CENTS):
        kinds = collections.Counter(k for _, k in group)
        if kinds["loudest"] >= 2 or kinds["partner"] >= 1:
            bars.append(float(numpy.median([hz for hz, _ in group])))
    return bars


def nearest_bar(hz: float, bars: list):
    best = min(bars, key=lambda b: abs(cents(hz, b)))
    return best if abs(cents(hz, best)) <= BAR_TOLERANCE_CENTS else None


def base_notes(stroke: dict, bars: list) -> list:
    """The stroke's loudest bar and its octave partner, as (bar, peak) pairs."""
    on_bars = [(nearest_bar(p["hz"], bars), p) for p in stroke["peaks"]]
    on_bars = [(b, p) for b, p in on_bars if b is not None]
    if not on_bars:
        return []
    loudest = max(on_bars, key=lambda bp: bp[1]["db"])
    partners = [(b, p) for b, p in on_bars if b != loudest[0] and p["rise_db"] >= PARTNER_RISE_DB
                and p["db"] - loudest[1]["db"] >= PARTNER_FLOOR_DB and is_octave(b, loudest[0])]
    return [loudest] + sorted(partners, key=lambda bp: -bp[1]["db"])[:1]


def learn_partials(strokes: list, bars: list) -> dict:
    """Ratios to a stroke's lowest base bar that recur in at least half of that bar's strokes (and at least twice)."""
    ratios = collections.defaultdict(list)
    count = collections.Counter()
    for s in strokes:
        base = base_notes(s, bars)
        if not base:
            continue
        low = min(b for b, _ in base)
        count[low] += 1
        seen = set()
        for p in s["peaks"]:
            r = p["hz"] / low
            if r > 1.06 and not is_octave(p["hz"], low):
                key = round(1200 * math.log2(r) / 25)
                if key not in seen:
                    seen.add(key)
                    ratios[low].append(r)
    partials = {}
    for low, rs in ratios.items():
        partials[low] = [float(numpy.median(g)) for g in cluster(rs, 30.0) if len(g) >= max(2, math.ceil(0.5 * count[low]))]
    return partials


def stroke_notes(stroke: dict, bars: list, partials: dict) -> list:
    base = base_notes(stroke, bars)
    if not base:
        return []
    chosen = list(base)
    low = min(b for b, _ in base)
    loud = base[0][1]["db"]
    # a knock: three or more unrelated peaks within KNOCK_DB of the loudest, where two mallets can strike at most two
    # bars. It is the mallet's noise on a ringing bar, inside the tremolo, and holds no new note
    unrelated = [p for p in stroke["peaks"] if p["db"] >= -KNOCK_DB and not is_octave(p["hz"], base[0][1]["hz"])
                 and not any(abs(cents(p["hz"] / low, r)) <= 30.0 for r in partials.get(low, []))]
    if len(unrelated) >= 3:
        return []
    extras = []
    for p in stroke["peaks"]:
        b = nearest_bar(p["hz"], bars)
        if b is None or any(b == c for c, _ in chosen):
            continue
        if p["rise_db"] < EXTRA_RISE_DB or p["db"] < loud - EXTRA_WITHIN_DB:
            continue
        if any(abs(cents(p["hz"] / low, r)) <= 30.0 for r in partials.get(low, [])):
            continue
        if any(abs(cents(p["hz"], q["hz"])) < SIDEBAND_CENTS and q["db"] > p["db"] for q in stroke["peaks"]):
            continue
        extras.append((b, p))
    chosen += extras
    chosen = sorted(chosen, key=lambda bp: -bp[1]["db"])[:2]  # two mallets
    return sorted(chosen, key=lambda bp: bp[0])


def measure_hz(y: numpy.ndarray, t: float, until: float, bar: float, praat: bool = True) -> dict:
    a = t + 0.015
    b = a + float(numpy.clip(until - a - 0.005, 0.04, 0.20))
    n = 1 << 17
    spectrum = amplitude_spectrum(y, a, b, n)
    freqs = numpy.fft.rfftfreq(n, 1 / SR)
    idx = numpy.nonzero((freqs >= bar * 2 ** (-50 / 1200)) & (freqs <= bar * 2 ** (50 / 1200)))[0]
    k = idx[numpy.argmax(spectrum[idx])]
    l0, l1, l2 = (math.log(spectrum[j] + 1e-12) for j in (k - 1, k, k + 1))
    denominator = l0 - 2 * l1 + l2
    shift = 0.5 * (l0 - l2) / denominator if denominator != 0 else 0.0
    hz = float(freqs[k] + shift * (freqs[1] - freqs[0]))
    praat_hz = None
    if praat:
        seg = y[int(a * SR):int(b * SR)].astype(numpy.float64)
        sound = parselmouth.Sound(seg, sampling_frequency=SR)
        sound = parselmouth.praat.call(sound, "Filter (pass Hann band)", bar * 0.92, bar * 1.08, bar * 0.02)
        pitch = sound.to_pitch_ac(time_step=0.005, pitch_floor=bar * 0.85, pitch_ceiling=bar * 1.15)
        values = pitch.selected_array["frequency"]
        values = values[values > 0]
        if values.size:
            praat_hz = float(numpy.median(values))
    return {"hz": hz, "praat_hz": praat_hz, "window_s": round(b - a, 3), "level": float(spectrum[k])}


def detect(y: numpy.ndarray, bars=None, partials=None):
    strokes = stroke_candidates(y, onsets(y))
    bars = bars if bars is not None else find_bars(strokes)
    partials = partials if partials is not None else learn_partials(strokes, bars)
    events = []
    for s in strokes:
        chosen = stroke_notes(s, bars, partials)
        if not chosen:
            continue
        if events and s["t"] - events[-1]["t"] < 0.03 and {b for b, _ in chosen} <= {b for b, _ in events[-1]["notes"]}:
            continue  # the same stroke found twice
        events.append({"t": s["t"], "notes": chosen})
    return events, bars, partials


def degrees(bar_hz: dict) -> tuple:
    """Octave-equivalent degree classes: (list of class centres in cents above the lowest bar, inferred classes)."""
    played = sorted(bar_hz)
    ref = bar_hz[played[0]]["hz"]
    pcs = sorted(cents(bar_hz[b]["hz"], ref) % 1200 for b in played)
    groups = [[pcs[0]]]
    for pc in pcs[1:]:
        if pc - groups[-1][-1] <= OCTAVE_TOLERANCE_CENTS:
            groups[-1].append(pc)
        else:
            groups.append([pc])
    if len(groups) > 1 and groups[-1][-1] - 1200 + OCTAVE_TOLERANCE_CENTS >= groups[0][0]:
        groups[0] = [g - 1200 for g in groups.pop()] + groups[0]
    centres = sorted(float(numpy.median(g)) for g in groups)
    inferred = []
    while len(centres) < 7:
        gaps = [((centres[(i + 1) % len(centres)] - c) % 1200, i) for i, c in enumerate(centres)]
        width, i = max(gaps)
        new = (centres[i] + width / 2) % 1200
        inferred.append(new)
        centres = sorted(centres + [new])
    if len(centres) > 7:
        sys.exit(f"found {len(centres)} octave-equivalent degrees, not seven: {centres}")
    return ref, centres, inferred


def class_of(hz: float, ref: float, centres: list) -> int:
    pc = cents(hz, ref) % 1200
    return min(range(7), key=lambda i: min(abs(pc - centres[i]), 1200 - abs(pc - centres[i])))


def resynthesize(notes: list, length: float) -> numpy.ndarray:
    out = numpy.zeros(int(length * SR) + 1)
    for n in notes:
        i0 = int(n["onset_s"] * SR)
        span = numpy.arange(0, min(int(1.5 * SR), out.size - i0)) / SR
        envelope = numpy.minimum(span / 0.004, 1.0) * numpy.exp(-span / 0.35)
        out[i0:i0 + span.size] += n["level"] * envelope * numpy.sin(2 * math.pi * n["hz"] * span)
    return out / (numpy.max(numpy.abs(out)) + 1e-9) * 0.5


def write_wav(path: pathlib.Path, data: numpy.ndarray) -> None:
    scipy.io.wavfile.write(str(path), SR, (numpy.clip(data, -1, 1) * 32767).astype(numpy.int16))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--media", default=os.environ.get("MELO_INTRO_MEDIA"),
                        help="the third-party media folder (default: $MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    if not args.media:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    folder = pathlib.Path(args.media).expanduser().resolve() / "other_tunings" / "roneat"
    info = json.loads((folder / "roneat_excerpt.json").read_text(encoding="utf-8"))
    y, _ = librosa.load(str(folder / "roneat_excerpt_analysis.wav"), sr=SR, mono=True)
    length = y.size / SR
    fade_start = info["excerpt"]["fade_out"]["excerpt_start_s"]

    events, bars, partials = detect(y)
    times = [e["t"] for e in events]

    # 5. frequencies
    raw = []
    for i, e in enumerate(events):
        following = times[i + 1] if i + 1 < len(events) else length
        for bar, peak in e["notes"]:
            m = measure_hz(y, e["t"], following, bar)
            raw.append({"stroke": i, "onset_s": e["t"], "bar": bar, "hz": m["hz"], "praat_hz": m["praat_hz"],
                        "window_s": m["window_s"], "level": m["level"], "db": peak["db"], "rise_db": peak["rise_db"]})
    bar_hz = {}
    for bar in bars:
        mine = [n["hz"] for n in raw if n["bar"] == bar]
        long = [n["hz"] for n in raw if n["bar"] == bar and n["window_s"] >= 0.12]
        if mine:
            use = long if len(long) >= 2 else mine
            bar_hz[bar] = {"hz": float(numpy.median(use)), "measured_over": len(use)}
    dropped = [n for n in raw if abs(cents(n["hz"], bar_hz[n["bar"]]["hz"])) > MEASURE_DROP_CENTS
               or (n["praat_hz"] is not None and abs(cents(n["praat_hz"], n["hz"])) > PRAAT_DROP_CENTS)]
    raw = [n for n in raw if n not in dropped]
    for bar in bar_hz:
        values = [n["hz"] for n in raw if n["bar"] == bar]
        bar_hz[bar]["notes"] = len(values)
        bar_hz[bar]["spread_cents"] = float(numpy.ptp([cents(v, bar_hz[bar]["hz"]) for v in values])) if values else 0.0
    bar_hz = {b: v for b, v in bar_hz.items() if v["notes"]}
    stroke_ids = sorted({n["stroke"] for n in raw})

    # 6. degree classes
    ref, centres, inferred = degrees(bar_hz)
    for n in raw:
        n["class"] = class_of(n["hz"], ref, centres)

    # 9. rhythm grid (needed for held notes)
    onset_list = [events[i]["t"] for i in stroke_ids]
    iois = numpy.diff(onset_list + [length])
    units = []
    for i in range(len(onset_list)):
        near = [d for d in iois[max(0, i - 4):i + 5] if 0.2 < d < 0.45]
        units.append(float(numpy.median(near)) if near else float(numpy.median([d for d in iois if 0.2 < d < 0.45])))
    # A regular stroke (at least 0.85 of a stroke after the one before) lands on a whole stroke, counted from the last
    # regular stroke; a fast stroke (the tremolo) lands on a quarter-stroke after the last regular stroke.
    grid = [0.0]
    anchor_t, anchor_g = onset_list[0], 0.0
    for i in range(1, len(onset_list)):
        ratio = (onset_list[i] - onset_list[i - 1]) / units[i - 1]
        span = (onset_list[i] - anchor_t) / units[i - 1]
        if ratio >= 0.85:
            g = anchor_g + max(1, round(span))
            anchor_t, anchor_g = onset_list[i], g
        else:
            g = max(grid[-1] + 0.25, anchor_g + round(span * 4) / 4)
        grid.append(g)
    grid_of = dict(zip(stroke_ids, grid))
    unit_of = dict(zip(stroke_ids, units))

    # 8. lines
    pairs = [[n for n in raw if n["stroke"] == s] for s in stroke_ids]
    pairs = [p for p in pairs if len(p) == 2]
    last = {"lower": math.exp(numpy.median([math.log(min(p, key=lambda n: n["hz"])["hz"]) for p in pairs])),
            "upper": math.exp(numpy.median([math.log(max(p, key=lambda n: n["hz"])["hz"]) for p in pairs]))}
    for s in stroke_ids:
        here = sorted((n for n in raw if n["stroke"] == s), key=lambda n: n["hz"])
        if len(here) == 2:
            here[0]["line"], here[1]["line"] = "lower", "upper"
        else:
            here[0]["line"] = min(("lower", "upper"), key=lambda ln: abs(cents(here[0]["hz"], last[ln])))
        for n in here:
            last[n["line"]] = n["hz"]
            n["doubled"] = len(here) == 2 and is_octave(here[0]["hz"], here[1]["hz"])
            n["dyad_with"] = None
    for line in ("lower", "upper"):
        mine = [n for n in raw if n["line"] == line]
        for a, b in zip(mine, mine[1:] + [None]):
            a["duration_s"] = (b["onset_s"] if b else length) - a["onset_s"]
            a["duration_strokes"] = (grid_of[b["stroke"]] if b else grid[-1] + (length - onset_list[-1]) / units[-1]) - grid_of[a["stroke"]]
    # tremolo: runs of strokes on one degree class less than two-thirds of a stroke apart
    tremolo_runs = []
    run = [stroke_ids[0]]
    for prev, s in zip(stroke_ids, stroke_ids[1:]):
        cls_prev = {n["class"] for n in raw if n["stroke"] == prev}
        cls_s = {n["class"] for n in raw if n["stroke"] == s}
        if events[s]["t"] - events[prev]["t"] < 0.67 * unit_of[prev] and cls_prev & cls_s:
            run.append(s)
        else:
            if len(run) >= 3:
                tremolo_runs.append(run)
            run = [s]
    if len(run) >= 3:
        tremolo_runs.append(run)
    in_tremolo = {s for r in tremolo_runs for s in r}

    # 7. tonic
    weight, held, bar_final = collections.Counter(), collections.Counter(), collections.Counter()
    for n in raw:
        weight[n["class"]] += min(n["duration_s"], 1.0)
        if n["duration_strokes"] >= 2 and n["stroke"] not in in_tremolo:
            held[n["class"]] += 1
    for s in stroke_ids:  # the note on the last stroke of each bar, once per stroke (the higher note of a pair)
        if grid_of[s] % STROKES_PER_BAR == STROKES_PER_BAR - 1:
            bar_final[max((n for n in raw if n["stroke"] == s), key=lambda n: n["hz"])["class"]] += 1
    first_class = min(raw, key=lambda n: (n["onset_s"], n["hz"]))["class"]
    last_class = max((n for n in raw if n["onset_s"] < fade_start), key=lambda n: (n["onset_s"], -n["hz"]))["class"]
    score = {c: weight[c] / max(weight.values()) + held[c] / max(1, max(held.values())) + bar_final[c] / max(1, max(bar_final.values()))
             + 0.5 * (c == first_class) + 0.5 * (c == last_class)
             for c in range(7)}
    tonic_class = max(score, key=score.get)
    tonic_candidates = [b for b in bar_hz if class_of(bar_hz[b]["hz"], ref, centres) == tonic_class]
    in_range = [b for b in tonic_candidates if DO0_RANGE_HZ[0] <= bar_hz[b]["hz"] < DO0_RANGE_HZ[1]]
    tonic_bar = in_range[0] if in_range else min(tonic_candidates, key=lambda b: abs(cents(bar_hz[b]["hz"], 370.0)))
    tonic_hz = bar_hz[tonic_bar]["hz"]

    def step_of(hz: float) -> int:
        k = (class_of(hz, ref, centres) - tonic_class) % 7
        class_cents = (centres[class_of(hz, ref, centres)] - centres[tonic_class]) % 1200
        if class_cents > 1200 - OCTAVE_TOLERANCE_CENTS:
            class_cents -= 1200
        octave = round((cents(hz, tonic_hz) - class_cents) / 1200)
        return 7 * octave + k

    for n in raw:
        n["step"] = step_of(n["hz"])
    named_bars = sorted(bar_hz, key=lambda b: bar_hz[b]["hz"])
    for b in named_bars:
        bar_hz[b]["step"] = step_of(bar_hz[b]["hz"])
    for s in stroke_ids:
        here = [n for n in raw if n["stroke"] == s]
        if len(here) == 2 and not here[0]["doubled"]:
            here[0]["dyad_with"], here[1]["dyad_with"] = name(here[1]["step"]), name(here[0]["step"])

    # 10. check by resynthesis
    synth = resynthesize(raw, length)
    write_wav(folder / "roneat_excerpt_resynth.wav", synth)
    original = y / (numpy.max(numpy.abs(y)) + 1e-9) * 0.5
    write_wav(folder / "roneat_excerpt_compare.wav", numpy.stack([original, synth[:original.size]], axis=1))
    synth32 = synth.astype(numpy.float32)
    s_events, _, _ = detect(synth32, bars=bars, partials={})
    found = [(e["t"], b) for e in s_events for b, _ in e["notes"]]
    recovered = [n for n in raw if any(b == n["bar"] and abs(t - n["onset_s"]) <= 0.02 for t, b in found)]
    missed = [n for n in raw if n not in recovered]
    extra = [(t, b) for t, b in found if not any(b == n["bar"] and abs(t - n["onset_s"]) <= 0.02 for n in raw)]
    pitch_errors = []
    for n in raw:
        if n["window_s"] >= 0.06:
            m = measure_hz(synth32, n["onset_s"], n["onset_s"] + n["window_s"] + 0.02, n["bar"], praat=False)
            pitch_errors.append(abs(cents(m["hz"], n["hz"])))
    freqs = numpy.fft.rfftfreq(NFFT_PAD, 1 / SR)
    band = (freqs > LOW_HZ) & (freqs < HIGH_HZ)
    similarity = []
    for s in stroke_ids:
        t = events[s]["t"]

        def new_energy(signal):
            pre = amplitude_spectrum(signal, t - 0.045, t - 0.003)
            post = amplitude_spectrum(signal, t + 0.012, t + 0.072)
            return numpy.maximum(post - pre, 0)[band]
        a_spec, b_spec = new_energy(y), new_energy(synth32)
        similarity.append((t, float(a_spec @ b_spec / (numpy.linalg.norm(a_spec) * numpy.linalg.norm(b_spec) + 1e-12))))
    praat_diffs = [abs(cents(n["praat_hz"], n["hz"])) for n in raw if n["praat_hz"]]

    # picture
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    spec = numpy.abs(librosa.stft(y, n_fft=8192, hop_length=512))
    sf = librosa.fft_frequencies(sr=SR, n_fft=8192)
    mask = (sf > 200) & (sf < 1500)
    image = librosa.amplitude_to_db(spec[mask], ref=spec.max())
    fig, axes = plt.subplots(4, 1, figsize=(22, 20))
    quarter = length / 4
    colours = {"lower": "#00e5ff", "upper": "#7cff00"}
    for q, ax in enumerate(axes):
        ax.imshow(image, origin="lower", aspect="auto", extent=[0, length, sf[mask][0], sf[mask][-1]], vmin=-60, vmax=0, cmap="magma")
        ax.set_yscale("log")
        ax.set_xlim(q * quarter, (q + 1) * quarter)
        ax.set_yticks([250, 300, 350, 400, 500, 600, 700, 800, 1000, 1200, 1400])
        ax.get_yaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        for n in raw:
            if q * quarter - 1 <= n["onset_s"] <= (q + 1) * quarter:
                ax.plot([n["onset_s"], n["onset_s"] + min(n["duration_s"], 0.6)], [n["hz"], n["hz"]], color=colours[n["line"]], lw=1.4)
                ax.text(n["onset_s"], n["hz"] * 1.025, name(n["step"]), color=colours[n["line"]], fontsize=8)
    axes[0].set_title("roneat ek excerpt: spectrogram with the transcribed notes (cyan: lower line; green: upper line)")
    fig.savefig(folder / "check_transcription.png", dpi=60, bbox_inches="tight")
    plt.close(fig)

    # output
    steps = []
    for a, b in zip(named_bars, named_bars[1:]):
        c = cents(bar_hz[b]["hz"], bar_hz[a]["hz"])
        span = bar_hz[b]["step"] - bar_hz[a]["step"]
        steps.append({"from": name(bar_hz[a]["step"]), "to": name(bar_hz[b]["step"]), "degrees": span, "cents": round(c, 1),
                      "minus_7edo_cents": round(c - span * EDO7_STEP, 1)})
    octaves = []
    for a in named_bars:
        for b in named_bars:
            if bar_hz[b]["step"] - bar_hz[a]["step"] == 7:
                octaves.append({"from": name(bar_hz[a]["step"]), "to": name(bar_hz[b]["step"]), "cents": round(cents(bar_hz[b]["hz"], bar_hz[a]["hz"]), 1)})
    # the seven degrees in one octave above the tonic, from the class centres
    degree_cents = []
    for k in range(7):
        c = (centres[(tonic_class + k) % 7] - centres[tonic_class]) % 1200
        degree_cents.append({"name": SOLFA[k], "cents_above_do": round(c, 1), "edo7_cents": round(k * EDO7_STEP, 1),
                             "minus_7edo_cents": round(c - k * EDO7_STEP, 1),
                             "inferred_no_bar_sounds": any(abs(((centres[(tonic_class + k) % 7]) - i) % 1200) < 1e-6 for i in inferred)})
    notes_out = []
    for i, n in enumerate(sorted(raw, key=lambda n: (n["onset_s"], n["hz"]))):
        notes_out.append({
            "index": i,
            "onset_s": round(n["onset_s"], 2),
            "duration_s": round(n["duration_s"], 2),
            "hz": round(n["hz"], 1),
            "cents_above_tonic": round(cents(n["hz"], tonic_hz), 1),
            "name": name(n["step"]),
            "edo7_step": n["step"],
            "edo7_cents": round(n["step"] * EDO7_STEP, 1),
            "line": n["line"],
            "doubled_at_octave": n["doubled"],
            "dyad_with": n["dyad_with"],
            "tremolo": n["stroke"] in in_tremolo,
            "grid_strokes": grid_of[n["stroke"]],
            "bar": int(grid_of[n["stroke"]] // STROKES_PER_BAR) + 1,
            "stroke_in_bar": round(grid_of[n["stroke"]] % STROKES_PER_BAR + 1, 2),
            "duration_strokes": round(n["duration_strokes"], 2),
            "level_db_in_stroke": round(n["db"], 1),
            "praat_hz": None if n["praat_hz"] is None else round(n["praat_hz"], 1),
            "in_fade_out": n["onset_s"] >= fade_start,
        })
    lines = {}
    for line in ("upper", "lower"):
        mine = [n for n in notes_out if n["line"] == line]
        lines[line] = {"notes": len(mine), "doubled_at_octave": sum(n["doubled_at_octave"] for n in mine),
                       "lowest": min(mine, key=lambda n: n["hz"])["name"], "highest": max(mine, key=lambda n: n["hz"])["name"]}
    strokes_total = len(stroke_ids)
    result = {
        "title": "Roneat Ek",
        "creator": "Martin Neil",
        "url": info["source"]["url"],
        "what_plays": "one roneat ek (Khmer xylophone), one player with two mallets, no other instrument; most strokes sound both mallets an octave apart",
        "excerpt": {k: info["excerpt"][k] for k in ("file", "source_start_s", "source_end_s", "fade_out", "fade_in", "fade_in_needed", "music_start", "duration_s")},
        "time_base": "seconds from the start of the excerpt (source time minus 15.00 s)",
        "naming": {
            "tuning": "7-edo, 171.4 cents a step",
            "names": "MeloPresto's default solfa names, Do Re Mi Fa So La Ti, with octave numbers. The roneat sounds seven bars to the octave; each bar takes the name of its degree above the tonic. Octave 0 is the octave whose Do lies between 262 and 523 Hz.",
            "reference_pitch_re0_hz_in_7edo": round(tonic_hz * 2 ** (1 / 7), 2),
        },
        "tonic": {
            "name": "Do₀",
            "hz": round(tonic_hz, 2),
            "evidence": {
                "seconds_sounding_by_degree": {SOLFA[(c - tonic_class) % 7]: round(weight[c], 2) for c in range(7)},
                "notes_held_two_strokes_or_more_by_degree": {SOLFA[(c - tonic_class) % 7]: held[c] for c in range(7)},
                "bar_final_notes_by_degree": {SOLFA[(c - tonic_class) % 7]: bar_final[c] for c in range(7)},
                "first_note": SOLFA[(first_class - tonic_class) % 7],
                "last_note_before_fade": SOLFA[(last_class - tonic_class) % 7],
                "score": {SOLFA[(c - tonic_class) % 7]: round(v, 2) for c, v in score.items()},
            },
        },
        "degrees": degree_cents,
        "bars": [{"name": name(bar_hz[b]["step"]), "hz": round(bar_hz[b]["hz"], 2), "cents_above_tonic": round(cents(bar_hz[b]["hz"], tonic_hz), 1),
                  "edo7_cents": round(bar_hz[b]["step"] * EDO7_STEP, 1), "notes": bar_hz[b]["notes"],
                  "spread_cents": round(bar_hz[b]["spread_cents"], 1)} for b in named_bars],
        "steps": steps,
        "octaves": octaves,
        "partials_found": {name(step_of(bar_hz[low]["hz"])): [round(r, 3) for r in rs] for low, rs in partials.items() if rs and low in bar_hz},
        "tempo": {
            "stroke_seconds_first_ten": round(float(numpy.median(units[:10])), 3),
            "stroke_seconds_last_ten": round(float(numpy.median(units[-10:])), 3),
            "strokes_per_minute_first_ten": round(60 / float(numpy.median(units[:10])), 1),
            "strokes_per_minute_last_ten": round(60 / float(numpy.median(units[-10:])), 1),
            "strokes_on_grid": strokes_total,
            "grid": "grid_strokes counts strokes from the first note: whole strokes, and quarter-strokes inside the tremolo; each interval is measured against the median of the nine strokes around it",
            "meter_interpretation": f"2/4, one stroke an eighth note, a bar every {STROKES_PER_BAR} strokes from the first note (quarter note about {round(30 / float(numpy.median(units[:10])))} per minute at the start and {round(30 / float(numpy.median(units[-10:])))} at the end). This is a reading of the phrases, which end on Do on the fourth stroke of a bar and repeat after 32 strokes; no drum or cymbal marks the beat",
        },
        "tremolo_runs": [{"from_s": round(events[r[0]]["t"], 2), "to_s": round(events[r[-1]]["t"], 2), "strokes": len(r),
                          "names": sorted({n2 for s in r for n2 in [name(n["step"]) for n in raw if n["stroke"] == s]})} for r in tremolo_runs],
        "lines": lines,
        "check": {
            "notes": len(raw),
            "dropped_as_misdetections": [{"onset_s": round(n["onset_s"], 2), "hz": round(n["hz"], 1), "bar_hz": round(bar_hz.get(n["bar"], {"hz": n["bar"]})["hz"], 1)} for n in dropped],
            "recovered_from_sines": len(recovered),
            "missed_in_sines_at_s": [round(n["onset_s"], 2) for n in missed],
            "extra_in_sines_at_s": [round(t, 2) for t, _ in extra],
            "sine_pitch_error_cents": {"median": round(float(numpy.median(pitch_errors)), 2), "max": round(float(numpy.max(pitch_errors)), 2)},
            "praat_vs_fft_cents": {"median": round(float(numpy.median(praat_diffs)), 2), "p90": round(float(numpy.percentile(praat_diffs, 90)), 2),
                                   "max": round(float(numpy.max(praat_diffs)), 2), "measured": len(praat_diffs),
                                   "over_20_at_s": [round(n["onset_s"], 2) for n in raw if n["praat_hz"] and abs(cents(n["praat_hz"], n["hz"])) > 20]},
            "stroke_spectrum_similarity": {"median": round(float(numpy.median([s for _, s in similarity])), 3),
                                           "min": round(float(numpy.min([s for _, s in similarity])), 3),
                                           "below_0.6_at_s": [round(t, 2) for t, s in similarity if s < 0.6]},
            "files": ["roneat_excerpt_resynth.wav", "roneat_excerpt_compare.wav", "check_transcription.png"],
        },
        "notes": notes_out,
    }
    (folder / "transcription.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("tonic", "degrees", "bars", "steps", "octaves", "partials_found", "tempo", "tremolo_runs", "lines", "check")},
                     ensure_ascii=False, indent=None))


if __name__ == "__main__":
    main()
