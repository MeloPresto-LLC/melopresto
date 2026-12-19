#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/brain_geometry/Brain_Geometry.html: section 4 of the introduction, "The geometry the brain uses".

A silent animatic, one step for each sentence of captions.txt:

1. [why.experiment] the paper's title, its six authors, the journal and the year, typeset on the page; then a line
                    drawing of a head from the side, with the paper's rostromedial prefrontal cortex marked.
2. [why.ipanema]    about a minute of the tonal-map video of "The Girl from Ipanema", with its own sound.
3. [why.tonnetz]    the video and its sound fade out together while MeloPresto's tonnetz fades in, every triad of the
                    White Notes, the Parallel Minor Notes and the Parallel Major Notes named; the tonnetz is fully in
                    view before the next sentence.
4. [why.so]         the named tonnetz.

Sources of everything the page shows:

- Every sentence and every word drawn in a picture: captions.txt (this script refuses a sentence holding "too").
- The paper: Janata, Birk, Van Horn, Leman, Tillmann and Bharucha, "The Cortical Topography of Tonal Structures
  Underlying Western Music", Science 298 (2002), 2167-2170 (kept outside this repository).
- The video: ipanema_chunk.mp4 in the brain_geometry/ folder of the third-party media folder named by --media or
  MELO_INTRO_MEDIA (third-party, never in this repository), cut and converted by prepare_video.py from a locally supplied copy of the tonal-map video
  (girl_from_ipanema_lbl.mov); ipanema_chunk.json records the span and why it was chosen. It is embedded in the page.
- The tonnetz, its note-buttons, and the name of every triad: the Kernel, through tools/jammer_lessons_export (its
  default output's `tonnetz` and `cells`, the wider button-field of Lessons/jammer_first_lessons/), which reaches the
  Kernel only through melo-api. The triad names are the Kernel's (melo_api::chord_name_normalize_json, read back with
  melo_api::chord_name_notes_json by the exporter).

Usage, from the repository root:
    MELO_INTRO_MEDIA=<third-party media folder> python3 Lessons/brain_geometry/prepare_video.py <source .mov> <preview directory>   (once)
    MELO_INTRO_MEDIA=<third-party media folder> python3 Lessons/brain_geometry/build_brain_geometry.py
    NODE_PATH=$(npm root -g) node Lessons/brain_geometry/verify_brain_geometry.js Lessons/brain_geometry/Brain_Geometry.html <directory for pictures>
"""
import base64
import json
import os
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORKSPACE = ROOT / "Libraries" / "melo"
TEMPLATE = HERE / "Brain_Geometry.template.html"
OUTPUT = HERE / "Brain_Geometry.html"
DRAFT = pathlib.Path(os.environ["MELO_INTRO_DRAFT"]) if os.environ.get("MELO_INTRO_DRAFT") else None
# Third-party media never enters this repository. Its folder, outside the repository, holds brain_geometry/ and
# instruments/; the builders are told where it is by --media or by the environment variable MELO_INTRO_MEDIA.
CHUNK_NAME, CHUNK_FACTS_NAME = "ipanema_chunk.mp4", "ipanema_chunk.json"
# The narration: the script written from captions.txt (Lessons/introduction_narration/make_narration_scripts.py)
# and its recordings in the narration voice (Lessons/jammer_first_lessons/narrate_beats.py), with their measurements.
NARRATION_SCRIPT, NARRATION = HERE / "narration-script.json", HERE / "narration"

STEPS = ["why.experiment", "why.ipanema", "why.tonnetz", "why.so"]
LABELS = ["label.paper-title", "label.paper-authors", "label.paper-journal", "label.brain-area", "label.video-credit", "label.video-credit-link", "label.narration-note"]
# The video's own page: "Astrud Gilberto, Joao Gilberto, &  Stan Getz -  The Girl from Ipanema", channel janatalab
# (Petr Janata's lab), uploaded 18 February 2009. The credit under the video links to it.
VIDEO_PAGE = "https://www.youtube.com/watch?v=7WcViyk7noo"
COLLECTIONS = ["White Notes", "Parallel Minor Notes", "Parallel Major Notes"]
# The video's chunk may be at most this large: the page embeds it.
MOST_BYTES = 1_600_000
# Timing, in seconds. [why.experiment] shows the paper, then the head. The video plays through [why.ipanema] and on
# into [why.tonnetz], where the video and its sound fade out together over FADE seconds while the tonnetz fades in;
# the video ends MARGIN seconds after the fade.
PAPER_SECONDS, FADE, MARGIN = 6.0, 6.0, 1.0


def caption_entries() -> dict:
    """Every entry of captions.txt by name: {name: {"caption"|"spoken"|"instruct"|"title"|"label": text}}."""
    entries, key = {}, None
    for line in (HERE / "captions.txt").read_text(encoding="utf-8").split("\n"):
        found = re.match(r"\[([a-z0-9.\-]+)\]$", line.strip())
        if found:
            key = found.group(1)
            entries.setdefault(key, {})
        elif key and re.match(r"(caption|spoken|instruct|title|label): ", line):
            field, text = line.split(": ", 1)
            entries[key][field] = text.strip()
    missing = [k for k in ["lesson.brain"] + STEPS + LABELS if not entries.get(k)] + [k for k in STEPS if "caption" not in entries.get(k, {})]
    if missing:
        sys.exit(f"captions.txt lacks {missing}")
    for key, fields in entries.items():
        for field, text in fields.items():
            if re.search(r"\btoo\b", text, re.I):
                sys.exit(f"captions.txt [{key}] {field}: the word that sounds like the number two; write \"also\"")
    return entries


def against_draft(entries: dict) -> str:
    """Whether the page's entries still match an optional external draft script (informative only: captions.txt is
    authoritative, and the build follows captions.txt)."""
    if not DRAFT or not DRAFT.exists():
        return "the draft script is not at hand"
    # Section 4 only, from [lesson.brain] to the next page: another section of the draft reuses one of these names.
    text = DRAFT.read_text(encoding="utf-8")
    section = text[text.index("[lesson.brain]"):]
    section = section[:section.index("\n[page.")] if "\n[page." in section else section
    draft, key = {}, None
    for line in section.split("\n"):
        found = re.match(r"\[([a-z0-9.\-]+)\]$", line.strip())
        if found:
            key = found.group(1)
        elif key in ["lesson.brain"] + STEPS and re.match(r"(caption|spoken|instruct|title): ", line):
            draft.setdefault(key, {})[line.split(": ", 1)[0]] = line.split(": ", 1)[1].strip()
    differ = [k for k in ["lesson.brain"] + STEPS if draft.get(k) != entries.get(k)]
    return "every entry is word for word the draft script's" if not differ else f"these entries differ from the draft script: {differ}"


def export_kernel() -> dict:
    proc = subprocess.run(["cargo", "run", "-q", "-p", "jammer-lessons-export"], cwd=WORKSPACE, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr[-3000:])
        sys.exit("the exporter failed (tools/jammer_lessons_export): a check on the Kernel facts did not hold, or the tool did not build")
    return json.loads(proc.stdout)


def named_tonnetz(kernel: dict) -> dict:
    """The tonnetz of the first lessons on its wider button-field, every triad of the three collections named."""
    tonnetz, errors = kernel["tonnetz"], []
    cells = {c["label"]: c for c in kernel["cells"] if c.get("wide")}
    collections = {c["name"]: c for c in tonnetz["collections"]}
    if sorted(collections) != sorted(COLLECTIONS):
        errors.append(f"the exporter's collections are {sorted(collections)}")
    for name in COLLECTIONS:
        triads = collections.get(name, {}).get("triads", [])
        if len(triads) != 6 or len(set(triads)) != 6:
            errors.append(f"{name}: the Kernel names {triads}, not six triads")
        for triad in triads:
            if not any(t["name"] == triad and t["collection"] == name for t in tonnetz["triangles"]):
                errors.append(f"{name}: {triad} has no triangle on the button-field")
    places = {}
    for t in tonnetz["triangles"]:
        if not all(label in cells and cells[label]["even"] for label in t["nodes"]):
            errors.append(f"{t['name']}: a corner is not a Re[Even] note-button of the field")
        key = tuple(sorted(t["nodes"]))
        if key in places and places[key] != t["name"]:
            errors.append(f"one triangle carries two names: {places[key]} and {t['name']}")
        places[key] = t["name"]
    for e in tonnetz["edges"]:
        if e["interval"] not in ("M5", "M3", "m3") or e["from"] not in cells or e["to"] not in cells:
            errors.append(f"the edge from {e['from']} to {e['to']} is not an M5, M3 or m3 of the field")
    if errors:
        sys.exit("\n".join(errors))
    return {"cells": [{"label": c["label"], "name": c["name"], "white": c["white"], "even": c["even"], "x": c["cx"], "y": c["cy"], "outline": c["vertices"][::3]} for c in cells.values()],
            "edges": tonnetz["edges"], "triangles": tonnetz["triangles"], "collections": [collections[name] for name in COLLECTIONS]}


def video(media: pathlib.Path) -> dict:
    CHUNK, CHUNK_FACTS = media / "brain_geometry" / CHUNK_NAME, media / "brain_geometry" / CHUNK_FACTS_NAME
    if not CHUNK.exists() or not CHUNK_FACTS.exists():
        sys.exit(f"{CHUNK} is missing: run prepare_video.py first")
    facts = json.loads(CHUNK_FACTS.read_text(encoding="utf-8"))
    size = CHUNK.stat().st_size
    if size > MOST_BYTES:
        sys.exit(f"ipanema_chunk.mp4 is {size} bytes, more than the page should embed ({MOST_BYTES})")
    streams = {s["codec_type"]: s for s in facts["chunk_probe"]["streams"]}
    v, a = streams.get("video", {}), streams.get("audio", {})
    if v.get("codec_name") != "h264" or v.get("profile") != "High" or v.get("pix_fmt") != "yuv420p" or v.get("width", 1) % 2 or v.get("height", 1) % 2 or a.get("codec_name") != "aac":
        sys.exit(f"ipanema_chunk.mp4 is not H.264 High yuv420p with even dimensions and AAC sound: {streams}")
    seconds = float(facts["chunk_probe"]["format"]["duration"])
    return {"src": "data:video/mp4;base64," + base64.b64encode(CHUNK.read_bytes()).decode("ascii"), "seconds": seconds, "width": v["width"], "height": v["height"],
            "start": facts["start_seconds"], "bytes": size, "mean_change": facts["mean_change"], "mean_change_whole": facts["mean_change_whole"],
            # [why.ipanema] lasts until the fade begins; the fade ends MARGIN seconds before the video does.
            "ipanema_seconds": seconds - FADE - MARGIN}


def narration(entries: dict, accept_heard: set, script_path: pathlib.Path = NARRATION_SCRIPT) -> dict:
    """Each narrated step's recording as a mono 64 kb/s MP3 data URI, with its length. Stops on a missing recording,
    a recording of other words than the script's (stale), or one whose words were heard otherwise (words_differ)."""
    script = json.loads(script_path.read_text(encoding="utf-8"))
    report = json.loads((NARRATION / "report.json").read_text(encoding="utf-8")) if (NARRATION / "report.json").exists() else {}
    out, errors = {}, []
    for beat in script["beats"]:
        key, stem = beat["key"], beat["recording"]
        flac = NARRATION / f"{stem}.flac"
        if key not in STEPS:
            errors.append(f"the narration script narrates [{key}], which is not a step of the page")
            continue
        if beat["text"] != entries[key]["caption"]:
            errors.append(f"[{key}]: the narration script's text is not captions.txt's caption; write the script again from captions.txt")
        if not flac.exists() or stem not in report:
            errors.append(f"[{key}]: no recording yet ({flac.name})")
            continue
        if report[stem]["speak"] != beat["speak"]:
            errors.append(f"[{key}]: the recording {flac.name} speaks other words than the script (a stale recording)")
        if report[stem].get("words_differ", 1) > 0 and stem not in accept_heard:
            errors.append(f"[{key}]: the recording {flac.name} was heard to say other words ({report[stem].get('heard')})")
        mp3 = subprocess.run(["ffmpeg", "-v", "error", "-i", str(flac), "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "64k", "-f", "mp3", "-"], capture_output=True)
        if mp3.returncode != 0:
            errors.append(f"[{key}]: could not encode {flac.name}")
            continue
        # The length of the sound as the page will play it: the MP3 decoded in full.
        decoded = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "s16le", "-ac", "1", "-ar", "16000", "-"], input=mp3.stdout, capture_output=True).stdout
        seconds = len(decoded) / 2 / 16000
        out[key] = {"src": "data:audio/mpeg;base64," + base64.b64encode(mp3.stdout).decode("ascii"), "seconds": seconds, "recording": stem, "bytes": len(mp3.stdout)}
    missing = [k for k in STEPS if k not in out and not any(e.startswith(f"[{k}]") for e in errors)]
    errors += [f"[{k}]: the narration script does not narrate this step" for k in missing]
    if errors:
        sys.exit("\n".join(errors))
    return out


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # A recording whose words the speech recognizer heard otherwise is refused unless named here, by its file stem,
    # after someone has decided that the difference is the recognizer's and not the voice's. The build prints it.
    parser.add_argument("--accept-heard", action="append", default=[], metavar="RECORDING")
    # For trying the page while a recording is being remade: another copy of the narration script.
    parser.add_argument("--script", type=pathlib.Path, default=NARRATION_SCRIPT)
    parser.add_argument("--media", type=pathlib.Path, default=os.environ.get("MELO_INTRO_MEDIA"), help="the third-party media folder, outside this repository (default: $MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    if args.media is None:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    entries = caption_entries()
    if entries["label.video-credit-link"]["label"] not in entries["label.video-credit"]["label"]:
        sys.exit("captions.txt: the words of [label.video-credit-link] do not stand in [label.video-credit]")
    kernel = export_kernel()
    tonnetz = named_tonnetz(kernel)
    clip = video(pathlib.Path(args.media))
    voice = narration(entries, set(args.accept_heard), args.script)
    if args.script != NARRATION_SCRIPT:
        print(f"narration: TRIAL BUILD from {args.script}, not the page's own narration script")
    facts = {
        "title": entries["lesson.brain"]["title"],
        "steps": [{"key": k, "caption": entries[k]["caption"]} for k in STEPS],
        "labels": {k.split(".", 1)[1]: entries[k]["label"] for k in LABELS},
        "tonnetz": tonnetz, "video": {**clip, "page": VIDEO_PAGE}, "timing": {"paper": PAPER_SECONDS, "fade": FADE}, "narration": voice,
    }
    html = TEMPLATE.read_text(encoding="utf-8").replace("__FACTS_JSON__", json.dumps(facts, ensure_ascii=False, separators=(",", ":")))
    OUTPUT.write_text(html, encoding="utf-8")
    names = sum(len(c["triads"]) for c in tonnetz["collections"])
    print(f"captions: {len(STEPS)} sentences and {len(LABELS)} labels from captions.txt; {against_draft(entries)}")
    print(f"tonnetz: {sum(c['even'] for c in tonnetz['cells'])} Re[Even] note-buttons, {len(tonnetz['edges'])} edges, {len(tonnetz['triangles'])} triangles; "
          f"{names} triads named by the Kernel: " + "; ".join(f"{c['name']}: {', '.join(c['triads'])}" for c in tonnetz["collections"]))
    print(f"video: {clip['seconds']:.1f} s from {clip['start'] // 60}:{clip['start'] % 60:02d} of the source, {clip['width']} by {clip['height']}, {clip['bytes'] / 1e6:.2f} MB; "
          f"[why.ipanema] plays {clip['ipanema_seconds']:.1f} s of it, and the cross-fade the next {FADE:.1f} s")
    for stem in args.accept_heard:
        print(f"narration: ACCEPTED although heard otherwise: {stem}")
    print("narration: " + "; ".join(f"[{k}] {v['recording']}, {v['seconds']:.2f} s, {v['bytes'] / 1e3:.0f} KB" for k, v in voice.items()))
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({len(html.encode('utf-8')) / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
