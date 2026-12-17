#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Check what build_meantone.py made, by measuring it. Exits non-zero when a check fails.

1. The Kernel's frequencies: each note's frequency, as the Kernel's sound component gave it, is the 31-edo frequency
   of that note: the Reference Pitch's frequency (Re0, as the Kernel resolves the staff) times 2 to the power of the
   note's count of P8 and M5 in cents over 1200, with the M5 at 1200 × 18/31 cents.
2. The sound is that of the parts: canon.wav is the sum of the two parts' sounds times one gain.
3. The pitches: every note's frequency, measured from its part's sound while the note sounds, is the Kernel's frequency
   for that note within MAX_CENTS.
4. The onsets: each part, played again from timing.json's notes and times, is the part's sound in canon.wav sample for
   sample; and each note, left out in turn, first changes the sound within ONSET_SECONDS of its onset in timing.json.
   (Pipes speaks softly and swells, so no measure of loudness alone finds its onsets within a few tens of ms; the
   difference a note makes to the sound finds each to the sample.) canon.mp3 is aligned with canon.wav.
5. The picture: canon-1.svg is MeloPresto Score's own export, newer than the score it was exported from, and is drawn in
   31-edo: each notehead stands above its staff's Do-line by the note's 31-edo height, measured with the staff's own
   9/8 and 3/2 ratio-lines as the scale of cents, and not by its 12-edo height.

Usage:
    python3 Lessons/other_tunings/meantone/verify_meantone.py <working directory>
"""
import json
import math
import pathlib
import re
import subprocess
import sys

import numpy

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "crescent_clef_satb"))
from build_page import DO_LINE, attr, box, by_staff, read  # noqa: E402

RATE = 48000
# A pitch read from a fraction of a second of an organ note scatters by a fraction of a cent; 31-edo and 12-edo
# differ by 3.2 cents for every M5 a note lies from Re0.
MAX_CENTS = 1.0
# A note's sound starts within this time of its onset in timing.json.
ONSET_SECONDS = 0.001
# A notehead's height, read from the drawing, within this many cents of the height it should have.
MAX_DRAWN_CENTS = 1.5
RATIO_LINE = "#9040c0"
PURE = {"9/8": 1200 * math.log2(9 / 8), "3/2": 1200 * math.log2(3 / 2)}
failures = []


def check(ok: bool, message: str) -> None:
    print(("ok    " if ok else "FAIL  ") + message)
    if not ok:
        failures.append(message)


def wav(path: pathlib.Path):
    data = path.read_bytes()
    fmt = int.from_bytes(data[20:22], "little")
    samples = numpy.frombuffer(data[44:], dtype="<f4" if fmt == 3 else "<i2").astype("float64")
    return (samples if fmt == 3 else samples / 32767).reshape(-1, 2)


def pitch(mono, start: float, end: float, want: float) -> float:
    """The frequency of the strongest peak within 40 cents of `want`, from the sound between `start` and `end`."""
    piece = mono[int(start * RATE):int(end * RATE)]
    piece = (piece - piece.mean()) * numpy.hanning(len(piece))
    size = 1 << 21
    spectrum = numpy.abs(numpy.fft.rfft(piece, size))
    bins = numpy.fft.rfftfreq(size, 1 / RATE)
    near = (bins > want * 2 ** (-40 / 1200)) & (bins < want * 2 ** (40 / 1200))
    k = int(numpy.argmax(numpy.where(near, spectrum, 0)))
    a, b, c = numpy.log(spectrum[k - 1:k + 2] + 1e-30)
    return float(bins[k] + (a - c) / (2 * (a - 2 * b + c)) * (bins[1] - bins[0]))


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    work = pathlib.Path(sys.argv[1]).resolve()
    timing = json.loads((work / "timing.json").read_text(encoding="utf-8"))
    music = json.loads((HERE / "music.json").read_text(encoding="utf-8"))
    generator = timing["tuning"]["generator_cents"]
    reference = timing["reference_hz"]
    notes = timing["notes"]

    # ---- 1. The Kernel's frequencies are 31-edo frequencies ----------------------------------------------------------
    check(abs(generator - 1200 * 18 / 31) < 1e-9 and music["tuning"]["name"] == "31-edo", f"the tuning is 31-edo: M5 = {generator:.4f} cents = 1200 × 18/31")
    worst = max(abs(1200 * math.log2(n["hz"] / (reference * 2 ** ((1200 * n["nPer"] + generator * n["nGen"]) / 1200)))) for n in notes)
    check(worst < 0.01, f"each of the {len(notes)} notes' Kernel frequency is Re0 ({reference:.4f} Hz) times its 31-edo interval from Re0 (worst {worst:.5f} cents)")

    # ---- 2. canon.wav is the two parts' sounds, mixed with one gain --------------------------------------------------
    mix = wav(work / "canon.wav")
    stems = {name: wav(work / stem) for name, stem in timing["stems"].items()}
    summed = sum(stems.values()) * timing["gain"]
    residual = float(numpy.abs(mix - summed).max()) if len(summed) == len(mix) else float("inf")
    check(residual < 1.5 / 32767, f"canon.wav is the sum of the parts' sounds times {timing['gain']:.3f} (largest difference {residual * 32767:.2f} of a 16-bit step)")

    # ---- 3. Each note sounds at the Kernel's frequency --------------------------------------------------------------
    errors = []
    for n in notes:
        mono = stems[n["part"]].mean(axis=1)
        start, end = n["on"] + min(0.12, 0.3 * (n["off"] - n["on"])), n["off"] - 0.01
        got = pitch(mono, start, end, n["hz"])
        errors.append((abs(1200 * math.log2(got / n["hz"])), n, got))
    worst_error, worst_note, _ = max(errors, key=lambda e: e[0])
    away = [abs(generator - 700) * abs(n["nGen"]) for n in notes]
    check(worst_error < MAX_CENTS, f"each of the {len(notes)} notes, measured from the sound, is at the Kernel's 31-edo frequency within {MAX_CENTS} cent "
          f"(mean {numpy.mean([e[0] for e in errors]):.3f}, worst {worst_error:.3f} cents, {worst_note['part']} bar {worst_note['bar']} {worst_note['label']}); "
          f"the same notes' 12-edo pitches lie 0 to {max(away):.1f} cents away, mean {numpy.mean(away):.1f}")
    (work / "pitch_errors.json").write_text(json.dumps([{"part": n["part"], "bar": n["bar"], "label": n["label"], "kernel_hz": n["hz"], "measured_hz": round(got, 4),
                                                         "error_cents": round(1200 * math.log2(got / n["hz"]), 4), "edo12_offset_cents": round((700 - generator) * n["nGen"], 3)}
                                                        for _, n, got in errors], ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- 4. Each note starts sounding at its onset in timing.json -----------------------------------------------
    # Each part is played again from timing.json's notes and times; the sound must be the part's sound in canon.wav,
    # sample for sample. Then each note is left out in turn: the first sample at which the part's sound in canon.wav
    # differs from the sound without that note is where the note starts in the sound.
    asks = {name: {"against": str(work / timing["stems"][name]), "sound": timing["sound"], "reference_pitch": timing["reference_pitch"], "generator_cents": generator, "velocity": timing["played"][name]["velocity"],
                   "tail_seconds": timing["played"][name]["tail_seconds"], "level_db": timing["played"][name]["level_db"], "heard_onsets": True,
                   "notes": [{"nPer": n["nPer"], "nGen": n["nGen"], "on": n["on"], "off": n["off"]} for n in notes if n["part"] == name]} for name in stems}
    runs = {name: subprocess.Popen(["node", str(HERE / "play_notes.mjs"), str(work / f"again_{timing['stems'][name]}")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True) for name in stems}
    heard = {}
    for name, run in runs.items():
        out, err = run.communicate(json.dumps(asks[name]))
        if run.returncode != 0:
            sys.exit(f"{name} could not be played again: {err.strip()[-800:]}")
        again = (work / f"again_{timing['stems'][name]}").read_bytes()
        check(again == (work / timing["stems"][name]).read_bytes(), f"{name}: played again from timing.json's notes and times, the sound is the part's sound in canon.wav, sample for sample")
        heard[name] = json.loads(out)["heard_onsets"]
    lags = [(h - n["on"]) * RATE for name in stems for h, n in zip(heard[name], [n for n in notes if n["part"] == name]) if h is not None]
    check(len(lags) == len(notes) and max(abs(v) for v in lags) <= ONSET_SECONDS * RATE,
          f"each of the {len(notes)} notes starts in the sound at its onset in timing.json: the sound first differs from the sound without the note "
          f"{min(lags):.0f} to {max(lags):.0f} samples ({1000 * max(abs(v) for v in lags) / RATE:.3f} ms) after it")
    # The MP3 a page plays starts where the WAV starts.
    decoded = work / "canon_from_mp3.wav"
    if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(work / "canon.mp3"), "-c:a", "pcm_f32le", str(decoded)]).returncode != 0:
        sys.exit("could not decode canon.mp3")
    mp3 = wav(decoded).mean(axis=1)
    reference_mono = mix.mean(axis=1)
    span = slice(int(7 * RATE), int(17 * RATE))
    shifts = range(-2400, 2401)
    score = [float(numpy.dot(reference_mono[span], mp3[span.start + k:span.stop + k])) for k in shifts]
    lag = list(shifts)[int(numpy.argmax(score))]
    check(abs(lag) <= 48 and abs(len(mp3) - len(mix)) <= 0.05 * RATE, f"canon.mp3 is aligned with canon.wav: lag {lag} samples ({1000 * lag / RATE:.2f} ms); lengths {len(mp3) / RATE:.3f} s and {len(mix) / RATE:.3f} s")
    check(abs(timing["audio_seconds"] - len(mix) / RATE) < 1e-6, f"canon.wav lasts {len(mix) / RATE:.2f} s, as timing.json says")

    # ---- 5. canon-1.svg is MeloPresto Score's own export, in 31-edo ------------------------------------------------
    svg = work / timing["svg"]
    text = svg.read_text(encoding="utf-8")
    source = work / "canon.mscx"
    check("<desc>Generated by MuseScore Studio" in text and "<title>canon.mscx</title>" in text and svg.stat().st_mtime >= source.stat().st_mtime,
          f"{svg.name} was written by MeloPresto Score (its inherited signature, \"Generated by MuseScore Studio\") from canon.mscx, after canon.mscx")
    states = re.findall(r'"generator_cents":([0-9.]+)', source.read_text(encoding="utf-8"))
    check(len(states) == 2 and all(abs(float(s) - generator) < 1e-9 for s in states), "both MeloPresto Staves of canon.mscx are in 31-edo")
    export = read(svg, "", carry=False)
    staves, marks, _ = by_staff(export, len(stems))
    drawn_worst, against_12, count = 0.0, [], 0
    for (name, part_marks) in zip(timing["stems"], marks):
        level = [m for m in part_marks if attr(m, "class") == "StaffLines" and m.startswith("<polyline") and abs(box(m)[1] - box(m)[3]) < 0.01]
        do_lines = sorted({round(box(m)[1], 2) for m in level if attr(m, "stroke") == DO_LINE})
        purple = sorted({round(box(m)[1], 2) for m in level if attr(m, "stroke") == RATIO_LINE})
        # Page units for one cent: the staff's two Do-lines, a P8 (2/1, 1200 cents) apart. The staff's 9/8 and 3/2
        # ratio-lines must then stand at their own cents above the lower Do-line.
        if len(do_lines) < 2:
            sys.exit(f"{name}: the staff should show two Do-lines; it shows {do_lines}")
        lowest = do_lines[-1]
        per_cent = (do_lines[-1] - do_lines[-2]) / 1200
        ratio = {key: min(abs((lowest - y) / per_cent - cents) for y in purple) for key, cents in PURE.items()}
        check(max(ratio.values()) < 0.5 and all(abs(abs(a - b) / per_cent - 1200) < 0.5 for a, b in zip(do_lines, do_lines[1:])),
              f"{name}: the staff's Do-lines are a P8 apart ({per_cent:.4f} page units per cent), and its 9/8 and 3/2 ratio-lines stand at their pure heights above the "
              f"lower Do-line (within {max(ratio.values()):.3f} cents)")
        # The part's noteheads as the SVG draws them, from left to right; they must be timing.json's.
        heads = sorted((box(m) for m in part_marks if attr(m, "class") == "Note"), key=lambda b: b[0])
        part_notes = [n for n in notes if n["part"] == name]
        check(len(heads) == len(part_notes) and all(max(abs(a - b) for a, b in zip(h, n["head"])) < 0.01 for h, n in zip(heads, part_notes)),
              f"{name}: the SVG's {len(heads)} noteheads on the staff are timing.json's {len(part_notes)}, at the same places")
        part_notes = [{**n, "y": (h[1] + h[3]) / 2} for n, h in zip(part_notes, heads)]
        height = lambda n, g, octave: 1200 * n["nPer"] + g * n["nGen"] - (1200 * (octave + 1) - 2 * g)   # cents above Do of `octave`
        # Which octave's Do the lowest Do-line is: the one that places the noteheads best.
        best = min(range(-6, 6), key=lambda o: max(abs((lowest - n["y"]) / per_cent - height(n, generator, o)) for n in part_notes))
        for n in part_notes:
            drawn = (lowest - n["y"]) / per_cent
            drawn_worst = max(drawn_worst, abs(drawn - height(n, generator, best)))
            against_12.append(abs(drawn - height(n, 700.0, best)))
            count += 1
    moved = [d for d in against_12 if d > 2 * MAX_DRAWN_CENTS]
    check(drawn_worst < MAX_DRAWN_CENTS and len(moved) > count // 2,
          f"each of the {count} noteheads stands at its note's 31-edo height above the Do-line (worst {drawn_worst:.2f} cents); {len(moved)} of them stand more than "
          f"{2 * MAX_DRAWN_CENTS:g} cents from their 12-edo height (up to {max(against_12):.1f} cents)")
    # canon_page.svg: the export's marks, each staff line carried to the last bar line. MeloPresto Score's own PNG export
    # (drawn at 150 pixels per inch, 1/8 pixel per SVG unit) draws each of those lines across the system: along each
    # line's row, the PNG is coloured in the bars beyond the first about as often as in the first.
    from PIL import Image
    png = numpy.asarray(Image.open(work / "canon-1.png").convert("RGB")).astype(int)
    scale = png.shape[1] / export["view"][2]
    page = read(work / "canon_page.svg", "", carry=False)
    check(len(page["marks"]) == len(export["marks"]), f"canon_page.svg holds the {len(export['marks'])} marks of {svg.name}, and no other")
    bars = sorted({box(m)[0] for m in export["marks"] if attr(m, "class") == "BarLine"})
    first_bar_end, last_bar = bars[1], bars[-1]
    ratios = []
    for mark in page["marks"]:
        x0, y0, x1, y1 = box(mark)
        if attr(mark, "class") != "StaffLines" or not mark.startswith("<polyline") or abs(y0 - y1) > 0.01 or x1 - x0 < 1000:
            continue
        r = int(round(y0 * scale))
        inked = png[r - 1:r + 2].sum(axis=2).min(axis=0) < 3 * 245
        within = lambda a, b: float(inked[int(a * scale) + 2:int(b * scale) - 2].mean())
        ratios.append((within(first_bar_end, last_bar) / max(within(x0, first_bar_end), 1e-9), y0))
    check(ratios and abs(max(box(m)[2] for m in page["marks"] if attr(m, "class") == "StaffLines" and m.startswith("<polyline") and abs(box(m)[1] - box(m)[3]) < 0.01) - last_bar) < 1
          and min(r for r, _ in ratios) > 0.7,
          f"each of the {len(ratios)} staff lines of canon_page.svg runs to the last bar line, and MeloPresto Score's PNG export draws it across the system "
          f"(the PNG's ink along the line beyond the first bar, against within it: {min(r for r, _ in ratios):.2f} to {max(r for r, _ in ratios):.2f})")
    xs = [o["x"] for o in timing["onsets"]]
    check(all(b > a for a, b in zip(xs, xs[1:])), f"the {len(xs)} onsets' x-positions rise from left to right with time")
    at = {o["on"]: o["x"] for o in timing["onsets"]}
    check(sorted(at) == sorted({n["on"] for n in notes}), "timing.json's onsets are the times at which its notes start")
    same = [abs(n["x"] - at.get(n["on"], float("inf"))) for n in notes]
    width = min(n["head"][2] - n["head"][0] for n in notes)
    check(max(same) < 0.1 * width, f"the noteheads struck together stand at one x-position (largest spread {max(same):.2f} page units; a notehead is {width:.1f} wide)")

    # The verifier's own working files: the parts played again and the decoded MP3.
    for name in stems:
        (work / f"again_{timing['stems'][name]}").unlink(missing_ok=True)
    decoded.unlink(missing_ok=True)
    print("all checks passed" if not failures else f"{len(failures)} check(s) failed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
