#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/introducing/Introducing_MeloPresto.html: the first page of the introduction, "Introducing MeloPresto".

A narrated animatic of four steps, one for each sentence of the owner's script in captions.txt:

1. [intro.suite]       the logo, front and centre, as the sentence begins; then, each as its phrase is said, the
                       MeloPresto Jammer app on a phone held sideways ("new instruments"), a MeloPresto Staff ("new staff
                       notation"), the Re[Even] tonnetz with its three collections coloured and no chord names ("new
                       tonnetz"), the chord names on it ("new nomenclature"), and the tuning slider ("even a new theory of
                       music"). Each new image comes in front and centre, in front of every other, while the image before
                       it shrinks and slides to its own corner: the logo to the top left, the phone to the top right, the
                       staff to the bottom left, the tonnetz to the bottom right.
2. [intro.designed]    the slider shrinks into the unoccupied centre; the four images stay in their corners.
3. [intro.competence]  the same; the word "knowledgeably" in italics.
4. [intro.alternative] the same.

Sources of everything the page shows and sounds:

- Every word: captions.txt beside this file (this script refuses a sentence holding "too").
- The logo: melopresto-tagline-lockup.svg beside this file, a copy of MeloPresto's own mark from the workspace's
  Assets/MeloPresto/assets/.
- The phone: the Kernel, through tools/jammer_lessons_export (its default output's `phone.landscape` and the cells on
  the held-sideways screen), drawn as Lessons/instruments/ draws it.
- The staff: MeloPresto Score's own export of the opening of Pachelbel's Canon in D in 31-edo, the page
  Lessons/other_tunings/meantone/build_meantone.py writes (canon_page.svg in the workspace's Temp/other_tunings_meantone/),
  shown from its head to the end of its seventh bar, so that it reads when small.
- The tonnetz and its chord names: the Kernel, through the same exporter (`tonnetz` and `cells`), as
  Lessons/brain_geometry/build_brain_geometry.py reads them (its named_tonnetz()).
- The slider: the tunings and their widths of the M5 from Lessons/crescent_clef_satb/music.json (`tuning_bars`), and
  each tuning's cultures from Lessons/other_tunings/captions.txt, as Lessons/other_tunings/ shows them.
- The narration: narration-script.json (written from captions.txt by
  Lessons/introduction_narration/make_narration_scripts.py) and its recordings in the owner's cloned voice in
  narration/, read and checked by Lessons/crescent_clef_satb/narration.py. The moment each image comes in is the moment
  the voice begins its phrase, measured by Lessons/jammer_first_lessons/narrate_beats.py --cues into
  narration/report.json; the build stops if a phrase's time is not measured.

Usage, from the repository root:
    python3 Lessons/introducing/build_introducing.py [--canon <dir>]
    NODE_PATH=$(npm root -g) node Lessons/introducing/verify_introducing.js Lessons/introducing/Introducing_MeloPresto.html <directory for pictures>
"""
import argparse
import importlib.util
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
LESSONS = ROOT / "Lessons"
sys.path.insert(0, str(LESSONS / "crescent_clef_satb"))
import narration as voice  # noqa: E402
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "introduction_narration"))
import series_controls  # noqa: E402


def load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


brain = load("build_brain_geometry", LESSONS / "brain_geometry" / "build_brain_geometry.py")
tunings_page = load("build_other_tunings", LESSONS / "other_tunings" / "build_other_tunings.py")

TEMPLATE = HERE / "Introducing_MeloPresto.template.html"
OUTPUT = HERE / "Introducing_MeloPresto.html"
LOGO = HERE / "melopresto-tagline-lockup.svg"
MUSIC = LESSONS / "crescent_clef_satb" / "music.json"
NARRATION_SCRIPT = "narration-script.json"
STEPS = ["intro.suite", "intro.designed", "intro.competence", "intro.alternative"]
# The images of step 1, in the order the narration names them; each comes in as its cued phrase begins.
IMAGES = ["phone", "staff", "tonnetz", "names", "slider"]
# The tuning the slider's knob shows.
KNOB = "12-edo"
# The Canon is shown to the end of this bar line (the seventh of its bar lines, counting the one after the head).
CANON_BARS = 7


def words() -> dict:
    """captions.txt by section: {section: {field: text}}."""
    found, key = {}, None
    for line in (HERE / "captions.txt").read_text(encoding="utf-8").split("\n"):
        head = re.match(r"\[([a-z0-9.\-]+)\]$", line.strip())
        if head:
            key = head.group(1)
            found[key] = {}
        elif key and not line.startswith("#") and re.match(r"[a-z_]+: ", line):
            field, text = line.split(": ", 1)
            found[key][field] = text.strip()
    errors = [f"captions.txt lacks the caption of [{k}]" for k in STEPS if not found.get(k, {}).get("caption")]
    if not (found.get("page.intro", {}).get("title") and found.get("intro.picture", {}).get("slider_title") and found.get("intro.narration", {}).get("note")):
        errors.append("captions.txt lacks the page title, the slider's title or the note")
    if "MeloPresto™" not in found.get("page.intro", {}).get("title", ""):
        errors.append("the page title does not mark MeloPresto™ on its first use")
    for k, fields in found.items():
        for field, text in fields.items():
            if re.search(r"\btoo\b", text, re.I):
                errors.append(f"[{k}] {field}: the word that sounds like the number two; write \"also\"")
            if field == "caption" and text.count("*") % 2:
                errors.append(f"[{k}]: an italic mark (*) is not closed")
    if len([p for p in found.get("intro.suite", {}).get("cues", "").split("|") if p.strip()]) != len(IMAGES):
        errors.append(f"[intro.suite] cues: must name {len(IMAGES)} phrases, one for each of {IMAGES}")
    if errors:
        sys.exit("\n".join(errors))
    return found


def cue_times(said: dict) -> list:
    """When the voice begins each cued phrase of step 1, in seconds from the start of its recording."""
    script = json.loads((HERE / NARRATION_SCRIPT).read_text(encoding="utf-8"))
    beat = next(b for b in script["beats"] if b["key"] == STEPS[0])
    report = json.loads((HERE / "narration" / "report.json").read_text(encoding="utf-8"))
    cues = report.get(beat["recording"], {}).get("cues")
    if not beat.get("cue_words") or not cues or not cues.get("ok") or cues.get("words") != beat["cue_words"]:
        sys.exit(f"[{STEPS[0]}]: the times of its cued phrases are not measured; run narrate_beats.py --script Lessons/introducing/{NARRATION_SCRIPT} "
                 "--out Lessons/introducing/narration --cues")
    starts = cues["starts_s"]
    if len(starts) != len(IMAGES) or any(a >= b for a, b in zip(starts, starts[1:])) or starts[-1] >= said[STEPS[0]]["seconds"]:
        sys.exit(f"[{STEPS[0]}]: the measured cue times {starts} are not {len(IMAGES)} times in order within the recording")
    return starts


def inner_svg(text: str, prefix: str) -> tuple:
    """The marks of an SVG file, its ids made the page's own by a prefix, and its viewBox."""
    box = [float(v) for v in re.search(r'viewBox="([^"]+)"', text).group(1).split()]
    inner = text[text.index(">", text.index("<svg")) + 1:text.rindex("</svg>")]
    inner = re.sub(r"<title>.*?</title>|<desc>.*?</desc>", "", inner, flags=re.S)
    inner = re.sub(r'id="([^"]+)"', rf'id="{prefix}\1"', inner)
    inner = re.sub(r"url\(#([^)]+)\)", rf"url(#{prefix}\1)", inner)
    inner = re.sub(r'href="#([^"]+)"', rf'href="#{prefix}\1"', inner)
    return inner, box


def canon(folder: pathlib.Path) -> dict:
    """MeloPresto Score's export of the Canon, from its head to the end of its CANON_BARS-th bar line."""
    path = folder / "canon_page.svg"
    if not path.exists():
        sys.exit(f"{path} is missing: run Lessons/other_tunings/meantone/build_meantone.py")
    text = path.read_text(encoding="utf-8")
    marks, box = inner_svg(text, "cn")
    bars = sorted({round(float(x), 2) for x in re.findall(r'class="BarLine"[^>]*points="([\d.]+),', text)})
    if len(bars) <= CANON_BARS:
        sys.exit(f"canon_page.svg has {len(bars)} bar lines")
    right = bars[CANON_BARS - 1] + 12
    return {"marks": marks, "view": [box[0], box[1], right - box[0], box[3]], "bars": CANON_BARS, "of": len(bars), "file": str(path)}


def phone(kernel: dict) -> dict:
    """The MeloPresto Jammer app on a phone held sideways: the Kernel's held-sideways screen and its note-buttons."""
    held = kernel["phone"]["landscape"]
    cells = [{"label": c["label"], "name": c["name"], "white": c["white"], "x": c["cx"], "y": c["cy"], "outline": c["vertices"]} for c in kernel["cells"] if c["landscape"]]
    if len(cells) != held["buttons"]:
        sys.exit(f"the Kernel's held-sideways screen has {len(cells)} note-buttons, not {held['buttons']}")
    return {"width": held["width"], "height": held["height"], "text": kernel["phone"]["active_diameter_px"] * 0.3, "cells": cells}


def slider(found: dict) -> list:
    """Each tuning of the slider: its name, its width of the M5, and its label or its cultures (other_tunings' captions)."""
    bars = json.loads(MUSIC.read_text(encoding="utf-8"))["tuning_bars"]["bars"]
    labels = tunings_page.sections()
    out = []
    for bar in bars:
        fields = labels.get(f"tuning.{bar['name']}", {})
        sets = [dict(zip(("culture", "instrument", "author"), [p.strip() for p in cite.split("|")][:3])) for cite in fields.get("cite", [])]
        if not (fields.get("label") or sets):
            sys.exit(f"Lessons/other_tunings/captions.txt gives {bar['name']} neither a label nor a culture")
        out.append({"name": bar["name"], "generator_cents": bar["generator_cents"], "label": fields.get("label"), "sets": sets})
    if KNOB not in {t["name"] for t in out}:
        sys.exit(f"{KNOB} is not on the slider")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--canon", type=pathlib.Path, default=None, help="meantone/build_meantone.py's working directory (default: the workspace's Temp/other_tunings_meantone)")
    args = parser.parse_args()
    found = words()
    script = json.loads((HERE / NARRATION_SCRIPT).read_text(encoding="utf-8"))
    stale = [b["key"] for b in script["beats"] if b["key"] in STEPS and b["text"] != found[b["key"]]["caption"]]
    if stale:
        sys.exit(f"{NARRATION_SCRIPT}'s text is not captions.txt's caption for {stale}; run make_narration_scripts.py")
    temp = tunings_page.workspace_temp()
    said = voice.narration(HERE, NARRATION_SCRIPT, STEPS, temp / "introducing_page" / "narration")
    cues = cue_times(said)
    kernel = brain.export_kernel()
    tonnetz = brain.named_tonnetz(kernel)
    staff = canon(args.canon or temp / "other_tunings_meantone")
    logo, logo_box = inner_svg(LOGO.read_text(encoding="utf-8"), "lg")
    facts = {
        "title": found["lesson.intro"]["title"] if found.get("lesson.intro") else found["page.intro"]["title"],
        "steps": [{"key": k, "caption": found[k]["caption"]} for k in STEPS],
        "images": IMAGES, "cues": dict(zip(IMAGES, cues)), "phrases": [p.strip() for p in found["intro.suite"]["cues"].split("|")],
        "narration": {k: {"src": v["src"], "seconds": v["seconds"], "recording": v["recording"]} for k, v in said.items()},
        "phone": phone(kernel), "tonnetz": tonnetz, "staff": {"view": staff["view"], "bars": staff["bars"]}, "logo": {"view": logo_box},
        "tunings": slider(found), "knob": KNOB, "words": {"slider_title": found["intro.picture"]["slider_title"], "note": found["intro.narration"]["note"]},
    }
    title = found["page.intro"]["title"]
    html = TEMPLATE.read_text(encoding="utf-8")
    html = html.replace("__PLAIN_TITLE__", title.replace("™", "")).replace("__TITLE__", title)
    html = html.replace("__LOGO_SVG__", logo).replace("__STAFF_SVG__", staff["marks"])
    html = html.replace("__FACTS_JSON__", json.dumps(facts, ensure_ascii=False, separators=(",", ":")))
    if re.search(r"__[A-Z_]+__", html):
        sys.exit("a placeholder of the template was left unfilled")
    # The Proceed button and the series order (Lessons/series.json).
    html = series_controls.apply(html, OUTPUT.name)
    OUTPUT.write_text(html, encoding="utf-8")
    print("narration: " + "; ".join(f"[{k}] {v['recording']}, {v['seconds']:.2f} s" for k, v in said.items())
          + f"; the page runs {sum(v['seconds'] + voice.TAIL_SECONDS for v in said.values()):.1f} s")
    print("cues: " + ", ".join(f"{image} at {t:.2f} s ('{phrase}')" for image, t, phrase in zip(IMAGES, cues, facts["phrases"])))
    print(f"staff: {staff['file']}, MeloPresto Score's export of the Canon in D in 31-edo, shown to bar line {staff['bars']} of {staff['of']}")
    print(f"phone: the Kernel's held-sideways screen with {len(facts['phone']['cells'])} note-buttons; tonnetz: {len(tonnetz['triangles'])} named triangles; "
          f"slider: {', '.join(t['name'] for t in facts['tunings'])}")
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({len(html.encode('utf-8')) / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
