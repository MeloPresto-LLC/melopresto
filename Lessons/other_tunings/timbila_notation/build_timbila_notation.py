#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Engrave the leading melody of Venancio Mbande's Chopi timbila orchestra, from the excerpt the page plays, on a
MeloPresto Staff in 7-edo with MeloPresto's default solfa names, and time each note to the excerpt.

The melody is read from timbila/transcription.json in other_tunings/ of the third-party media folder (--media or
MELO_INTRO_MEDIA): 82 notes with their onsets in the excerpt, their 7-edo names, their places on a grid of half-pulses
(the pulse is 0.413 s) and the two performed stops.

The notation. The music has a pulse but no meter in the Western sense: it runs in cycles of 15 pulses, each ending on
Do₀, and in the excerpt's second half the cycle closes with a stop (silence) before the music enters again. So:

- a half-pulse is written as an eighth note and a pulse as a quarter note; each note lasts until the next one, as the
  transcription measures it (`duration_half_pulses`); a length no single note value gives is written as tied notes;
- a note followed by a stop sounds until the stop begins, and the stop is written as a rest;
- bar lines stand only at the boundaries of the cycle. The boundaries are measured, not assumed: the first note after
  each stop starts a cycle, and the two stops' re-entries are one cycle (15 pulses) apart. A boundary one cycle
  earlier is accepted only where the cycle's closing figure (its notes from its ninth half-pulse to its Do) recurs
  there exactly. The denser opening, where the figure does not recur, is left unbarred: one measure;
- no time signature is shown (the score's nominal 15/4, one cycle, is invisible), and the eighths are beamed by the
  pulse;
- the unbarred opening stands on the first system and the barred cycles on the second; no measure numbers.

This script, in a working directory outside the repository, writes the score (Lessons/crescent_clef_satb/
build_scores.py writes it; the staff's state is 7-edo, M5 = 1200 × 4/7 cents, and its note-name set is the default
`melo-canonical-solfa`), has MeloPresto Score export it as SVG and PNG trimmed to the music (`timbila-1.svg`,
`timbila-1.png`, `timbila_600dpi-1.png`), writes `timbila_page.svg` (the staff lines carried across the system, as
for the Canon and the slendro melody) and `timing.json`, and runs verify_timbila_notation.py. The notation is silent:
the excerpt carries the sound.

Usage, from the repository root:
    MELO_INTRO_MEDIA=<third-party media folder> python3 \
        Lessons/other_tunings/timbila_notation/build_timbila_notation.py <working directory>
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE.parent.parent / "crescent_clef_satb"))
sys.path.insert(0, str(HERE.parent / "slendro_notation"))
import build_scores  # noqa: E402
from build_scores import STYLE, lattice, mscore, score_xml  # noqa: E402
from build_page import attr, box, by_staff, read  # noqa: E402
from build_slendro_notation import page_svg  # noqa: E402

GENERATOR = 1200 * 4 / 7
LABEL_PACK = "melo-canonical-solfa"
# Re0 sounds C5, the conventional pitch nearest the excerpt's Re0 (537.2 Hz, 46 cents above C5).
REFERENCE = {"step": "C", "alter": 0, "octave": 5}
# One cycle: 15 pulses, written as 15 quarter notes; invisible.
TIME = (15, 4)
# Note values in half-pulses (eighth notes): those one note can write.
VALUE = {1: "e", 2: "q", 3: "q.", 4: "h", 6: "h.", 7: "h..", 8: "w"}
build_scores.DURATION.setdefault("h..", ("half", 2, 3.5))
build_scores.DURATION.setdefault("w", ("whole", 0, 4.0))
CYCLE_HALF_PULSES = 30
# The closing figure of a cycle: its notes from this half-pulse of the cycle to its Do.
FIGURE_FROM = 8
PAGE = STYLE.format(width=17, height=6, printable=16.2, spatium=1.5)
TRIM_PIXELS = "12"
# Two systems: the unbarred opening, then the barred cycles.
SYSTEMS = 2


def media_folder(arg) -> pathlib.Path:
    value = arg or os.environ.get("MELO_INTRO_MEDIA")
    if not value:
        sys.exit("Name the third-party media folder with --media or MELO_INTRO_MEDIA.")
    return pathlib.Path(value).expanduser().resolve() / "other_tunings" / "timbila"


def split(length: int) -> list:
    """A length in half-pulses as note values, longest first, to be tied."""
    parts = []
    while length:
        value = max(v for v in VALUE if v <= length)
        parts.append(value)
        length -= value
    return parts


def melody(transcription: dict) -> dict:
    notes = transcription["notes"]
    half = transcription["tempo"]["pulse_s"] / 2
    start = transcription["excerpt"]["source_start_s"]
    stops = [s["quiet_from_s"] - start for s in transcription["excerpt"]["near_stops"]]
    grid = [n["grid_half_pulses"] for n in notes]
    if any(g != int(g) for g in grid) or any(b <= a for a, b in zip(grid, grid[1:])):
        sys.exit("the notes' places on the grid of half-pulses should be whole and rising")
    grid = [int(g) for g in grid]
    events = []   # (half-pulse, length, note index or None for a rest)
    for i, n in enumerate(notes):
        end = grid[i + 1] if i + 1 < len(notes) else grid[i] + round(n["duration_half_pulses"])
        stop = next((s for s in stops if n["onset_s"] < s < notes[i + 1]["onset_s"]), None) if i + 1 < len(notes) else None
        sounding = end - grid[i] if stop is None else round((stop - n["onset_s"]) / half)
        events.append((grid[i], sounding, i))
        if sounding < end - grid[i]:
            events.append((grid[i] + sounding, end - grid[i] - sounding, None))
    total = events[-1][0] + events[-1][1]
    # The cycle boundaries: each stop's re-entry, then one cycle earlier while the closing figure recurs.
    entries = [grid[i + 1] for i, n in enumerate(notes[:-1]) if any(n["onset_s"] < s < notes[i + 1]["onset_s"] for s in stops)]
    if len(entries) < 2 or any(b - a != CYCLE_HALF_PULSES for a, b in zip(entries, entries[1:])):
        sys.exit(f"the re-entries after the stops should be one cycle ({CYCLE_HALF_PULSES} half-pulses) apart: {entries}")
    figure = lambda b: [(g - b, notes[i]["name"]) for i, g in enumerate(grid) if b + FIGURE_FROM <= g < b + CYCLE_HALF_PULSES]
    reference_figure = figure(entries[0])
    if not reference_figure or reference_figure[-1][1] != "Do₀":
        sys.exit(f"the cycle after the first stop should close on Do₀: {reference_figure}")
    closing = reference_figure[:[name for _, name in reference_figure].index("Do₀") + 1]
    def recurs(b: int) -> bool:
        found = figure(b)
        return found[:len(closing)] == closing
    boundaries = list(entries)
    while boundaries[0] - CYCLE_HALF_PULSES >= 0 and recurs(boundaries[0] - CYCLE_HALF_PULSES):
        boundaries.insert(0, boundaries[0] - CYCLE_HALF_PULSES)
    boundaries = [b for b in boundaries if 0 < b < total]
    for b in boundaries:
        if any(at < b < at + length for at, length, _ in events):
            sys.exit(f"a note or rest crosses the cycle boundary at half-pulse {b}")
    edges = [0] + boundaries + [total]
    measures = []
    for a, b in zip(edges, edges[1:]):
        items = []
        for at, length, index in events:
            if a <= at < b:
                values = split(length)
                for k, value in enumerate(values):
                    what = "r" if index is None else notes[index]["name"]
                    items.append({"item": f"{what}:{VALUE[value]}", "index": index, "tied": index is not None and k < len(values) - 1, "head": k == 0,
                                  "at": at + sum(values[:k]), "value": value})
        measures.append({"from": a, "to": b, "items": items})
    return {"half_seconds": half, "events": events, "measures": measures, "boundaries": boundaries, "closing_figure": closing, "entries": entries}


def with_ties(text: str, measures: list) -> str:
    """Tie each note marked `tied` to the next chord (MeloPresto Score's own form, a Tie spanner on both notes), and
    beam the eighths by the pulse: an eighth on the pulse starts a beam, an eighth half a pulse later continues it."""
    chords = [item for m in measures for item in m["items"] if not item["item"].startswith("r:")]
    parts = re.split(r"(<Chord>)", text)
    if len(parts) != 2 * len(chords) + 1:
        sys.exit("the score's chords are not the melody's")
    for k, item in enumerate(chords):
        if item["value"] == 1:
            parts[2 * k + 1] += "<BeamMode>" + ("begin" if item["at"] % 2 == 0 else "mid") + "</BeamMode>"
        if not item["tied"]:
            continue
        span = Fraction(int(build_scores.DURATION[item["item"].split(":")[1]][2] * 8), 32)
        body, after = 2 * k + 2, 2 * k + 4
        parts[body] = parts[body].replace("<Note>", f'<Note><Spanner type="Tie"><Tie></Tie><next><location><fractions>{span}</fractions></location></next></Spanner>', 1)
        parts[after] = parts[after].replace("<Note>", f'<Note><Spanner type="Tie"><prev><location><fractions>-{span}</fractions></location></prev></Spanner>', 1)
    return "".join(parts)


def score(tune: dict, work: pathlib.Path, tempo: float) -> pathlib.Path:
    measures = [[item["item"] for item in m["items"]] for m in tune["measures"]]
    style = PAGE.replace("</Style>", f"<showMeasureNumber>0</showMeasureNumber><meloNoteLabelPack>{LABEL_PACK}</meloNoteLabelPack></Style>")
    text = score_xml([("Melody", measures, None)], REFERENCE, TIME, tempo, GENERATOR, "Chopi timbila", style)
    for old, new in [("<name>melo12tet</name>", "<name>melo7edo</name>"),
                     ("<longName>Melody</longName><shortName>M.</shortName>", "<longName></longName><shortName></shortName>"),
                     (f"<TimeSig><sigN>{TIME[0]}</sigN>", f"<TimeSig><visible>0</visible><sigN>{TIME[0]}</sigN>")]:
        if text.count(old) != 1:
            sys.exit(f"the score should hold {old} once")
        text = text.replace(old, new)
    text = with_ties(text, tune["measures"])
    # The unbarred opening on the first system, the barred cycles on the second.
    opening = re.search(r"<Measure[^>]*>", text)
    text = text[:opening.end()] + "<LayoutBreak><subtype>line</subtype></LayoutBreak>" + text[opening.end():]
    source = work / "timbila.mscx"
    source.write_text(text, encoding="utf-8")
    for old in list(work.glob("timbila-*.svg")) + list(work.glob("timbila-*.png")) + list(work.glob("timbila_600dpi-*.png")):
        old.unlink()
    mscore(source, work / "timbila.svg", "-T", TRIM_PIXELS)
    mscore(source, work / "timbila.png", "-T", TRIM_PIXELS, "-r", "150")
    mscore(source, work / "timbila_600dpi.png", "-T", str(4 * int(TRIM_PIXELS)), "-r", "600")
    pages = sorted(work.glob("timbila-*.svg"))
    if [p.name for p in pages] != ["timbila-1.svg"]:
        sys.exit(f"MeloPresto Score should draw the melody on one page; it drew {[p.name for p in pages]}")
    return pages[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("work", type=pathlib.Path, help="a working directory outside the repository")
    parser.add_argument("--media", help="the third-party media folder (else MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    work = args.work.resolve()
    if work == ROOT or ROOT in work.parents:
        sys.exit(f"the working directory must lie outside the repository ({ROOT})")
    work.mkdir(parents=True, exist_ok=True)
    folder = media_folder(args.media)
    transcription = json.loads((folder / "transcription.json").read_text(encoding="utf-8"))
    tune = melody(transcription)
    tempo = round(60 / transcription["tempo"]["pulse_s"], 3)
    svg = score(tune, work, tempo)
    page_svg(svg, work).rename(work / "timbila_page.svg")
    text = (work / "timbila_page.svg").read_text(encoding="utf-8").replace("<title>Ladrang Wilujeng, 5-edo, Slendro names</title>", "<title>Chopi timbila, 7-edo</title>")
    (work / "timbila_page.svg").write_text(text, encoding="utf-8")

    # The noteheads from left to right: each note's own head, then the heads of the notes tied to it.
    export = read(svg, "", carry=False)
    staves, staff_marks, _ = by_staff(export, SYSTEMS)
    heads = [(system, b) for system, marks in enumerate(staff_marks) for b in sorted((box(m) for m in marks if attr(m, "class") == "Note"), key=lambda b: b[0])]
    written = [item for m in tune["measures"] for item in m["items"] if item["index"] is not None]
    if len(heads) != len(written):
        sys.exit(f"{len(written)} noteheads written (ties included), but MeloPresto Score drew {len(heads)}")
    source_notes = transcription["notes"]
    notes = []
    for (system, head), item in zip(heads, written):
        if item["head"]:
            n = source_notes[item["index"]]
            n_per, n_gen = lattice(n["name"])
            bar = next(k for k, m in enumerate(tune["measures"], start=1) if m["from"] <= n["grid_half_pulses"] < m["to"])
            notes.append({"index": item["index"], "label": n["name"], "nPer": n_per, "nGen": n_gen, "bar": bar, "system": system, "half_pulse": int(n["grid_half_pulses"]),
                          "onset": n["onset_s"], "onsets": {"excerpt": n["onset_s"]},
                          "x": round((head[0] + head[2]) / 2, 2), "y": round((head[1] + head[3]) / 2, 2), "head": [round(v, 2) for v in head], "tied_heads": []})
        else:
            notes[-1]["tied_heads"].append([round(v, 2) for v in head])
    bar_lines = sorted({(system, round(box(m)[0], 2)) for system, marks in enumerate(staff_marks) for m in marks if attr(m, "class") == "BarLine"})
    excerpt = transcription["excerpt"]
    timing = {
        "note": "Times are seconds from the start of the excerpt the page plays (timbila_excerpt.mp4), at the sound's onsets. Places are in the "
                "viewBox units of timbila-1.svg, MeloPresto Score's SVG export (and of timbila_page.svg). Each note's x is its own notehead's centre; "
                "a note written as tied notes lists the heads it is tied to. Bar lines stand only at the cycle's boundaries (15 pulses); the opening is unbarred.",
        "piece": transcription["title"], "tuning": {"name": "7-edo", "generator_cents": GENERATOR}, "note_label_pack": LABEL_PACK,
        "reference_pitch": REFERENCE, "pulse_seconds": transcription["tempo"]["pulse_s"], "cycle_pulses": CYCLE_HALF_PULSES // 2,
        "excerpt_seconds": excerpt["duration_s"], "stops": [{"from": s["quiet_from_s"] - excerpt["source_start_s"], "to": s["quiet_to_s"] - excerpt["source_start_s"]} for s in excerpt["near_stops"]],
        "svg": svg.name, "view_box": export["view"], "staff": {"top": staves[0][0], "bottom": staves[0][1]},
        "systems": [{"system": k, "top": top, "bottom": bottom} for k, (top, bottom) in enumerate(staves)],
        "bar_lines_x": [x for _, x in bar_lines], "bar_lines": [{"system": system, "x": x} for system, x in bar_lines],
        "bars": [{"bar": k, "from_half_pulse": m["from"], "onsets": {"excerpt": next(n["onset"] for n in notes if m["from"] <= n["half_pulse"] < m["to"])}}
                 for k, m in enumerate(tune["measures"], start=1)],
        "cycle_boundaries_half_pulses": tune["boundaries"], "closing_figure": [{"half_pulse_in_cycle": at, "name": name} for at, name in tune["closing_figure"]],
        "notes": notes,
    }
    (work / "timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {work}: timbila-1.svg, timbila_page.svg, timbila-1.png, timing.json; {len(notes)} notes, {len(heads) - len(notes)} tied heads, "
          f"{len(tune['measures'])} measures (cycle boundaries at half-pulses {tune['boundaries']})", flush=True)
    done = subprocess.run([sys.executable, str(HERE / "verify_timbila_notation.py"), str(work), "--media", str(folder.parent.parent)])
    sys.exit(done.returncode)


if __name__ == "__main__":
    main()
