#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build the five pages of the MeloPresto Jammer's first lessons, each a page of the narrated introduction series
(Lessons/series.json): Meet_the_Jammer.html, Diatonic_Do_Mode_and_the_Seven_Modes.html,
Two_Circles_and_the_Triads.html, Chord_Names.html and The_Tonnetz.html, in Lessons/jammer_first_lessons/. A page of
two lessons plays them one after the other. Every page is made from the one template, with only its own lessons'
animatics, contracts, sung notes and recordings.

1. Runs the Rust exporter (`tools/jammer_lessons_export`), which reaches the
   Kernel only through `melo-api`, checks what it exports and exits non-zero on
   a failed check.
2. Builds the animatics from the exported Kernel facts and from lesson-text.txt,
   which holds every caption, every spoken sentence that is not made from its
   caption, every line shown under a caption and every lesson title. An animatic
   states, for each interval-arrow, only its interval, its direction and its
   starting note; the page derives every endpoint from the Kernel's interval
   vectors. A caption states its facts in words, and the build stops if a fact
   is missing from a caption or differs from the Kernel's.
3. Checks the animatics against jammer-lessons-contracts.json (the
   interval-arrow contract of RULES/MeloPresto_Animatics.md, and the goals of
   each animatic) and stops on any violation.
4. Renders each sung note with MeloSinger's own core
   (`tools/jammer_lessons_voice`) at the frequency the Kernel gives, and
   encodes it with ffmpeg.
5. Writes narration-script.json: for every spoken beat its caption, the sentence
   the voice says and the name of its recording. A recording is named by the
   sentence it speaks, so an edit to one sentence asks for one new recording.
   Reads the recordings found in narration/.
6. Embeds each page's share of the data into Jammer_First_Lessons.template.html, with the series' Proceed button.
7. Optionally (--verify) measures the pitch of every sung note and loads each
   page headless with Playwright (verify_jammer_lessons.js).

Usage, from the repository root:
    python3 Lessons/jammer_first_lessons/build_jammer_lessons.py
    NODE_PATH=$(npm root -g) <python with parselmouth> Lessons/jammer_first_lessons/build_jammer_lessons.py --verify --shots <directory>
"""
import argparse
import base64
import hashlib
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "introduction_narration"))
import series_controls  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORKSPACE = ROOT / "Libraries" / "melo"
TEMPLATE = HERE / "Jammer_First_Lessons.template.html"
# The pages, in series order, and the lessons each holds (owner decision 1a, 2026-11-28).
PAGES = (
    ("Meet_the_Jammer.html", ("meet_the_jammer",)),
    ("Diatonic_Do_Mode_and_the_Seven_Modes.html", ("diatonic_do_mode", "the_seven_modes")),
    ("Two_Circles_and_the_Triads.html", ("two_circles", "the_triads")),
    ("Chord_Names.html", ("chord_names",)),
    ("The_Tonnetz.html", ("the_tonnetz",)),
)
CONTRACTS = HERE / "jammer-lessons-contracts.json"
NARRATION_DIR = HERE / "narration"
NARRATION_SCRIPT = HERE / "narration-script.json"
VOICE_TOOL = ROOT / "tools" / "jammer_lessons_voice" / "Cargo.toml"
PLACEHOLDERS = ("__KERNEL_JSON__", "__CONTRACTS_JSON__", "__SCENES_JSON__", "__VOICE_JSON__", "__NARRATION_JSON__")
TITLES = ("__PAGE_TITLE__", "__PAGE_HEADING__")
ARROW_KEYS = {"id", "interval", "direction", "from"}
ORDER = ("meet_the_jammer", "diatonic_do_mode", "the_seven_modes", "two_circles", "the_triads", "chord_names", "the_tonnetz")
ANIMATIC_KEYS = ("title", "start", "arrows", "collections", "stacks", "marks", "ring", "beats")
# What an animatic sings, in order, where its contract states no plan of its own.
SUNG_PLAN = ({"kind": "sung"}, {"kind": "modes"}, {"kind": "ring_walks"})
PX_PER_MM = 96.0 / 25.4
ORDINALS = {"2": "second", "3": "third", "4": "fourth", "5": "fifth", "6": "sixth", "7": "seventh"}
# How long a sung note is held, and the time from one sung note to the next, in milliseconds.
SUNG_MS = 620
SUNG_EVERY_MS = 900
# The tonic indicator's quick slide from one mode's tonic to the next (the owner's note of 2026-11-28: "smoothly and rapidly").
TONIC_GLIDE_MS = 450
# How the voice names each interval of a cue list, in a spoken sentence.
SPOKEN_INTERVAL = {"M2": ("major", "second"), "m2": ("minor", "second")}
# On a circle diagram the notes of a walk follow each other a little faster.
RING_EVERY_MS = 750
# The pitch of a sung note may differ from the Kernel's frequency by this many cents.
PITCH_TOLERANCE_CENTS = 5.0


def export_kernel() -> dict:
    proc = subprocess.run(
        ["cargo", "run", "-q", "-p", "jammer-lessons-export"], cwd=WORKSPACE, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.exit("exporter failed: a check on the exported Kernel facts did not hold")
    return json.loads(proc.stdout)


def lattice(note: dict) -> dict:
    return {"nPer": note["nPer"], "nGen": note["nGen"]}


NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
                "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def count_word(n: int) -> str:
    return NUMBER_WORDS[n] if n < len(NUMBER_WORDS) else str(n)


class Facts:
    """Look-ups on the exported Kernel facts."""

    def __init__(self, kernel: dict):
        self.kernel = kernel
        self.cells = {(c["name"], c["octave"]): c for c in kernel["cells"]}
        self.by_lattice = {(c["nPer"], c["nGen"]): c for c in kernel["cells"]}

    def cell(self, name: str, octave: int) -> dict:
        return self.cells[(name, octave)]

    def label(self, name: str, octave: int) -> str:
        return self.cell(name, octave)["label"]

    def pitch(self, key: int, name: str, octave: int) -> str:
        return self.kernel["keys"][key]["pitch_names"][self.label(name, octave)]

    def end(self, note: dict, interval: str, direction: int) -> dict:
        v = self.kernel["intervals"][interval]
        return {"nPer": note["nPer"] + direction * v["nPer"], "nGen": note["nGen"] + direction * v["nGen"]}

    def shown(self, orientation: str) -> list:
        return [c for c in self.kernel["cells"] if c[orientation]]

    def extremes(self, orientation: str) -> tuple:
        """The lowest and the highest note-button of a screen, by the frequency each sounds."""
        hertz = self.kernel["keys"][0]["hertz"]
        cells = sorted(self.shown(orientation), key=lambda c: hertz[c["label"]])
        return cells[0], cells[-1]


def build_scenes(kernel: dict, text: dict = None) -> dict:
    """The animatics, from the exported Kernel facts and the words of lesson-text.txt."""
    f = Facts(kernel)
    w = Words(read_lesson_text() if text is None else text)
    do0, so0, re0, do1, fa_low = f.label("Do", 0), f.label("So", 0), f.label("Re", 0), f.label("Do", 1), f.label("Fa", -1)
    port = f.shown("portrait")
    # The White Notes in scale order from Do: the note-class names of the first Do-mode walk.
    white_in_order = [n["label"].rstrip("₋₀₁₂₃₄₅₆₇₈₉") for n in kernel["do_mode"]["first"][:7]]
    assert sorted(white_in_order) == sorted({c["name"] for c in port})

    # ---- 1. Meet the Jammer ---------------------------------------------------
    meet = [
        beat(w.say("meet.free-play")),
        beat(w.say("meet.note-names")),
        beat(w.say("meet.sideways-count")),
        beat(w.say("meet.white-notes", the_white_notes=white_in_order), act("emphasize", set="white")),
        beat(w.say("meet.other-notes"), act("emphasize", set="other")),
        beat(w.say("meet.turn-upright", the_collection="White Notes"),
             act("emphasize", set=None), act("orient", to="portrait"), act("camera", to="portrait")),
        beat(w.say("meet.turn-sideways"), act("orient", to="landscape"), act("camera", to="landscape")),
        beat(w.say("meet.play-do", the_note_played=do0), act("press", note=do0, sing=True, at="end")),
        beat(w.say("meet.shift-control"), act("shift", on=True, at=1800)),
        beat(w.say("meet.shift-tap-do", the_note_tapped=do0, its_pitch_name=f.pitch(0, "Do", 0)),
             act("tap", note=do0, at=1500), act("names", key=0, at=1700)),
        beat(w.say("meet.shift-tap-target", the_notes=[do0, so0], the_pitch_name_of_the_target=f.pitch(0, "So", 0)),
             act("tap", note=so0, at="end"), act("target", note=so0, at="end")),
        beat(w.say("meet.shift-release"),
             act("shift", on=False), act("names", key=None), act("target", note=None), act("key", to=1)),
        beat(w.say("meet.play-do-in-new-key", the_notes=[do0, so0], the_new_pitch_name=f.pitch(1, "Do", 0)),
             act("press", note=do0, sing=True, at="end")),
        beat(w.say("meet.shift-again", the_note_tapped=do0, the_new_pitch_name=f.pitch(1, "Do", 0)),
             act("shift", on=True), act("tap", note=do0, at=1500), act("names", key=1, at=1700)),
        beat(w.say("meet.shift-back", the_note_tapped=fa_low, its_pitch_name=f.pitch(1, "Fa", -1)),
             act("tap", note=fa_low, at=1800), act("target", note=fa_low, at=1800),
             act("shift", on=False, at="end"), act("names", key=None, at="end"), act("target", note=None, at="end"), act("key", to=0, at="end")),
        beat(w.say("meet.play-do-again", the_note_played=do0, its_pitch_name=f.pitch(0, "Do", 0)), act("press", note=do0, sing=True, at="end")),
        beat(w.say("meet.upright-white-notes"), act("orient", to="portrait"), act("camera", to="portrait")),
    ]

    # ---- 2. Diatonic Do-mode --------------------------------------------------
    first, second = kernel["do_mode"]["first"], kernel["do_mode"]["second"]
    steps = kernel["do_mode"]["steps"]
    arrows = []
    for walk_id, notes in (("first", first), ("second", second)):
        for index, step in enumerate(steps):
            arrows.append({"id": f"{walk_id}-{index + 1}", "interval": step, "direction": 1, "from": lattice(notes[index])})

    def sung_walk(walk_id: str, notes: list) -> list:
        actions = []
        for index, note in enumerate(notes):
            at = index * SUNG_EVERY_MS
            # The interval-arrow from the note before appears as the note sounds.
            if index:
                actions.append(act("arrows", show=[f"{walk_id}-{index}"], at=at))
            actions.append(act("press", note=note["label"], sing=True, at=at))
        return actions

    ids = lambda interval: [a["id"] for a in arrows if a["interval"] == interval]
    contract = json.loads(CONTRACTS.read_text(encoding="utf-8"))["animatics"]["diatonic_do_mode"]
    collections = {}
    for required in contract["collections"]:
        route = [lattice(f.cell(*stop)) for stop in required["route"]]
        collections[required["id"]] = {
            "member": {"id": required["id"], "interval": required["interval"], "direction": required["direction"], "from": route[0]},
            "route": route,
        }
    m2_route, small_route = contract["collections"][0]["route"], contract["collections"][1]["route"]
    step_html = lambda labels: " ".join(f'<span class="step {"major" if s[0] == "M" else "minor"}">{s}</span>' for s in labels)
    do_low = first[0]["label"]

    walk = [
        beat(w.say("do.play-up", the_first_and_last_notes=[do_low, do0])),
        beat(w.say("do.singer-and-arrows")),
        beat(None, *sung_walk("first", first), caption=" ".join(n["label"] for n in first), silent=True),
        # The one moving M2 arrow visits every M2 of the walk while the sentence says that each has the same length and
        # direction; the one moving m2 arrow does the same for the m2 arrows.
        beat(w.say("do.look-at-M2", the_name_of_the_interval="Major Second"), act("dim", arrows=ids("m2")), act("trace", collection="M2-shape", stop=0, at=900),
             *[act("trace", collection="M2-shape", stop=stop, at=f"{round(38 + 50 * (stop - 1) / (len(m2_route) - 2))}%") for stop in range(1, len(m2_route))]),
        beat(w.say("do.look-at-small-m2", the_name_of_the_interval="minor second"), act("dim", arrows=ids("M2")), act("trace", collection="m2-shape", stop=0, at=900),
             *[act("trace", collection="m2-shape", stop=stop, at=f"{round(50 + 35 * (stop - 1) / (len(small_route) - 2))}%") for stop in range(1, len(small_route))]),
        beat(w.say("do.play-on", the_first_and_last_notes=[do0, do1]), act("trace", collection=None), act("dim", arrows=[])),
        beat(None, *sung_walk("second", second), caption=" ".join(n["label"] for n in second), silent=True),
        beat(w.say("do.named", the_name_of_the_mode=contract["names"]),
             act("lit", notes=[first[0]["label"], second[0]["label"], second[-1]["label"]])),
        # Each interval-arrow of the walk from Do0 flashes as the narration names its interval (cue_actions places them).
        cued(beat(w.say("do.cycle", the_name_of_the_mode=contract["names"], the_interval_cycle=", ".join(steps)), act("detail", html=w.detail("do.cycle", {"steps": step_html(steps)}))),
             [f"second-{index + 1}" for index in range(len(steps))], steps),
    ]

    # ---- 3. The seven modes ---------------------------------------------------
    required = json.loads(CONTRACTS.read_text(encoding="utf-8"))["animatics"]["the_seven_modes"]
    chain_from = {(a["from"]["nPer"], a["from"]["nGen"]): a["id"] for a in arrows}
    chain_ids = [a["id"] for a in arrows]
    by_tonic = {m["tonic"]["label"]: m for m in kernel["modes"]}
    walked = [by_tonic[f.label(*m["tonic"])] for m in required["modes"]]

    def mode_walk(mode: dict) -> list:
        actions = []
        for index, note in enumerate(mode["notes"]):
            at = index * SUNG_EVERY_MS
            if index:
                # The interval-arrow from the note before: one arrow of the one interval-cycle.
                before = mode["notes"][index - 1]
                arrow_id = chain_from[(before["nPer"], before["nGen"])]
                actions += [act("arrows", show=[arrow_id], at=at), act("undim", arrows=[arrow_id], at=at)]
            actions.append(act("press", note=note["label"], sing=True, at=at))
        return actions

    name_of = lambda mode: mode["tonic"]["label"].rstrip("₋₀₁₂₃₄₅₆₇₈₉")
    # The next mode: the tonic indicator slides quickly to its tonic, and the whole stack dims again.
    start_mode = lambda mode, key: [act("dim", arrows=chain_ids), act("tonic", note=mode["tonic"]["label"], glide=TONIC_GLIDE_MS),
                                    act("detail", html=w.detail(key, {"steps": step_html(mode["steps"])}))]
    key_of = lambda mode: name_of(mode).lower()
    # The two-octave interval stack of Diatonic Do-mode from Do-1, drawn as the Do-mode lesson's last beat draws it, with the
    # tonic indicator on Do-1. The indicator glides to Re-1, and the stack dims before Re-mode is played.
    do_tonic = kernel["do_mode"]["first"][0]["label"]
    seven = [beat(w.say("modes.start-re", the_mode_that_starts=walked[0]["mode"]),
                  act("arrows", show=chain_ids), act("tonic", note=do_tonic),
                  act("tonic", note=walked[0]["tonic"]["label"], at="62%"),
                  act("detail", html=w.detail("modes.start-re", {"steps": step_html(walked[0]["steps"])}), at="62%"),
                  act("dim", arrows=chain_ids, at="end"))]
    for index, mode in enumerate(walked):
        notes_caption = " ".join(n["label"] for n in mode["notes"])
        if index + 1 < len(walked):
            seven.append(beat(None, *mode_walk(mode), caption=notes_caption, silent=True))
            following = walked[index + 1]
            key = f"modes.after-{key_of(mode)}"
            seven.append(beat(w.say(key, the_mode_that_ended=mode["mode"], the_mode_that_starts=following["mode"]), *start_mode(following, key)))
        else:
            # The last mode played: its notes, and then the sentence that ends the walks.
            seven.append(beat(w.say("modes.and-so-on"), *mode_walk(mode), after=notes_caption, say_at=len(mode["notes"]) * SUNG_EVERY_MS))

    # The tonics along the Stack of Fifths, each with its fan of six interval-arrows.
    fans, fan_ids = [], {}
    for mode in kernel["traversal"]:
        cell = f.by_lattice[(mode["tonic"]["nPer"], mode["tonic"]["nGen"])]
        fan_ids[mode["mode"]] = []
        for arrow in mode["fan"]:
            arrow_id = f"fan-{cell['name']}{cell['octave']}-{arrow['interval']}"
            fans.append({"id": arrow_id, "interval": arrow["interval"], "direction": 1, "from": lattice(mode["tonic"])})
            fan_ids[mode["mode"]].append(arrow_id)
    stack = kernel["traversal"]
    seven.append(beat(w.say("modes.stack-of-fifths", the_tonics_in_order=", ".join(name_of(m) for m in stack), the_interval_between_tonics="M5"),
                      act("only", show=[]), act("tonic", note=stack[0]["tonic"]["label"]), act("detail", html=None), act("camera", to="traversal")))
    for index, mode in enumerate(stack):
        names = [a["interval"] for a in mode["fan"]]
        key = f"modes.fan-{key_of(mode)}"
        show = [act("tonic", note=mode["tonic"]["label"]), act("only", show=fan_ids[mode["mode"]], at=500 if index else 0),
                act("detail", html=w.detail(key, {"intervals": step_html(names)}))]
        if index == 0:
            seven.append(beat(w.say(key, the_mode=mode["mode"]), *show))
            continue
        earlier = [a["interval"] for a in stack[index - 1]["fan"]]
        changed = [n for n, e in zip(names, earlier) if n != e]
        assert len(changed) == 1 and changed[0][0] == "m", (mode["mode"], changed)
        seven.append(beat(w.say(key, the_mode=mode["mode"], the_degree_that_is_now_minor=ORDINALS[changed[0][1]], the_minor_interval=changed[0]), *show))
    seven.append(beat(w.say("modes.one-flip")))

    # One size or two sizes: Perfect, minor and major; pitch-width is not arrow-length.
    octave = required["arrows"][0]
    octave_arrow = {"id": octave["id"], "interval": octave["interval"], "direction": octave["direction"], "from": lattice(f.cell(*octave["from"]))}
    unison = required["marks"][0]
    marks = [{"id": unison["id"], "kind": unison["kind"], "at": lattice(f.cell(*unison["at"])), "label": "P1"}]
    wide, narrow = next(a for a in arrows if a["id"] == "second-1"), next(a for a in arrows if a["id"] == "second-3")
    assert (wide["interval"], narrow["interval"]) == ("M2", "m2")
    cents = kernel["cents"]
    assert cents["P8"] == 1200 and cents["M2"] > cents["m2"]

    def length_mm(arrow: dict) -> float:
        a, b = f.by_lattice[(arrow["from"]["nPer"], arrow["from"]["nGen"])], f.by_lattice[tuple(f.end(arrow["from"], arrow["interval"], arrow["direction"]).values())]
        return math.hypot(b["cx"] - a["cx"], b["cy"] - a["cy"]) / PX_PER_MM

    assert length_mm(narrow) > length_mm(wide)
    bar = lambda cls, width: f'<span class="bar {cls}" style="width:{width:.0f}px"></span>'
    width_rows = "".join(f'<span class="step {cls}">{name}</span>{bar(cls, cents[name] * 0.6)}<span>{cents[name]:g} {w.unit("cents")}</span>'
                         for name, cls in (("M2", "major"), ("m2", "minor")))
    length_rows = "".join(f'<span class="step {cls}">{a["interval"]} {w.unit("arrow")}</span>{bar("arrow", length_mm(a) * 2.6)}<span>{length_mm(a):.0f} {w.unit("millimetres")}</span>'
                          for a, cls in ((wide, "major"), (narrow, "minor")))
    bars = lambda rows: f'<span class="bars">{rows}</span>'
    seven += [
        beat(w.say("modes.one-or-two-sizes"), act("only", show=[]), act("tonic", note=None), act("detail", html=None), act("camera", to="walk")),
        beat(w.say("modes.perfect", the_names_of_the_perfect_intervals=["P1", "P8", "Perfect Unison", "Perfect Octave"]),
             act("marks", show=[unison["id"]]), act("only", show=[octave["id"]])),
        beat(w.say("modes.minor-and-major"), act("marks", show=[]), act("only", show=[wide["id"], narrow["id"]])),
        beat(w.say("modes.pitch-width", the_width_of_M2_in_cents=f"{cents['M2']:g}", the_width_of_m2_in_cents=f"{cents['m2']:g}"),
             act("detail", html=w.detail("modes.pitch-width", {"pitch-width bars": bars(width_rows)}))),
        beat(w.say("modes.not-arrow-length"),
             act("detail", html=w.detail("modes.not-arrow-length", {"pitch-width bars": bars(width_rows), "arrow-length bars": bars(length_rows)}))),
    ]

    # ---- 4. Two circles -------------------------------------------------------
    need = json.loads(CONTRACTS.read_text(encoding="utf-8"))["animatics"]["two_circles"]
    circles_of = kernel["circles"]
    second_ids = [a["id"] for a in arrows if a["id"].startswith("second-")]
    home = {name: lattice(f.cell(name, octave)) for name, octave in need["ring"]["home"]}
    arc_ids = lambda ring: [f"{ring}-{i + 1}" for i in range(len(circles_of[ring]["steps"]))]

    def arc_between(ring: str, before: str, after: str) -> str:
        names = [n["name"] for n in circles_of[ring]["notes"]]
        index = names.index(before)
        assert names[(index + 1) % len(names)] == after, (ring, before, after)
        return f"{ring}-{index + 1}"

    def ring_walk(ring: str, cells: list) -> list:
        """A walk sung round a circle after the beat's sentence: each arc appears, undimmed, as its end note sounds."""
        actions = []
        for index, cell in enumerate(cells):
            at = f"end+{index * RING_EVERY_MS}"
            if index:
                arc = arc_between(ring, cells[index - 1]["name"], cell["name"])
                actions += [act("arcs", show=[arc], at=at), act("arc-undim", arcs=[arc], at=at)]
            actions.append(act("press", note=cell["label"], sing=True, at=at))
        return actions

    def walked_cells(route: dict) -> list:
        cells = [f.cell(*route["tonic"])]
        for step in route["steps"]:
            cells.append(f.by_lattice[tuple(f.end(cells[-1], step, 1).values())])
        return cells

    seconds, thirds = circles_of["seconds"], circles_of["thirds"]
    assert kernel["cents"]["M2"] > kernel["cents"]["m2"] and kernel["cents"]["M3"] > kernel["cents"]["m3"]
    two = [
        # The circle's seven notes wait, unseen, exactly on their note-buttons.
        beat(w.say("circles.one-octave", the_two_notes=[do0, do1]), act("arrows", show=second_ids), act("tonic", note=do0),
             act("ring", show="seconds", place="field")),
        beat(w.say("circles.lift", the_name_of_the_circle="Diatonic Circle of Seconds"),
             act("ring", place="ring", at=500), act("field", show=False, at=500),
             act("only", show=[], at=500), act("tonic", note=None, at=500), act("arcs-only", show=arc_ids("seconds"), at=1700)),
        beat(w.say("circles.re-at-top", the_note_at_the_top=seconds["notes"][0]["name"]), act("ring-lit", notes=[seconds["notes"][0]["name"]])),
        beat(w.say("circles.arcs", the_two_seconds=sorted(set(seconds["steps"]))), act("ring-lit", notes=[])),
        beat(w.say("circles.once-around")),
    ]
    for route in need["ring_walks"]:
        if route["ring"] != "seconds":
            continue
        two.append(beat(w.say(f"circles.mode-{route['tonic'][0].lower()}", the_mode=route["mode"]),
                        act("arc-dim", arcs=arc_ids("seconds")), act("ring-tonic", note=route["tonic"][0]), *ring_walk("seconds", walked_cells(route))))
    two += [
        beat(w.say("circles.one-circle"), act("arc-dim", arcs=[]), act("ring-tonic", note=None)),
        beat(w.say("circles.same-as-field"), act("ring", view="right"), act("camera", to="beside"), act("field", show=True), act("arrows", show=second_ids)),
        beat(w.say("circles.cycle-is-plain")),
        beat(w.say("circles.thirds", the_name_of_the_circle="Diatonic Circle of Thirds"),
             act("field", show=False), act("only", show=[]), act("ring", view="full"),
             act("arcs-only", show=[], at=300), act("ring", show="thirds", at=900), act("arcs-only", show=arc_ids("thirds"), at=1900)),
    ]

    # ---- 5. The triads --------------------------------------------------------
    tri = json.loads(CONTRACTS.read_text(encoding="utf-8"))["animatics"]["the_triads"]
    all_thirds = arc_ids("thirds")
    mode_of = {m["tonic"]["label"].rstrip("₋₀₁₂₃₄₅₆₇₈₉"): m["mode"] for m in kernel["modes"]}

    def triad_cells(root: list, intervals: list) -> list:
        cells = [f.cell(*root)]
        for interval in intervals:
            cells.append(f.by_lattice[tuple(f.end(cells[-1], interval, 1).values())])
        return cells

    chord = lambda cells, at: [act("press", note=c["label"], sing=True, at=at) for c in cells]
    after = lambda ms: f"end+{ms}" if ms else "end"
    triads = [
        beat(w.say("triads.intro"),
             act("ring", show="thirds"), act("field", show=False), act("arcs-only", show=all_thirds)),
        beat(w.say("triads.every-mode", the_first_root=f.label(*tri["ring_triads"][0]["root"])), act("arc-dim", arcs=all_thirds)),
    ]
    for required_triad in tri["ring_triads"]:
        cells = triad_cells(required_triad["root"], required_triad["thirds"])
        names = [c["name"] for c in cells]
        arcs = [arc_between("thirds", names[0], names[1]), arc_between("thirds", names[1], names[2])]
        # One note after another, each arc appearing with the note it leads to; then the three notes together.
        triads.append(beat(
            None, act("arc-dim", arcs=all_thirds), act("ring-tonic", note=names[0]), act("ring-lit", notes=names),
            act("press", note=cells[0]["label"], sing=True, at=200),
            act("arc-undim", arcs=[arcs[0]], at=650), act("press", note=cells[1]["label"], sing=True, at=650),
            act("arc-undim", arcs=[arcs[1]], at=1100), act("press", note=cells[2]["label"], sing=True, at=1100),
            *chord(cells, 1900),
            caption=w.detail("triads.each-on-circle", {"mode": mode_of[names[0]], "notes": " ".join(c["label"] for c in cells)}), silent=True))
    triads.append(beat(w.say("triads.to-field"), act("ring-tonic", note=None), act("ring-lit", notes=[]), act("arcs-only", show=[]),
                       act("field", show=True, at=300), act("ring", place="field", at=300)))
    triad_arrows, triad_ids = [], {}
    for required_triad in tri["triads"]:
        cells = triad_cells(required_triad["root"], required_triad["thirds"])
        ids = [f"triad-{required_triad['root'][0]}{required_triad['root'][1]}-{i + 1}" for i in range(len(required_triad["thirds"]))]
        triad_arrows += [{"id": arrow_id, "interval": third, "direction": 1, "from": lattice(cells[i])}
                         for i, (arrow_id, third) in enumerate(zip(ids, required_triad["thirds"]))]
        triad_ids[cells[0]["label"]] = (ids, cells)
        triads.append(beat(
            None, act("only", show=ids), act("tonic", note=cells[0]["label"]), *chord(cells, 500),
            caption=w.detail("triads.each-on-field", {"mode": mode_of[cells[0]["name"]], "notes": " ".join(c["label"] for c in cells)}), silent=True))
    stacks = {}
    for wanted in tri["stacks"]:
        note, members = f.cell(*wanted["route"][0]), []
        for index, third in enumerate(wanted["thirds"]):
            members.append({"id": f"{wanted['id']}-{index + 1}", "interval": third, "direction": 1, "from": lattice(note)})
            note = f.by_lattice[tuple(f.end(note, third, 1).values())]
        stacks[wanted["id"]] = {"members": members, "route": [lattice(f.cell(*stop)) for stop in wanted["route"]]}
    major, minor = tri["stacks"]
    stop_cells = lambda stack, n: triad_cells(stack["route"][n], stack["thirds"])
    move = lambda stack, n, at: [act("stack", id=stack["id"], stop=n, at=at), act("tonic", note=f.label(*stack["route"][n]), at=at)]
    mode_at = lambda stack, n: mode_of[stack["route"][n][0]]
    ti_ids, ti_cells = triad_ids[f.label("Ti", -1)]
    for stack, key in ((major, "major"), (minor, "minor")):
        assert stack["route"][3] == stack["route"][1] and stack["route"][4] == stack["route"][0]
        first, second = stack["thirds"]
        triads += [
            beat(w.say(f"triads.{key}-stack", the_mode=mode_at(stack, 0), the_two_thirds=[first, second]),
                 act("only", show=[]), *move(stack, 0, 0), *chord(stop_cells(stack, 0), "end")),
            beat(w.say(f"triads.{key}-slide-one", the_note=stack["route"][1][0], the_mode=mode_at(stack, 1)),
                 *move(stack, 1, "end"), *chord(stop_cells(stack, 1), after(1100))),
            beat(w.say(f"triads.{key}-slide-two", the_note=stack["route"][2][0], the_mode=mode_at(stack, 2)),
                 *move(stack, 2, "end"), *chord(stop_cells(stack, 2), after(1100))),
            beat(w.say(f"triads.{key}-triad", the_first_third=first, the_name_of_the_triad=f"{key} triad"),
                 act("flash", id=stack["id"], member=0, at=1500)),
            beat(w.say(f"triads.{key}-modes", the_three_modes=[mode_at(stack, n) for n in (2, 1, 0)], the_name_of_the_modes=f"{key} modes"),
                 *move(stack, 3, "end"), *move(stack, 4, after(1700))),
        ]
    triads += [
        beat(w.say("triads.ti", the_mode=mode_of["Ti"], the_notes=", ".join(c["name"] for c in ti_cells), the_two_thirds=sorted(set(a["interval"] for a in triad_arrows if a["id"] in ti_ids))),
             act("stack", id=None), act("only", show=ti_ids), act("tonic", note=ti_cells[0]["label"]), *chord(ti_cells, "end")),
        beat(w.say("triads.engine", the_notes=", ".join(c["name"] for c in ti_cells))),
    ]

    # ---- 6. Chord names -------------------------------------------------------
    nam = json.loads(CONTRACTS.read_text(encoding="utf-8"))["animatics"]["chord_names"]
    lengths = unique_lengths(kernel)
    assert lengths["Do"] == lengths["Fa"] and lengths["La"] == lengths["Re"], lengths

    def on_ring(name: str, count: int, at=0) -> list:
        """A stack of thirds on a note, on the Circle of Thirds: its notes lit, its arcs undimmed, the note marked."""
        index = [n["name"] for n in thirds["notes"]].index(name)
        arcs = [f"thirds-{(index + k) % 7 + 1}" for k in range(count)]
        return [act("arc-dim", arcs=all_thirds, at=at), act("arc-undim", arcs=arcs, at=at), act("ring-tonic", note=name, at=at),
                act("ring-lit", notes=stack_notes(kernel, name, count), at=at)]

    ring_chords = [part for part in nam["sung_plan"] if part["kind"] == "ring_chord"]
    ring_cells = lambda part: triad_cells(part["root"], thirds_from(kernel, part["root"][0], part["count"]))
    said = lambda name: ", ".join(stack_notes(kernel, name, lengths[name]))
    lengths_line = " · ".join(f'{u["root"]} <span class="step">{lengths[u["root"]]}</span>' for u in nam["unique"])
    chords_beats = [
        beat(w.say("names.chords", the_word="tertian"), act("ring", show="thirds"), act("field", show=False), act("arcs-only", show=all_thirds)),
        beat(w.say("names.on-circle", the_two_notes=["Ti", "Fa"], the_name_of_the_circle="Diatonic Circle of Thirds"), act("ring-lit", notes=["Ti", "Fa"])),
    ]
    for part, key in zip(ring_chords, ("names.unique-ti", "names.unique-so")):
        name = part["root"][0]
        assert part["count"] == lengths[name], (name, lengths)
        chords_beats.append(beat(w.say(key, how_many_thirds=count_word(lengths[name]) + " thirds", the_notes=said(name)),
                                 *on_ring(name, lengths[name]), *chord(ring_cells(part), "end")))
    chords_beats += [
        beat(w.say("names.unique-rest", the_counts=[count_word(lengths[n]) for n in ("Mi", "Do", "La")]),
             *on_ring("Mi", lengths["Mi"]), *on_ring("Do", lengths["Do"], "30%"), *on_ring("Fa", lengths["Fa"], "46%"),
             *on_ring("La", lengths["La"], "66%"), *on_ring("Re", lengths["Re"], "84%"),
             act("detail", html=w.detail("names.unique-rest", {"lengths": lengths_line}))),
        beat(w.say("names.degrees"), act("ring-tonic", note=None), act("ring-lit", notes=[]), act("arcs-only", show=[]), act("detail", html=None),
             act("field", show=True, at=300), act("ring", place="field", at=300)),
    ]
    chord_arrows, chord_of = [], {}
    for wanted in nam["chords"]:
        cells = triad_cells(wanted["root"], wanted["thirds"])
        ids = [f"chord-{wanted['name']}-{i + 1}" for i in range(len(wanted["thirds"]))]
        chord_arrows += [{"id": ids[i], "interval": third, "direction": 1, "from": lattice(cells[i])} for i, third in enumerate(wanted["thirds"])]
        span_id = f"chord-{wanted['name']}-span" if wanted.get("span") else None
        if span_id:
            chord_arrows.append({"id": span_id, "interval": wanted["span"], "direction": 1, "from": lattice(cells[0])})
        chord_of[wanted["name"]] = (wanted, cells, ids, span_id)

    def name_line(name: str):
        degrees = " · ".join(f'{cell["name"]} <span class="step">{2 * i + 1}</span>' for i, cell in enumerate(chord_of[name][1]))
        return act("detail", html=w.detail("names.name-line", {"name": f'<span class="chord-name">{name}</span>', "degrees": degrees}))

    def show_chord(name: str, span: bool = False) -> list:
        _, cells, ids, span_id = chord_of[name]
        return [act("only", show=ids + ([span_id] if span and span_id else [])), act("tonic", note=cells[0]["label"])]

    first_chord, first_cells, _, first_span = chord_of[nam["chords"][0]["name"]]
    notes_of = lambda name: ", ".join(c["name"] for c in chord_of[name][1])
    chords_beats += [
        beat(w.say("names.do5-notes", the_mode=mode_of[first_cells[0]["name"]], the_notes=[c["name"] for c in first_cells]),
             *show_chord(first_chord["name"]), *chord(first_cells, "end")),
        beat(w.say("names.do5-sum", the_thirds=first_chord["thirds"], the_interval_they_add_up_to=first_chord["span"]), act("arrows", show=[first_span], at="62%")),
        beat(w.say("names.do5-name", the_name=first_chord["name"]), name_line(first_chord["name"])),
    ]
    for wanted in nam["chords"][1:]:
        name, cells = wanted["name"], chord_of[wanted["name"]][1]
        facts = {"the_name": name}
        if wanted.get("span"):
            facts.update(the_mode=mode_of[cells[0]["name"]], the_interval_they_add_up_to=wanted["span"])
        else:
            facts.update(the_notes=notes_of(name))
        chords_beats.append(beat(w.say(f"names.{name.lower()}", **facts), *show_chord(name, span=True), name_line(name), *chord(cells, "end")))
    so7 = nam["stacks"][0]
    applied_cells = stop_cells(so7, 1)
    outside = [c for c in applied_cells if not c["white"]]
    assert [c["name"] for c in outside] == so7["applied"]["borrows"]
    chords_beats += [
        beat(w.say("names.form", the_form="XxN"), act("detail", html=None)),
        beat(w.say("names.shortest", the_names=[u["name"] for u in nam["unique"]]), act("only", show=[]), act("tonic", note=None)),
        beat(w.say("names.turn"), act("orient", to="landscape"), act("camera", to="landscape")),
        beat(w.say("names.so7-again", the_name=so7["id"], the_thirds=sorted(set(so7["thirds"]))),
             act("stack", id=so7["id"], stop=0), *chord(stop_cells(so7, 0), "end")),
        beat(w.say("names.re-so7", the_name=so7["applied"]["name"], the_notes_it_reaches=[c["name"] for c in applied_cells[1:]]),
             act("stack", id=so7["id"], stop=1, at="12%"), *chord(applied_cells, "end")),
        beat(w.say("names.five-of-five", the_name=so7["applied"]["name"]), act("tonic", note=f.label("Do", -1))),
        beat(w.say("names.borrowed", the_name=so7["applied"]["name"], the_borrowed_note=outside[0]["name"], the_collection="Parallel Major Notes"),
             act("lit", notes=[c["label"] for c in outside])),
    ]

    # ---- 7. The tonnetz -------------------------------------------------------
    ton = json.loads(CONTRACTS.read_text(encoding="utf-8"))["animatics"]["the_tonnetz"]["tonnetz"]
    white_triads, minor_triads, major_triads = (c["order"] for c in ton["collections"])
    # A triad's name appears as the narration comes to it: the first at `first` per cent of the way, the others spread up to `last`.
    spread = lambda names, first, last: [act("triads", show=[name], at=f"{round(first + (last - first) * i / (len(names) - 1))}%") for i, name in enumerate(names)]
    listed = lambda names: ", ".join(names[:-1]) + " and " + names[-1]
    tonnetz_beats = [
        beat(w.say("tonnetz.sideways", the_note_at_the_centre=re0)),
        beat(w.say("tonnetz.widen", the_note_at_the_centre=re0), act("orient", to="wide"), act("camera", to="tonnetz")),
        beat(w.say("tonnetz.even", the_note_kept=re0, the_two_sets=["Re[Even]", "Re[Odd]"]), act("ghost", on=True, at="15%")),
        beat(w.say("tonnetz.edges", the_three_edges=ton["edges"], the_word="tonnetz"), act("edges", show=True, at="20%")),
        beat(w.say("tonnetz.triangles")),
        beat(w.say("tonnetz.white", the_first_triad=white_triads[0], the_collection=ton["collections"][0]["name"], the_triads=listed(white_triads)),
             act("triads", show=[white_triads[0]], at="8%"), *spread(white_triads[1:], 58, 94)),
        beat(w.say("tonnetz.minor", the_first_triad=minor_triads[0], the_collection=ton["collections"][1]["name"], the_other_triads=listed(minor_triads[1:])),
             act("triads", show=[minor_triads[0]], at="34%"), *spread(minor_triads[1:], 66, 95)),
        beat(w.say("tonnetz.major", the_collection=ton["collections"][2]["name"], the_triads=listed(major_triads)), *spread(major_triads, 40, 94)),
        beat(w.say("tonnetz.sides", the_collections=[c["name"] for c in ton["collections"]])),
    ]

    scenes = {
        "order": list(ORDER),
        "animatics": {
            "meet_the_jammer": {
                "title": w.title("lesson.meet"),
                "start": {"orientation": "landscape", "camera": "landscape"},
                "arrows": [], "collections": {}, "beats": meet,
            },
            "diatonic_do_mode": {
                "title": w.title("lesson.do"),
                "start": {"orientation": "portrait", "camera": "walk"},
                "arrows": arrows, "collections": collections, "beats": walk,
            },
            "the_seven_modes": {
                "title": w.title("lesson.modes"),
                "start": {"orientation": "portrait", "camera": "walk"},
                "arrows": [dict(a) for a in arrows] + fans + [octave_arrow], "collections": {}, "marks": marks, "beats": seven,
            },
            "two_circles": {
                "title": w.title("lesson.circles"),
                "start": {"orientation": "portrait", "camera": "walk"},
                "arrows": [dict(a) for a in arrows if a["id"] in second_ids], "collections": {}, "ring": {"home": home}, "beats": two,
            },
            "the_triads": {
                "title": w.title("lesson.triads"),
                "start": {"orientation": "portrait", "camera": "walk"},
                "arrows": triad_arrows, "collections": {}, "stacks": stacks,
                "ring": {"home": {name: lattice(f.cell(name, octave)) for name, octave in tri["ring"]["home"]}}, "beats": triads,
            },
            "chord_names": {
                "title": w.title("lesson.names"),
                "start": {"orientation": "portrait", "camera": "walk"},
                "arrows": chord_arrows, "collections": {},
                "stacks": {so7["id"]: {
                    "members": [{"id": f"{so7['id']}-{i + 1}", "interval": third, "direction": 1, "from": lattice(c)}
                                for i, (third, c) in enumerate(zip(so7["thirds"], stop_cells(so7, 0)))],
                    "route": [lattice(f.cell(*stop)) for stop in so7["route"]]}},
                "ring": {"home": {name: lattice(f.cell(name, octave)) for name, octave in nam["ring"]["home"]}}, "beats": chords_beats,
            },
            "the_tonnetz": {
                "title": w.title("lesson.tonnetz"),
                "start": {"orientation": "landscape", "camera": "landscape"},
                "arrows": [], "collections": {}, "beats": tonnetz_beats,
            },
        },
    }
    if WORD_LIST not in w.entries:
        raise TextError(f"{LESSON_TEXT.name}: no entry is named [{WORD_LIST}]")
    w.used.add(WORD_LIST)
    w.all_used()
    for animatic_id, animatic in scenes["animatics"].items():
        for index, item in enumerate(animatic["beats"]):
            item["id"] = f"{animatic_id}-{index + 1:02d}"
    return scenes


# ---------------------------------------------------------------------------
# The words. lesson-text.txt holds every caption, every spoken sentence that
# is not made from its caption, every line shown under a caption, and every
# lesson title. The build fills in nothing: a caption states its facts in
# words, and the build checks each fact against the Kernel's.
# ---------------------------------------------------------------------------
LESSON_TEXT = HERE / "lesson-text.txt"
TEXT_FIELDS = ("caption", "spoken", "detail", "title", "cents", "millimetres", "arrow")
# Under this name every line is a word and the way the voice says it.
WORD_LIST = "pronunciations"
SUBSCRIPT = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


class TextError(SystemExit):
    """lesson-text.txt cannot be used as it is; the message says where and why."""


def read_lesson_text(path: pathlib.Path = None, lines: list = None) -> dict:
    """The entries of lesson-text.txt by name. A line that starts with # is for people and is ignored."""
    path = LESSON_TEXT if path is None else path
    names = "|".join(sorted(spoken_names()))
    entries, key = {}, None
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines() if lines is None else lines, start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            key = line[1:-1].strip()
            if key in entries:
                raise TextError(f"{path.name} line {number}: the name [{key}] is written twice")
            entries[key] = {"line": number}
            continue
        field, colon, value = line.partition(":")
        field = field.strip()
        if key == WORD_LIST and colon and field and value.strip():
            if field in entries[key]:
                raise TextError(f"{path.name} line {number}: {field} is listed twice")
            entries[key][field] = value.strip()
            continue
        if key is None or not colon or field not in TEXT_FIELDS:
            raise TextError(f"{path.name} line {number}: a line is a note (#), a name in square brackets, or starts with one of: {', '.join(f + ':' for f in TEXT_FIELDS)}")
        if field in entries[key]:
            raise TextError(f"{path.name} line {number}: [{key}] has two {field}: lines")
        # Owner rule of 2026-11-26: a lesson never says "too" for "also". A listener cannot tell "too" from "two".
        if field in ("caption", "spoken") and re.search(r"\btoo\b", value, flags=re.IGNORECASE):
            raise TextError(f"{path.name} line {number}: [{key}] says “too”; write “also”, because a listener hears “too” and “two” as one word")
        # A note name typed with a plain octave number (Do0, Fa-1) is shown with its subscript; captions use the typographic apostrophe.
        # The phone's octaves run from -3 to 3; a larger number after a solfa name is a chord name's numeral (Do5, So7).
        value = re.sub(rf"\b({names})(-?)([0-3])\b", lambda m: m[1] + ("₋" if m[2] else "") + m[3].translate(SUBSCRIPT), value.strip())
        entries[key][field] = value.replace("'", "’") if field == "caption" else value
    return entries


class Words:
    """The words of lesson-text.txt, handed to the beats that show them."""

    def __init__(self, entries: dict):
        self.entries, self.used = entries, set()

    def _entry(self, key: str, field: str) -> dict:
        entry = self.entries.get(key)
        if entry is None or field not in entry:
            raise TextError(f"{LESSON_TEXT.name}: [{key}] needs a {field}: line" if entry else f"{LESSON_TEXT.name}: no entry is named [{key}]")
        self.used.add(key)
        return entry

    def say(self, key: str, **facts) -> dict:
        """A beat's caption and, if the file states one, its spoken sentence. Each fact is taken
        from the Kernel, and the caption must state it."""
        entry = self._entry(key, "caption")
        for meaning, value in facts.items():
            for part in [value] if isinstance(value, str) else value:
                if part not in entry["caption"]:
                    raise TextError(f"{LESSON_TEXT.name} line {entry['line']}, [{key}]: the caption must say “{part}” ({meaning.replace('_', ' ')}: a fact from the Kernel)")
        return {"key": key, "say": entry["caption"], "spoken": entry.get("spoken")}

    def detail(self, key: str, parts: dict) -> str:
        """The line shown under a caption. Text in {braces} stands for a list or a picture the build makes."""
        entry = self._entry(key, "detail")
        asked = set(re.findall(r"\{([^{}]+)\}", entry["detail"]))
        if asked != set(parts):
            raise TextError(f"{LESSON_TEXT.name} line {entry['line']}, [{key}]: the detail: line must hold exactly {', '.join('{' + p + '}' for p in parts)}")
        return re.sub(r"\{([^{}]+)\}", lambda m: parts[m[1]], entry["detail"])

    def title(self, key: str) -> str:
        return self._entry(key, "title")["title"]

    def unit(self, name: str) -> str:
        return self._entry("words.units", name)[name]

    def all_used(self) -> None:
        unused = sorted(set(self.entries) - self.used)
        if unused:
            raise TextError(f"{LESSON_TEXT.name}: [{unused[0]}] (line {self.entries[unused[0]]['line']}) is not the name of a beat")


def act(do: str, **fields) -> dict:
    return {"do": do, **fields}


def beat(sentence, *actions, caption: str = None, silent: bool = False, after: str = None, say_at: int = None) -> dict:
    """One beat: a sentence from lesson-text.txt (or, for a silent beat, a caption made from the Kernel's note names) and its actions.
    `after`: the caption first shows these words (the notes a walk sings) and then the sentence, and the voice says only the
    sentence. `say_at`: the narration starts so many milliseconds into the beat, after the notes are sung."""
    if silent:
        return {"say": "", "caption": caption, "actions": list(actions), "silent": True}
    out = {"key": sentence["key"], "say": sentence["say"] if after is None else f"{after}. {sentence['say']}", "actions": list(actions), "silent": False}
    if sentence["spoken"] or after is not None:
        out["speak"] = sentence["spoken"] or sentence["say"]
    if say_at is not None:
        out["sayAt"] = say_at
    return out


def cued(item: dict, arrows: list, intervals: list) -> dict:
    """A beat whose interval-arrows flash, one after another, each as the narration names its interval. Until the
    recording's word times are measured (narrate_beats.py --cues), each flash is placed by its word's share of the sentence."""
    words = (item.get("speak") or item["say"]).split()
    starts = cue_words(words, intervals)
    item["cues"] = {"arrows": list(arrows), "intervals": list(intervals)}
    item["actions"] += [act("flash-arrow", arrow=arrow, at=f"{round(100 * start / len(words))}%") for arrow, start in zip(arrows, starts)]
    return item


def cue_words(words: list, intervals: list) -> list:
    """The index of the word at which the voice begins to name each interval of the list, in order."""
    starts, w = [], 0
    for interval in intervals:
        said = SPOKEN_INTERVAL[interval]
        while w + 1 < len(words) and not (words[w].lower() == said[0] and words[w + 1].lower().strip(",.") == said[1]):
            w += 1
        if w + 1 >= len(words):
            raise TextError(f"the spoken sentence does not name {interval} where its interval-arrow should flash: {' '.join(words)}")
        starts.append(w)
        w += 2
    return starts


# ---------------------------------------------------------------------------
# The contract check. The page runs the same check before it draws anything.
# ---------------------------------------------------------------------------
def arrow_errors(f: Facts, arrow, where: str) -> list:
    errors = []
    if not isinstance(arrow, dict):
        return [f"{where}: not an interval-arrow"]
    for key in arrow:
        if key not in ARROW_KEYS:
            errors.append(f'{where}: "{key}" is not allowed; an interval-arrow states only its interval, direction and starting note')
    if arrow.get("interval") not in f.kernel["intervals"]:
        errors.append(f"{where}: unknown interval {arrow.get('interval')}")
    if arrow.get("direction") not in (1, -1):
        errors.append(f"{where}: direction must be 1 or -1")
    start = arrow.get("from")
    if not isinstance(start, dict) or set(start) != {"nPer", "nGen"}:
        errors.append(f"{where}: the starting note is a lattice note (nPer, nGen)")
    if errors:
        return errors
    if (start["nPer"], start["nGen"]) not in f.by_lattice:
        errors.append(f"{where}: no note-button at the starting note")
    end = f.end(start, arrow["interval"], arrow["direction"])
    if (end["nPer"], end["nGen"]) not in f.by_lattice:
        errors.append(f"{where}: no note-button at the end note")
    return errors


def replay(animatic: dict):
    """Each beat with the state at its end, and every action with the state it acts in."""
    state = {"orientation": animatic["start"]["orientation"], "shift": False, "names": None, "key": 0, "arrows": [], "dim": [], "tonic": None, "anchored": False,
             "ring": None, "place": "ring", "arcs": [], "arc_dim": [], "stack": None}
    for item in animatic["beats"]:
        ordered = sorted(enumerate(item["actions"]), key=lambda pair: (order_of(pair[1]), pair[0]))
        for _, action in ordered:
            before = dict(state, arrows=list(state["arrows"]), dim=list(state["dim"]), arcs=list(state["arcs"]), arc_dim=list(state["arc_dim"]))
            do = action["do"]
            if do == "orient":
                state["orientation"] = action["to"]
            elif do == "shift":
                state["shift"] = action["on"]
                state["anchored"] = False
            elif do == "names":
                state["names"] = action["key"]
            elif do == "key":
                state["key"] = action["to"]
            elif do == "arrows":
                state["arrows"] = state["arrows"] + [a for a in action["show"] if a not in state["arrows"]]
            elif do == "only":
                state["arrows"], state["dim"] = list(action["show"]), []
            elif do == "dim":
                state["dim"] = list(action["arrows"])
            elif do == "undim":
                state["dim"] = [a for a in state["dim"] if a not in action["arrows"]]
            elif do == "tonic":
                state["tonic"] = action["note"]
            elif do == "ring":
                state["ring"] = action["show"] if "show" in action else state["ring"]
                state["place"] = action.get("place", state["place"])
            elif do == "stack":
                state["stack"] = None if action["id"] is None else (action["id"], action["stop"])
            elif do == "arcs":
                state["arcs"] = state["arcs"] + [a for a in action["show"] if a not in state["arcs"]]
            elif do == "arcs-only":
                state["arcs"], state["arc_dim"] = list(action["show"]), []
            elif do == "arc-dim":
                state["arc_dim"] = list(action["arcs"])
            elif do == "arc-undim":
                state["arc_dim"] = [a for a in state["arc_dim"] if a not in action["arcs"]]
            yield item, action, before, state
        yield item, None, None, state


def thirds_from(kernel: dict, name: str, count: int = 2) -> list:
    """The thirds stacked on a note: the arcs clockwise from its note-class on the Circle of Thirds (two of them make its triad)."""
    circle = kernel["circles"]["thirds"]
    index = [n["name"] for n in circle["notes"]].index(name)
    return [circle["steps"][(index + k) % len(circle["steps"])] for k in range(count)]


def stack_notes(kernel: dict, name: str, count: int) -> list:
    """The note-classes of a stack of thirds on a note: the note and the next `count` notes clockwise on the Circle of Thirds."""
    names = [n["name"] for n in kernel["circles"]["thirds"]["notes"]]
    index = names.index(name)
    return [names[(index + k) % len(names)] for k in range(count + 1)]


def unique_lengths(kernel: dict) -> dict:
    """For each White Note: how many thirds must be stacked on it before no other White Note has the same stack of thirds."""
    names = [n["name"] for n in kernel["circles"]["thirds"]["notes"]]
    return {name: next(count for count in range(1, len(names))
                       if all(thirds_from(kernel, other, count) != thirds_from(kernel, name, count) for other in names if other != name))
            for name in names}


def expected_sung(f: Facts, kernel: dict, required: dict, errors: list, where: str):
    """Every note the contract asks an animatic to sing, in order. For each: its pitch-name if stated; the circle it
    is sung on, if any; the note before it in a walk ("after"); the intervals of its chord ("needs"); the arrow-stack
    stop it sounds with; and how many notes back its chord began ("with")."""
    plan = required.get("sung_plan", [p for p in SUNG_PLAN if p["kind"] in required])
    if not plan:
        return None
    named = lambda pair: f.cells.get((pair[0], pair[1]))
    step = lambda note, interval: f.by_lattice.get(tuple(f.end(note, interval, 1).values()))
    note_of = lambda cell, **more: {"cell": cell, "pitch": None, "ring": None, "after": None, "needs": [], "stack": None, "with": None, **more}
    out = []

    def chord(root: list, intervals: list, ring=None, stack=None) -> None:
        cells = [named(root)]
        for interval in intervals:
            cells.append(step(cells[-1], interval))
        needs = list(zip(cells, cells[1:]))
        out.extend(note_of(cell, ring=ring, needs=needs, stack=stack, **{"with": i}) for i, cell in enumerate(cells))

    for part in plan:
        kind = part["kind"]
        if kind == "sung":
            out.extend(note_of(named((name, octave)), pitch=pitch, after="beat") for name, octave, pitch in required["sung"])
        elif kind in ("modes", "ring_walks"):
            for walk in required[kind]:
                note = named(walk["tonic"])
                out.append(note_of(note, ring=walk.get("ring")))
                for interval in walk["steps"]:
                    after, note = note, step(note, interval)
                    if note is None or not note["white"]:
                        errors.append(f"{where}: {walk.get('mode', 'a walk')} leaves the White Notes")
                        break
                    out.append(note_of(note, ring=walk.get("ring"), after=after))
        elif kind == "ring_triads":
            for triad in required["ring_triads"]:
                # One note after another round the Circle of Thirds, then the three notes together.
                note = named(triad["root"])
                out.append(note_of(note, ring="thirds"))
                for interval in triad["thirds"]:
                    after, note = note, step(note, interval)
                    out.append(note_of(note, ring="thirds", after=after))
                chord(triad["root"], triad["thirds"], ring="thirds")
        elif kind == "triads":
            for triad in required["triads"]:
                chord(triad["root"], triad["thirds"])
        elif kind == "triad":
            triad = next(t for t in required["triads"] if t["root"] == part["root"])
            chord(triad["root"], triad["thirds"])
        elif kind == "chords":
            for named_chord in required["chords"]:
                chord(named_chord["root"], named_chord["thirds"])
        elif kind == "ring_chord":
            chord(part["root"], thirds_from(kernel, part["root"][0], part["count"]), ring="thirds")
        elif kind == "stack":
            stack = next(w for w in required["stacks"] if w["id"] == part["id"])
            for stop in part["stops"]:
                chord(stack["route"][stop], stack["thirds"], stack=(stack["id"], stop))
    return out


def points_as_named(quality: str, root: dict, third: dict, fifth: dict) -> bool:
    """A major triad's triangle points up: its root and third lie in one row, its fifth above them. A minor
    triad's triangle points down: its third and fifth lie in one row, its root below them. (On a screen, up is the smaller y.)"""
    if quality == "major":
        return abs(root["cy"] - third["cy"]) < 1e-6 and fifth["cy"] < root["cy"] - 1e-6
    return abs(third["cy"] - fifth["cy"]) < 1e-6 and root["cy"] > third["cy"] + 1e-6


def order_of(action: dict) -> float:
    at = action.get("at", 0)
    # "end" is the end of the beat's narration; "end+750" is 750 milliseconds after it.
    # "40%" is that share of the way through the narration: after the actions timed in milliseconds from the beat's start.
    if isinstance(at, str):
        return 1e9 + float(at[:-1]) if at.endswith("%") else 1e12 + float(at[3:] or 0)
    return float(at)


def scene_errors(kernel: dict, scenes: dict, contracts: dict) -> list:
    f = Facts(kernel)
    errors = []
    named = lambda pair: f.cells.get((pair[0], pair[1]))
    same = lambda a, b: a["nPer"] == b["nPer"] and a["nGen"] == b["nGen"]
    # The phone: what each screen shows.
    for orientation, required in contracts["phone"].items():
        classes = sorted({c["nGen"] for c in f.shown(orientation)})
        if classes != list(range(required["note_classes"][0], required["note_classes"][1] + 1)):
            errors.append(f"{orientation}: the screen shows note-classes {classes[0]} to {classes[-1]}, {required['note_classes']} required")
        if "lowest" in required:
            lowest, highest = f.extremes(orientation)
            if lowest is not named(required["lowest"]) or highest is not named(required["highest"]):
                errors.append(f"{orientation}: the screen must run from {required['lowest']} to {required['highest']}")
        if "fixture" in required:
            app = json.loads((HERE / required["fixture"]).read_text(encoding="utf-8"))
            if {c["label"] for c in f.shown(orientation)} != set(app["at_start"]):
                errors.append(f"{orientation}: the note-buttons differ from the ones MeloPresto Jammer shows")
            for label, pitch in app["at_start"].items():
                if kernel["keys"][0]["pitch_names"].get(label) != pitch:
                    errors.append(f"{orientation}: {label} must show the pitch-name {pitch} at the start")
            moved = next(k for k in kernel["keys"] if k["change"] == "M7")
            for label, pitch in app["after_key_change_do0_then_ti0"].items():
                if moved["pitch_names"].get(label) != pitch:
                    errors.append(f"{orientation}: {label} must show the pitch-name {pitch} after the app's key change")
    if sorted(scenes["animatics"]) != sorted(contracts["animatics"]) or scenes["order"] != list(ORDER):
        errors.append("the animatics differ from the contract's")
        return errors
    for animatic_id, required in contracts["animatics"].items():
        animatic = scenes["animatics"][animatic_id]
        where = animatic_id
        for key in animatic:
            if key not in ANIMATIC_KEYS:
                errors.append(f'{where}: "{key}" is not allowed')
        before = len(errors)
        for index, arrow in enumerate(animatic["arrows"]):
            errors.extend(arrow_errors(f, arrow, f"{where} arrow {index + 1}"))
        if len(errors) > before:
            continue
        by_id = {a["id"]: a for a in animatic["arrows"]}
        if len(by_id) != len(animatic["arrows"]):
            errors.append(f"{where}: two interval-arrows share an id")
        # Constructions: one interval-arrow for each constituent interval, in order, through every note between.
        claimed = set()
        for construction in required["constructions"]:
            chain = [by_id.get(f"{construction['id']}-{i + 1}") for i in range(len(construction["steps"]))]
            if any(a is None for a in chain):
                errors.append(f"{where} {construction['id']}: {len(construction['steps'])} constituent interval-arrows required")
                continue
            claimed.update(a["id"] for a in chain)
            if not same(chain[0]["from"], named(construction["from"])):
                errors.append(f"{where} {construction['id']}: the construction starts on {construction['from']}")
            for i, (arrow, (interval, direction)) in enumerate(zip(chain, construction["steps"])):
                if arrow["interval"] != interval or arrow["direction"] != direction:
                    errors.append(f"{where} {construction['id']} arrow {i + 1}: must be one {interval}, found {arrow['interval']}")
                if i and not same(arrow["from"], f.end(chain[i - 1]["from"], chain[i - 1]["interval"], chain[i - 1]["direction"])):
                    errors.append(f"{where} {construction['id']} arrow {i + 1}: does not start where arrow {i} ends")
            last = f.end(chain[-1]["from"], chain[-1]["interval"], chain[-1]["direction"])
            if not same(last, named(construction["to"])):
                errors.append(f"{where} {construction['id']}: the construction must end on {construction['to']}")
        # Fans: from one tonic, one interval-arrow to each other note of the mode, each ending on a White Note.
        fan_tonics = []
        for fan in required.get("fans", []):
            tonic, ends = named(fan["tonic"]), set()
            fan_tonics.append(tonic)
            for interval in fan["intervals"]:
                arrow = by_id.get(f"fan-{fan['tonic'][0]}{fan['tonic'][1]}-{interval}")
                if arrow is None:
                    errors.append(f"{where} fan {fan['tonic']}: no interval-arrow for {interval}")
                    continue
                claimed.add(arrow["id"])
                if not same(arrow["from"], tonic):
                    errors.append(f"{where} fan {fan['tonic']} {interval}: must start on the tonic")
                if arrow["interval"] != interval or arrow["direction"] != 1:
                    errors.append(f"{where} fan {fan['tonic']}: must be one {interval} upward, found {arrow['interval']}")
                end = f.end(arrow["from"], arrow["interval"], arrow["direction"])
                if not f.by_lattice[(end["nPer"], end["nGen"])]["white"]:
                    errors.append(f"{where} fan {fan['tonic']} {interval}: must end on a White Note")
                ends.add((end["nPer"], end["nGen"]))
            if len(ends) != len(fan["intervals"]):
                errors.append(f"{where} fan {fan['tonic']}: two arrows end on one note")
        if "traversal" in required:
            # The goal of the traversal: from the first tonic, each tonic is one interval above the tonic before.
            wanted = required["traversal"]
            if len(fan_tonics) != wanted["count"] or fan_tonics[0] is not named(wanted["from"]):
                errors.append(f"{where}: the traversal must start on {wanted['from']} and have {wanted['count']} tonics")
            for before_tonic, tonic in zip(fan_tonics, fan_tonics[1:]):
                if not same(tonic, f.end(before_tonic, wanted["interval"], 1)):
                    errors.append(f"{where}: {tonic['label']} is not one {wanted['interval']} above {before_tonic['label']}")
            majors = [sum(1 for i in fan["intervals"] if i[0] == "M") for fan in required["fans"]]
            if majors != list(range(len(majors) - 1, -1, -1)):
                errors.append(f"{where}: along the traversal each mode must have one major interval fewer")
        for single in required.get("arrows", []):
            arrow = by_id.get(single["id"])
            if arrow is None:
                errors.append(f"{where}: no interval-arrow {single['id']}")
                continue
            claimed.add(arrow["id"])
            if arrow["interval"] != single["interval"] or arrow["direction"] != single["direction"] or not same(arrow["from"], named(single["from"])):
                errors.append(f"{where} {single['id']}: must be one {single['interval']} from {single['from']}")
        # Triads: from a root, one interval-arrow for each of its two thirds, the second starting where the first ends.
        for triad in required.get("triads", []):
            here = f"{where} triad {triad['root']}"
            if thirds_from(kernel, triad["root"][0], len(triad["thirds"])) != triad["thirds"]:
                errors.append(f"{here}: the Circle of Thirds gives {' and '.join(thirds_from(kernel, triad['root'][0]))}")
            start = named(triad["root"])
            for i, interval in enumerate(triad["thirds"]):
                arrow = by_id.get(f"triad-{triad['root'][0]}{triad['root'][1]}-{i + 1}")
                if arrow is None:
                    errors.append(f"{here}: {len(triad['thirds'])} constituent interval-arrows required")
                    continue
                claimed.add(arrow["id"])
                if arrow["interval"] != interval or arrow["direction"] != 1:
                    errors.append(f"{here} arrow {i + 1}: must be one {interval}, found {arrow['interval']}")
                if not same(arrow["from"], start):
                    errors.append(f"{here} arrow {i + 1}: does not start where the arrow before ends")
                start = f.end(arrow["from"], arrow["interval"], arrow["direction"])
        # Named chords: from the shape root, one interval-arrow for each third of its stack, cut after the name's
        # numeral; and, where the contract asks for it, one interval-arrow for the one interval that the thirds add up to.
        for chord in required.get("chords", []):
            here, numeral = f"{where} chord {chord['name']}", 2 * len(chord["thirds"]) + 1
            own = thirds_from(kernel, chord["root"][0], len(chord["thirds"]))
            if own != chord["thirds"]:
                errors.append(f"{here}: the Circle of Thirds gives {', '.join(own)}")
            if chord["name"] != f"{chord['root'][0]}{numeral}":
                errors.append(f"{here}: a stack of {len(chord['thirds'])} thirds on {chord['root'][0]} is named {chord['root'][0]}{numeral}")
            start = named(chord["root"])
            for i, interval in enumerate(chord["thirds"]):
                arrow = by_id.get(f"chord-{chord['name']}-{i + 1}")
                if arrow is None:
                    errors.append(f"{here}: {len(chord['thirds'])} constituent interval-arrows required")
                    continue
                claimed.add(arrow["id"])
                if arrow["interval"] != interval or arrow["direction"] != 1:
                    errors.append(f"{here} arrow {i + 1}: must be one {interval}, found {arrow['interval']}")
                if not same(arrow["from"], start):
                    errors.append(f"{here} arrow {i + 1}: does not start where the arrow before ends")
                start = f.end(arrow["from"], arrow["interval"], arrow["direction"])
            if chord.get("span"):
                arrow = by_id.get(f"chord-{chord['name']}-span")
                total = {k: sum(kernel["intervals"][t][k] for t in chord["thirds"]) for k in ("nPer", "nGen")}
                if arrow is None:
                    errors.append(f"{here}: no interval-arrow for the {chord['span']} that its thirds add up to")
                    continue
                claimed.add(arrow["id"])
                if arrow["interval"] != chord["span"] or arrow["direction"] != 1 or not same(arrow["from"], named(chord["root"])):
                    errors.append(f"{here}: its span must be one {chord['span']} from {chord['root']}, found {arrow['interval']}")
                if kernel["intervals"].get(chord["span"]) != total or int(chord["span"][1:]) != numeral:
                    errors.append(f"{here}: its thirds do not add up to one {chord['span']}")
        # The shortest stack of thirds that belongs to one mode alone, for each White Note.
        if "unique" in required:
            lengths = unique_lengths(kernel)
            for wanted in required["unique"]:
                held = stack_notes(kernel, wanted["root"], lengths[wanted["root"]])
                if lengths[wanted["root"]] != wanted["thirds"] or wanted["name"] != f"{wanted['root']}{2 * wanted['thirds'] + 1}":
                    errors.append(f"{where}: the shortest stack of thirds that is {wanted['root']}'s alone has {lengths[wanted['root']]} thirds")
                if not {"Ti", "Fa"} <= set(held) or {"Ti", "Fa"} <= set(held[:-1]):
                    errors.append(f"{where}: the stack on {wanted['root']} does not become its own as it comes to hold both Ti and Fa")
            if sorted(w["root"] for w in required["unique"]) != sorted(lengths):
                errors.append(f"{where}: the contract must state the shortest stack for each of the seven White Notes")
        for arrow_id in by_id:
            if arrow_id not in claimed:
                errors.append(f"{where}: interval-arrow {arrow_id} belongs to no construction of the contract")
        # Arrow-stacks: interval-arrows in order, each starting where the one before ends, built once and
        # moved together, as they are, from note to note. At every stop the stack must fit the note's own thirds.
        stacks, wanted_stacks = animatic.get("stacks", {}), required.get("stacks", [])
        if sorted(stacks) != sorted(w["id"] for w in wanted_stacks):
            errors.append(f"{where}: the arrow-stacks differ from the contract's")
        else:
            for wanted in wanted_stacks:
                found, here = stacks[wanted["id"]], f"{where} {wanted['id']}"
                if set(found) != {"members", "route"} or not isinstance(found["members"], list):
                    errors.append(f"{here}: an arrow-stack states only its members and its route")
                    continue
                member_errors = [e for i, member in enumerate(found["members"]) for e in arrow_errors(f, member, f"{here} member {i + 1}")]
                errors.extend(member_errors)
                if member_errors:
                    continue
                if len(found["members"]) != len(wanted["thirds"]):
                    errors.append(f"{here}: {len(wanted['thirds'])} constituent interval-arrows required")
                    continue
                for i, member in enumerate(found["members"]):
                    if member["interval"] != wanted["thirds"][i] or member["direction"] != 1:
                        errors.append(f"{here} member {i + 1}: must be one {wanted['thirds'][i]}, found {member['interval']}")
                    before_member = found["members"][i - 1]
                    if i and not same(member["from"], f.end(before_member["from"], before_member["interval"], 1)):
                        errors.append(f"{here} member {i + 1}: does not start where member {i} ends")
                route = [named(stop) for stop in wanted["route"]]
                if len(found["route"]) != len(route) or any(not same(a, b) for a, b in zip(found["route"], route)):
                    errors.append(f"{here}: the route differs from the contract's")
                elif not same(found["members"][0]["from"], route[0]):
                    errors.append(f"{here}: the first member starts on the first note of the route")
                else:
                    for n, (pair, stop) in enumerate(zip(wanted["route"], route)):
                        # A stop where the contract applies the chord shape to another note: there the stack need not fit the note's
                        # own thirds, and it reaches exactly the notes outside the White Notes that the contract says it borrows.
                        applied = n in wanted.get("applied", {}).get("stops", [])
                        fits = thirds_from(kernel, pair[0], len(wanted["thirds"])) == wanted["thirds"]
                        if fits == applied:
                            errors.append(f"{here}: on {pair} the chord shape is the note's own, not applied to it" if applied else f"{here}: the arrow-stack does not fit on {pair}")
                        note, borrowed = stop, []
                        for member in found["members"]:
                            note = f.by_lattice.get(tuple(f.end(note, member["interval"], 1).values()))
                            if note is None:
                                errors.append(f"{here}: no note-button where a member points from {pair}")
                                break
                            if not note["white"]:
                                if applied:
                                    borrowed.append(note["name"])
                                else:
                                    errors.append(f"{here}: from {pair} a member does not point to a White Note")
                        if applied and borrowed != wanted["applied"]["borrows"]:
                            errors.append(f"{here}: on {pair} the chord borrows {', '.join(borrowed) or 'no note'}, the contract says {', '.join(wanted['applied']['borrows'])}")
        # Marks: a mark is not an interval-arrow; the contract names each one.
        marks, wanted_marks = animatic.get("marks", []), required.get("marks", [])
        if len(marks) != len(wanted_marks) or any(
                m.get("id") != w["id"] or m.get("kind") != w["kind"] or not same(m.get("at", {"nPer": None, "nGen": None}), named(w["at"])) or set(m) != {"id", "kind", "at", "label"}
                for m, w in zip(marks, wanted_marks)):
            errors.append(f"{where}: the marks differ from the contract's")
        # Collections: one interval-arrow, built once, moved as it is from note to note.
        if sorted(animatic["collections"]) != sorted(c["id"] for c in required["collections"]):
            errors.append(f"{where}: the collections differ from the contract's")
        else:
            for wanted in required["collections"]:
                found = animatic["collections"][wanted["id"]]
                if set(found) != {"member", "route"}:
                    errors.append(f"{where} {wanted['id']}: a collection states only its member and its route")
                    continue
                errors.extend(arrow_errors(f, found["member"], f"{where} {wanted['id']}"))
                member = found["member"]
                if member.get("interval") != wanted["interval"] or member.get("direction") != wanted["direction"]:
                    errors.append(f"{where} {wanted['id']}: the member must be one {wanted['interval']}")
                route = [named(stop) for stop in wanted["route"]]
                if len(found["route"]) != len(route) or any(not same(a, b) for a, b in zip(found["route"], route)):
                    errors.append(f"{where} {wanted['id']}: the route differs from the contract's")
                elif not same(member["from"], route[0]):
                    errors.append(f"{where} {wanted['id']}: the member starts on the first note of the route")
                else:
                    for stop in found["route"]:
                        end = f.end(stop, member["interval"], member["direction"])
                        if (end["nPer"], end["nGen"]) not in f.by_lattice:
                            errors.append(f"{where} {wanted['id']}: no note-button where the member points from a stop")
        # Circle diagrams: Re at the top; the steps the contract states; each note stands where the
        # pitch-widths of the arcs before it end; once round the circle is a whole number of P8.
        arc_ids = set()
        for wanted in required.get("circles", []):
            circle = kernel.get("circles", {}).get(wanted["id"])
            if circle is None or circle["steps"] != wanted["steps"] or circle["notes"][0] != {"name": "Re", "cents": 0.0}:
                errors.append(f"{where}: the Circle of {wanted['id']} differs from the contract's")
                continue
            width = 0.0
            for index, interval in enumerate(circle["steps"]):
                if abs(circle["notes"][index]["cents"] - width) > 1e-6:
                    errors.append(f"{where}: on the Circle of {wanted['id']}, {circle['notes'][index]['name']} does not stand where the arcs before it end")
                width += kernel["cents"][interval]
                arc_ids.add(f"{wanted['id']}-{index + 1}")
            if abs(width - circle["total_cents"]) > 1e-6 or abs(width - wanted["octaves"] * kernel["cents"]["P8"]) > 1e-6:
                errors.append(f"{where}: the Circle of {wanted['id']} must close after {wanted['octaves']} P8")
        if "ring" in required or "ring" in animatic:
            found, wanted_home = animatic.get("ring", {}), required.get("ring", {}).get("home", [])
            home = found.get("home", {}) if isinstance(found, dict) else {}
            if (not isinstance(found, dict) or set(found) != {"home"} or len(home) != len(wanted_home) or len({pair[0] for pair in wanted_home}) != 7
                    or any(pair[0] not in home or not same(home[pair[0]], named(pair)) for pair in wanted_home)):
                errors.append(f"{where}: the note-buttons of the circle's notes differ from the contract's")
        # The tonnetz: the three diatonic collections the contract states, each with the Kernel's names of its six
        # major and minor triads; every triangle is a root, the note one third above it and the note one M5 above it,
        # on Re[Even] note-buttons of the wider button-field; a major triad's triangle points up, a minor triad's down.
        # The triads are shown in the contract's order.
        if "tonnetz" in required:
            wanted, found = required["tonnetz"], kernel["tonnetz"]
            vectors, by_label = kernel["intervals"], {c["label"]: c for c in kernel["cells"]}
            if found["note_classes"] != wanted["note_classes"] or found["rows"] != wanted["rows"]:
                errors.append(f"{where}: the wider button-field differs from the contract's")
            if len(found["collections"]) != len(wanted["collections"]) or any(
                    have["name"] != want["name"] or have["note_classes"] != want["note_classes"] or sorted(have["triads"]) != sorted(want["order"])
                    for have, want in zip(found["collections"], wanted["collections"])):
                errors.append(f"{where}: the Kernel's triads of the three collections differ from the contract's")
            for triangle in found["triangles"]:
                root, third, fifth = (by_label.get(label) for label in triangle["nodes"])
                ok = (None not in (root, third, fifth) and all(c["wide"] and c["even"] for c in (root, third, fifth))
                      and same(third, f.end(root, triangle["third"], 1)) and same(fifth, f.end(root, "M5", 1))
                      and (triangle["quality"] == "major") == (triangle["third"] == "M3") and points_as_named(triangle["quality"], root, third, fifth))
                if not ok:
                    errors.append(f"{where}: the triangle of {triangle['name']} on {', '.join(triangle['nodes'])} is not that triad's")
            for edge in found["edges"]:
                a, b = by_label.get(edge["from"]), by_label.get(edge["to"])
                if edge["interval"] not in wanted["edges"] or a is None or b is None or not (a["even"] and b["even"]) or not same(b, f.end(a, edge["interval"], 1)):
                    errors.append(f"{where}: the edge from {edge['from']} to {edge['to']} is not one {edge['interval']} between Re[Even] note-buttons")
            shown_order = [name for item in animatic["beats"] for action in sorted(item["actions"], key=order_of) if action["do"] == "triads" for name in action["show"]]
            if shown_order != [name for collection in wanted["collections"] for name in collection["order"]]:
                errors.append(f"{where}: the triads must be shown in the contract's order, starting with {wanted['collections'][0]['order'][0]}; found {', '.join(shown_order)}")
            known = {t["name"] for t in found["triangles"]}
            for item in animatic["beats"]:
                for action in item["actions"]:
                    if action["do"] in ("triads", "triad-lit") and not set(action["show"]) <= known:
                        errors.append(f"{where} {item['id']}: unknown triad {', '.join(sorted(set(action['show']) - known))}")
                    if action["do"] in ("ghost", "edges", "triads", "triad-lit") and "wide" not in [a["to"] for b in animatic["beats"][:animatic["beats"].index(item) + 1] for a in b["actions"] if a["do"] == "orient"]:
                        errors.append(f"{where} {item['id']}: the tonnetz is drawn on the wider button-field")
        # The beats: orientations, key changes, sung notes, and an interval-arrow for each sung note after the first.
        orientations = [animatic["start"]["orientation"]]
        sung, changes, pending = [], [], None
        for item, action, before_state, state in replay(animatic):
            if action is None:
                continue
            do = action["do"]
            if do == "orient" and action["to"] != orientations[-1]:
                orientations.append(action["to"])
            if do in ("shift", "tap", "names", "key") and before_state["orientation"] != required.get("key_changes_in", before_state["orientation"]):
                errors.append(f"{where} {item['id']}: the key change must be shown with the phone held {required['key_changes_in']}")
            if do == "tap":
                if not before_state["shift"]:
                    errors.append(f"{where} {item['id']}: a tap for a key change needs SHIFT held")
                cell = next(c for c in kernel["cells"] if c["label"] == action["note"])
                if pending is None:
                    pending = {"anchor": cell, "target": None}
                else:
                    pending["target"] = cell
            if do == "key":
                if pending is None or pending["target"] is None:
                    errors.append(f"{where} {item['id']}: a key change needs a tap on the anchor and a tap on a target")
                else:
                    changes.append((pending, action["to"]))
                pending = None
            if do == "press" and action.get("sing"):
                if before_state["shift"]:
                    errors.append(f"{where} {item['id']}: no note sounds while SHIFT is held")
                sung.append((item, action, before_state))
        if orientations != required["orientations"]:
            errors.append(f"{where}: the phone is held {orientations}, {required['orientations']} required")
        if len(changes) != len(required["key_changes"]):
            errors.append(f"{where}: {len(required['key_changes'])} key changes required, {len(changes)} shown")
        else:
            moved = {"nPer": 0, "nGen": 0}
            for (taps, to_key), wanted in zip(changes, required["key_changes"]):
                if taps["anchor"] is not named(wanted["anchor"]) or taps["target"] is not named(wanted["target"]):
                    errors.append(f"{where}: a key change must tap {wanted['anchor']} and then {wanted['target']}")
                    continue
                vector = kernel["intervals"][wanted["interval"]]
                delta = {k: taps["target"][k] - taps["anchor"][k] for k in ("nPer", "nGen")}
                if delta != {k: wanted["direction"] * vector[k] for k in ("nPer", "nGen")}:
                    errors.append(f"{where}: from {wanted['anchor']} to {wanted['target']} is not one {wanted['interval']}")
                moved = {k: moved[k] + delta[k] for k in ("nPer", "nGen")}
                key = kernel["keys"][to_key]
                if key["displacement"] != moved:
                    errors.append(f"{where}: after the key change the page uses the wrong key")
                elif key["pitch_names"][f.label("Do", 0)] != wanted["do0_sounds"]:
                    errors.append(f"{where}: after the key change Do0 must sound {wanted['do0_sounds']}")
        # What must be sung, in the order of the contract's plan.
        expected = expected_sung(f, kernel, required, errors, where)
        if expected is not None:
            if len(sung) != len(expected):
                errors.append(f"{where}: {len(expected)} sung notes required, {len(sung)} found")
            else:
                previous, shown = None, {a["id"]: a for a in animatic["arrows"]}
                for index, ((item, action, state), want) in enumerate(zip(sung, expected)):
                    cell, ring = want["cell"], want["ring"]
                    on_ring = state["ring"] if state["ring"] is not None and state["place"] == "ring" else None
                    arrow_shown = lambda start, end: any(
                        a_id in shown and a_id not in state["dim"] and same(shown[a_id]["from"], start)
                        and same(f.end(start, shown[a_id]["interval"], shown[a_id]["direction"]), end) for a_id in state["arrows"])

                    def arc_shown(start, end) -> bool:
                        circle = kernel["circles"][ring]
                        circle_names = [n["name"] for n in circle["notes"]]
                        at = circle_names.index(start["name"])
                        arc = f"{ring}-{at + 1}"
                        return (circle_names[(at + 1) % len(circle_names)] == end["name"] and arc in state["arcs"] and arc not in state["arc_dim"]
                                and same(f.end(start, circle["steps"][at], 1), end))

                    if action["note"] != cell["label"]:
                        errors.append(f"{where} {item['id']}: {cell['label']} must be sung, found {action['note']}")
                    elif want["pitch"] is not None and kernel["keys"][state["key"]]["pitch_names"][cell["label"]] != want["pitch"]:
                        errors.append(f"{where} {item['id']}: {cell['label']} must sound {want['pitch']}")
                    if on_ring != ring:
                        errors.append(f"{where} {item['id']}: {cell['label']} must be sung {'on the Circle of ' + ring if ring else 'on the button-field'}")
                        previous = (item, cell)
                        continue
                    # A note of a walk: what shows the interval from the note before is on screen, undimmed, when the note sounds.
                    before_note = want["after"]
                    if before_note == "beat":
                        before_note = previous[1] if required["constructions"] and previous is not None and previous[0] is item else None
                    if before_note is not None and not (arc_shown(before_note, cell) if ring else arrow_shown(before_note, cell)):
                        errors.append(f"{where} {item['id']}: no {'arc' if ring else 'interval-arrow'} from the note before appears with {cell['label']}")
                    # A note of a chord: every interval of the chord is on screen, and the chord's notes sound together.
                    for start, end in want["needs"]:
                        on_stack = want["stack"] is not None and state["stack"] == want["stack"]
                        if not (on_stack or (arc_shown(start, end) if ring else arrow_shown(start, end))):
                            errors.append(f"{where} {item['id']}: the {'arc' if ring else 'interval-arrow'} from {start['label']} is not on screen when the chord sounds")
                    if want["stack"] is not None and state["stack"] != want["stack"]:
                        errors.append(f"{where} {item['id']}: {cell['label']} must sound with the arrow-stack {want['stack'][0]} at stop {want['stack'][1]}")
                    if want["with"] is not None:
                        first_item, first_action, _ = sung[index - want["with"]]
                        if first_item is not item or first_action.get("at", 0) != action.get("at", 0):
                            errors.append(f"{where} {item['id']}: the notes of the chord must sound together")
                    previous = (item, cell)
        names = required.get("names", [])
        for name in [names] if isinstance(names, str) else names:
            if not any(name in item["say"] for item in animatic["beats"]):
                errors.append(f"{where}: no caption names {name}")
        for item in animatic["beats"]:
            for action in item["actions"]:
                if action["do"] in ("arrows", "only"):
                    for arrow_id in action["show"]:
                        if arrow_id not in by_id:
                            errors.append(f"{where} {item['id']}: unknown interval-arrow {arrow_id}")
                if action["do"] in ("stack", "flash") and action["id"] is not None:
                    found_stack = animatic.get("stacks", {}).get(action["id"])
                    if found_stack is None or (action["do"] == "stack" and not 0 <= action["stop"] < len(found_stack["route"])) or (
                            action["do"] == "flash" and not 0 <= action["member"] < len(found_stack["members"])):
                        errors.append(f"{where} {item['id']}: unknown stop or member of the arrow-stack {action['id']}")
                if action["do"] == "ring" and action.get("show") is not None and action["show"] not in [c["id"] for c in required.get("circles", [])]:
                    errors.append(f"{where} {item['id']}: unknown circle {action['show']}")
                if action["do"] in ("arcs", "arcs-only"):
                    for arc_id in action["show"]:
                        if arc_id not in arc_ids:
                            errors.append(f"{where} {item['id']}: unknown arc {arc_id}")
                if action["do"] == "flash-arrow" and action["arrow"] not in [a["id"] for a in animatic["arrows"]]:
                    errors.append(f"{where} {item['id']}: unknown interval-arrow {action['arrow']}")
                if action["do"] == "trace" and action["collection"] is not None:
                    found = animatic["collections"].get(action["collection"])
                    if found is None or not 0 <= action["stop"] < len(found["route"]):
                        errors.append(f"{where} {item['id']}: unknown stop of {action['collection']}")
    return errors


# ---------------------------------------------------------------------------
# Sound: MeloSinger's sung notes, and the narration recordings.
# ---------------------------------------------------------------------------
def sung_notes(kernel: dict, scenes: dict) -> dict:
    """Every (note, key) the animatics sing, with the frequency the Kernel gives."""
    cells = {c["label"]: c for c in kernel["cells"]}
    notes = {}
    for animatic in scenes["animatics"].values():
        for item, action, before, _ in replay(animatic):
            if action and action["do"] == "press" and action.get("sing"):
                voice_id = f"{action['note']}@{before['key']}"
                notes[voice_id] = {
                    "label": action["note"], "key": before["key"], "nGen": cells[action["note"]]["nGen"],
                    "hz": kernel["keys"][before["key"]]["hertz"][action["note"]],
                }
    return notes


def run(command: list, **kwargs) -> subprocess.CompletedProcess:
    proc = subprocess.run(command, capture_output=True, **kwargs)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode() if isinstance(proc.stderr, bytes) else proc.stderr)
        sys.exit(f"failed: {' '.join(str(part) for part in command[:4])} …")
    return proc


def data_uri(mp3: pathlib.Path) -> str:
    return "data:audio/mpeg;base64," + base64.b64encode(mp3.read_bytes()).decode("ascii")


def to_mp3(source: pathlib.Path, target: pathlib.Path, bitrate: str) -> None:
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(source), "-ac", "1", "-codec:a", "libmp3lame", "-b:a", bitrate, str(target)])


def seconds_of(path: pathlib.Path) -> float:
    proc = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(proc.stdout.decode().strip())


def render_voice(notes: dict, work: pathlib.Path, verify: bool) -> dict:
    """Sing every note with MeloSinger's core; return the encoded clips by voice id."""
    listing = [
        {"file": f"note{index:02d}", "hz": note["hz"], "nGen": note["nGen"], "seconds": SUNG_MS / 1000.0}
        for index, note in enumerate(notes.values())
    ]
    run(["cargo", "run", "-q", "--release", "--manifest-path", str(VOICE_TOOL), "--", str(work)],
        input=json.dumps(listing).encode("utf-8"))
    clips = {}
    for item, (voice_id, note) in zip(listing, notes.items()):
        wav, mp3 = work / f"{item['file']}.wav", work / f"{item['file']}.mp3"
        to_mp3(wav, mp3, "64k")
        if verify:
            check_pitch(mp3, note, voice_id)
        clips[voice_id] = {"hz": note["hz"], "label": note["label"], "key": note["key"], "audio": data_uri(mp3)}
    return clips


def check_pitch(mp3: pathlib.Path, note: dict, voice_id: str) -> None:
    """The encoded clip, as the page will play it, sounds the frequency the Kernel gives."""
    try:
        import parselmouth
    except ImportError:
        sys.exit("--verify needs the project's Python environment (Praat through parselmouth) to measure the sung pitch")
    decoded = mp3.with_suffix(".check.wav")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), str(decoded)])
    pitch = parselmouth.Sound(str(decoded)).to_pitch(pitch_floor=max(40.0, note["hz"] / 2.2), pitch_ceiling=note["hz"] * 2.2)
    values = pitch.selected_array["frequency"]
    voiced = sorted(v for v in values if v > 0)
    if len(voiced) < 5:
        sys.exit(f"sung note {voice_id}: no pitch found")
    median = voiced[len(voiced) // 2]
    cents = 1200.0 * math.log2(median / note["hz"])
    print(f"  sung {voice_id}: asked {note['hz']:.2f} Hz, measured {median:.2f} Hz ({cents:+.2f} cents)")
    if abs(cents) > PITCH_TOLERANCE_CENTS:
        sys.exit(f"sung note {voice_id}: {cents:+.1f} cents from the Kernel's frequency")


SUBSCRIPTS = {"₀": "zero", "₁": "one", "₂": "two", "₃": "three", "₄": "four", "₅": "five"}
INTERVAL_WORDS = {"2": "second", "3": "third", "4": "fourth", "5": "fifth", "6": "sixth", "7": "seventh"}
PRONUNCIATIONS = ROOT / "sdk" / "notation" / "note-labels" / "pronunciations" / "melo-canonical-solfa.json"
# How a voice is told to say each note-class name. Written as a note name, "Do" is read as "due"
# and "Ti" as "tie" (measured with the owner's cloned voice, 2026-11-25). The owner's rule: Do as
# Doh, Re as Ray, Mi as Mee, Fa as Fah, So as Soh, La as Lah, Ti as Tee. Those are the sung forms
# of the canonical pronunciation pack, which also holds the other 28 names and which MeloSinger sings.
OWNER_RULE = {"Do": "Doh", "Re": "Ray", "Mi": "Mee", "Fa": "Fah", "So": "Soh", "La": "Lah", "Ti": "Tee"}


def spoken_names() -> dict:
    """Each of the 35 note-class names as a voice is told to say it: the sung form of the
    canonical pronunciation pack. The build stops if the pack and the owner's rule disagree."""
    entries = json.loads(PRONUNCIATIONS.read_text(encoding="utf-8"))["entries"]
    spoken = {name: entry["sung_form"].capitalize() for name, entry in entries.items()}
    for name, word in OWNER_RULE.items():
        if spoken.get(name) != word:
            sys.exit(f"the pronunciation pack gives {name} as {spoken.get(name)}, the owner's rule as {word}")
    return spoken


def pronunciations(text: dict = None) -> dict:
    """The [pronunciations] entry of lesson-text.txt: each word as a caption writes it, and the
    same word spelled so that the owner's voice says it as he does (MeloPresto as Mellow Presto,
    diatonic as dye-atonic). The voice reads ordinary spelling only; it takes no phonetic symbols."""
    entry = (read_lesson_text() if text is None else text).get(WORD_LIST, {})
    return {written: said for written, said in entry.items() if written != "line"}


def speakable(text: str, words: dict = None) -> str:
    """The text as a voice reads it: the words of the pronunciation list as the list spells them,
    solfa names by their sound, and octave numbers, pitch-names and interval names in words. A
    caption writes a solfa name with a capital letter and never starts a sentence with the
    English words Do, So, Me or My."""
    spoken = spoken_names()
    text = text.replace("™", "")
    for written, said in (pronunciations() if words is None else words).items():
        # A word is matched whole, in capitals or not; a capital first letter is kept.
        text = re.sub(r"\b" + re.escape(written) + r"\b", lambda m: said[0].upper() + said[1:] if m[0][0].isupper() else said, text, flags=re.IGNORECASE)
    # A chord name: its shape root, then its numeral (Do5: Doh five); before a colon, the note the chord shape is started on (Re:So7: Ray Soh seven).
    solfa = "|".join(sorted(spoken))
    text = re.sub(rf"\b({solfa}):(?=(?:{solfa})\d)", lambda m: m[1] + " ", text)
    text = re.sub(rf"\b({solfa})(\d{{1,2}})\b", lambda m: f"{m[1]} {NUMBER_WORDS[int(m[2])]}", text)
    text = re.sub(r"\b(" + solfa + r")(?=[₋₀-₉\s,.:;\-]|$)", lambda m: spoken[m[1]], text)
    text = re.sub(r"([A-Z][a-z]+)(₋?)([₀-₅])", lambda m: f"{m[1]} {'minus ' if m[2] else ''}{SUBSCRIPTS[m[3]]}", text)
    text = re.sub(r"\b([A-G])(♯|♭)?(\d)\b", lambda m: f"{m[1]}{' sharp' if m[2] == '♯' else ' flat' if m[2] == '♭' else ''} {NUMBER_WORDS[int(m[3])]}", text)
    text = re.sub(r"\b([Mm])([2-7])\b", lambda m: f"{'major' if m[1] == 'M' else 'minor'} {INTERVAL_WORDS[m[2]]}", text)
    return text.replace("P8", "perfect octave")


def recording_name(speak: str) -> str:
    """A recording is named by the sentence it speaks, so an edit to one sentence asks for one new
    recording, and a beat that moves keeps its recording."""
    return hashlib.sha1(speak.encode("utf-8")).hexdigest()[:12]


def narration_script(scenes: dict, text: dict = None) -> list:
    """Every spoken beat: its caption, the sentence the voice says, and the name of its recording."""
    script, words = [], pronunciations(text)
    for animatic_id in scenes["order"]:
        for item in scenes["animatics"][animatic_id]["beats"]:
            if item["silent"]:
                continue
            # A beat may state its own spoken sentence; solfa names are respelled in every spoken sentence.
            speak = speakable(item.get("speak") or item["say"], words)
            line = {"id": item["id"], "key": item["key"], "lesson": scenes["animatics"][animatic_id]["title"],
                    "text": item["say"], "speak": speak, "recording": recording_name(speak)}
            if item.get("cues"):
                # The words at which narrate_beats.py --cues measures when the voice begins to name each interval.
                line["cue_words"] = cue_words(speak.split(), item["cues"]["intervals"])
            script.append(line)
    return script


def narration(scenes: dict, work: pathlib.Path) -> tuple:
    """The script of every beat, and the recordings found for the beats."""
    script, recordings = narration_script(scenes), {}
    for line in script:
        for suffix in (".flac", ".wav", ".mp3", ".m4a"):
            source = NARRATION_DIR / (line["recording"] + suffix)
            if source.exists():
                mp3 = work / f"narration-{line['recording']}.mp3"
                if not mp3.exists():
                    to_mp3(source, mp3, "40k")
                recordings[line["id"]] = {"seconds": seconds_of(mp3), "audio": data_uri(mp3)}
                break
    return script, recordings


def place_cues(scenes: dict, script: list, recordings: dict) -> list:
    """Each flash of a cued beat at the moment its recording names the interval, as narrate_beats.py --cues measured it
    (narration/report.json). Returns the beats whose recording has no measured cues."""
    report_path = NARRATION_DIR / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    by_id, missing = {line["id"]: line for line in script}, []
    for animatic in scenes["animatics"].values():
        for item in animatic["beats"]:
            if not item.get("cues"):
                continue
            line = by_id[item["id"]]
            measured = report.get(line["recording"], {}).get("cues")
            if not measured or measured.get("words") != line["cue_words"] or item["id"] not in recordings:
                missing.append(item["key"])
                continue
            flashes = [a for a in item["actions"] if a["do"] == "flash-arrow"]
            for action, start in zip(flashes, measured["starts_s"]):
                action["at"] = round(start * 1000)
            recordings[item["id"]]["cues"] = {"arrows": item["cues"]["arrows"], "starts_s": measured["starts_s"]}
    return missing


def page_part(scenes: dict, contracts: dict, ids: tuple) -> tuple:
    """The scenes and the contracts of one page: its own lessons alone, in their order."""
    return ({**scenes, "order": list(ids), "animatics": {i: scenes["animatics"][i] for i in ids}},
            {**contracts, "animatics": {i: contracts["animatics"][i] for i in ids}})


def embed(template: str, blocks: dict, title: str) -> str:
    html = template
    for placeholder in TITLES:
        if html.count(placeholder) != 1:
            sys.exit(f"the template must hold {placeholder} exactly once")
        html = html.replace(placeholder, title.replace("&", "&amp;").replace("<", "&lt;"))
    for placeholder in PLACEHOLDERS:
        if html.count(placeholder) != 1:
            sys.exit(f"the template must hold {placeholder} exactly once")
        html = html.replace(placeholder, json.dumps(blocks[placeholder], ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    return html


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--verify", action="store_true", help="measure the sung pitches and run the browser check")
    parser.add_argument("--shots", help="directory for the browser check's screenshots")
    args = parser.parse_args()

    kernel = export_kernel()
    contracts = json.loads(CONTRACTS.read_text(encoding="utf-8"))
    scenes = build_scenes(kernel)
    errors = scene_errors(kernel, scenes, contracts)
    if errors:
        sys.exit("the animatics break their contract:\n  " + "\n  ".join(errors))
    for animatic in scenes["animatics"].values():
        for item in animatic["beats"]:
            item.pop("speak", None)
    with tempfile.TemporaryDirectory() as directory:
        work = pathlib.Path(directory)
        voice = render_voice(sung_notes(kernel, scenes), work, args.verify)
        script, recordings = narration(build_scenes(kernel), work)
    uncued = place_cues(scenes, script, recordings)
    if uncued:
        print(f"warning: no measured word times for {', '.join(uncued)}; run narrate_beats.py --cues. The flashes are placed by word count.")
    NARRATION_SCRIPT.write_text(json.dumps({
        "generated_by": "Lessons/jammer_first_lessons/build_jammer_lessons.py",
        "use": "Edit lesson-text.txt, not this file. 'text' is the caption; 'speak' is the sentence the voice says; 'recording' names its file in narration/ (narrate_beats.py makes the missing ones in the owner's cloned voice).",
        "pronunciations": pronunciations(),
        "beats": script,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    template = TEMPLATE.read_text(encoding="utf-8")
    failed = []
    for file, ids in PAGES:
        output = HERE / file
        part, part_contracts = page_part(scenes, contracts, ids)
        sung = sung_notes(kernel, part)
        beat_ids = {item["id"] for i in ids for item in scenes["animatics"][i]["beats"]}
        said = {k: v for k, v in recordings.items() if k in beat_ids}
        title = series_controls.neighbours(file)[0]["title"]
        html = embed(template, {
            "__KERNEL_JSON__": kernel, "__CONTRACTS_JSON__": part_contracts, "__SCENES_JSON__": part,
            "__VOICE_JSON__": {k: v for k, v in voice.items() if k in sung}, "__NARRATION_JSON__": said,
        }, title)
        # The Proceed button and the series order (Lessons/series.json).
        html = series_controls.apply(html, file)
        output.write_text(html, encoding="utf-8")
        beats = sum(len(part["animatics"][i]["beats"]) for i in ids)
        spoken = sum(1 for i in ids for item in scenes["animatics"][i]["beats"] if not item["silent"])
        print(f"wrote {output.relative_to(ROOT)}: {len(ids)} animatic{'s' if len(ids) > 1 else ''}, {beats} beats, {len(sung)} sung notes, "
              f"{len(said)} of {spoken} narration recordings, {len(html.encode('utf-8')) // 1024} KB")
        if args.verify:
            command = ["node", str(HERE / "verify_jammer_lessons.js"), str(output)]
            if args.shots:
                command.append(str(pathlib.Path(args.shots) / output.stem))
            if subprocess.run(command).returncode != 0:
                failed.append(file)
    if failed:
        sys.exit("the browser check failed: " + ", ".join(failed))
    if args.verify:
        command = ["node", str(HERE / "verify_circle_degrees.js"), str(HERE / "Two_Circles_and_the_Triads.html")]
        if args.shots:
            command.append(str(pathlib.Path(args.shots) / "circle-degrees"))
        run(command)


if __name__ == "__main__":
    main()
