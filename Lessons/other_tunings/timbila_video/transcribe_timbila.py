#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Transcribe the melody of the timbila excerpt that Other_Tunings.html plays, for notation in 7-edo with MeloPresto's
solfa names.

Input: timbila_excerpt_analysis.wav and timbila_excerpt.json, written by prepare_timbila_video.py into
other_tunings/timbila/ of the third-party media folder (--media or MELO_INTRO_MEDIA). Output, in the same folder:

- transcription.json, in the shape of the roneat's: the excerpt's span and fades, the tonic and the evidence for it, the
  bars of the melody's register, the measured steps between them, the pulse, and every melody note (onset, duration,
  Hz, cents above the tonic, 7-edo note name, whether it falls in the fade);
- timbila_melody_resynth.wav: every melody note re-synthesised as a decaying sine;
- timbila_melody_compare.wav: the original on the left channel and the sines on the right, for listening;
- check_transcription.png: the spectrogram of the melody's register with the transcribed notes drawn over it.

The orchestra plays several parts at once: a bass line (120 to 200 Hz), long ringing notes and runs in the middle
(240 to 330 Hz), a high repeated figure (about 920 Hz) and, between them, the melody, the uppermost clear line of the
middle register (about 355 to 660 Hz), whose phrases fall by step. The melody is separated by its register and its
loudness, with the stroke detector of the roneat transcription (Lessons/other_tunings/roneat_video/transcribe_roneat.py):

1. the excerpt's sound is band-passed to MELODY_BAND (4th-order Butterworth, forward and backward);
2. onsets and the new-energy peaks of each stroke, as for the roneat, between 342 and 700 Hz (above the middle
   part's highest bar, about 325 Hz);
3. the register's bars: the loudest new peak of each stroke, clustered within 35 cents; a cluster heard twice is a bar;
4. a melody note: a stroke whose loudest new peak lies on a bar, rose by MIN_RISE_DB or more, and lies within
   MELODY_FLOOR_DB of the loudest melody stroke of the excerpt. Quieter strokes in the register are the other parts'
   notes and the knocks of mallets on ringing bars;
5. each note's frequency from the longer window after it, checked with Praat (parselmouth), as for the roneat; a note
   on which they disagree by more than 40 cents, or measured more than 30 cents from its bar, is dropped;
6. the tonic, Do: the music's home note, judged from its cadences. Twice in the excerpt the whole orchestra stops
   together for about 1.3 s and starts again; the last stroke before each stop is the cadence. The pitch classes
   sounding in that stroke, from 100 to 1000 Hz, are named by the melody's bars, octave-equivalent within 45 cents,
   and the class that most of them share is Do. The melody's last notes before the stops, and the time each degree
   sounds, are reported beside it;
7. names: the register's bars (seven or more) are consecutive degrees, each named by its degree above or below Do in
   MeloPresto's default solfa names; octave 0 is the octave whose Do lies between 262 and 523 Hz (middle C and the C
   above it), as for the Canon in D on the same page;
8. the rhythm: the orchestra's pulse from the autocorrelation of the onset strength of the whole excerpt; each melody
   note's place on a grid of half-pulses, counted from the last note, against the pulse;
9. the check, as for the roneat: the notes as sines, the detector run on the sines, and the original's new-energy
   spectrum at every melody note compared with the sines'.

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 -I \
        Lessons/other_tunings/timbila_video/transcribe_timbila.py
"""
import argparse
import collections
import importlib.util
import json
import math
import os
import pathlib
import sys

import librosa
import numpy
import scipy.signal

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("transcribe_roneat", HERE.parent / "roneat_video" / "transcribe_roneat.py")
tr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tr)

SR = tr.SR
SOLFA = tr.SOLFA
EDO7_STEP = tr.EDO7_STEP
MELODY_BAND = (335.0, 720.0)
DETECT_HZ = (342.0, 700.0)
MIN_RISE_DB = 12.0
MELODY_FLOOR_DB = -20.0
SAME_NOTE_S = 0.06
CLASS_TOLERANCE_CENTS = 45.0
CADENCE_FLOOR_DB = -15.0
DO0_RANGE_HZ = (261.63, 523.25)


def name(step: int) -> str:
    return tr.name(step)


def bandpass(y: numpy.ndarray, band: tuple) -> numpy.ndarray:
    sos = scipy.signal.butter(4, band, btype="band", fs=SR, output="sos")
    return scipy.signal.sosfiltfilt(sos, y).astype(numpy.float32)


def melody_strokes(yb: numpy.ndarray, bars=None):
    tr.LOW_HZ, tr.HIGH_HZ = DETECT_HZ
    times = tr.onsets(yb)
    strokes = tr.stroke_candidates(yb, times)
    if bars is None:
        seeds = [max(s["peaks"], key=lambda p: p["db"])["hz"] for s in strokes if s["peaks"]]
        bars = [float(numpy.median(g)) for g in tr.cluster(seeds, tr.BAR_TOLERANCE_CENTS) if len(g) >= 2]
    freqs = numpy.fft.rfftfreq(tr.NFFT_PAD, 1 / SR)
    out = []
    for i, s in enumerate(strokes):
        if not s["peaks"]:
            continue
        loudest = max(s["peaks"], key=lambda p: p["db"])
        bar = tr.nearest_bar(loudest["hz"], bars)
        if bar is None or loudest["rise_db"] < MIN_RISE_DB:
            continue
        following = strokes[i + 1]["t"] if i + 1 < len(strokes) else s["t"] + 0.3
        length = float(numpy.clip(following - s["t"] - 0.015, 0.03, 0.09))
        post = tr.amplitude_spectrum(yb, s["t"] + 0.012, s["t"] + 0.012 + length)
        pre = tr.amplitude_spectrum(yb, s["t"] - 0.045, s["t"] - 0.003)
        k = int(round(loudest["hz"] / freqs[1]))
        out.append({"t": s["t"], "bar": bar, "abs_db": 20 * math.log10(max(post[k] - pre[k], 1e-9)), "rise_db": loudest["rise_db"]})
    if not out:
        return [], bars
    top = max(o["abs_db"] for o in out)
    notes = []
    for o in out:
        if o["abs_db"] - top < MELODY_FLOOR_DB:
            continue
        if notes and o["bar"] == notes[-1]["bar"] and o["t"] - notes[-1]["t"] < SAME_NOTE_S:
            continue
        notes.append({**o, "db": o["abs_db"] - top})
    return notes, bars


def class_index(hz: float, bar_hz: list):
    """The degree class (0 to 6, the first seven of the consecutive bars) that holds hz octave-equivalently, or None."""
    for i, b in enumerate(bar_hz[:7]):
        c = tr.cents(hz, b) % 1200
        if min(c, 1200 - c) <= CLASS_TOLERANCE_CENTS:
            return i
    return None


def cadence(y: numpy.ndarray, stop_from: float, bar_hz: list) -> dict:
    """The pitch classes of the last stroke before a stop: the peaks of 20 to 250 ms after it, 100 to 1000 Hz."""
    env = librosa.onset.onset_strength(y=y[:int(stop_from * SR)], sr=SR, hop_length=256)
    times = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=256, units="time")
    last = float(times[-1])
    spectrum = tr.amplitude_spectrum(y, last + 0.02, last + 0.25)
    freqs = numpy.fft.rfftfreq(tr.NFFT_PAD, 1 / SR)
    level = 20 * numpy.log10(spectrum + 1e-9)
    band = (freqs > 100) & (freqs < 1000)
    top = level[band].max()
    peaks, _ = scipy.signal.find_peaks(numpy.where(band, level, -400.0), distance=int(15 / freqs[1]))
    peaks = [p for p in peaks if level[p] >= top + CADENCE_FLOOR_DB]
    found = [{"hz": round(float(freqs[p]), 1), "db": round(float(level[p] - top), 1), "class": class_index(float(freqs[p]), bar_hz)} for p in peaks]
    return {"last_stroke_s": round(last, 2), "peaks": found}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--media", default=os.environ.get("MELO_INTRO_MEDIA"),
                        help="the third-party media folder (default: $MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    if not args.media:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    folder = pathlib.Path(args.media).expanduser().resolve() / "other_tunings" / "timbila"
    info = json.loads((folder / "timbila_excerpt.json").read_text(encoding="utf-8"))
    excerpt = info["excerpt"]
    offset = excerpt["source_start_s"]
    fade_start = excerpt["fade_out"]["excerpt_start_s"]
    y, _ = librosa.load(str(folder / "timbila_excerpt_analysis.wav"), sr=SR, mono=True)
    length = y.size / SR
    yb = bandpass(y, MELODY_BAND)

    # 1-4. melody notes
    found, bars = melody_strokes(yb)
    # 5. frequencies
    raw = []
    for i, n in enumerate(found):
        following = found[i + 1]["t"] if i + 1 < len(found) else length
        m = tr.measure_hz(yb, n["t"], following, n["bar"])
        raw.append({**n, "onset_s": n["t"], "hz": m["hz"], "praat_hz": m["praat_hz"], "window_s": m["window_s"], "level": m["level"]})
    bar_hz = {}
    for b in bars:
        mine = [n["hz"] for n in raw if n["bar"] == b]
        long = [n["hz"] for n in raw if n["bar"] == b and n["window_s"] >= 0.12]
        if mine:
            bar_hz[b] = float(numpy.median(long if len(long) >= 2 else mine))
    dropped = [n for n in raw if n["bar"] not in bar_hz or abs(tr.cents(n["hz"], bar_hz[n["bar"]])) > tr.MEASURE_DROP_CENTS
               or (n["praat_hz"] is not None and abs(tr.cents(n["praat_hz"], n["hz"])) > tr.PRAAT_DROP_CENTS)]
    raw = [n for n in raw if n not in dropped]
    played = sorted(b for b in bar_hz if any(n["bar"] == b for n in raw))
    if len(played) < 7:
        sys.exit(f"the melody's register holds {len(played)} bars, fewer than the seven degrees: {[round(bar_hz[b], 1) for b in played]}")
    hz_list = [bar_hz[b] for b in played]
    for i in range(len(hz_list) - 1):
        step = tr.cents(hz_list[i + 1], hz_list[i])
        if not 100 < step < 260:
            sys.exit(f"bars {hz_list[i]:.1f} and {hz_list[i + 1]:.1f} Hz are {step:.0f} cents apart, not one degree")

    # 6. tonic from the cadences before the two stops
    cadences = []
    for stop in excerpt["near_stops"]:
        stop_from = stop["quiet_from_s"] - offset
        cadences.append(cadence(y, stop_from - 0.3, hz_list) | {"stop_quiet_from_s": round(stop_from, 2)})
    votes = collections.Counter(p["class"] for c in cadences for p in c["peaks"] if p["class"] is not None)
    weight = collections.Counter()
    for a, b in zip(raw, raw[1:] + [None]):
        weight[played.index(a["bar"])] += min((b["onset_s"] if b else length) - a["onset_s"], 1.0)
    before_stop = []
    for c in cadences:
        last = [n for n in raw if n["onset_s"] <= c["last_stroke_s"] + 0.05]
        if last:
            before_stop.append(played.index(last[-1]["bar"]))
    tonic_index = votes.most_common(1)[0][0] if votes else max(weight, key=weight.get)
    # the Do in 262..523 Hz is Do0; the melody's bars span less than an octave, so their octave is fixed by it
    tonic_hz = hz_list[tonic_index]
    while tonic_hz >= DO0_RANGE_HZ[1]:
        tonic_hz /= 2
    while tonic_hz < DO0_RANGE_HZ[0]:
        tonic_hz *= 2
    shift = round(math.log2(tonic_hz / hz_list[tonic_index]))  # octaves from the melody's tonic bar to Do0

    def step_of(index: int) -> int:
        return index - tonic_index - 7 * shift

    # 8. pulse and grid
    env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=256)
    ac = librosa.autocorrelate(env - env.mean())
    lags = numpy.arange(ac.size) * 256 / SR
    window = (lags > 0.3) & (lags < 0.6)
    candidates = [i for i in range(1, ac.size - 1) if window[i] and ac[i] > ac[i - 1] and ac[i] > ac[i + 1]]
    pulse_i = max(candidates, key=lambda i: ac[i])
    a0, a1, a2 = ac[pulse_i - 1], ac[pulse_i], ac[pulse_i + 1]
    pulse = float((pulse_i + 0.5 * (a0 - a2) / (a0 - 2 * a1 + a2)) * 256 / SR)
    half = pulse / 2
    grid = [0.0]
    for a, b in zip(raw, raw[1:]):
        grid.append(grid[-1] + max(1, round((b["onset_s"] - a["onset_s"]) / half)))
    for n, g in zip(raw, grid):
        n["grid_half_pulses"] = g

    # notes
    notes_out = []
    for i, n in enumerate(raw):
        index = played.index(n["bar"])
        step = step_of(index)
        following = raw[i + 1]["onset_s"] if i + 1 < len(raw) else length
        notes_out.append({
            "index": i,
            "onset_s": round(n["onset_s"], 2),
            "source_s": round(n["onset_s"] + offset, 2),
            "duration_s": round(following - n["onset_s"], 2),
            "hz": round(n["hz"], 1),
            "cents_above_tonic": round(tr.cents(n["hz"], tonic_hz), 1),
            "name": name(step),
            "edo7_step": step,
            "edo7_cents": round(step * EDO7_STEP, 1),
            "line": "melody",
            "grid_half_pulses": n["grid_half_pulses"],
            "duration_half_pulses": (raw[i + 1]["grid_half_pulses"] - n["grid_half_pulses"]) if i + 1 < len(raw) else round((length - n["onset_s"]) / half, 1),
            "level_db_in_melody": round(n["db"], 1),
            "praat_hz": None if n["praat_hz"] is None else round(n["praat_hz"], 1),
            "in_fade_out": n["onset_s"] >= fade_start,
        })

    # 9. check
    synth = tr.resynthesize(raw, length)
    tr.write_wav(folder / "timbila_melody_resynth.wav", synth)
    original = y / (numpy.max(numpy.abs(y)) + 1e-9) * 0.5
    tr.write_wav(folder / "timbila_melody_compare.wav", numpy.stack([original, synth[:original.size]], axis=1))
    synth32 = synth.astype(numpy.float32)
    s_notes, _ = melody_strokes(synth32, bars=list(bar_hz))
    recovered = [n for n in raw if any(s["bar"] == n["bar"] and abs(s["t"] - n["onset_s"]) <= 0.02 for s in s_notes)]
    pitch_errors = [abs(tr.cents(tr.measure_hz(synth32, n["onset_s"], n["onset_s"] + n["window_s"] + 0.02, n["bar"], praat=False)["hz"], n["hz"]))
                    for n in raw if n["window_s"] >= 0.06]
    freqs = numpy.fft.rfftfreq(tr.NFFT_PAD, 1 / SR)
    band = (freqs > DETECT_HZ[0]) & (freqs < DETECT_HZ[1])
    similarity = []
    for n in raw:
        t = n["onset_s"]

        def new_energy(signal):
            pre = tr.amplitude_spectrum(signal, t - 0.045, t - 0.003)
            post = tr.amplitude_spectrum(signal, t + 0.012, t + 0.072)
            return numpy.maximum(post - pre, 0)[band]
        a_spec, b_spec = new_energy(yb), new_energy(synth32)
        similarity.append((t, float(a_spec @ b_spec / (numpy.linalg.norm(a_spec) * numpy.linalg.norm(b_spec) + 1e-12))))
    praat_diffs = [abs(tr.cents(n["praat_hz"], n["hz"])) for n in raw if n["praat_hz"]]

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    spec = numpy.abs(librosa.stft(y, n_fft=8192, hop_length=512))
    sf = librosa.fft_frequencies(sr=SR, n_fft=8192)
    mask = (sf > 100) & (sf < 1200)
    image = librosa.amplitude_to_db(spec[mask], ref=spec.max())
    fig, axes = plt.subplots(3, 1, figsize=(22, 16))
    third = length / 3
    for q, ax in enumerate(axes):
        ax.imshow(image, origin="lower", aspect="auto", extent=[0, length, sf[mask][0], sf[mask][-1]], vmin=-60, vmax=0, cmap="magma")
        ax.set_yscale("log")
        ax.set_xlim(q * third, (q + 1) * third)
        ax.set_yticks([120, 150, 180, 220, 270, 330, 400, 490, 600, 730, 900, 1100])
        ax.get_yaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        for n, o in zip(raw, notes_out):
            if q * third - 1 <= n["onset_s"] <= (q + 1) * third:
                ax.plot([n["onset_s"], n["onset_s"] + min(o["duration_s"], 0.6)], [n["hz"], n["hz"]], color="#7cff00", lw=1.6)
                ax.text(n["onset_s"], n["hz"] * 1.03, o["name"], color="#7cff00", fontsize=8)
        ax.axvline(fade_start, color="white", lw=0.8, ls="--")
    axes[0].set_title("timbila excerpt: spectrogram with the transcribed melody (green); dashed line: start of the fade-out")
    fig.savefig(folder / "check_transcription.png", dpi=60, bbox_inches="tight")
    plt.close(fig)

    steps = [{"from": name(step_of(i)), "to": name(step_of(i + 1)), "degrees": 1, "cents": round(tr.cents(hz_list[i + 1], hz_list[i]), 1),
              "minus_7edo_cents": round(tr.cents(hz_list[i + 1], hz_list[i]) - EDO7_STEP, 1)} for i in range(len(hz_list) - 1)]
    octaves = [{"from": name(step_of(i)), "to": name(step_of(i + 7)), "cents": round(tr.cents(hz_list[i + 7], hz_list[i]), 1)}
               for i in range(len(hz_list) - 7)]
    result = {
        "title": "Venancio Mbande - Chopi Timbila",
        "creator": "HiMLBLOZEN (Fragile Cultures)",
        "url": info["source"]["url"],
        "what_plays": "an eleven-piece Chopi timbila orchestra (the video's caption: Venancio Mbande's seven-year-old son Domingos leads it); in the excerpt the camera shows one player at a large timbila. Parts: a bass line (120 to 200 Hz), ringing notes and runs in the middle (240 to 330 Hz), the melody above them (355 to 660 Hz), and a high repeated figure near 920 Hz",
        "transcribed_part": "the melody: the uppermost clear line of the middle register, Do-centred names So₋₁ to Fa₀ (about 355 to 660 Hz), separated by register and loudness; in interlocking music it may join notes of more than one player",
        "excerpt": {k: excerpt[k] for k in ("file", "source_start_s", "source_end_s", "fade_out", "fade_in", "fade_in_needed", "near_stops", "duration_s")},
        "time_base": f"seconds from the start of the excerpt (source time minus {offset:.2f} s)",
        "naming": {
            "tuning": "7-edo, 171.4 cents a step",
            "names": "MeloPresto's default solfa names, Do Re Mi Fa So La Ti, with octave numbers. The melody's seven bars are seven consecutive degrees; each takes the name of its degree above or below Do. Octave 0 is the octave whose Do lies between 262 and 523 Hz.",
            "reference_pitch_re0_hz_in_7edo": round(tonic_hz * 2 ** (1 / 7), 2),
        },
        "tonic": {
            "name": "Do₀",
            "hz": round(tonic_hz, 2),
            "evidence": {
                "cadences_before_the_stops": [{**c, "peaks": [{**p, "class": None if p["class"] is None else name(step_of(p["class"]))[:2]} for p in c["peaks"]]} for c in cadences],
                "cadence_votes_by_degree": {name(step_of(c))[:2]: v for c, v in votes.items()},
                "melody_note_before_each_stop": [name(step_of(i)) for i in before_stop],
                "melody_seconds_by_degree": {name(step_of(c))[:2]: round(v, 2) for c, v in sorted(weight.items())},
            },
        },
        "bars": [{"name": name(step_of(i)), "hz": round(h, 2), "cents_above_tonic": round(tr.cents(h, tonic_hz), 1),
                  "edo7_cents": round(step_of(i) * EDO7_STEP, 1), "notes": sum(1 for n in raw if n["bar"] == played[i])} for i, h in enumerate(hz_list)],
        "steps": steps,
        "octaves": octaves,
        "tempo": {
            "pulse_s": round(pulse, 3),
            "pulses_per_minute": round(60 / pulse, 1),
            "grid": "grid_half_pulses counts half-pulses from the first melody note; each interval is rounded to whole half-pulses",
        },
        "lines": {"melody": {"notes": len(notes_out), "lowest": min(notes_out, key=lambda n: n["hz"])["name"], "highest": max(notes_out, key=lambda n: n["hz"])["name"]}},
        "check": {
            "notes": len(raw),
            "dropped_as_misdetections": [{"onset_s": round(n["onset_s"], 2), "hz": round(n["hz"], 1)} for n in dropped],
            "recovered_from_sines": len(recovered),
            "missed_in_sines_at_s": [round(n["onset_s"], 2) for n in raw if n not in recovered],
            "sine_pitch_error_cents": {"median": round(float(numpy.median(pitch_errors)), 2), "max": round(float(numpy.max(pitch_errors)), 2)},
            "praat_vs_fft_cents": {"median": round(float(numpy.median(praat_diffs)), 2), "p90": round(float(numpy.percentile(praat_diffs, 90)), 2),
                                   "max": round(float(numpy.max(praat_diffs)), 2), "measured": len(praat_diffs)},
            "note_spectrum_similarity": {"median": round(float(numpy.median([s for _, s in similarity])), 3),
                                         "min": round(float(numpy.min([s for _, s in similarity])), 3),
                                         "below_0.6_at_s": [round(t, 2) for t, s in similarity if s < 0.6]},
            "files": ["timbila_melody_resynth.wav", "timbila_melody_compare.wav", "check_transcription.png"],
        },
        "notes": notes_out,
    }
    (folder / "transcription.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("tonic", "bars", "steps", "tempo", "lines", "check")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
