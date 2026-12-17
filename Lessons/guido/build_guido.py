#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/guido/After_Guido.html: section 6 of the introduction, "A thousand years after Guido". Silent.

Four steps, one for each sentence of captions.txt:

1. [guido.goal]   a monk teaching singers (the page's own drawing).
2. [guido.adds]   held still: MeloPresto's Re[Even] tonnetz with every triad of the White Notes, the Parallel Minor
                  Notes and the Parallel Major Notes named, drawn as Lessons/brain_geometry/Brain_Geometry.html draws
                  it; the tuning slider at its left, at 12-edo; and the one-octave Do-bounded MeloPresto Staff laid
                  across it along its isotones, placed as Lessons/staff_cross_field/Staff_Across_Field.html places
                  its staff at 12-edo.
3. [guido.same]   people of every age playing and singing together (the page's own drawing); each phone, held
                  sideways, shows the Kernel's held-sideways button-field (the exporter's default `phone.landscape`
                  and `cells`), scaled down.
4. [guido.launch] the date, Make Music Day and the MeloPresto name.

Sources of what step 2 shows:

- The note-buttons' places, the note names, the heights of the notes at 12-edo and the staff's notes: the Kernel,
  tools/jammer_lessons_export with --cross (the button-field of Staff_Across_Field.html).
- The tonnetz's triangles, edges, collections and triad names: the same exporter's default output (`tonnetz`), as on
  Brain_Geometry.html. Its triangles lie on another, wider pane; this page draws them on the --cross field's places,
  after proving that each corner names the same lattice note (nPer, nGen) in both exports.
- The staff: every mark is MeloPresto Score's SVG export of a one-octave Do-bounded staff in 12-edo, written here as a
  native score and exported headless. Score's page is turned and scaled once, without distortion, so that each of its
  scale dots lies on the isotone of its note, at the place used by Staff_Across_Field.html, with extra room for the measured header; the staff's
  lines run on until they meet the button-field, and the isotones carry each note's height across it.

This script stops if any of these fails:

1. Every sentence is in captions.txt, and none holds the word that sounds like "two" in the sense of "also".
2. The Kernel names six triads in each of the three collections; every triad has at least one triangle whose three
   corners are Re[Even] note-buttons of the --cross field, and each corner is the same lattice note in both exports.
3. Every edge of the default tonnetz between two note-buttons of the --cross field is an edge of the --cross field.
4. At 12-edo, a note's height is one affine function of its note-button's place (the isotones are straight lines).
5. MeloPresto Score's scale dots lie at the Kernel's heights of the staff's notes at 12-edo.
6. Every note-button that sounds a staff note's pitch at 12-edo lies on that note's isotone.

Usage, from the repository root:
    python3 Lessons/guido/build_guido.py <directory for MeloPresto Score's exports>
    NODE_PATH=$(npm root -g) node Lessons/guido/verify_guido.js Lessons/guido/After_Guido.html <exports> <pictures>
"""
import argparse
import base64
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "Lessons" / "crescent_clef_satb"))
sys.path.insert(0, str(ROOT / "Lessons" / "staff_cross_field"))
from build_page import attr, box, is_clef, read   # noqa: E402  the reading of MeloPresto Score's SVG export
from build_scores import STYLE, lattice, mscore, note_xml, staff_type   # noqa: E402  native scores and the headless export
from build_staff_across_field import affine_fit   # noqa: E402  the plane of heights over the button-field
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "introduction_narration"))
import series_controls  # noqa: E402

TEMPLATE = HERE / "After_Guido.template.html"
OUTPUT = HERE / "After_Guido.html"
WORKSPACE = ROOT / "Libraries" / "melo"
STAFF_ACROSS = ROOT / "Lessons" / "staff_cross_field" / "Staff_Across_Field.template.html"
STEPS = ["guido.goal", "guido.adds", "guido.same", "guido.launch"]
COLLECTIONS = ["White Notes", "Parallel Minor Notes", "Parallel Major Notes"]
TUNING = "12-edo"
# The Reference Pitch: the pitch of Re0. MeloPresto Score writes the tonic's pitch beside the tonic indicator.
REFERENCE = {"step": "D", "alter": 0, "octave": 4}
# A long staff, so that its lines reach the button-field; the page draws them only as far as the field.
PAGE = STYLE.format(width=9, height=4, printable=8.2, spatium=1.9)
# How far, in MeloPresto Score's page units, a scale dot of Score's may lie from the Kernel's height (about 2 cents).
DOT_TOLERANCE = 2.5
# How far, in the button-field's units, a note-button's centre may lie from its isotone.
CENTRE_TOLERANCE = 0.05


def words() -> dict:
    """captions.txt by section: {section: {field: text}}. The page reads every sentence from here."""
    sections, key = {}, None
    for line in (HERE / "captions.txt").read_text(encoding="utf-8").split("\n"):
        found = re.match(r"\[([a-z0-9.\-]+)\]$", line.strip())
        if found:
            key = found.group(1)
            sections[key] = {}
        elif key and not line.startswith("#") and re.match(r"[a-z]+: ", line):
            field, text = line.split(": ", 1)
            sections[key][field] = text.strip()
    missing = [k for k in ["page.guido", "lesson.guido", *STEPS] if not (sections.get(k, {}).get("caption") or sections.get(k, {}).get("title"))]
    if missing or len(sections.get("guido.launch.picture", {})) != 3 or not sections.get("guido.narration", {}).get("note"):
        sys.exit(f"captions.txt lacks {missing or 'the words of the launch picture'}")
    for key, fields in sections.items():
        for field, text in fields.items():
            if re.search(r"\btoo\b", text, re.I):
                sys.exit(f"captions.txt [{key}] {field}: the word that sounds like the number two; write \"also\"")
    return sections


def narration(said: dict) -> dict:
    """The owner's recordings, one for each step, as compressed MP3 data URIs keyed by the step's caption key.

    The narration script (narration-script.json, written from captions.txt) names each step's recording; the recording run
    writes narration/<recording>.flac and measures it in narration/report.json. The build stops if a step has no
    recording, if the script no longer matches captions.txt, if a recording says other words than the script (a stale
    recording), or if the words heard back differ from the words asked for."""
    script = json.loads((HERE / "narration-script.json").read_text(encoding="utf-8"))
    report_path = HERE / "narration" / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    beats = {beat["key"]: beat for beat in script["beats"]}
    out, problems = {}, []
    for key in STEPS:
        beat = beats.get(key)
        if not beat:
            problems.append(f"[{key}] has no beat in narration-script.json")
            continue
        if beat["text"] != said[key]["caption"]:
            problems.append(f"[{key}]: narration-script.json's text is not captions.txt's caption (rerun make_narration_scripts.py)")
        flac, entry = HERE / "narration" / f"{beat['recording']}.flac", report.get(beat["recording"])
        if not flac.exists() or not entry:
            problems.append(f"[{key}]: no recording yet (narration/{beat['recording']}.flac)")
            continue
        if entry.get("speak") != beat["speak"]:
            problems.append(f"[{key}]: the recording says other words than the script: a stale recording")
        if entry.get("words_differ", 1) > 0:
            problems.append(f"[{key}]: {entry.get('words_differ')} words heard back differ from the script")
        with tempfile.TemporaryDirectory() as work:
            mp3 = pathlib.Path(work) / "n.mp3"
            if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(flac), "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "64k", str(mp3)]).returncode != 0:
                sys.exit(f"could not encode narration/{flac.name}")
            seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)], capture_output=True, text=True).stdout.strip())
            out[key] = {"recording": beat["recording"], "seconds": seconds, "flac_seconds": entry.get("seconds"), "audio": "data:audio/mpeg;base64," + base64.b64encode(mp3.read_bytes()).decode("ascii")}
    if problems:
        sys.exit("narration: " + "; ".join(problems))
    print("narration: " + ", ".join(f"[{key}] {n['recording']} {n['seconds']:.2f} s" for key, n in out.items())
          + f"; {sum(len(n['audio']) for n in out.values()) // 1024} KB of MP3 at 64 kb/s, mono")
    return out


def export_kernel(*options: str) -> dict:
    proc = subprocess.run(["cargo", "run", "-q", "-p", "jammer-lessons-export", "--", *options], cwd=WORKSPACE, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr[-3000:])
        sys.exit("the Kernel's exporter failed")
    return json.loads(proc.stdout)


def named_tonnetz(default: dict, cross: dict) -> dict:
    """The default export's named tonnetz, on the --cross field's note-buttons."""
    errors = []
    places = {c["label"]: c for c in cross["cross"]["cells"]}
    lattice_of = {c["label"]: (c["nPer"], c["nGen"]) for c in default["cells"]}
    tonnetz = default["tonnetz"]
    collections = {c["name"]: c for c in tonnetz["collections"]}
    if sorted(collections) != sorted(COLLECTIONS):
        errors.append(f"the exporter's collections are {sorted(collections)}")
    on_field = [t for t in tonnetz["triangles"] if all(label in places for label in t["nodes"])]
    for t in on_field:
        for label in t["nodes"]:
            if lattice_of.get(label) != (places[label]["nPer"], places[label]["nGen"]):
                errors.append(f"{t['name']}: {label} is {lattice_of.get(label)} in the default export and {(places[label]['nPer'], places[label]['nGen'])} on the --cross field")
            if not places[label]["even"]:
                errors.append(f"{t['name']}: {label} is not a Re[Even] note-button of the --cross field")
    for name in COLLECTIONS:
        triads = collections.get(name, {}).get("triads", [])
        if len(triads) != 6 or len(set(triads)) != 6:
            errors.append(f"{name}: the Kernel names {triads}, not six triads")
        for triad in triads:
            if not any(t["name"] == triad and t["collection"] == name for t in on_field):
                errors.append(f"{name}: {triad} has no triangle on the --cross field")
    cross_edges = {frozenset((e["from"], e["to"])): e["interval"] for e in cross["cross"]["edges"]}
    edges = [e for e in tonnetz["edges"] if e["from"] in places and e["to"] in places]
    for e in edges:
        if cross_edges.get(frozenset((e["from"], e["to"]))) != e["interval"]:
            errors.append(f"the edge {e['from']}–{e['to']} ({e['interval']}) is not an edge of the --cross field")
    if errors:
        sys.exit("\n".join(errors))
    print(f"tonnetz: {len(on_field)} of the default export's {len(tonnetz['triangles'])} triangles lie on the --cross field, each corner the same lattice note in both exports; "
          f"all {sum(len(collections[n]['triads']) for n in COLLECTIONS)} triads of the three collections are among them; {len(edges)} edges, every one an edge of the --cross field")
    return {"triangles": on_field, "edges": edges, "collections": [collections[name] for name in COLLECTIONS]}


def staff_score(generator: float) -> str:
    """A native MeloPresto Score file: one MeloPresto Staff, the Do-bounded octave from Do-1 to Do0, in one tuning.
    The staff's range is set by the notes on it, so it holds Do-1 and Do0 as one invisible whole note; nothing else."""
    low, high = lattice("Do₋₁"), lattice("Do₀")
    hidden = lambda label: note_xml(label, REFERENCE).replace("<Note>", "<Note><visible>0</visible>")
    timeline = json.dumps({"schema": "melostaff-reference-v1", "initial": REFERENCE, "events": []}, separators=(",", ":"))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<museScore version="4.70"><programVersion>4.7.4</programVersion><programRevision></programRevision><Score>'
            f'<metaTag name="meloReferenceTimelineV1">{timeline}</metaTag><Division>480</Division>{PAGE}<metaTag name="workTitle">One octave</metaTag>'
            f'<Part id="1"><Staff id="1">{staff_type(low, high, generator)}</Staff><trackName>Voice</trackName><Instrument id="voice"><longName></longName><shortName></shortName><trackName>Voice</trackName>'
            '<minPitchP>36</minPitchP><maxPitchP>96</maxPitchP><minPitchA>36</minPitchA><maxPitchA>96</maxPitchA><instrumentId>voice.vocals</instrumentId><Channel><program value="52"/></Channel></Instrument></Part>'
            '<Staff id="1"><Measure><voice><TimeSig><visible>0</visible><sigN>4</sigN><sigD>4</sigD></TimeSig>'
            f'<Chord><visible>0</visible><durationType>whole</durationType>{hidden("Do₋₁")}{hidden("Do₀")}</Chord></voice></Measure></Staff></Score></museScore>\n')


def staff_across_constants() -> dict:
    """Where Staff_Across_Field.html puts its staff: the staff's axis at STAFF_X = FIELD.left - n, and each scale dot
    DOT_GAP along its isotone from the axis. Read from that page's source, so that the two pages agree."""
    text = STAFF_ACROSS.read_text(encoding="utf-8")
    found = re.search(r"const STAFF_X = FIELD\.left - (\d+(?:\.\d+)?), DOT_GAP = (\d+(?:\.\d+)?)", text)
    if not found:
        sys.exit("Staff_Across_Field.template.html no longer states STAFF_X and DOT_GAP as this script reads them")
    return {"back": float(found.group(1)), "dot_gap": float(found.group(2))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exports", type=pathlib.Path)
    args = parser.parse_args()
    said = words()
    spoken = narration(said)
    default, cross = export_kernel(), export_kernel("--cross")
    tonnetz = named_tonnetz(default, cross)
    cells = cross["cross"]["cells"]
    tuning = next(t for t in cross["staff"]["tunings"] if t["name"] == TUNING)
    cents = tuning["cross_cents"]
    staff_notes = cross["cross"]["staff_notes"]
    if staff_notes[0] != "Do₋₁" or staff_notes[-1] != "Do₀" or len(staff_notes) != 8:
        sys.exit(f"the Kernel's staff is not the octave from Do₋₁ to Do₀: {staff_notes}")

    # ---- The plane of heights over the button-field at 12-edo, and the staff's axis (as Staff_Across_Field.html) ------
    a, b, c = affine_fit([(cell["cx"], cell["cy"], cents[cell["label"]]) for cell in cells])
    worst = max(abs(a * cell["cx"] + b * cell["cy"] + c - cents[cell["label"]]) for cell in cells)
    if worst > 0.02:
        sys.exit(f"{TUNING}: height is not an affine function of place on the button-field (off by {worst:.4f} cents)")
    grad = math.hypot(a, b)
    u, d = (-b / grad, a / grad), (-a / grad, -b / grad)   # u along an isotone, to the right; d down the staff
    xs = [v[0] for cell in cells for v in cell["vertices"]]
    ys = [v[1] for cell in cells for v in cell["vertices"]]
    field = {"left": min(xs), "right": max(xs), "top": min(ys), "bottom": max(ys)}
    placing = staff_across_constants()
    low, high = cents[staff_notes[0]], cents[staff_notes[-1]]
    mid = (low + high) / 2
    staff_x = field["left"] - placing["back"]
    axis = (staff_x, (mid - c - a * staff_x) / b)
    on_axis = lambda p: (axis[0] - d[0] * (p - mid) / grad, axis[1] - d[1] * (p - mid) / grad)
    dot_at = lambda p: (on_axis(p)[0] + u[0] * placing["dot_gap"], on_axis(p)[1] + u[1] * placing["dot_gap"])

    # ---- MeloPresto Score's export of the staff ---------------------------------------------------------------------
    args.exports.mkdir(parents=True, exist_ok=True)
    stem = args.exports / f"staff_{TUNING}"
    stem.with_suffix(".mscx").write_text(staff_score(tuning["generator_cents"]), encoding="utf-8")
    for old in args.exports.glob(f"staff_{TUNING}-*"):
        old.unlink()
    mscore(stem.with_suffix(".mscx"), stem.with_suffix(".svg"))
    mscore(stem.with_suffix(".mscx"), stem.with_suffix(".png"), "-r", "150")
    export = read(args.exports / f"staff_{TUNING}-1.svg", "s", carry=False)
    if len(export["do_lines"]) != 2:
        sys.exit(f"MeloPresto Score drew {len(export['do_lines'])} Do-lines")
    top, do_y = export["do_lines"]
    per_cent = (do_y - top) / 1200.0   # Score's page units for one cent: the Do-lines are one octave apart
    marks = export["marks"]
    clef_x = min(box(m)[0] for m in marks if is_clef(m))
    rows = [m for m in marks if attr(m, "class") == "StaffLines" and m.startswith("<path") and not is_clef(m) and attr(m, "stroke") is None
            and attr(m, "fill") is None and box(m)[2] < clef_x and box(m)[3] > top - 5]
    # Dots are the repeated equal glyphs in one column. Labels may be on
    # either side, so the rightmost mark is not a dot-column identifier.
    columns = {}
    for mark in rows:
        x0, y0, x1, y1 = box(mark)
        columns.setdefault((round(x0), round(x1 - x0), round(y1 - y0)), []).append(mark)
    column = max(columns.values(), key=len)
    dots = sorted(((box(m)[0] + box(m)[2]) / 2, (box(m)[1] + box(m)[3]) / 2) for m in column)
    dot_ys = sorted((y for _, y in dots), reverse=True)
    want = [do_y - (cents[label] - low) * per_cent for label in staff_notes]
    off = max(abs(g - w) for g, w in zip(dot_ys, want)) if len(dot_ys) == len(want) else math.inf
    if off > DOT_TOLERANCE:
        sys.exit(f"MeloPresto Score's scale dots are at {[round(v, 1) for v in dot_ys]}, the Kernel's heights at {[round(v, 1) for v in want]}")
    print(f"{TUNING}: MeloPresto Score's {len(dot_ys)} scale dots lie within {off:.2f} page units of the Kernel's heights (one cent is {per_cent:.3f} units)")
    dot_x = sum(x for x, _ in dots) / len(dots)

    # Score's page, turned and scaled once: a point (x, y) of the page goes to the button-field's place
    #   dot_at(mid) + u * k * (x - dot_x) + d * k * (y - y_mid),   k = 1 / (grad * per_cent),
    # so a height of p cents on Score's page lies on the isotone of p, and each scale dot where Staff_Across_Field.html
    # draws it. The map is a turn and one scale (u and d are perpendicular unit vectors): nothing is distorted.
    k = 1.0 / (grad * per_cent)
    y_mid = do_y - (mid - low) * per_cent
    origin = dot_at(mid)
    e, f = origin[0] - k * (u[0] * dot_x + d[0] * y_mid), origin[1] - k * (u[1] * dot_x + d[1] * y_mid)
    matrix = [u[0] * k, u[1] * k, d[0] * k, d[1] * k, e, f]
    place = lambda x, y: (matrix[0] * x + matrix[2] * y + matrix[4], matrix[1] * x + matrix[3] * y + matrix[5])
    # Reserve the measured head width, including the second label column.
    # Moving the entire staff along the isotones preserves every pitch alignment.
    clip_x = field["left"] - 6
    head = [m for m in marks if m.startswith("<path")]
    head_right = max(place(x, y)[0] for m in head for x in (box(m)[0], box(m)[2]) for y in (box(m)[1], box(m)[3]))
    retreat = max(0.0, head_right - clip_x) / u[0]
    if retreat:
        axis = (axis[0] - retreat * u[0], axis[1] - retreat * u[1])
        matrix[4] -= retreat * u[0]
        matrix[5] -= retreat * u[1]
    for label, y in zip(staff_notes, want):
        px, py = place(dot_x, y)
        if abs(a * px + b * py + c - cents[label]) > 0.5:
            sys.exit(f"the turned staff puts {label}'s scale dot {a * px + b * py + c - cents[label]:.3f} cents from its isotone")

    # ---- The isotones, and the note-buttons each passes through ------------------------------------------------------
    isotones, joined = [], {}
    for label in staff_notes:
        start = dot_at(cents[label])
        reach = (field["right"] + 14 - start[0]) / u[0]
        through = [cell["label"] for cell in sorted(cells, key=lambda cell: cell["nGen"]) if abs(cents[cell["label"]] - cents[label]) < 1e-6]
        for name in through:
            cell = next(cell for cell in cells if cell["label"] == name)
            # Distance from the centre to the line through `start` along u.
            gap = abs((cell["cx"] - start[0]) * u[1] - (cell["cy"] - start[1]) * u[0])
            if gap > CENTRE_TOLERANCE:
                sys.exit(f"{name} lies {gap:.3f} units from the isotone of {label}")
            joined[name] = label
        isotones.append({"note": label, "x1": start[0], "y1": start[1], "x2": start[0] + reach * u[0], "y2": start[1] + reach * u[1], "through": through})
    print(f"isotones: {len(isotones)}, through {len(joined)} note-buttons, every centre within {CENTRE_TOLERANCE} units of its isotone: "
          + "; ".join(f"{i['note']}: {' = '.join(i['through'])}" for i in isotones))

    # The staff's lines run on only as far as the button-field: the head stays left of it.
    clip_x = field["left"] - 6
    # The head: every mark that is not one of the staff's lines (the clef, the scale dots, their names, the tonic
    # indicators, the pitch of the tonic and the "M5=" label).
    head = [m for m in marks if m.startswith("<path")]
    corners = [place(x, y) for m in head for x in (box(m)[0], box(m)[2]) for y in (box(m)[1], box(m)[3])]
    if max(x for x, _ in corners) > clip_x + 1e-6:
        sys.exit("the staff's head reaches into the button-field")
    reached = max(place(box(m)[2], box(m)[1])[0] for m in marks if attr(m, "class") == "StaffLines" and m.startswith("<polyline"))
    if reached < clip_x:
        sys.exit("MeloPresto Score's staff lines end before the button-field: widen PAGE")
    staff_svg = ("<defs>" + "".join(f'<clipPath id="{key}">{value}</clipPath>' for key, value in export["clips"].items()) + "</defs>"
                 + "".join(marks))

    # MeloPresto Jammer held sideways, for the phones in the people picture: the Kernel's held-sideways screen and the
    # note-buttons on it. The White Notes are the note-classes Fa to Ti, M5 -3 to +3 from Re (Nomenclature.md, section 7).
    held = default["phone"]["landscape"]
    sideways = [cell for cell in default["cells"] if cell["landscape"]]
    if len(sideways) != held["buttons"] or any(cell["white"] != (-3 <= cell["nGen"] <= 3) for cell in sideways):
        sys.exit(f"the Kernel's held-sideways screen has {len(sideways)} note-buttons, not {held['buttons']}, or a White Note outside Fa to Ti")
    phone = {"width": held["width"], "height": held["height"], "cells": [{"label": cell["label"], "white": cell["white"], "x": cell["cx"], "y": cell["cy"], "outline": cell["vertices"]} for cell in sideways]}
    print(f"phones: the Kernel's held-sideways screen, {held['width']:.1f} by {held['height']:.1f}, with {len(sideways)} note-buttons, {sum(cell['white'] for cell in sideways)} of them White Notes")
    slim_cells = [{"label": cell["label"], "name": cell["name"], "white": cell["white"], "even": cell["even"], "x": cell["cx"], "y": cell["cy"],
                   "outline": cell["vertices"][::3], "cents": cents[cell["label"]]} for cell in cells]
    slider = [{"name": t["name"], "generator_cents": t["generator_cents"]} for t in cross["staff"]["tunings"]]
    facts = {"steps": STEPS, "captions": {key: said[key]["caption"] for key in STEPS}, "title": said["page.guido"]["title"], "lesson": said["lesson.guido"]["title"],
             "picture": said["guido.launch.picture"], "note": said["guido.narration"]["note"], "phone": phone, "tonnetz": tonnetz, "cells": slim_cells, "field": field, "tuning": TUNING, "slider": slider,
             "generator_cents": tuning["generator_cents"], "plane": [a, b, c], "u": u, "d": d, "staff_notes": staff_notes,
             "staff_cents": {label: cents[label] for label in staff_notes}, "isotones": isotones, "joined": joined,
             "staff_matrix": matrix, "clip_x": clip_x, "staff_box": [min(x for x, _ in corners), min(y for _, y in corners), max(x for x, _ in corners), max(y for _, y in corners)],
             "view": export["view"], "do_lines": export["do_lines"], "per_cent": per_cent}
    html = (TEMPLATE.read_text(encoding="utf-8").replace("__STAFF_SVG__", staff_svg).replace("__TITLE__", facts["title"]).replace("__PLAIN_TITLE__", facts["title"].replace("™", ""))
            .replace("__FACTS_JSON__", json.dumps(facts, ensure_ascii=False, separators=(",", ":")))
            .replace("__NARRATION_JSON__", json.dumps(spoken, ensure_ascii=False, separators=(",", ":"))))
    # The Proceed button and the series order (Lessons/series.json).
    html = series_controls.apply(html, OUTPUT.name)
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)}: {len(STEPS)} steps; the staff from MeloPresto Score in {TUNING}, turned {math.degrees(math.atan2(u[1], u[0])):.2f} degrees and "
          f"scaled {k:.4f}; {len(cells)} note-buttons, {len(tonnetz['triangles'])} named triangles; {len(html.encode('utf-8')) // 1024} KB")


if __name__ == "__main__":
    main()
