#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Measure the tuning of xylophone recordings that are candidates for 7-edo, and rank them by their fit to 7-edo.

Input: for each candidate, other_tunings/candidates_7edo/<id>/<id>.audio.* (the audio yt-dlp extracted) and
<id>.audio.info.json, in the third-party media folder (--media or MELO_INTRO_MEDIA). Output, in the same folder:

- <id>/<id>.mono.wav: the audio, mono, 44.1 kHz (made with ffmpeg if absent);
- <id>/measurement.json: every measured note, the bars, the pitch classes with their spread, the steps, the fits to
  7-edo and to the Western diatonic scale, the octave sizes, and the best 35 s excerpt;
- ranking.json and ranking.md: all candidates, ranked by their mean absolute deviation from 7-edo.

Method, reusing Lessons/other_tunings/roneat_video/transcribe_roneat.py:

1. onsets: spectral flux of the log spectrum between 200 Hz and 3 kHz (its onsets());
2. at each onset, the spectral peaks that rose at the stroke (its stroke_candidates(), the band widened to the
   instrument's range); the stroke's note is its loudest new peak;
3. each note's frequency: the peak nearest it in a window from 15 ms after the onset up to 200 ms, Hann, zero-padded,
   interpolated, and Praat's autocorrelation pitch on the same window band-passed within 8% (its measure_hz()). A note
   on which the two disagree by more than 40 cents is dropped;
4. the bars: notes clustered within 35 cents; a bar needs at least --min-notes notes. Bars an octave apart (within
   60 cents) form one pitch class; a pitch class's value is the median of its notes folded into one octave;
5. the fits: the mean absolute deviation, in cents, of the pitch classes from the nearest 7-edo scale (the offset that
   minimises it), and from the nearest Western diatonic scale (12-edo major scale, every rotation, every offset). With
   seven pitch classes, the classes are matched to the scale degrees in order; otherwise each to its nearest degree;
6. the excerpt: the 35 s window (in 0.5 s steps) with the most measured notes per second whose loudest peak stands
   well clear of the rest of the stroke's spectrum, and the least unpitched energy (spectral flatness).

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 -I \
        Lessons/other_tunings/seven_edo_candidates/measure_candidates.py [--only <id> ...]
"""
import argparse
import importlib.util
import itertools
import json
import math
import os
import pathlib
import subprocess
import sys

import librosa
import numpy

sys.dont_write_bytecode = True  # leave no cache beside the imported roneat script
HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("transcribe_roneat", HERE.parent / "roneat_video" / "transcribe_roneat.py")
roneat = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(roneat)

SR = roneat.SR
cents = roneat.cents
EDO7 = [i * 1200.0 / 7 for i in range(7)]
MAJOR = [0.0, 200.0, 400.0, 500.0, 700.0, 900.0, 1100.0]
EXCERPT_S = 35.0
PRAAT_DROP_CENTS = 40.0
BAR_CENTS = 35.0
OCTAVE_CENTS = 60.0
CLEAR_DB = 6.0


def wrap(c: float) -> float:
    """A signed distance in cents folded into (-600, 600]."""
    c = (c + 600.0) % 1200.0 - 600.0
    return c


def fit(classes: list, scale: list, rotations: bool) -> dict:
    """Best mean absolute deviation of the pitch classes (cents in one octave) from the scale, over offsets and rotations."""
    classes = sorted(c % 1200 for c in classes)
    best = None
    modes = range(len(scale)) if rotations else [0]
    for mode in modes:
        rotated = sorted((s - scale[mode]) % 1200 for s in scale)
        for start in numpy.arange(0, 1200, 0.25):
            target = [(r + start) % 1200 for r in rotated]
            if len(classes) == len(target):
                # order-preserving: try each cyclic alignment of sorted classes to sorted targets
                tsorted = sorted(target)
                devs = None
                for k in range(len(tsorted)):
                    d = [wrap(classes[i] - tsorted[(i + k) % len(tsorted)]) for i in range(len(classes))]
                    if devs is None or sum(map(abs, d)) < sum(map(abs, devs)):
                        devs = d
            else:
                devs = [min((wrap(c - t) for t in target), key=abs) for c in classes]
            mad = float(numpy.mean(numpy.abs(devs)))
            if best is None or mad < best["mad_cents"] - 1e-9:
                best = {"mad_cents": mad, "max_abs_cents": float(numpy.max(numpy.abs(devs))), "offset_cents": float(start),
                        "mode_rotation": mode, "deviations_cents": [round(float(x), 1) for x in devs]}
    if rotations:
        names = ["Ionian (major)", "Dorian", "Phrygian", "Lydian", "Mixolydian", "Aeolian (minor)", "Locrian"]
        best["mode_name"] = names[best["mode_rotation"]]
    else:
        best.pop("mode_rotation")
    return best


def ensure_wav(folder: pathlib.Path, cid: str) -> pathlib.Path:
    wav = folder / f"{cid}.mono.wav"
    if not wav.exists():
        source = next(p for p in folder.glob(f"{cid}.audio.*") if not p.name.endswith(".json"))
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(source), "-ac", "1", "-ar", str(SR),
                        str(wav)], check=True)
    return wav


def measure(y: numpy.ndarray, low: float, high: float) -> tuple:
    roneat.LOW_HZ, roneat.HIGH_HZ = low, high
    times = roneat.onsets(y)
    strokes = roneat.stroke_candidates(y, times)
    notes, rejected = [], 0
    length = y.size / SR
    for i, s in enumerate(strokes):
        if not s["peaks"]:
            continue
        loudest = max(s["peaks"], key=lambda p: p["db"])
        if loudest["rise_db"] < 6.0:
            continue
        others = [p["db"] for p in s["peaks"] if p is not loudest and abs(cents(p["hz"], loudest["hz"])) > 90]
        clarity = -max(others) if others else 26.0
        following = strokes[i + 1]["t"] if i + 1 < len(strokes) else length
        m = roneat.measure_hz(y, s["t"], following, loudest["hz"])
        if m["hz"] <= 0 or m["praat_hz"] is None or abs(cents(m["praat_hz"], m["hz"])) > PRAAT_DROP_CENTS:
            rejected += 1
            continue
        notes.append({"onset_s": round(s["t"], 3), "hz": round(m["hz"], 2), "praat_hz": round(m["praat_hz"], 2),
                      "window_s": m["window_s"], "clarity_db": round(clarity, 1)})
    return notes, rejected, len(strokes)


def bars_and_classes(notes: list, min_notes: int) -> dict:
    hz = sorted(n["hz"] for n in notes)
    groups = roneat.cluster(hz, BAR_CENTS)
    bars = [{"hz": float(numpy.median(g)), "notes": len(g)} for g in groups if len(g) >= min_notes]
    for b in bars:
        mine = [h for h in hz if abs(cents(h, b["hz"])) <= BAR_CENTS]
        b["spread_cents"] = round(float(numpy.ptp([cents(h, b["hz"]) for h in mine])), 1)
        b["sd_cents"] = round(float(numpy.std([cents(h, b["hz"]) for h in mine])), 1)
    # pitch classes: fold bars into an octave above the lowest bar, merge within OCTAVE_CENTS
    ref = bars[0]["hz"]
    folded = sorted(((cents(b["hz"], ref) % 1200, b) for b in bars), key=lambda x: x[0])
    groups = [[folded[0]]]
    for item in folded[1:]:
        if item[0] - groups[-1][-1][0] <= OCTAVE_CENTS:
            groups[-1].append(item)
        else:
            groups.append([item])
    if len(groups) > 1 and groups[-1][-1][0] - 1200 + OCTAVE_CENTS >= groups[0][0][0]:
        groups[0] = [(c - 1200, b) for c, b in groups.pop()] + groups[0]
    classes = []
    for g in groups:
        members = [b for _, b in g]
        values = []
        for n in notes:
            for b in members:
                if abs(cents(n["hz"], b["hz"])) <= BAR_CENTS:
                    values.append(wrap(cents(n["hz"], ref) - g[0][0]) + g[0][0])
        centre = float(numpy.median(values))
        classes.append({"cents_above_lowest_bar": round(centre % 1200, 1), "notes": len(values),
                        "spread_cents": round(float(numpy.ptp(values)), 1),
                        "iqr_cents": round(float(numpy.subtract(*numpy.percentile(values, [75, 25]))), 1),
                        "bars_hz": [round(b["hz"], 2) for b in members]})
    classes.sort(key=lambda c: c["cents_above_lowest_bar"])
    # octaves: pairs of bars about 1200 cents apart
    octaves = []
    for a, b in itertools.combinations(bars, 2):
        c = cents(b["hz"], a["hz"])
        if abs(abs(c) - 1200) <= OCTAVE_CENTS:
            octaves.append({"low_hz": round(min(a["hz"], b["hz"]), 2), "high_hz": round(max(a["hz"], b["hz"]), 2),
                            "cents": round(abs(c), 1)})
    return {"reference_hz": round(ref, 2), "bars": bars, "classes": classes, "octaves": octaves}


def rotate_to_tonic(classes: list, tonic: int) -> list:
    base = classes[tonic]["cents_above_lowest_bar"]
    rotated = sorted(((c["cents_above_lowest_bar"] - base) % 1200, c) for c in classes)
    degrees = [round(r, 1) for r, _ in rotated]
    steps = [round((degrees[(i + 1) % len(degrees)] - degrees[i]) % 1200, 1) for i in range(len(degrees))]
    return degrees, steps


def best_excerpt(y: numpy.ndarray, notes: list, class_hz: list) -> dict:
    length = y.size / SR
    flat = librosa.feature.spectral_flatness(y=y, n_fft=2048, hop_length=1024)[0]
    flat_t = numpy.arange(flat.size) * 1024 / SR
    on_class = [n for n in notes if any(abs(wrap(cents(n["hz"], h))) <= BAR_CENTS for h in class_hz)]
    best = None
    span = min(EXCERPT_S, length)
    for start in numpy.arange(0, max(0.0, length - span) + 0.01, 0.5):
        inside = [n for n in on_class if start <= n["onset_s"] < start + span]
        clear = [n for n in inside if n["clarity_db"] >= CLEAR_DB]
        f = float(numpy.median(flat[(flat_t >= start) & (flat_t < start + span)]))
        score = len(clear) / span * (1.0 - min(1.0, 20 * f))
        if best is None or score > best["score"]:
            best = {"start_s": round(float(start), 1), "end_s": round(float(start + span), 1), "score": round(score, 3),
                    "notes": len(inside), "clear_notes": len(clear), "median_flatness": round(f, 4)}
    return best


def octave_scale(bars: list, notes: list) -> dict:
    """The scale read from one register: the bars from a bar up to its octave partner, in the octave holding the most
    notes (preferring one with exactly seven bars), so that octave stretch or compression does not blur the degrees.

    A bar within 90 cents of a bar with four times its notes is taken as a misdetection (a sideband or a partial of the
    busier bar) and left out. Each degree also gathers the notes of its octave partners in other registers."""
    keep = [b for b in bars if not any(o is not b and abs(cents(o["hz"], b["hz"])) < 90 and o["notes"] >= 4 * b["notes"]
                                        for o in bars)]
    keep.sort(key=lambda b: b["hz"])
    options = []
    for i, b in enumerate(keep):
        partners = [j for j in range(i + 1, len(keep)) if abs(cents(keep[j]["hz"], b["hz"]) - 1200) <= 80]
        if not partners:
            continue
        j = min(partners, key=lambda j: abs(cents(keep[j]["hz"], b["hz"]) - 1200))
        inside = keep[i:j]
        options.append((len(inside) == 7, sum(x["notes"] for x in keep[i:j + 1]), i, j))
    if not options:
        return {}
    _, _, i, j = max(options)
    inside, top = keep[i:j], keep[j]
    base = inside[0]["hz"]
    degrees = [cents(b["hz"], base) for b in inside]
    octave = cents(top["hz"], base)
    steps = [b - a for a, b in zip(degrees, degrees[1:] + [octave])]
    per_degree = []
    for b, d in zip(inside, degrees):
        here = [cents(n["hz"], b["hz"]) for n in notes if abs(cents(n["hz"], b["hz"])) <= BAR_CENTS]
        family = [x for x in keep if abs(wrap(cents(x["hz"], b["hz"]))) <= 80]
        allreg = [wrap(cents(n["hz"], b["hz"])) for n in notes
                  if any(abs(cents(n["hz"], x["hz"])) <= BAR_CENTS for x in family)]
        per_degree.append({"bar_hz": round(b["hz"], 2), "cents_above_lowest": round(d, 1), "notes_this_bar": len(here),
                           "sd_cents_this_bar": round(float(numpy.std(here)), 1),
                           "range_cents_this_bar": round(float(numpy.ptp(here)), 1),
                           "notes_all_octaves": len(allreg),
                           "iqr_cents_all_octaves": round(float(numpy.subtract(*numpy.percentile(allreg, [75, 25]))), 1),
                           "octave_partners_hz": [round(x["hz"], 2) for x in family if x is not b]})
    equal = [k * octave / len(inside) for k in range(len(inside))]
    return {"lowest_bar_hz": round(base, 2), "octave_bar_hz": round(top["hz"], 2), "octave_cents": round(octave, 1),
            "degrees_cents": [round(d, 1) for d in degrees], "steps_cents": [round(s, 1) for s in steps],
            "degree_detail": per_degree, "fit_7edo": fit(degrees, EDO7, rotations=False) if len(inside) == 7 else None,
            "fit_diatonic": fit(degrees, MAJOR, rotations=True) if len(inside) == 7 else None,
            "fit_equal_division_of_measured_octave": {
                "step_cents": round(octave / len(inside), 1),
                "mad_cents": round(float(numpy.mean([abs(d - e) for d, e in zip(degrees, equal)])), 1)},
            "excluded_bars_hz": [round(b["hz"], 2) for b in bars if b not in keep]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--media", default=os.environ.get("MELO_INTRO_MEDIA"),
                        help="the third-party media folder (default: $MELO_INTRO_MEDIA)")
    parser.add_argument("--only", nargs="*", help="candidate ids to measure (default: every folder)")
    parser.add_argument("--low", type=float, default=110.0, help="lowest note frequency considered, Hz")
    parser.add_argument("--high", type=float, default=1600.0, help="highest note frequency considered, Hz")
    parser.add_argument("--min-notes", type=int, default=4, help="notes a bar needs to count")
    args = parser.parse_args()
    if not args.media:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    root = pathlib.Path(args.media).expanduser().resolve() / "other_tunings" / "candidates_7edo"
    ids = args.only or sorted(p.name for p in root.iterdir() if p.is_dir())
    results = []
    for cid in ids:
        folder = root / cid
        info = json.loads((folder / f"{cid}.audio.info.json").read_text(encoding="utf-8"))
        y, _ = librosa.load(str(ensure_wav(folder, cid)), sr=SR, mono=True)
        notes, rejected, strokes = measure(y, args.low, args.high)
        shape = bars_and_classes(notes, args.min_notes)
        classes = shape["classes"]
        pcs = [c["cents_above_lowest_bar"] for c in classes]
        # tonic candidate: the pitch class with the most notes
        tonic = max(range(len(classes)), key=lambda i: classes[i]["notes"])
        degrees, steps = rotate_to_tonic(classes, tonic)
        class_hz = [shape["reference_hz"] * 2 ** (p / 1200) for p in pcs]
        result = {
            "id": cid, "url": f"https://www.youtube.com/watch?v={cid}", "title": info.get("title"),
            "creator": info.get("uploader"), "duration_s": info.get("duration"),
            "strokes_detected": strokes, "notes_measured": len(notes), "notes_rejected_praat": rejected,
            "pitch_classes": len(classes), "tonic_candidate_index": tonic,
            "degrees_cents_above_tonic_candidate": degrees, "steps_cents": steps, "smallest_step_cents": min(steps),
            "largest_step_cents": max(steps), "fit_7edo": fit(pcs, EDO7, rotations=False),
            "fit_diatonic": fit(pcs, MAJOR, rotations=True), "excerpt": best_excerpt(y, notes, class_hz),
            "register_scale": octave_scale(shape["bars"], notes),
            **shape,
        }
        (folder / "measurement.json").write_text(json.dumps({**result, "notes": notes}, indent=1, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
        results.append(result)
        rs = result["register_scale"]
        print(f"{cid}: folded {len(classes)} classes, 7-edo MAD {result['fit_7edo']['mad_cents']:.1f}, diatonic MAD "
              f"{result['fit_diatonic']['mad_cents']:.1f}; register {len(rs.get('degrees_cents', []))} bars "
              f"{rs.get('degrees_cents')} octave {rs.get('octave_cents')} steps {rs.get('steps_cents')} "
              f"7-edo {rs['fit_7edo']['mad_cents'] if rs.get('fit_7edo') else None} "
              f"diatonic {rs['fit_diatonic']['mad_cents'] if rs.get('fit_diatonic') else None}", flush=True)

    def key(r: dict) -> float:
        rs = r["register_scale"]
        return rs["fit_7edo"]["mad_cents"] if rs.get("fit_7edo") else r["fit_7edo"]["mad_cents"]

    if not args.only:
        results.sort(key=key)
        (root / "ranking.json").write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        lines = ["| Rank | Video | Creator | Register bars | 7-edo MAD (register) | Diatonic MAD (register) | Octave | "
                 "Smallest step | 7-edo MAD (folded) | Diatonic MAD (folded) | Notes | Excerpt |",
                 "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for i, r in enumerate(results, 1):
            e, rs = r["excerpt"], r["register_scale"]
            f7 = f"{rs['fit_7edo']['mad_cents']:.1f}" if rs.get("fit_7edo") else "n/a"
            fd = f"{rs['fit_diatonic']['mad_cents']:.1f}" if rs.get("fit_diatonic") else "n/a"
            lines.append(f"| {i} | [{r['title']}]({r['url']}) | {r['creator']} | {len(rs.get('degrees_cents', []))} | {f7} | "
                         f"{fd} | {rs.get('octave_cents')} | {min(rs.get('steps_cents', [0])):.0f} | "
                         f"{r['fit_7edo']['mad_cents']:.1f} | {r['fit_diatonic']['mad_cents']:.1f} | {r['notes_measured']} | "
                         f"{e['start_s']}–{e['end_s']} s |")
        (root / "ranking.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
