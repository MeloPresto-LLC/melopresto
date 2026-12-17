#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Check what build_slendro_notation.py made, by measuring it. Exits non-zero when a check fails.

1. The picture is MeloPresto Score's own export of a 5-edo score in the Slendro note-name set: slendro-1.svg carries
   MeloPresto Score's signature and is newer than slendro.mscx, whose staff is 5-edo (M5 = 720 cents) with the
   collection Do Re Mi So La and whose style names the note-name set `slendro`.
2. The scale dots stand at their 5-edo heights above the Do-line, measured with the P8 between the two Nem dots as the
   scale of cents, and not at their 12-edo heights.
3. Each scale dot has its full Slendro note name, including its signed octave, verified by the glyph positions
   and OCR (optical character recognition, tesseract) of the name and subscript in the 600-dpi PNG export.
4. Every notehead stands at its note's 5-edo height, and the noteheads are timing.json's.
5. Every onset in timing.json is transcription.json's onset for that note in that half of the video, and the notes are
   transcription.json's notes.
6. slendro_page.svg holds the export's marks, each staff line carried to the last bar line, and MeloPresto Score's PNG
   export draws each of those lines across the system.

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 \
        Lessons/other_tunings/slendro_notation/verify_slendro_notation.py <working directory>
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile

import numpy
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "crescent_clef_satb"))
from build_page import DO_LINE, attr, box, read  # noqa: E402
from build_slendro_notation import GENERATOR, HALVES, LABEL_PACK, NAMES, PENTATONIC, media_folder  # noqa: E402

# A height read from the drawing, within this many cents of the height it should have.
MAX_DRAWN_CENTS = 1.5
# Each note-class's height above Do, as counts of (P8, M5).
CLASS = {"Do": (0, 0), "Re": (-1, 2), "Mi": (-2, 4), "So": (0, 1), "La": (-1, 3)}
failures = []


def check(ok: bool, message: str) -> None:
    print(("ok    " if ok else "FAIL  ") + message)
    if not ok:
        failures.append(message)


def ocr(png, box_px, mode: str) -> str:
    """Tesseract's reading of a region of a PNG export, near-black ink only (the staff lines are coloured)."""
    x0, y0, x1, y1 = (int(round(v)) for v in box_px)
    piece = png[max(0, y0):y1, max(0, x0):x1]
    ink = (piece.max(axis=2) < 110) & (piece.max(axis=2) - piece.min(axis=2) < 40)
    picture = Image.fromarray(numpy.where(ink, 0, 255).astype("uint8"))
    framed = Image.new("L", (picture.width + 80, picture.height + 80), 255)
    framed.paste(picture, (40, 40))
    with tempfile.TemporaryDirectory() as folder:
        path = pathlib.Path(folder) / "region.png"
        framed.save(path)
        done = subprocess.run(["tesseract", str(path), "-", "--psm", mode], capture_output=True, text=True)
    return done.stdout.strip()


def label_marks(head, column, dots, expected, left_names):
    """Find full labels on their required side of the measured dot column."""
    left = min(box(m)[0] for m in column)
    right = max(box(m)[2] for m in column)
    wants = dict(zip(sorted(dots), expected))
    words = []
    for mark in head:
        x0, y0, x1, y1 = box(mark)
        if attr(mark, "stroke") is not None or attr(mark, "fill") is not None or y0 <= min(dots) - 200:
            continue
        row = min(dots, key=lambda y: abs(y - (y0 + y1) / 2))
        name = re.sub(r"[-0-9]", "", wants[row])
        if (x1 < left if name in left_names else x0 > right):
            words.append(mark)
    return words


def full_label_rows(png, export, words, dots, expected):
    """Read the class and subscript separately, preserving the signed octave.

    SVG coordinates use 1200 units/inch; this PNG is 600 dpi. Their trim
    margins differ, so register the centred exports rather than scaling
    their whole widths (which incorrectly scales the margins as well).
    """
    scale = 0.5
    dx = (png.shape[1] - export["view"][2] * scale) / 2
    dy = (png.shape[0] - export["view"][3] * scale) / 2
    groups = {y: [] for y in dots}
    for mark in words:
        bounds = box(mark)
        groups[min(dots, key=lambda y: abs(y - (bounds[1] + bounds[3]) / 2))].append(bounds)
    results = []
    for dot, want in zip(sorted(dots), expected):
        glyphs = sorted(groups[dot], key=lambda b: b[0])
        if len(glyphs) != 2:
            results.append((want, f"{len(glyphs)} glyph groups", False))
            continue
        name, subscript = glyphs
        def region(b):
            return (b[0] * scale + dx - 2, b[1] * scale + dy - 2,
                    b[2] * scale + dx + 2, b[3] * scale + dy + 2)
        seen_name = re.sub(r"[^A-Za-z]", "", ocr(png, region(name), "7"))
        x0, y0, x1, y1 = (int(round(v)) for v in region(subscript))
        piece = png[y0:y1, x0:x1]
        ink = (piece.max(axis=2) < 110) & (piece.max(axis=2) - piece.min(axis=2) < 40)
        columns = numpy.flatnonzero(ink.any(axis=0))
        runs = numpy.split(columns, numpy.where(numpy.diff(columns) > 1)[0] + 1)
        negative = False
        if len(runs) > 1 and len(runs[0]):
            first = runs[0]
            rows = numpy.flatnonzero(ink[:, first].any(axis=1))
            negative = len(first) > 2 * len(rows)
            if negative:
                x0 += int(runs[1][0]) - 2
        seen_octave = ocr(png, (x0, y0, x1, y1), "7").replace("O", "0").strip()
        seen = seen_name + ("-" if negative else "") + seen_octave
        aligned = (abs((name[1] + name[3]) / 2 - dot) < (name[3] - name[1]) / 4
                   and subscript[0] >= name[2] and subscript[1] > (name[1] + name[3]) / 2
                   and subscript[3] > name[3])
        results.append((want, seen, aligned and seen == want))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("work", type=pathlib.Path)
    parser.add_argument("--media", help="the third-party media folder (else MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    work = args.work.resolve()
    timing = json.loads((work / "timing.json").read_text(encoding="utf-8"))
    transcription = json.loads((media_folder(args.media) / "transcription.json").read_text(encoding="utf-8"))
    notes = timing["notes"]

    # ---- 1. MeloPresto Score's own export of a 5-edo score in the Slendro set ----------------------------------------
    svg = work / timing["svg"]
    text = svg.read_text(encoding="utf-8")
    source = work / "slendro.mscx"
    check("<desc>Generated by MuseScore Studio" in text and "<title>slendro.mscx</title>" in text and svg.stat().st_mtime >= source.stat().st_mtime,
          f"{svg.name} was written by MeloPresto Score (its inherited signature, \"Generated by MuseScore Studio\") from slendro.mscx, after slendro.mscx")
    score = source.read_text(encoding="utf-8")
    states = re.findall(r"<meloStateJson>(.*?)</meloStateJson>", score)
    state = json.loads(states[0]) if len(states) == 1 else {}
    check(state.get("generator_cents") == GENERATOR and json.dumps(state.get("scale"), separators=(",", ":")) == PENTATONIC
          and re.search(rf"<Style>.*<meloNoteLabelPack>{LABEL_PACK}</meloNoteLabelPack>.*</Style>", score, re.S) is not None,
          f"slendro.mscx has one MeloPresto Staff in 5-edo (M5 = {GENERATOR:g} cents), collection {PENTATONIC}, and the score's note-name set is {LABEL_PACK!r}")

    # ---- 2. The scale dots at their 5-edo heights --------------------------------------------------------------------
    export = read(svg, "", carry=False)
    marks = export["marks"]
    time_x = min(box(m)[0] for m in marks if attr(m, "class") == "TimeSig")
    do_lines = sorted({round(box(m)[1], 2) for m in marks if m.startswith("<polyline") and attr(m, "stroke") == DO_LINE and abs(box(m)[1] - box(m)[3]) < 0.01})
    if len(do_lines) != 1:
        sys.exit(f"the staff should show one Do-line; it shows {do_lines}")
    do_y = do_lines[0]
    head = [m for m in marks if attr(m, "class") == "StaffLines" and m.startswith("<path") and "clip-path=" not in m and box(m)[2] < time_x]
    # The scale dots: the column of equal glyphs at the head of the staff (the Do dot also has its diamond).
    widths = {}
    for m in head:
        x0, y0, x1, y1 = box(m)
        widths.setdefault((round(x0), round(x1 - x0)), []).append(m)
    column = max(widths.values(), key=len)
    dots = sorted(((box(m)[1] + box(m)[3]) / 2 for m in column), reverse=True)
    dot_x0 = min(box(m)[0] for m in column)
    per_cent = (dots[0] - dots[-1]) / 1200   # the lowest and highest dots, Nem below Ji and Nem above it, are a P8 apart
    heights = [(do_y - y) / per_cent for y in dots]
    want = sorted([1200 * p + GENERATOR * g + (-1200 if name == "La" else 0) for name, (p, g) in CLASS.items()] + [1200 * CLASS["La"][0] + GENERATOR * CLASS["La"][1]])
    want_12 = sorted([1200 * p + 700 * g + (-1200 if name == "La" else 0) for name, (p, g) in CLASS.items()] + [1200 * CLASS["La"][0] + 700 * CLASS["La"][1]])
    worst = max(abs(a - b) for a, b in zip(heights, want)) if len(heights) == len(want) else float("inf")
    check(worst < MAX_DRAWN_CENTS and min(abs(a - b) for a, b in zip(heights, want_12) if abs(b) > 1) > 10,
          f"the {len(dots)} scale dots stand at the 5-edo heights {', '.join(f'{w:g}' for w in want)} cents above the Do-line (worst {worst:.2f} cents), "
          f"not at the 12-edo heights {', '.join(f'{w:g}' for w in want_12)}")
    class_at = lambda cents: min(CLASS, key=lambda name: min(abs((cents - (1200 * CLASS[name][0] + GENERATOR * CLASS[name][1])) - 1200 * k) for k in range(-3, 4)))

    # ---- 3. The scale dots' names: by glyph position and by OCR ----------------------------------------------------------
    png = numpy.asarray(Image.open(work / "slendro-1.png").convert("RGB")).astype(int)
    scale = png.shape[1] / export["view"][2]
    fine = numpy.asarray(Image.open(work / "slendro_600dpi-1.png").convert("RGB")).astype(int)
    fine_scale = fine.shape[1] / export["view"][2]
    expected = ["Nem0", "Ma0", "Lu0", "Ro0", "Ji0", "Nem-1"]
    words = label_marks(head, column, dots, expected, {"Ji", "Ro", "Ma"})
    rows = full_label_rows(fine, export, words, dots, expected)
    check(all(ok for _, _, ok in rows),
          "each Slendro scale dot has its complete, aligned note name (including signed octave): "
          + ", ".join(f"{want} read {seen!r}" for want, seen, _ in rows))

    # ---- 4. The noteheads at their 5-edo heights -------------------------------------------------------------------
    note_heads = sorted((box(m) for m in marks if attr(m, "class") == "Note"), key=lambda b: b[0])
    check(len(note_heads) == len(notes) and all(max(abs(a - b) for a, b in zip(h, n["head"])) < 0.01 for h, n in zip(note_heads, notes)),
          f"the SVG's {len(note_heads)} noteheads are timing.json's {len(notes)}, at the same places")
    height = lambda n, g: 1200 * n["nPer"] + g * n["nGen"] - (1200 - 2 * g)   # cents above Do0, at lattice (1, -2)
    drawn = [((do_y - (h[1] + h[3]) / 2) / per_cent, n) for h, n in zip(note_heads, notes)]
    worst = max(abs(d - height(n, GENERATOR)) for d, n in drawn)
    off_12 = [abs(d - height(n, 700.0)) for d, n in drawn]
    check(worst < MAX_DRAWN_CENTS and sum(1 for v in off_12 if v > 10) > len(notes) // 2,
          f"each of the {len(notes)} noteheads stands at its note's 5-edo height above the Do-line (worst {worst:.2f} cents); "
          f"{sum(1 for v in off_12 if v > 10)} of them stand more than 10 cents from their 12-edo height (up to {max(off_12):.0f} cents)")
    xs = [n["x"] for n in notes]
    check(all(b > a for a, b in zip(xs, xs[1:])), f"the {len(xs)} notes' x-positions rise from left to right with time")

    # ---- 5. The onsets are transcription.json's ------------------------------------------------------------------
    for half in HALVES:
        source_notes = transcription["halves"][half]["notes"]
        same_notes = [n["label"].translate(str.maketrans("₋₀₁₂₃₄₅₆₇₈₉", "-0123456789")) for n in notes] == [s["name_ascii"] for s in source_notes]
        same_times = len(source_notes) == len(notes) and all(n["onsets"][half] == s["onset_s"] for n, s in zip(notes, source_notes))
        check(same_notes and same_times, f"{half}: timing.json's {len(notes)} notes and onsets are transcription.json's, note for note "
              f"({source_notes[0]['onset_s']:.2f} s to {source_notes[-1]['onset_s']:.2f} s)")

    # ---- 6. slendro_page.svg: the staff lines carried, as the PNG draws them ----------------------------------------
    page = read(work / "slendro_page.svg", "", carry=False)
    check(len(page["marks"]) == len(marks), f"slendro_page.svg holds the {len(marks)} marks of {svg.name}, and no other")
    bars = sorted({box(m)[0] for m in marks if attr(m, "class") == "BarLine"})
    first_bar_end, last_bar = bars[1], bars[-1]
    ratios = []
    for mark in page["marks"]:
        x0, y0, x1, y1 = box(mark)
        if attr(mark, "class") != "StaffLines" or not mark.startswith("<polyline") or abs(y0 - y1) > 0.01 or x1 - x0 < 1000:
            continue
        r = int(round(y0 * scale))
        inked = png[r - 1:r + 2].sum(axis=2).min(axis=0) < 3 * 245
        within = lambda a, b: float(inked[int(a * scale) + 2:int(b * scale) - 2].mean())
        ratios.append(within(first_bar_end, last_bar) / max(within(x0, first_bar_end), 1e-9))
    ends = [box(m)[2] for m in page["marks"] if attr(m, "class") == "StaffLines" and m.startswith("<polyline") and abs(box(m)[1] - box(m)[3]) < 0.01 and box(m)[2] - box(m)[0] > 1000]
    check(ratios and max(abs(e - last_bar) for e in ends) < 1 and min(ratios) > 0.7,
          f"each of the {len(ratios)} staff lines of slendro_page.svg runs to the last bar line, and MeloPresto Score's PNG export draws it across the system "
          f"(the PNG's ink along the line beyond the first bar, against within it: {min(ratios):.2f} to {max(ratios):.2f})")

    print("all checks passed" if not failures else f"{len(failures)} check(s) failed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
