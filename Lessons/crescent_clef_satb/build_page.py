#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/crescent_clef_satb/Crescent_Clef_SATB.html from MeloPresto Score's own exports.

The page shows a four-part song on a single, continuous, multi-octave stack of MeloPresto staves, then lifts the soprano, the alto and the tenor
onto staves of their own, ending on the open SATB system exactly as MeloPresto Score draws it; then it changes to a
jazz lead sheet. Every mark on the page is a mark of MeloPresto Score's SVG export (build_scores.py): this script
only sorts the marks by staff and moves each staff up or down. On the continuous staff each part lies where its
Do-line meets the others' Do-lines, an octave apart for each octave between them.

Usage, from the repository root:
    python3 Lessons/crescent_clef_satb/build_page.py <directory of exports> [--audio <directory>]

With --audio the page carries the recorded four parts and lead sheet, and the owner's narration (narration/, checked
by narration.py).
"""
import argparse
import base64
import json
import math
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from narration import loudness, narration, page_part, seconds_of

# The loudness every song on this page plays at: the narration's (narrate_beats.py, TARGET_LUFS).
MUSIC_LUFS = -20.8
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "introduction_narration"))
import series_controls  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
TEMPLATE = HERE / "Crescent_Clef_SATB.template.html"
OUTPUT = HERE / "Crescent_Clef_SATB.html"
DO_LINE = "#e03030"
ELEMENT = re.compile(r"<(?:path|polyline)\b[^>]*/>")
NUMBER = r"-?\d+(?:\.\d+)?(?:e-?\d+)?"


def attr(element: str, name: str):
    found = re.search(rf'\b{name}="([^"]*)"', element)
    return found.group(1) if found else None


def box(element: str) -> tuple:
    """The element's extent on the page: (x0, y0, x1, y1)."""
    numbers = [float(v) for v in re.findall(NUMBER, attr(element, "points") or attr(element, "d") or "")]
    xs, ys = numbers[0::2], numbers[1::2]
    matrix = attr(element, "transform")
    if matrix:
        a, b, c, d, e, f = (float(v) for v in re.findall(NUMBER, matrix))
        xs, ys = [a * x + c * y + e for x, y in zip(numbers[0::2], numbers[1::2])], [b * x + d * y + f for x, y in zip(numbers[0::2], numbers[1::2])]
    return min(xs), min(ys), max(xs), max(ys)


def read(path: pathlib.Path, prefix: str, carry: bool = True) -> dict:
    """An export's marks, its clip paths renamed so that several exports can share one page."""
    text = path.read_text(encoding="utf-8")
    view = [float(v) for v in re.search(r'viewBox="([^"]*)"', text).group(1).split()]
    clips = {m.group(1): m.group(2) for m in re.finditer(r'<clipPath id="([^"]*)">\s*(<path[^>]*/>)\s*</clipPath>', text)}
    body = re.sub(r"<defs>.*?</defs>", "", text, flags=re.S)
    marks = []
    for element in ELEMENT.findall(body):
        if attr(element, "class") == "" and attr(element, "fill") == "#ffffff":
            continue   # the page's white ground
        marks.append(re.sub(r'clip-path="url\(#([^)]*)\)"', lambda m: f'clip-path="url(#{prefix}{m.group(1)})"', element))
    # MeloPresto Score's SVG export draws a MeloPresto Staff's lines across the first measure only; its PNG export
    # draws them across the whole system. Each line is carried here to the system's last bar line, and the finished
    # picture is compared with the PNG export (verify_page.js).
    bar_xs = [box(e)[0] for e in marks if attr(e, "class") == "BarLine"]
    if bar_xs and carry:
        right = max(bar_xs)
        def carried(mark: str) -> str:
            points = attr(mark, "points")
            if attr(mark, "class") != "StaffLines" or not mark.startswith("<polyline") or "clip-path" in mark or not points:
                return mark
            (x0, y0), (x1, y1) = [tuple(float(v) for v in pair.split(",")) for pair in points.split()][:2]
            if abs(y0 - y1) > 1e-6 or len(points.split()) != 2:
                return mark
            return mark.replace(f'points="{points}"', f'points="{x0},{y0} {right},{y1}"')
        marks = [carried(mark) for mark in marks]
    return {"view": view, "clips": {prefix + key: value for key, value in clips.items()}, "marks": marks,
            "do_lines": sorted(box(e)[1] for e in marks if attr(e, "stroke") == DO_LINE)}


def words(needed: list) -> dict:
    """The sentences of captions.txt by their names; `needed` lists the names a page cannot do without."""
    entries, key = {}, None
    for line in (HERE / "captions.txt").read_text(encoding="utf-8").split("\n"):
        found = re.match(r"\[([a-z0-9.\-]+)\]$", line.strip())
        if found:
            key = found.group(1)
        elif key and re.match(r"(caption|title|note): ", line):
            entries[key] = line.split(": ", 1)[1].strip()
    missing = [k for k in needed if not entries.get(k)]
    if missing:
        sys.exit(f"captions.txt lacks {missing}")
    for key, sentence in entries.items():
        if re.search(r"\btoo\b", sentence, re.I):
            sys.exit(f"captions.txt [{key}]: the word that sounds like the number two; write \"also\"")
    return entries


def is_clef(mark: str) -> bool:
    return "clip-path=" in mark


# The marks that are a part's notes: note heads, their dots, stems and beams.
NOTE_MARKS = ("Note", "NoteDot", "Stem", "Beam", "Hook")


def by_staff(export: dict, count: int) -> tuple:
    """An export's marks sorted by staff, from the top: (each staff's top and bottom, each staff's marks, the marks that
    join the staves). A bar line that stays inside one staff gives that staff's top and bottom."""
    bars = sorted({(round(box(e)[1], 1), round(box(e)[3], 1)) for e in export["marks"] if attr(e, "class") == "BarLine"})
    tops = sorted({top for top, _ in bars})
    staves = [(top, min(bottom for t, bottom in bars if t == top)) for top in tops]
    if len(staves) != count:
        sys.exit(f"the score should have {count} staves, found {staves}")
    middles = [(top + bottom) / 2 for top, bottom in staves]
    sorted_marks, system = [[] for _ in staves], []
    for mark in export["marks"]:
        x0, y0, x1, y1 = box(mark)
        if (y1 - y0) > 1.05 * max(bottom - top for top, bottom in staves):
            system.append(mark)   # the bracket's line and the bar lines that join the staves
            continue
        sorted_marks[min(range(count), key=lambda i: abs((y0 + y1) / 2 - middles[i]))].append(mark)
    return staves, sorted_marks, system


def clashes(placed: list) -> list:
    """The clashes among note marks: `placed` holds (mark, dx, dy). A beam that crosses a note head, a stem that runs
    through the inside of a note head, two beams that overlap, and two stems that run along each other are clashes; a
    stem beside the heads of its own chord is not."""
    boxes = [(attr(mark, "class"), tuple(v + (dx, dy)[i % 2] for i, v in enumerate(box(mark)))) for mark, dx, dy in placed]
    heads = [b for cls, b in boxes if cls == "Note"]
    found = []
    for cls, (x0, y0, x1, y1) in boxes:
        if cls not in ("Beam", "Stem"):
            continue
        for hx0, hy0, hx1, hy1 in heads:
            inset_x, inset_y = 0.25 * (hx1 - hx0), 0.25 * (hy1 - hy0)
            if x0 < hx1 - inset_x and x1 > hx0 + inset_x and y0 < hy1 - inset_y and y1 > hy0 + inset_y:
                found.append((cls, round((x0 + x1) / 2), round((hy0 + hy1) / 2)))
    # Two beams that overlap, and two stems that run along each other, are clashes as well.
    for kind in ("Beam", "Stem"):
        same = sorted(b for cls, b in boxes if cls == kind)
        for i, (x0, y0, x1, y1) in enumerate(same):
            for ox0, oy0, ox1, oy1 in same[i + 1:]:
                across = min(x1, ox1) - max(x0, ox0) > (0.0 if kind == "Beam" else -4.0)
                if across and min(y1, oy1) - max(y0, oy0) > 1.0:
                    found.append((kind + " on " + kind, round((x0 + x1) / 2), round((y0 + y1) / 2)))
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exports", type=pathlib.Path)
    parser.add_argument("--audio", type=pathlib.Path)
    parser.add_argument("--narration-from", type=pathlib.Path, help="read the recordings from this folder instead of narration/ (for trying the page before the recordings exist)")
    args = parser.parse_args()
    music = json.loads((HERE / "music.json").read_text(encoding="utf-8"))
    names = list(music["satb"])
    captions = words(["page.clef", "narration.credit", "clef.stack", "clef.sung", "clef.lead", "clef.phone"])
    lacking = [name for name in names[:-1] if not captions.get("clef." + name.lower())]
    if lacking:
        sys.exit(f"captions.txt lacks the sentence for lifting {lacking}")
    satb = read(args.exports / "satb-1.svg", "p")

    # ---- Sort the open score's marks by staff ---------------------------------------------------------------------
    staves, sorted_marks, system = by_staff(satb, len(names))
    parts = dict(zip(names, sorted_marks))
    # The bracket's two hooks belong to the top and the bottom staff, which is where they were sorted.

    # ---- Where each part lies on the continuous staff -------------------------------------------------------------
    # The Do-lines of a part, and which Do each is: the octave of the Do at or below the part's lowest note.
    def height(label: str) -> float:
        import math
        table = {"Fa": -3, "Do": -2, "So": -1, "Re": 0, "La": 1, "Mi": 2, "Ti": 3}
        name = label.rstrip("₋₀₁₂₃₄₅₆₇₈₉"); octave = int(label[len(name):].translate(str.maketrans("₋₀₁₂₃₄₅₆₇₈₉", "-0123456789")))
        n_gen = table[name]
        return 1200 * (octave - math.floor((700 * n_gen + 200) / 1200)) + 700 * n_gen
    do_height = lambda octave: 1200 * (octave + 1) - 1400
    lines = {name: sorted(box(e)[1] for e in parts[name] if attr(e, "stroke") == DO_LINE) for name in names}
    bass_lines = lines[names[-1]]
    if len(bass_lines) < 2:
        sys.exit("the lowest part should show two Do-lines, to give the height of an octave")
    octave_px = bass_lines[-1] - bass_lines[0]
    placed = {}
    for name in names:
        heights = [height(item.split(":")[0]) for measure in music["satb"][name] for item in measure]
        # The Do-lines a part shows are the Do within its frame, the lowest one drawn lowest.
        dos = [o for o in range(-6, 6) if any(abs(do_height(o) - h) < 1e-6 for h in heights) or min(heights) < do_height(o) < max(heights)]
        if len(dos) != len(lines[name]):
            sys.exit(f"{name}: {len(lines[name])} Do-lines drawn, {len(dos)} Do within its notes")
        placed[name] = {"do_octave": dos[0], "do_y": lines[name][-1]}
    base = placed[names[-1]]
    for name in names:
        # On the continuous staff this part's lowest Do-line lies the right number of octaves above the bass's.
        target = base["do_y"] - (placed[name]["do_octave"] - base["do_octave"]) * octave_px
        placed[name]["lift"] = target - placed[name]["do_y"]   # how far down the part lies while it shares the staff

    # ---- Each group of parts that still shares a staff ---------------------------------------------------------------
    # shared-1.svg holds the open score's four staves and then one staff for each group, on which MeloPresto Score has
    # written the group's parts in two voices: the upper voice's stems up, the lower voice's stems down. A group's clef
    # and its notes are taken from its staff and set so that its lowest Do-line is the bass's lowest Do-line.
    together = read(args.exports / "shared-1.svg", "g")
    _, shared_staves, _ = by_staff(together, 2 * len(names) - 1)
    clips = dict(satb["clips"]); clips.update(together["clips"])
    heads_of = lambda marks: sorted((box(e)[0], box(e)[1]) for e in marks if attr(e, "class") == "Note")
    shared, receipts = {}, []
    for first in range(len(names) - 1):
        group, members = "".join(name[0] for name in names[first:]), names[first:]
        marks = shared_staves[len(names) + first]
        notes = [e for e in marks if attr(e, "class") in NOTE_MARKS]
        dy = base["do_y"] - max(box(e)[1] for e in marks if attr(e, "stroke") == DO_LINE)
        dx = min(x for x, _ in heads_of(parts[names[-1]])) - min(x for x, _ in heads_of(marks))
        # Every note head of the group's parts, laid on the shared staff, must lie on a note head of this staff.
        there, worst = heads_of(notes), 0.0
        for name in members:
            for x, y in heads_of(parts[name]):
                worst = max(worst, min(math.hypot(x - (sx + dx), y + placed[name]["lift"] - (sy + dy)) for sx, sy in there))
        if len(there) != sum(len(heads_of(parts[name])) for name in members) or worst > 1.5:
            sys.exit(f"{group}: the shared staff's note heads are not the parts' note heads ({len(there)} heads, {worst:.2f} units apart at worst)")
        before = clashes([(e, 0.0, placed[name]["lift"]) for name in members for e in parts[name] if attr(e, "class") in NOTE_MARKS])
        after = clashes([(e, dx, dy) for e in notes])
        receipts.append(f"{group}: {len(before)} clashes with each part stemmed alone, {len(after)} as MeloPresto Score writes them in two voices; note heads agree within {worst:.2f} units")
        if after:
            sys.exit(f"{group}: stems or beams still cross note heads on the shared staff: {after[:6]}")
        shared[group] = {"clef": [e for e in marks if is_clef(e)], "notes": notes, "dx": dx, "dy": dy}
    tip_x = max(box(e)[2] for e in parts[names[-1]] if is_clef(e))
    for group, entry in shared.items():
        if abs(max(box(e)[2] for e in entry["clef"]) + entry["dx"] - tip_x) > 1.5:
            sys.exit(f"{group}: the shared staff's clef does not end where the bass's clef ends")

    lead = read(args.exports / "lead-1.svg", "l")
    clips.update(lead["clips"])
    lead_marks = lead["marks"]
    soprano_do = lines[names[0]][-1]
    lead_shift = soprano_do - lead["do_lines"][0]   # the lead sheet's upper Do-line on the soprano's Do-line

    order = [{"name": name, "letter": name[0], "lift": round(placed[name]["lift"], 3), "top": staves[i][0], "bottom": staves[i][1]} for i, name in enumerate(names)]
    def group_of(marks, cls=""):
        return "".join(marks)
    svg = []
    svg.append("<defs>" + "".join(f'<clipPath id="{key}">{value}</clipPath>' for key, value in clips.items()) + "</defs>")
    svg.append('<g id="system">' + "".join(system) + "</g>")
    for name in names:
        own = parts[name]
        svg.append(f'<g class="part" id="part-{name[0]}" data-name="{name}">'
                   + '<g class="own-clef">' + "".join(e for e in own if is_clef(e)) + "</g>"
                   + '<g class="own-name">' + "".join(e for e in own if attr(e, "class") == "InstrumentName") + "</g>"
                   + '<g class="own-time">' + "".join(e for e in own if attr(e, "class") == "TimeSig") + "</g>"
                   + '<g class="own-bracket">' + "".join(e for e in own if attr(e, "class") == "Bracket") + "</g>"
                   + '<g class="own-notes">' + "".join(e for e in own if attr(e, "class") in NOTE_MARKS) + "</g>"
                   + "".join(e for e in own if not is_clef(e) and attr(e, "class") not in ("InstrumentName", "TimeSig", "Bracket") + NOTE_MARKS) + "</g>")
    for group, entry in shared.items():
        svg.append(f'<g class="shared-clef" id="clef-{group}" transform="translate({entry["dx"]:.3f}, {entry["dy"]:.3f})">' + "".join(entry["clef"]) + "</g>")
        svg.append(f'<g class="shared-notes" id="notes-{group}" transform="translate({entry["dx"]:.3f}, {entry["dy"]:.3f})">' + "".join(entry["notes"]) + "</g>")
    svg.append(f'<g id="lead" transform="translate(0, {lead_shift:.3f})">' + "".join(lead_marks) + "</g>")

    # ---- The phone that plays along with the lead sheet ------------------------------------------------------------
    # Every note of the lead sheet's melody and chords, and when each sounds, in quarter notes from the start. The
    # exporter asks the Kernel which views of the phone held sideways have a note-button for every one of those notes,
    # and gives the button-field of the view nearest Re0.
    from build_scores import DURATION, lattice
    sounding = []
    for part in ("melody", "comping"):
        at = 0.0
        for measure in music["lead"][part]:
            for item in measure:
                what, length = item.split(":")
                if what != "r":
                    sounding.append({"part": part, "from": at, "to": at + DURATION[length][2], "notes": what.split("+")})
                at += DURATION[length][2]
    asked = sorted({lattice(label) for event in sounding for label in event["notes"]})
    exporter = subprocess.run(["cargo", "run", "-q", "-p", "jammer-lessons-export", "--", "--pane-for-notes"], cwd=ROOT / "Libraries" / "melo",
                              input=json.dumps([{"nPer": n_per, "nGen": n_gen} for n_per, n_gen in asked]), capture_output=True, text=True)
    if exporter.returncode != 0:
        sys.exit("the phone held sideways cannot play the lead sheet: " + exporter.stderr.strip())
    phone = json.loads(exporter.stdout)
    on_phone = {cell["label"] for cell in phone["pane"]["cells"]}
    missing = sorted({label for event in sounding for label in event["notes"]} - on_phone)
    if missing:
        sys.exit(f"the phone has no note-button for {missing}")
    lead_bottom = max(box(e)[3] for e in lead_marks) + lead_shift
    # The phone's sentence names the note at the center of the screen, which the Kernel's answer decides.
    if phone["anchor"]["label"] not in captions["clef.phone"]:
        sys.exit(f"captions.txt [clef.phone] should name the note at the center of the phone's screen, {phone['anchor']['label']}")

    bracket = next(box(e) for e in system if attr(e, "class") == "Bracket")
    # Where the notes of the soprano fall across the page, for the line that follows the sound.
    onsets = sorted(box(e)[0] for e in parts[names[0]] if attr(e, "class") == "Note")
    lead_onsets = sorted(box(e)[0] for e in lead_marks if attr(e, "class") == "Note")
    facts = {"parts": order, "octave_px": octave_px, "view": satb["view"], "bracket": {"x": bracket[0], "top": bracket[1], "bottom": bracket[3]},
             "captions": captions, "lead_shift": lead_shift, "lead_bottom": lead_bottom, "phone": phone, "sounding": sounding, "onsets": onsets, "lead_onsets": lead_onsets, "music": {"satb": music["satb"][names[0]], "lead": music["lead"]["melody"], "tempo": music["tempo_quarters_per_minute"]},
             "extent": {"left": min(box(e)[0] for marks in parts.values() for e in marks), "right": max(box(e)[2] for marks in parts.values() for e in marks)}}
    audio, voice = {}, {}
    if args.audio:
        import tempfile
        with tempfile.TemporaryDirectory() as level_work:
            for key in ("satb", "lead"):
                clip = args.audio / f"{key}.mp3"
                if clip.exists():
                    # Both songs play at the narration's loudness, so neither is quieter than the other or than the voice
                    # (owner, 2026-11-28: the lead sheet "should not be quieter"). One gain over the whole clip, limited.
                    gain = MUSIC_LUFS - loudness(clip)
                    level = pathlib.Path(level_work) / f"{key}.mp3"
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(clip), "-af", f"volume={gain:.2f}dB,alimiter=limit=0.95", "-codec:a", "libmp3lame", "-b:a", "128k", str(level)], check=True)
                    measured = loudness(level)
                    if abs(measured - MUSIC_LUFS) > 1.0:
                        sys.exit(f"{key}.mp3 measures {measured:.1f} LUFS after levelling, not {MUSIC_LUFS}")
                    print(f"{key}: {loudness(clip):.1f} LUFS raised by {gain:+.1f} dB to {measured:.1f} LUFS")
                    audio[key] = "data:audio/mpeg;base64," + base64.b64encode(level.read_bytes()).decode("ascii")
                    facts.setdefault("sound_seconds", {})[key] = seconds_of(level)
        # The narration: the owner's recordings of the page's sentences, in the order of the page.
        import tempfile
        with tempfile.TemporaryDirectory() as work:
            voice, facts["spoken"] = page_part(narration(HERE, "narration-script-crescent-clef.json", ["clef.stack"] + [f"clef.{name.lower()}" for name in names[:-1]] + ["clef.sung", "clef.lead", "clef.phone"],
                                                         pathlib.Path(work), args.narration_from))
    facts["credit"] = captions["narration.credit"]
    title = captions["page.clef"]
    html = (TEMPLATE.read_text(encoding="utf-8").replace("__TITLE__", title).replace("__PLAIN_TITLE__", title.replace("™", "")).replace("__SVG__", "\n".join(svg)).replace("__FACTS_JSON__", json.dumps(facts, ensure_ascii=False, separators=(",", ":")))
            .replace("__AUDIO_JSON__", json.dumps(audio, separators=(",", ":"))).replace("__NARRATION_JSON__", json.dumps(voice, separators=(",", ":"))))
    # The Proceed button and the series order (Lessons/series.json).
    html = series_controls.apply(html, OUTPUT.name)
    OUTPUT.write_text(html, encoding="utf-8")
    print("\n".join(receipts))
    print(f"phone held sideways: the Kernel gives the view anchors {', '.join(phone['anchors'])} for the lead sheet's {len(asked)} notes; shown with {phone['anchor']['label']} at the center, {len(phone['pane']['cells'])} note-buttons")
    print(f"wrote {OUTPUT.relative_to(ROOT)}: " + ", ".join(f"{p['name']} lies {p['lift']:.0f} units lower on the continuous staff" for p in order) + f"; {len(system)} marks join the staves; sound: {sorted(audio) or 'none'}; narration: {len(voice)} sentences, {sum(facts.get('spoken', {}).values()):.1f} s; {len(html.encode('utf-8')) // 1024} KB")


if __name__ == "__main__":
    main()
