#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Engrave the slendro melody of Steven Sutipen's video on a MeloPresto Staff in 5-edo, with the Slendro note-name set,
and time each note to the video, for Lessons/other_tunings/.

The melody ("Ladrang Wilujeng", the main melody, as the video's banner names it) is read from transcription.json in
other_tunings/ of the third-party media folder (--media or MELO_INTRO_MEDIA), which
Lessons/other_tunings/slendro_video/transcribe_slendro_melody.py writes from the video. The video plays the melody
twice: in 5-edo, then in the traditional tuning. The two halves have the same notes in the same rhythm; the one score
is shown under both. transcription.json gives no onsets for the scale passages before the melodies, so the notation
starts at the melody.

This script, in a working directory outside the repository:

1. derives the rhythm from the 5-edo half's onsets (each note lasts until the next one, in beats of the median time
   between onsets; the last note fills its bar), and checks that the traditional half has the same notes and rhythm;
2. writes the score: one MeloPresto Staff whose state is 5-edo (M5 = 720 cents), its collection Do Re Mi So La, its
   scale dots named on the left, and the score's note-name set `slendro` (style `meloNoteLabelPack`), so that the
   scale dots read Ji Ro Lu Ma Nem for Do Re Mi So La (Lessons/crescent_clef_satb/build_scores.py writes the score);
3. has MeloPresto Score, run headless, export it as SVG and PNG, trimmed to the music (`slendro-1.svg`,
   `slendro-1.png`, and `slendro_600dpi-1.png` for reading the names), and writes `slendro_page.svg`: the SVG's marks with each staff line carried across the system,
   as the PNG draws it (as Lessons/other_tunings/meantone/build_meantone.py does for the Canon);
4. writes `timing.json`: each note's onset in the video in each half, and its notehead's place in the SVG;
5. runs verify_slendro_notation.py.

The notation is silent: the video carries the sound.

Usage, from the repository root:
    MELO_INTRO_MEDIA=<third-party media folder> python3 \
        Lessons/other_tunings/slendro_notation/build_slendro_notation.py <working directory>
"""
import argparse
import json
import os
import pathlib
import statistics
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE.parent.parent / "crescent_clef_satb"))
sys.path.insert(0, str(HERE.parent / "meantone"))
import build_scores  # noqa: E402
from build_scores import SCALE, STYLE, lattice, mscore, score_xml  # noqa: E402
from build_meantone import placed  # noqa: E402
from build_page import read  # noqa: E402

build_scores.DURATION.setdefault("w", ("whole", 0, 4.0))
HALVES = ["5edo", "traditional"]
GENERATOR = 720.0
# The collection: Do Re Mi So La, as steps from Do.
PENTATONIC = '["M2","m3","M2","m3","M2"]'
LABEL_PACK = "slendro"
# The note-name set reads Do Re Mi So La as these names.
NAMES = {"Do": "Ji", "Re": "Ro", "Mi": "Lu", "So": "Ma", "La": "Nem"}
# The Reference Pitch: Re0 sounds E♭4, the conventional pitch nearest the video's ro (308.8 Hz, 13 cents below E♭4).
REFERENCE = {"step": "E", "alter": -1, "octave": 4}
TIME = (4, 4)
DURATION_OF_BEATS = {1: "q", 4: "w"}
PAGE = STYLE.format(width=10, height=8, printable=9.2, spatium=1.6)
TRIM_PIXELS = "12"
SUBSCRIPT = str.maketrans("-0123456789", "₋₀₁₂₃₄₅₆₇₈₉")


def media_folder(arg) -> pathlib.Path:
    value = arg or os.environ.get("MELO_INTRO_MEDIA")
    if not value:
        sys.exit("Name the third-party media folder with --media or MELO_INTRO_MEDIA.")
    return pathlib.Path(value).expanduser().resolve() / "other_tunings"


def melody(transcription: dict) -> dict:
    """The notes, their rhythm in beats, bars and beats in the bar, and each note's onset in each half."""
    halves = {half: transcription["halves"][half]["notes"] for half in HALVES}
    names = {half: [n["name_ascii"] for n in notes] for half, notes in halves.items()}
    if names["5edo"] != names["traditional"]:
        sys.exit("the two halves of the video do not play the same notes")
    onsets = {half: [n["onset_s"] for n in notes] for half, notes in halves.items()}
    beat = statistics.median(b - a for a, b in zip(onsets["5edo"], onsets["5edo"][1:]))
    rhythm = {}
    for half in HALVES:
        gaps = [(b - a) / beat for a, b in zip(onsets[half], onsets[half][1:])]
        if any(abs(g - round(g)) > 0.1 for g in gaps):
            sys.exit(f"{half}: an onset falls off the beat: {[round(g, 2) for g in gaps]}")
        rhythm[half] = [round(g) for g in gaps]
    if rhythm["5edo"] != rhythm["traditional"]:
        sys.exit("the two halves of the video play the melody in different rhythms")
    per_bar = TIME[0] * 4 // TIME[1]
    beats = rhythm["5edo"] + [None]
    notes, at = [], 0
    for index, name in enumerate(names["5edo"]):
        length = beats[index] if beats[index] is not None else per_bar - at % per_bar   # the last note fills its bar
        if at % per_bar + length > per_bar or length not in DURATION_OF_BEATS:
            sys.exit(f"note {index + 1} ({name}, {length} beats) does not fit the bar in {TIME[0]}/{TIME[1]}")
        stem, octave = name.rstrip("-0123456789"), name[len(name.rstrip("-0123456789")):]
        label = stem + octave.translate(SUBSCRIPT)
        n_per, n_gen = lattice(label)
        notes.append({"index": index, "label": label, "class": stem, "slendro": NAMES[stem], "nPer": n_per, "nGen": n_gen, "bar": at // per_bar + 1,
                      "beat_in_bar": at % per_bar + 1, "beats": length, "onsets": {half: onsets[half][index] for half in HALVES}})
        at += length
    if at % per_bar:
        sys.exit("the melody does not fill its last bar")
    return {"beat_seconds": beat, "notes": notes}


def score(notes: list, work: pathlib.Path, tempo: float) -> pathlib.Path:
    measures = []
    for n in notes:
        if n["beat_in_bar"] == 1:
            measures.append([])
        measures[-1].append(f"{n['label']}:{DURATION_OF_BEATS[n['beats']]}")
    style = PAGE.replace("</Style>", f"<lastSystemFillLimit>1</lastSystemFillLimit><meloNoteLabelPack>{LABEL_PACK}</meloNoteLabelPack></Style>")
    text = score_xml([("Melody", measures, None)], REFERENCE, TIME, tempo, GENERATOR, "Ladrang Wilujeng", style)
    # The staff's collection is the pentatonic Do Re Mi So La, its scale dots use the default double-column labels; no part name is shown.
    for old, new in [(SCALE, PENTATONIC), ("<name>melo12tet</name>", "<name>melo5edo</name>"),
                     ("<longName>Melody</longName><shortName>M.</shortName>", "<longName></longName><shortName></shortName>")]:
        if text.count(old) != 1:
            sys.exit(f"the score should hold {old} once")
        text = text.replace(old, new)
    source = work / "slendro.mscx"
    source.write_text(text, encoding="utf-8")
    for old in list(work.glob("slendro-*.svg")) + list(work.glob("slendro-*.png")) + list(work.glob("slendro_600dpi-*.png")):
        old.unlink()
    mscore(source, work / "slendro.svg", "-T", TRIM_PIXELS)
    mscore(source, work / "slendro.png", "-T", TRIM_PIXELS, "-r", "150")
    # A PNG at four times the resolution, from which the check reads the scale dots' names.
    mscore(source, work / "slendro_600dpi.png", "-T", str(4 * int(TRIM_PIXELS)), "-r", "600")
    pages = sorted(work.glob("slendro-*.svg"))
    if [p.name for p in pages] != ["slendro-1.svg"]:
        sys.exit(f"MeloPresto Score should draw the melody on one page; it drew {[p.name for p in pages]}")
    return pages[0]


def page_svg(svg: pathlib.Path, work: pathlib.Path) -> pathlib.Path:
    """The export's marks with each staff line carried to the last bar line (build_page.read), and nothing else changed."""
    export = read(svg, "", carry=True)
    view = " ".join(f"{v:g}" for v in export["view"])
    clips = "".join(f'<clipPath id="{key}">{value}</clipPath>' for key, value in export["clips"].items())
    out = work / "slendro_page.svg"
    out.write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" width="{export["view"][2] / 47.244:.3f}mm" '
                   f'height="{export["view"][3] / 47.244:.3f}mm"><title>Ladrang Wilujeng, 5-edo, Slendro names</title><desc>The marks of {svg.name}, MeloPresto '
                   f"Score's export, with each staff line carried to the last bar line</desc><defs>{clips}</defs>\n"
                   '<rect width="100%" height="100%" fill="#ffffff"/>\n' + "\n".join(export["marks"]) + "\n</svg>\n", encoding="utf-8")
    return out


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
    notes = tune["notes"]
    tempo = round(60 / tune["beat_seconds"], 3)
    svg = score(notes, work, tempo)
    heads = placed(svg, {"Melody": notes})
    page_svg(svg, work)
    for n, (x0, y0, x1, y1) in zip(notes, heads["heads"]["Melody"]):
        n.update({"x": round((x0 + x1) / 2, 2), "y": round((y0 + y1) / 2, 2), "head": [round(v, 2) for v in (x0, y0, x1, y1)]})
    sections = transcription["sections"]
    timing = {
        "note": "Times are seconds in the video the page plays, at the sound's onsets (the video's moving dots lead the sound by 75 to 88 ms). "
                "The same notation is shown under both halves of the video: the melody in 5-edo, then in the traditional tuning. Places are in the "
                "viewBox units of slendro-1.svg, MeloPresto Score's SVG export (and of slendro_page.svg). transcription.json gives no onsets for the scale "
                "passages, so the notation starts at the melody.",
        "piece": transcription["piece"], "tuning": {"name": "5-edo", "generator_cents": GENERATOR}, "note_label_pack": LABEL_PACK, "names": NAMES,
        "reference_pitch": REFERENCE, "time": list(TIME), "beat_seconds": tune["beat_seconds"], "tempo_quarters_per_minute": tempo,
        "melody_spans": {half: sections[f"{half}_melody_s"] for half in HALVES},
        "svg": svg.name, "view_box": heads["view"], "staff": {"top": heads["staves"][0][0], "bottom": heads["staves"][0][1]}, "bar_lines_x": heads["bar_lines"],
        "bars": [{"bar": b, "onsets": {half: next(n["onsets"][half] for n in notes if n["bar"] == b) for half in HALVES}} for b in sorted({n["bar"] for n in notes})],
        "notes": notes,
    }
    (work / "timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {work}: slendro-1.svg, slendro_page.svg, slendro-1.png, timing.json; {len(notes)} notes in {len(timing['bars'])} bars of "
          f"{TIME[0]}/{TIME[1]}, a beat every {tune['beat_seconds']:.3f} s", flush=True)
    done = subprocess.run([sys.executable, str(HERE / "verify_slendro_notation.py"), str(work), "--media", str(folder.parent)])
    sys.exit(done.returncode)


if __name__ == "__main__":
    main()
