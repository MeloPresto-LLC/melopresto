#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Cross-check a candidate's measured bars against the peaks of its long-term average spectrum.

measure_candidates.py measures each stroke at its attack. This check is independent of onsets: it averages the power
spectrum of the whole recording, or of one excerpt (Welch, 2^16-point Hann segments, 0.67 Hz resolution), and lists
the prominent peaks between --low and --high Hz. For each bar of the register scale in <id>/measurement.json it
reports the nearest such peak and the difference in cents, and writes <id>/crosscheck_spectrum.json.

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 -I \
        Lessons/other_tunings/seven_edo_candidates/crosscheck_spectrum.py <id> [--start S --end S]
"""
import argparse
import json
import math
import os
import pathlib
import sys

import librosa
import numpy
import scipy.signal

SR = 44100


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("id")
    parser.add_argument("--media", default=os.environ.get("MELO_INTRO_MEDIA"))
    parser.add_argument("--start", type=float, default=None)
    parser.add_argument("--end", type=float, default=None)
    parser.add_argument("--low", type=float, default=200.0)
    parser.add_argument("--high", type=float, default=1100.0)
    args = parser.parse_args()
    if not args.media:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    folder = pathlib.Path(args.media).expanduser().resolve() / "other_tunings" / "candidates_7edo" / args.id
    measured = json.loads((folder / "measurement.json").read_text(encoding="utf-8"))
    offset = args.start or 0.0
    duration = None if args.end is None else args.end - offset
    y, _ = librosa.load(str(folder / f"{args.id}.mono.wav"), sr=SR, mono=True, offset=offset, duration=duration)
    freqs, power = scipy.signal.welch(y, fs=SR, window="hann", nperseg=1 << 16, noverlap=1 << 15)
    db = 10 * numpy.log10(power + 1e-20)
    band = (freqs >= args.low) & (freqs <= args.high)
    idx, props = scipy.signal.find_peaks(numpy.where(band, db, db[band].min()), prominence=6.0, distance=8)
    peaks = sorted(((float(freqs[i]), float(props["prominences"][k])) for k, i in enumerate(idx)), key=lambda p: p[0])
    rows = []
    scale = measured["register_scale"]
    bars = [scale["lowest_bar_hz"] * 2 ** (c / 1200) for c in scale["degrees_cents"]] + [scale["octave_bar_hz"]]
    for b in bars:
        hz, prom = min(peaks, key=lambda p: abs(math.log2(p[0] / b)))
        rows.append({"bar_hz": round(b, 2), "spectrum_peak_hz": round(hz, 2), "prominence_db": round(prom, 1),
                     "difference_cents": round(1200 * math.log2(hz / b), 1)})
    # the run against one 7-edo grid across all registers, without folding into an octave,
    # so that octave stretch counts against the fit; and the equal step that fits the peaks best (least squares)
    # the longest run of neighbouring strong peaks (10 dB or more) whose steps all lie between 110 and 240 cents: one
    # register's consecutive bars, without gaps where a bar is missing or a partial intrudes
    candidates = [h for h, p in peaks if p >= 10.0]
    runs, run = [], [candidates[0]]
    for h in candidates[1:]:
        if 110 <= 1200 * math.log2(h / run[-1]) <= 240:
            run.append(h)
        else:
            runs.append(run)
            run = [h]
    runs.append(run)
    strong = max(runs, key=len)
    c = [1200 * math.log2(h / strong[0]) for h in strong]
    step = 1200 / 7
    best = min(((float(numpy.mean([abs((x - o + step / 2) % step - step / 2) for x in c])), o)
                for o in numpy.arange(0, step, 0.25)), key=lambda t: t[0])
    index = [round((x - best[1]) / step) for x in c]
    slope, intercept = numpy.polyfit(index, c, 1)
    residual = [x - (slope * k + intercept) for x, k in zip(c, index)]
    chain = {"peaks_hz": [round(h, 2) for h in strong], "cents_above_lowest": [round(x, 1) for x in c],
             "steps_cents": [round(b - a, 1) for a, b in zip(c, c[1:])], "grid_index": index,
             "mad_from_7edo_grid_cents": round(best[0], 1), "best_equal_step_cents": round(float(slope), 1),
             "implied_octave_cents": round(float(slope) * 7, 1),
             "mad_from_best_equal_step_cents": round(float(numpy.mean(numpy.abs(residual))), 1)}
    print(json.dumps(chain))
    out = {"id": args.id, "span_s": [offset, args.end], "peaks": [[round(h, 2), round(p, 1)] for h, p in peaks],
           "bars": rows, "chain": chain}
    (folder / "crosscheck_spectrum.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
