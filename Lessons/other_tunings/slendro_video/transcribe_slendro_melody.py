#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Transcribe the melody of Steven Sutipen's slendro Short, once in 5-edo and once in the traditional tuning.

The video (YouTube Short, https://www.youtube.com/shorts/u3JdMYRyG-E) is third-party media and never enters this
repository; it is read from other_tunings/ in the third-party media folder named by --media or MELO_INTRO_MEDIA (see
edit_slendro_title.py for how it was downloaded). The transcription is data derived from the video, so it is written
there too, as transcription.json.

The sound, measured. A synthetic metallophone plays every scale tone; its partials stand at 1, 3.00, 4.41, 4.85,
7.47 and 7.75 times its fundamental, and the fundamental is its loudest partial. It plays each tuning's scale up and
down while the pentagons are drawn (0 to 7.2 s and 7.3 to 14.3 s), and then the melody (the balungan, the main
melody, of "Ladrang Wilujeng") once in each tuning. Under the melody sound a drum (a cluster of partials from 155 to
190 Hz), a low gong (a beating pair near 78 and 82 Hz) and a second, higher line without the metallophone's
partials (strongest near 534 and 606 to 618 Hz).

How the notes are found (sound only):

1. A short-time spectrum (Hann window of WINDOW samples, hop HOP) is taken. For every candidate fundamental from
   F_LO to F_HI Hz in 5-cent steps, a metallophone score is the geometric mean of the magnitudes at the fundamental and
   at its four strong upper partials (near 4.41, 4.85, 7.47 and 7.75 times higher; the ratios are measured from the
   first scale passage). Other instruments, which lack those partials, score low.
2. An onset is a peak of the largest score rise over RISE_HOPS hops, at least MIN_GAP seconds after the previous one.
   Its candidates are the CANDIDATES fundamentals whose score rose most; for each, the onset time is the window centre
   at which its score first reaches half-way from its level before the rise to its peak.
3. A candidate is a struck metallophone tone when at least three of its four upper partials stand within
   PARTIAL_TOLERANCE cents of the measured ratios and no more than PARTIAL_FLOOR dB under the fundamental, and when
   the tone is at least STRIKE_RISE_DB louder just after the onset than just before it. The first candidate that
   passes is the note; onsets with none (the drum, the higher line, a tone still ringing) are listed as rejected.
4. Each note's frequency is the peak of a zero-padded spectrum of the sound from 30 ms after its onset to the next
   onset (at most 0.6 s), interpolated on the log magnitude, within 40 cents of the candidate. Its duration is the
   time to the next note (the last note's, to the end of its section).
5. Praat (through parselmouth) is run on the same span of the sound as a second, independent tracker.

Naming. The five slendro tones ji, ro, lu, ma and nem are named Do, Re, Mi, So and La, with Do = ji as the owner's
brief sets it. The video agrees: it names its 0-cent corner Ji, both scale passages start and end on ji, and ji is the
one tone the two tunings share exactly. (The melody's phrases end on lu, nem and ro, and it ends on the low nem, its
gong tone.) Each note is named by the nearest tone of its own tuning's scale passage. Octave numbers count from the
lowest Do of the melody (the median of its strikes), called Do₀; octave 0 runs from Do₀ up to the next Do. The video
gives no Reference Pitch, so the numbering is relative to the melody.

Check by resynthesis. A sine at each transcribed frequency, onset and duration is written as
slendro_melody_sines.wav, and slendro_melody_check.wav holds the original (left) and the sines (right). Praat is run
on the sines and must give back each note's frequency; and the original's spectrum must have a peak within 10 cents
of each sine.

The video's dots (from video_description.json, if describe_slendro_video.py has been run) are compared note by note.

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 -I \
        Lessons/other_tunings/slendro_video/transcribe_slendro_melody.py
"""
import argparse
import json
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import parselmouth
import soundfile as sf
from scipy.signal import find_peaks

SOURCE_NAME = "slendro_5tet_vs_traditional_original.mp4"
SR = 44100
WINDOW = 4096
HOP = 220
F_LO, F_HI = 180.0, 1100.0
RISE_HOPS = 8
MIN_GAP = 0.4
# The metallophone's strong upper partials, as nominal multiples of its fundamental; their exact ratios are measured.
NOMINAL_PARTIALS = [4.407, 4.849, 7.47, 7.75]
PARTIAL_TOLERANCE = 6.0
PARTIAL_FLOOR = 35.0
CANDIDATES = 5
STRIKE_RISE_DB = 4.0
# Sections, in seconds, from the video's lettering (the active pentagon) and the sound.
SCALE_5EDO = (0.0, 7.25)
SCALE_TRAD = (7.25, 14.35)
MELODY_5EDO = (14.35, 36.35)
MELODY_TRAD = (36.35, 60.26)
NAMES = ["Do", "Re", "Mi", "So", "La"]
JAVANESE = ["ji", "ro", "lu", "ma", "nem"]
KEPATIHAN = ["1", "2", "3", "5", "6"]
DOT_NAMES = {"0c": 0, "240c": 1, "480c": 2, "720c": 3, "960c": 4, "Ji": 0, "Ro": 1, "Lu": 2, "Ma": 3, "Nem": 4}
SUBSCRIPT = str.maketrans("-0123456789", "₋₀₁₂₃₄₅₆₇₈₉")


def run(command: list) -> bytes:
    proc = subprocess.run(command, capture_output=True)
    if proc.returncode != 0:
        sys.exit(f"command failed: {' '.join(map(str, command))}\n{proc.stderr.decode(errors='replace')}")
    return proc.stdout


def media_dir(arg):
    value = arg or os.environ.get("MELO_INTRO_MEDIA")
    if not value:
        sys.exit("Name the third-party media folder with --media or MELO_INTRO_MEDIA.")
    folder = pathlib.Path(value).expanduser().resolve() / "other_tunings"
    if not (folder / SOURCE_NAME).is_file():
        sys.exit(f"{SOURCE_NAME} is not in {folder}")
    return folder


def cents(a, b):
    return 1200.0 * math.log2(a / b)


def spectrum(x, t0, t1):
    seg = x[int(t0 * SR):int(t1 * SR)]
    seg = seg * np.hanning(len(seg))
    n = 1 << 19
    mag = np.abs(np.fft.rfft(seg, n))
    return np.fft.rfftfreq(n, 1 / SR), mag


def peak_near(f, mag, f0, width_cents):
    lo, hi = f0 * 2 ** (-width_cents / 1200), f0 * 2 ** (width_cents / 1200)
    idx = np.nonzero((f > lo) & (f < hi))[0]
    p = idx[np.argmax(mag[idx])]
    a, b, c = np.log(mag[p - 1:p + 2] + 1e-12)
    d = 0.5 * (a - c) / (a - 2 * b + c)
    return float(f[p] + d * (f[1] - f[0])), float(20 * np.log10(mag[p] + 1e-12))


def stft(x):
    win = np.hanning(WINDOW)
    starts = np.arange(0, len(x) - WINDOW, HOP)
    frames = np.stack([x[s:s + WINDOW] * win for s in starts])
    mag = np.abs(np.fft.rfft(frames, axis=1))
    return (starts + WINDOW / 2) / SR, np.fft.rfftfreq(WINDOW, 1 / SR), mag


def detect(x, span, ratios, min_gap=MIN_GAP):
    """Onsets and candidate fundamentals of the metallophone: its fundamental and its partials at `ratios`."""
    t0, t1 = span
    seg = x[int(t0 * SR):int(t1 * SR)]
    times, freqs, mag = stft(seg)
    times = times + t0
    grid = F_LO * 2 ** (np.arange(0, int(1200 * math.log2(F_HI / F_LO)) // 5) * 5 / 1200)

    def at(fs):
        return np.stack([np.interp(fs, freqs, m) for m in mag])

    logs = [np.log(at(grid) + 1e-9)] + [np.log(at(grid * r) + 1e-9) for r in ratios]
    score = np.exp(np.mean(logs, axis=0))
    rise = np.zeros_like(score)
    rise[RISE_HOPS:] = score[RISE_HOPS:] - score[:-RISE_HOPS]
    best = rise.max(1)
    peaks, _ = find_peaks(best, distance=int(min_gap * SR / HOP), height=0.08 * best.max())
    notes = []
    for p in peaks:
        # Candidates: the fundamentals whose score rose most at this onset (local maxima along frequency).
        r = rise[p]
        local = [g for g in range(1, len(grid) - 1) if r[g] >= r[g - 1] and r[g] >= r[g + 1] and r[g] > 0]
        local = sorted(local, key=lambda g: -r[g])[:CANDIDATES]
        cands = []
        for g in local:
            col = score[:, g]
            before = col[max(0, p - RISE_HOPS)]
            top = col[p:p + RISE_HOPS].max()
            half = before + 0.5 * (top - before)
            k = max(0, p - RISE_HOPS)
            while k < p and col[k + 1] < half:
                k += 1
            frac = (half - col[k]) / max(col[k + 1] - col[k], 1e-12)
            cands.append({"onset": float(times[k] + frac * (times[k + 1] - times[k])), "candidate_hz": float(grid[g])})
        notes.append(dict(cands[0], strength=float(best[p]), candidates=cands))
    return notes


def refine(x, notes, end):
    for i, n in enumerate(notes):
        nxt = notes[i + 1]["onset"] if i + 1 < len(notes) else end
        n["duration"] = nxt - n["onset"]
        f, mag = spectrum(x, n["onset"] + 0.03, n["onset"] + min(n["duration"], 0.6))
        n["hz"], n["level_db"] = peak_near(f, mag, n["candidate_hz"], 40)
    return notes


def praat_median(snd, t0, t1, f_ref):
    part = snd.extract_part(from_time=t0, to_time=t1, preserve_times=True)
    pitch = part.to_pitch_ac(time_step=0.005, pitch_floor=150, pitch_ceiling=1200, very_accurate=True)
    f = pitch.selected_array["frequency"]
    f = f[f > 0]
    if not len(f):
        return None
    return float(np.median(f))


def name_notes(notes, scale, lowest_do):
    """Nearest tone of the scale passage, as cents above Do within the octave; octave relative to lowest_do."""
    degrees = scale["degree_cents"]
    for n in notes:
        c = cents(n["hz"], lowest_do)
        octave = math.floor((c + 120) / 1200)
        within = c - 1200 * octave
        k = int(np.argmin([abs(within - d) for d in degrees + [1200.0]]))
        if k == 5:
            k, octave = 0, octave + 1
        n["cents_above_lowest_do"] = round(c, 1)
        n["degree"] = k
        n["name"] = f"{NAMES[k]}{str(octave).translate(SUBSCRIPT)}"
        n["name_ascii"] = f"{NAMES[k]}{octave}"
        n["javanese"] = JAVANESE[k]
        n["kepatihan"] = KEPATIHAN[k]
        n["octave"] = octave
        n["off_scale_tone_cents"] = round(within - 1200 * (k == 0 and within > 600) - degrees[k], 1)
    return notes


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--media", help="the third-party media folder (else MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    folder = media_dir(args.media)
    wav = folder / "slendro_audio_mono.wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(folder / SOURCE_NAME), "-map", "0:a", "-ac", "1", "-ar", str(SR),
         "-c:a", "pcm_s16le", str(wav)])
    x, sr = sf.read(wav)
    if sr != SR:
        sys.exit("unexpected sample rate")
    total = len(x) / SR
    snd = parselmouth.Sound(str(wav))

    # The metallophone's partial ratios, from the first scale passage: each partial's peak near its nominal multiple.
    rough = refine(x, detect(x, SCALE_5EDO, [4.849], min_gap=0.4), SCALE_5EDO[1])
    ratio = []
    for r in NOMINAL_PARTIALS:
        found = []
        for n in rough:
            f, mag = spectrum(x, n["onset"] + 0.03, n["onset"] + min(n["duration"], 0.6))
            p, _ = peak_near(f, mag, r * n["hz"], 30)
            found.append(p / n["hz"])
        ratio.append(float(np.median(found)))

    out = {"source": SOURCE_NAME, "source_url": "https://www.youtube.com/shorts/u3JdMYRyG-E",
           "piece": "Ladrang Wilujeng (balungan, the main melody), as the video's banner names it",
           "metallophone_partial_ratios": [round(r, 4) for r in ratio],
           "naming": ("Do = ji, Re = ro, Mi = lu, So = ma, La = nem; octave numbers count from the melody's lowest "
                      "Do, called Do0 (Do₀); cents are above that Do (negative below it)"),
           "do_choice": ("Do = ji as the brief sets it; the video agrees: its 0-cent corner is labelled Ji, both scale "
                         "passages start and end on ji, and ji is the one tone the two tunings share exactly. The "
                         "melody's four-note phrases end on lu, nem, lu (held), ro, lu, nem, lu and nem, and the "
                         "melody ends on the low nem (La-1), its gong tone."),
           "sections": {"5edo_scale_passage_s": list(SCALE_5EDO), "traditional_scale_passage_s": list(SCALE_TRAD),
                        "5edo_melody_s": list(MELODY_5EDO), "traditional_melody_s": list(MELODY_TRAD)}}
    dots = None
    desc = folder / "video_description.json"
    if desc.is_file():
        d = json.loads(desc.read_text())
        dots = {"5edo": [r for r in d["dots_upper_pentagon"] if r["from_s"] >= MELODY_5EDO[0] - 0.1],
                "traditional": [r for r in d["dots_lower_pentagon"] if r["from_s"] >= MELODY_TRAD[0] - 0.1]}

    sines = np.zeros_like(x)
    halves = {}
    for key, scale_span, melody_span in (("5edo", SCALE_5EDO, MELODY_5EDO),
                                         ("traditional", SCALE_TRAD, MELODY_TRAD)):
        tones = refine(x, detect(x, scale_span, ratio, min_gap=0.4), scale_span[1])
        do = tones[0]["hz"]
        ups = [t["hz"] for t in tones[:6]]
        degree_cents = [round(cents(h, do), 1) for h in ups[:5]]
        scale = {"tones_hz": [round(h, 2) for h in ups], "degree_cents": degree_cents,
                 "steps_cents": [round(cents(ups[i + 1], ups[i]), 1) for i in range(5)],
                 "all_scale_passage_tones_hz": [round(t["hz"], 2) for t in tones]}
        found = detect(x, melody_span, ratio)
        # A struck metallophone tone shows its upper partials at the measured ratios (within PARTIAL_TOLERANCE cents,
        # no more than PARTIAL_FLOOR dB under the fundamental) for at least three of the four; the drum and the
        # higher line do not, and are reported separately.
        notes, rejected = [], []
        for i, n in enumerate(found):
            nxt = found[i + 1]["onset"] if i + 1 < len(found) else melody_span[1]
            tried = []
            for c in n["candidates"]:
                f, mag = spectrum(x, c["onset"] + 0.03, c["onset"] + min(nxt - c["onset"], 0.6))
                hz, level = peak_near(f, mag, c["candidate_hz"], 40)
                good = 0
                for r in ratio:
                    p, lv = peak_near(f, mag, r * hz, 30)
                    good += abs(cents(p, r * hz)) <= PARTIAL_TOLERANCE and lv >= level - PARTIAL_FLOOR
                # A new strike: the tone is louder just after the onset than just before it (a tone still ringing
                # from an earlier strike is not a new note).
                fa, ma = spectrum(x, c["onset"] + 0.02, c["onset"] + 0.22)
                fb, mb = spectrum(x, c["onset"] - 0.22, c["onset"] - 0.02)
                rise_db = peak_near(fa, ma, hz, 20)[1] - peak_near(fb, mb, hz, 20)[1]
                if rise_db < STRIKE_RISE_DB:
                    good = min(good, 2)
                tried.append({"onset": c["onset"], "candidate_hz": c["candidate_hz"], "hz": hz,
                              "partials_found": int(good), "rise_db": round(float(rise_db), 1),
                              "strength": n["strength"]})
                if good >= 3:
                    break
            if tried[-1]["partials_found"] >= 3:
                notes.append(tried[-1])
            else:
                rejected.append(tried[0])
        notes = refine(x, notes, melody_span[1])
        # The lowest Do: the median of the Do strikes in the lowest octave the melody uses Do in.
        dos = [n["hz"] for n in notes if abs(((cents(n["hz"], do) + 600) % 1200) - 600) < 60]
        lowest_do = float(np.median([h for h in dos if cents(h, min(dos)) < 60]))
        notes = name_notes(notes, scale, lowest_do)
        for n in notes:
            n["praat_hz"] = praat_median(snd, n["onset"] + 0.03, n["onset"] + min(n["duration"], 0.6), n["hz"])
        # Resynthesis.
        for n in notes:
            i0 = int(n["onset"] * SR)
            ln = min(int(min(n["duration"], 3.0) * SR), len(x) - i0)
            tt = np.arange(ln) / SR
            env = np.exp(-tt / 0.6) * np.minimum(1, tt / 0.005)
            sines[i0:i0 + ln] += 0.25 * env * np.sin(2 * math.pi * n["hz"] * tt)
        # Step sizes between the melody's own tones, from the median frequency of each named note.
        by_name = {}
        for n in notes:
            by_name.setdefault(n["name_ascii"], []).append(n["hz"])
        tones_used = sorted(((float(np.median(v)), k, len(v)) for k, v in by_name.items()))
        steps = [{"from": tones_used[i][1], "to": tones_used[i + 1][1],
                  "cents": round(cents(tones_used[i + 1][0], tones_used[i][0]), 1),
                  "minus_240": round(cents(tones_used[i + 1][0], tones_used[i][0]) - 240, 1)}
                 for i in range(len(tones_used) - 1)]
        half = {"melody_span_s": list(melody_span), "scale_passage": scale,
                "rejected_onsets": [{"onset_s": round(n["onset"], 2), "hz": round(n["hz"], 1),
                                     "partials_found": n["partials_found"], "rise_db": n["rise_db"]}
                                    for n in rejected],
                "lowest_do_hz": round(lowest_do, 2), "note_count": len(notes),
                "tune": " ".join(n["name_ascii"] for n in notes),
                "tune_kepatihan": " ".join(n["kepatihan"] for n in notes),
                "tones_used": [{"name": k, "median_hz": round(h, 2), "count": c,
                                "cents_above_lowest_do": round(cents(h, lowest_do), 1)} for h, k, c in tones_used],
                "steps_between_tones_used": steps,
                "notes": [{"onset_s": round(n["onset"], 2), "duration_s": round(n["duration"], 2),
                           "hz": round(n["hz"], 2), "cents_above_lowest_do": n["cents_above_lowest_do"],
                           "name": n["name"], "name_ascii": n["name_ascii"], "javanese": n["javanese"],
                           "kepatihan": n["kepatihan"], "octave": n["octave"],
                           "cents_from_scale_passage_tone": n["off_scale_tone_cents"],
                           "praat_hz": None if n["praat_hz"] is None else round(n["praat_hz"], 2)}
                          for n in notes]}
        if dots is not None:
            seq = dots[key]
            agree = 0
            pairs = []
            for n in notes:
                hit = [r for r in seq if r["from_s"] - 0.25 <= n["onset"] < r["to_s"] - 0.25]
                lab = hit[0]["label"] if hit else None
                same = lab is not None and DOT_NAMES[lab] == n["degree"]
                agree += same
                pairs.append({"onset_s": round(n["onset"], 2), "dot": lab, "agrees": bool(same),
                              "dot_from_s": hit[0]["from_s"] if hit else None})
            half["video_dot_check"] = {"dot_runs": len(seq), "notes_agreeing": agree, "pairs": pairs}
        halves[key] = half

    # Praat on the sines, and the original's peaks at the sines' frequencies.
    sines_path = folder / "slendro_melody_sines.wav"
    sf.write(sines_path, sines, SR, subtype="PCM_16")
    sf.write(folder / "slendro_melody_check.wav", np.stack([x, sines], 1), SR, subtype="PCM_16")
    ssnd = parselmouth.Sound(str(sines_path))
    for key, half in halves.items():
        worst_praat, worst_peak = 0.0, 0.0
        for n in half["notes"]:
            t0, t1 = n["onset_s"] + 0.03, n["onset_s"] + min(n["duration_s"], 0.6)
            p = praat_median(ssnd, t0, t1, n["hz"])
            n["sine_praat_hz"] = None if p is None else round(p, 2)
            if p is not None:
                worst_praat = max(worst_praat, abs(cents(p, n["hz"])))
            f, mag = spectrum(x, t0, t1)
            pk, _ = peak_near(f, mag, n["hz"], 30)
            n["original_peak_hz"] = round(pk, 2)
            worst_peak = max(worst_peak, abs(cents(pk, n["hz"])))
        praat_orig = [abs(cents(n["praat_hz"], n["hz"])) for n in half["notes"] if n["praat_hz"]]
        half["checks"] = {
            "sine_resynthesis_praat_worst_cents": round(worst_praat, 2),
            "original_peak_at_sine_worst_cents": round(worst_peak, 2),
            "praat_on_original_within_50_cents": f"{sum(c < 50 for c in praat_orig)} of {len(half['notes'])}"}
    out["halves"] = halves
    out["outputs"] = ["transcription.json", "slendro_audio_mono.wav", "slendro_melody_sines.wav",
                      "slendro_melody_check.wav"]
    (folder / "transcription.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    for key, half in halves.items():
        print(key, half["note_count"], half["tune"])
        print("  scale passage steps", half["scale_passage"]["steps_cents"])
        print("  tones used", [(t["name"], t["median_hz"], t["cents_above_lowest_do"]) for t in half["tones_used"]])
        print("  steps", [(s["from"], s["to"], s["cents"]) for s in half["steps_between_tones_used"]])
        print("  checks", half["checks"], half.get("video_dot_check", {}).get("notes_agreeing"))


if __name__ == "__main__":
    main()
