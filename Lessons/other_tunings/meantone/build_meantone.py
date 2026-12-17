#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Engrave and sound the opening of Pachelbel's Canon in D in 31-edo for Lessons/other_tunings/.

music.json beside this file holds the notes (MeloPresto note names, Do = D) of the ground bass and the first violin.
This script, in a working directory outside the repository:

1. writes the score as a MeloPresto Score file, each part on a MeloPresto Staff whose state is 31-edo
   (Lessons/crescent_clef_satb/build_scores.py writes it, as it writes the sibling pages' scores);
2. has MeloPresto Score, run headless, export it as SVG and PNG, trimmed to the music (`canon-1.svg`, `canon-1.png`),
   and writes `canon_page.svg`: the SVG's marks with each staff line carried across the system, as the PNG draws it;
3. plays each part on the Kernel's sound component with the MeloPresto Sound "Pipes" (play_notes.mjs), each note at the
   Kernel's 31-edo frequency with Re0 sounding E4, and mixes the two parts into `canon.wav` and `canon.mp3`;
4. writes `timing.json`: each note's onset and release in seconds, its notehead's place in the SVG, and each onset's
   x-position, so that a page can move a playhead or light each note as it sounds;
5. runs verify_meantone.py, which measures the sound and the picture against the Kernel.

Usage, from the repository root:
    python3 Lessons/other_tunings/meantone/build_meantone.py <working directory>
"""
import argparse
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE.parent.parent / "crescent_clef_satb"))
import build_scores  # noqa: E402
from build_scores import STYLE, lattice, mscore, score_xml  # noqa: E402
from build_page import attr, box, by_staff, read  # noqa: E402
from build_tuning_page import mp3_of, write_wav  # noqa: E402

# A whole note, for the rests of bars 1 and 2 and the closing bar.
build_scores.DURATION.setdefault("w", ("whole", 0, 4.0))

# The MeloPresto Sound the piece is played on: syntonic work uses Pipes (owner rule: sounds belong to temperaments).
SOUND = "Pipes"
# How hard each part's notes are struck, 0 to 1 (the sound's amplitude follows it). Pipes speaks slowly, so a short note
# sounds softer than a long one; struck this hard, the first violin's eighths stand level with the bass's quarters and
# its quarters above them.
VELOCITY = {"Violin I": 1.0, "Basso": 0.3}
# Pipes swells while a note is held (about 9 dB from half a second to three and a half seconds). The closing notes are
# held for a whole bar, so the player eases the level off as they swell, to keep them near the level a quarter note
# reaches: seconds from the closing onset, and decibels from the sound's own level.
HOLD_DB = [[0.9, 0.0], [1.25, -2.5], [1.75, -5.5], [2.25, -7.5], [2.75, -9.0], [3.25, -10.5], [3.75, -11.5]]
# Each note is released at this fraction of its written length (the last note is held to its full length), so that
# a note struck again, as in bar 10, is heard to start again.
ARTICULATION = 0.92
# How long the sound runs after the last release: the organ's release and the room's reverberation.
TAIL_SECONDS = 2.5
# The mix's peak is brought to this fraction of full scale by one gain; nothing else is changed.
PEAK = 0.8
RATE = 48000
# One system on a page this wide: MeloPresto Score fits the eleven bars on it.
PAGE = STYLE.format(width=13, height=12, printable=12.2, spatium=1.4)
TRIM_PIXELS = "12"


def notes_of(music: dict) -> dict:
    """Each part's notes in order: label, lattice note, onset and length in beats and seconds, and the bar."""
    seconds = 60 / music["tempo_quarters_per_minute"]
    beats_per_bar = music["time"][0] * 4 / music["time"][1]
    parts = {}
    for name, measures in music["parts"].items():
        found, beat = [], 0.0
        for bar, measure in enumerate(measures, start=1):
            if abs(beat - (bar - 1) * beats_per_bar) > 1e-9:
                sys.exit(f"{name}: bar {bar - 1} is not {beats_per_bar:g} beats long")
            for item in measure:
                what, length = item.split(":")
                quarters = build_scores.DURATION[length][2]
                if what != "r":
                    if "+" in what:
                        sys.exit(f"{name}, bar {bar}: each part is one line; {what} is a chord")
                    n_per, n_gen = lattice(what)
                    found.append({"label": what, "nPer": n_per, "nGen": n_gen, "bar": bar, "beat": round(beat, 6), "beats": quarters,
                                  "on": round(beat * seconds, 6), "length": round(quarters * seconds, 6)})
                beat += quarters
        parts[name] = found
    return parts


def score(music: dict, work: pathlib.Path) -> pathlib.Path:
    """The score as MeloPresto Score writes it, and MeloPresto Score's own SVG and PNG exports of it."""
    parts = [(name, measures, None) for name, measures in music["parts"].items()]
    text = score_xml(parts, music["reference_pitch"], tuple(music["time"]), music["tempo_quarters_per_minute"], music["tuning"]["generator_cents"],
                     music["title"], PAGE)
    source = work / "canon.mscx"
    source.write_text(text, encoding="utf-8")
    for old in list(work.glob("canon-*.svg")) + list(work.glob("canon-*.png")):
        old.unlink()
    mscore(source, work / "canon.svg", "-T", TRIM_PIXELS)
    mscore(source, work / "canon.png", "-T", TRIM_PIXELS, "-r", "150")
    pages = sorted(work.glob("canon-*.svg"))
    if [p.name for p in pages] != ["canon-1.svg"]:
        sys.exit(f"MeloPresto Score should draw the piece on one page; it drew {[p.name for p in pages]}")
    return pages[0]


def sound(music: dict, parts: dict, work: pathlib.Path) -> dict:
    """Each part played on its own sound component, then the two mixed. Returns what was played."""
    import numpy
    end = max(n["on"] + n["length"] for notes in parts.values() for n in notes)
    stems, played = {}, {}
    for name, notes in parts.items():
        close = notes[-1]["on"]
        ask = {"sound": SOUND, "reference_pitch": music["reference_pitch"], "generator_cents": music["tuning"]["generator_cents"], "velocity": VELOCITY[name],
               "tail_seconds": TAIL_SECONDS + end - max(n["on"] + n["length"] for n in notes), "level_db": [[0.0, 0.0]] + [[close + t, db] for t, db in HOLD_DB],
               "notes": [{"nPer": n["nPer"], "nGen": n["nGen"], "on": n["on"], "off": n["on"] + n["length"] * (1 if n is notes[-1] else ARTICULATION)} for n in notes]}
        stem = work / f"stem_{name.replace(' ', '_')}.wav"
        done = subprocess.run(["node", str(HERE / "play_notes.mjs"), str(stem)], input=json.dumps(ask), capture_output=True, text=True)
        if done.returncode != 0:
            sys.exit(f"{name} could not be played: {done.stderr.strip()[-800:]}")
        reply = json.loads(done.stdout)
        played[name] = {"stem": stem.name, "velocity": VELOCITY[name], "tail_seconds": ask["tail_seconds"], "level_db": ask["level_db"], "reference_hz": reply["reference_hz"], "generator_cents": reply["generator_cents"],
                        "notes": [{**n, "off": a["off"], "hz": hz} for n, a, hz in zip(notes, ask["notes"], reply["hertz"])]}
        stems[name] = numpy.frombuffer(stem.read_bytes()[44:], dtype="<f4")
    if len({len(s) for s in stems.values()}) != 1:
        sys.exit("the parts' sounds differ in length")
    mix = sum(stems.values())
    peak = float(numpy.abs(mix).max())
    if not 0 < peak < 0.999:
        sys.exit(f"the mix's peak is {peak}: silent, or at full scale inside the sound component")
    gain = PEAK / peak
    write_wav(work / "canon.wav", mix * gain)
    mp3_of(work / "canon.wav")
    return {"sound": SOUND, "gain": gain, "seconds": len(mix) / 2 / RATE, "parts": played}


def placed(svg: pathlib.Path, parts: dict) -> dict:
    """Each note's notehead in MeloPresto Score's SVG: the staves from the top are the parts in music.json's order, and
    a part's noteheads from left to right are its notes in order."""
    export = read(svg, "", carry=False)
    staves, marks, _ = by_staff(export, len(parts))
    heads = {}
    for (name, notes), staff_marks in zip(parts.items(), marks):
        found = sorted((box(m) for m in staff_marks if attr(m, "class") == "Note"), key=lambda b: b[0])
        if len(found) != len(notes):
            sys.exit(f"{name}: {len(notes)} notes, but MeloPresto Score drew {len(found)} noteheads on its staff")
        heads[name] = found
    bars = sorted({round(box(m)[0], 2) for m in export["marks"] if attr(m, "class") == "BarLine"})
    return {"view": export["view"], "staves": staves, "heads": heads, "bar_lines": bars}


def page_svg(svg: pathlib.Path, work: pathlib.Path) -> pathlib.Path:
    """canon-1.svg with each staff line carried to the system's last bar line. MeloPresto Score's SVG export draws a
    MeloPresto Staff's lines across the first measure only, and its PNG export across the whole system; the sibling
    pages carry them in the same way (build_page.read). Nothing else is changed. verify_meantone.py compares the lines
    with the PNG export."""
    export = read(svg, "", carry=True)
    view = " ".join(f"{v:g}" for v in export["view"])
    clips = "".join(f'<clipPath id="{key}">{value}</clipPath>' for key, value in export["clips"].items())
    out = work / "canon_page.svg"
    out.write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" width="{export["view"][2] / 47.244:.3f}mm" '
                   f'height="{export["view"][3] / 47.244:.3f}mm"><title>Canon in D, 31-edo</title><desc>The marks of {svg.name}, MeloPresto Score\'s export, with each '
                   f'staff line carried to the last bar line</desc><defs>{clips}</defs>\n<rect width="100%" height="100%" fill="#ffffff"/>\n'
                   + "\n".join(export["marks"]) + "\n</svg>\n", encoding="utf-8")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("work", type=pathlib.Path, help="a working directory outside the repository")
    args = parser.parse_args()
    work = args.work.resolve()
    if work == ROOT or ROOT in work.parents:
        sys.exit(f"the working directory must lie outside the repository ({ROOT})")
    work.mkdir(parents=True, exist_ok=True)
    music = json.loads((HERE / "music.json").read_text(encoding="utf-8"))
    parts = notes_of(music)
    svg = score(music, work)
    picture = placed(svg, parts)
    page_svg(svg, work)
    played = sound(music, parts, work)

    notes, onsets = [], {}
    for staff, (name, part) in enumerate(played["parts"].items()):
        for index, (note, head) in enumerate(zip(part["notes"], picture["heads"][name])):
            x0, y0, x1, y1 = head
            entry = {"part": name, "staff": staff, "index": index, "label": note["label"], "nPer": note["nPer"], "nGen": note["nGen"], "bar": note["bar"],
                     "beat": note["beat"], "on": note["on"], "off": round(note["off"], 6), "hz": note["hz"],
                     "x": round((x0 + x1) / 2, 2), "y": round((y0 + y1) / 2, 2), "head": [round(v, 2) for v in head]}
            notes.append(entry)
            onsets.setdefault(note["on"], []).append(entry)
    timing = {
        "note": "Times are seconds from the start of canon.wav and canon.mp3. Places are in the viewBox units of canon-1.svg, MeloPresto Score's SVG export. "
                "Each onset's x is the centre of the noteheads struck then; each note's head is its notehead's box (x0, y0, x1, y1).",
        "piece": f"{music['composer']}, {music['title']}", "tuning": music["tuning"], "reference_pitch": music["reference_pitch"],
        "tempo_quarters_per_minute": music["tempo_quarters_per_minute"], "time": music["time"], "sound": played["sound"],
        "audio_seconds": played["seconds"], "gain": played["gain"], "reference_hz": next(iter(played["parts"].values()))["reference_hz"],
        "svg": svg.name, "view_box": picture["view"], "staves": [{"part": name, "top": top, "bottom": bottom} for name, (top, bottom) in zip(parts, picture["staves"])],
        "bar_lines_x": picture["bar_lines"],
        "bars": [{"bar": b + 1, "on": round(b * music["time"][0] * 60 / music["tempo_quarters_per_minute"], 6)} for b in range(len(next(iter(music["parts"].values()))))],
        "onsets": [{"on": on, "x": round(sum(e["x"] for e in group) / len(group), 2), "notes": [f"{e['part']}#{e['index']}" for e in group]} for on, group in sorted(onsets.items())],
        "notes": notes,
        "stems": {name: part["stem"] for name, part in played["parts"].items()},
        "played": {name: {"velocity": part["velocity"], "tail_seconds": part["tail_seconds"], "level_db": part["level_db"]} for name, part in played["parts"].items()},
    }
    (work / "timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {work}: canon-1.svg, canon_page.svg, canon-1.png, canon.wav, canon.mp3, timing.json; {len(notes)} notes, {len(timing['onsets'])} onsets, "
          f"{played['seconds']:.2f} s of sound on {SOUND}", flush=True)
    done = subprocess.run([sys.executable, str(HERE / "verify_meantone.py"), str(work)])
    sys.exit(done.returncode)


if __name__ == "__main__":
    main()
