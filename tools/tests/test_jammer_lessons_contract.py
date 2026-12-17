# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The contract of the five lesson pages of the Jammer's first lessons (Lessons/jammer_first_lessons/, build.PAGES).

The Kernel facts are read from the tracked, generated pages, so these tests need no Rust build.
"""
import copy
import importlib.util
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = ROOT / "Lessons" / "jammer_first_lessons"
MEET = "meet_the_jammer"
WALK = "diatonic_do_mode"

_spec = importlib.util.spec_from_file_location("build_jammer_lessons", HERE / "build_jammer_lessons.py")
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)


def _embedded(name: str, page: str = None) -> dict:
    prefix = f"const {name} = "
    for line in (HERE / (page or build.PAGES[0][0])).read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            return json.loads(line[len(prefix):].rstrip().rstrip(";").replace("<\\/", "</"))
    raise AssertionError(f"{name} is not embedded in the generated page")


@pytest.fixture(scope="module")
def kernel():
    return _embedded("KERNEL")


@pytest.fixture(scope="module")
def contracts():
    return json.loads((HERE / "jammer-lessons-contracts.json").read_text(encoding="utf-8"))


@pytest.fixture()
def scenes(kernel):
    return build.build_scenes(kernel)


def _without_speech(scenes: dict) -> dict:
    out = copy.deepcopy(scenes)
    for animatic in out["animatics"].values():
        for beat in animatic["beats"]:
            beat.pop("speak", None)
    return out


def test_generated_pages_hold_the_current_contract_and_scenes(kernel, contracts, scenes):
    # The page places each flash of a cued beat at the moment its recording names the interval (narration/report.json).
    placed = copy.deepcopy(scenes)
    script = build.narration_script(placed)
    assert build.place_cues(placed, script, {line["id"]: {} for line in script}) == []
    # Each page holds its own lessons alone, and together the pages hold every lesson once, in order.
    assert [i for _, ids in build.PAGES for i in ids] == list(build.ORDER)
    for page, ids in build.PAGES:
        part, part_contracts = build.page_part(_without_speech(placed), contracts, ids)
        assert _embedded("CONTRACTS", page) == part_contracts
        assert _embedded("BUILT_SCENES", page) == part
        assert _embedded("KERNEL", page) == kernel


def test_narration_script_holds_every_spoken_beat(scenes):
    script = json.loads((HERE / "narration-script.json").read_text(encoding="utf-8"))["beats"]
    spoken = [beat for animatic_id in scenes["order"] for beat in scenes["animatics"][animatic_id]["beats"] if not beat["silent"]]
    assert [(line["id"], line["text"]) for line in script] == [(beat["id"], beat["say"]) for beat in spoken]
    # A voice reads no subscript, no pitch-name and no interval name as written.
    for line in script:
        assert not any(mark in line["speak"] for mark in "₋₀₁₂₃™"), line
        assert " M2" not in line["speak"] and " m2" not in line["speak"], line


def test_a_voice_reads_each_solfa_name_as_it_is_sung(scenes):
    """Written as a note name, 'Do' is read as 'due' and 'Ti' as 'tie'. The spoken script
    respells each solfa name by its sound: doh, ray, mee, fah, soh, lah, tee."""
    script = {line["id"]: line for line in json.loads((HERE / "narration-script.json").read_text(encoding="utf-8"))["beats"]}
    for line in script.values():
        assert not re.search(r"\b(Do|Re|Mi|Fa|So|La|Ti)\b", line["speak"]), line
        # The caption keeps the note names as written.
        assert "Doh" not in line["text"] and "Soh" not in line["text"], line
    white = next(line for line in script.values() if "White Notes: Do, Re, Mi" in line["text"])
    assert "Doh, Ray, Mee, Fah, Soh, Lah and Tee" in white["speak"]
    assert any("Doh zero sounds C four" in line["speak"] for line in script.values())
    assert any("Fah minus one" in line["speak"] for line in script.values())
    assert any("Dye-atonic Doh-mode" in line["speak"] for line in script.values())
    assert build.speakable("Tap Fi₀, then Te₋₁.") == "Tap Fee zero, then Tay minus one."
    # MeloPresto's own words are spelled as the owner's voice stresses them.
    assert build.speakable("MeloPresto™ and MeloSinger use solfa.") == "Mellow Presto and Mellow Singer use sol-fah."
    assert not any(word in line["speak"] for line in script.values() for word in ("MeloPresto", "MeloSinger", "solfa", "iatonic"))
    # The ordinary English words do, so and la are not respelled.
    assert build.speakable("To do so, play La₀ and sing la.") == "To do so, play Lah zero and sing la."


def test_built_scenes_keep_the_contract(kernel, contracts, scenes):
    assert build.scene_errors(kernel, scenes, contracts) == []
    walk = scenes["animatics"][WALK]
    assert [arrow["interval"] for arrow in walk["arrows"]] == ["M2", "M2", "m2", "M2", "M2", "M2", "m2"] * 2
    assert all(set(arrow) == {"id", "interval", "direction", "from"} for arrow in walk["arrows"])


def test_the_phone_shows_the_white_notes_alone_when_upright(kernel):
    upright = [cell for cell in kernel["cells"] if cell["portrait"]]
    sideways = [cell for cell in kernel["cells"] if cell["landscape"]]
    assert all(cell["white"] for cell in upright)
    assert sorted({cell["nGen"] for cell in upright}) == list(range(-3, 4))
    assert any(not cell["white"] for cell in sideways)
    assert sorted({cell["nGen"] for cell in sideways}) == list(range(-8, 9))


def test_the_key_change_moves_the_pitch_of_so0_to_do0(kernel):
    start, changed = kernel["keys"][0], kernel["keys"][1]
    assert start["pitch_names"]["Do₀"] == "C4" and changed["pitch_names"]["Do₀"] == "G4"
    assert changed["hertz"]["Do₀"] == pytest.approx(start["hertz"]["So₀"], rel=1e-6)
    # No note name changes: both keys name the same note-buttons.
    assert set(start["pitch_names"]) == set(changed["pitch_names"])


def _combined_arrow(scenes, kernel):
    arrows = scenes["animatics"][WALK]["arrows"]
    arrows[0:2] = [{"id": "first-1", "interval": "M3", "direction": 1, "from": arrows[0]["from"]}]


def _first_arrow_is_another_interval(scenes, kernel):
    scenes["animatics"][WALK]["arrows"][0]["interval"] = "M3"


def _authored_endpoint(scenes, kernel):
    scenes["animatics"][WALK]["arrows"][2]["to"] = {"nPer": 0, "nGen": 0}


def _multiplier(scenes, kernel):
    scenes["animatics"][WALK]["arrows"][1]["multiplier"] = 2


def _break_in_the_chain(scenes, kernel):
    arrows = scenes["animatics"][WALK]["arrows"]
    arrows[3]["from"] = dict(arrows[0]["from"])


def _arrow_outside_every_construction(scenes, kernel):
    arrows = scenes["animatics"][WALK]["arrows"]
    arrows.append({"id": "extra", "interval": "M3", "direction": 1, "from": dict(arrows[0]["from"])})


def _moving_arrow_with_a_scale(scenes, kernel):
    scenes["animatics"][WALK]["collections"]["M2-shape"]["scale"] = 1.2


def _moving_arrow_of_another_interval(scenes, kernel):
    scenes["animatics"][WALK]["collections"]["M2-shape"]["member"]["interval"] = "M3"


def _moving_arrow_with_another_route(scenes, kernel):
    collections = scenes["animatics"][WALK]["collections"]
    collections["m2-shape"]["route"][1] = dict(collections["M2-shape"]["route"][1])


def _note_sung_without_its_arrow(scenes, kernel):
    beat = next(beat for beat in scenes["animatics"][WALK]["beats"] if beat["silent"])
    beat["actions"] = [action for action in beat["actions"] if action["do"] != "arrows" or action["show"] != ["first-3"]]


def _wrong_note_sung(scenes, kernel):
    beat = next(beat for beat in scenes["animatics"][WALK]["beats"] if beat["silent"])
    presses = [action for action in beat["actions"] if action["do"] == "press"]
    presses[2]["note"] = presses[1]["note"]


def _key_change_shown_upright(scenes, kernel):
    beats = scenes["animatics"][MEET]["beats"]
    turn = next(beat for beat in beats if any(a["do"] == "orient" and a["to"] == "landscape" for a in beat["actions"]))
    turn["actions"] = [action for action in turn["actions"] if action["do"] != "orient"]


def _key_change_to_another_note(scenes, kernel):
    taps = [action for beat in scenes["animatics"][MEET]["beats"] for action in beat["actions"] if action["do"] == "tap"]
    taps[1]["note"] = "La₀"


def _key_not_changed_back(scenes, kernel):
    keys = [action for beat in scenes["animatics"][MEET]["beats"] for action in beat["actions"] if action["do"] == "key"]
    keys[1]["to"] = 1


def _note_sung_while_shift_is_held(scenes, kernel):
    beats = scenes["animatics"][MEET]["beats"]
    held = next(beat for beat in beats if any(a["do"] == "names" and a["key"] == 0 for a in beat["actions"]))
    held["actions"].append({"do": "press", "note": "Do₀", "sing": True, "at": "end"})


def _mode_not_named(scenes, kernel):
    for beat in scenes["animatics"][WALK]["beats"]:
        beat["say"] = beat["say"].replace("Diatonic Do-mode", "that scale")


def _app_shows_another_pitch_name(scenes, kernel):
    kernel["keys"][0]["pitch_names"]["Do₀"] = "B♯3"


MODES = "the_seven_modes"


def test_each_mode_starts_the_one_interval_cycle_on_its_own_note(kernel, contracts):
    """The contract states each mode's steps as Theory.md section 4.3 lists them; the Kernel gives the same."""
    by_tonic = {mode["tonic"]["label"]: mode for mode in kernel["modes"]}
    cycle = ["M2", "M2", "m2", "M2", "M2", "M2", "m2"]
    for index, required in enumerate(contracts["animatics"][MODES]["modes"], start=1):
        assert required["steps"] == cycle[index:] + cycle[:index], required["mode"]
        cell = next(c for c in kernel["cells"] if c["name"] == required["tonic"][0] and c["octave"] == required["tonic"][1])
        assert by_tonic[cell["label"]]["steps"] == required["steps"], required["mode"]


def test_the_traversal_goes_up_one_stack_of_fifths(kernel, contracts):
    """The goal in the owner's words: start on Fa and go up to Ti along a single stack-of-fifths line."""
    tonics = [mode["tonic"] for mode in kernel["traversal"]]
    m5 = kernel["intervals"]["M5"]
    assert [t["label"][:2] for t in tonics] == ["Fa", "Do", "So", "Re", "La", "Mi", "Ti"]
    for before, after in zip(tonics, tonics[1:]):
        assert (after["nPer"] - before["nPer"], after["nGen"] - before["nGen"]) == (m5["nPer"], m5["nGen"])
    # One line on the screen: every step is one and the same move.
    centre = {c["label"]: (c["cx"], c["cy"]) for c in kernel["cells"]}
    moves = [(centre[b["label"]][0] - centre[a["label"]][0], centre[b["label"]][1] - centre[a["label"]][1]) for a, b in zip(tonics, tonics[1:])]
    assert all(abs(m[0] - moves[0][0]) < 0.01 and abs(m[1] - moves[0][1]) < 0.01 for m in moves)
    assert [[a["interval"] for a in mode["fan"]] for mode in kernel["traversal"]] == [fan["intervals"] for fan in contracts["animatics"][MODES]["fans"]]


def test_a_contract_whose_tonics_are_folded_into_one_octave_is_refused(kernel, contracts, scenes):
    """The mistake of 2026-11-23: tonics written Fa, Do, So, ... inside one octave, up an M5 and down an M4 by turns."""
    folded = copy.deepcopy(contracts)
    folded["animatics"][MODES]["fans"][1]["tonic"] = ["Do", 0]
    errors = build.scene_errors(kernel, scenes, folded)
    assert any("is not one M5 above" in error for error in errors), errors


def _tonics_folded_into_one_octave(scenes, kernel):
    for arrow in scenes["animatics"][MODES]["arrows"]:
        if arrow["id"].startswith("fan-Do-1-"):
            arrow["from"] = {"nPer": arrow["from"]["nPer"] + 1, "nGen": arrow["from"]["nGen"]}


def _fan_arrow_of_another_interval(scenes, kernel):
    next(a for a in scenes["animatics"][MODES]["arrows"] if a["id"] == "fan-Fa-2-M4")["interval"] = "m4"


def _fan_with_five_arrows(scenes, kernel):
    animatic = scenes["animatics"][MODES]
    animatic["arrows"] = [a for a in animatic["arrows"] if a["id"] != "fan-So-1-m7"]


def _mode_walked_with_a_wrong_note(scenes, kernel):
    walk = [beat for beat in scenes["animatics"][MODES]["beats"] if beat["silent"]][1]
    presses = [action for action in walk["actions"] if action["do"] == "press"]
    presses[1]["note"] = presses[0]["note"]


def _mode_note_without_its_arrow(scenes, kernel):
    walk = [beat for beat in scenes["animatics"][MODES]["beats"] if beat["silent"]][0]
    walk["actions"] = [action for action in walk["actions"] if action["do"] != "undim" or action["arrows"] != ["first-4"]]


def _octave_that_is_not_an_octave(scenes, kernel):
    next(a for a in scenes["animatics"][MODES]["arrows"] if a["id"] == "octave")["interval"] = "M7"


def _unison_drawn_as_an_arrow(scenes, kernel):
    animatic = scenes["animatics"][MODES]
    animatic["arrows"].append({"id": "unison", "interval": "M2", "direction": 1, "from": dict(animatic["marks"][0]["at"])})


def _mark_on_another_note(scenes, kernel):
    scenes["animatics"][MODES]["marks"][0]["at"]["nGen"] += 2


def _mode_not_named_in_three(scenes, kernel):
    for beat in scenes["animatics"][MODES]["beats"]:
        beat["say"] = beat["say"].replace("La-mode", "the next mode")


@pytest.mark.parametrize("breakage, message", [
    (_tonics_folded_into_one_octave, "must start on the tonic"),
    (_fan_arrow_of_another_interval, "must be one M4 upward, found m4"),
    (_fan_with_five_arrows, "no interval-arrow for m7"),
    (_mode_walked_with_a_wrong_note, "must be sung"),
    (_mode_note_without_its_arrow, "no interval-arrow from the note before appears with"),
    (_octave_that_is_not_an_octave, "octave: must be one P8"),
    (_unison_drawn_as_an_arrow, "belongs to no construction"),
    (_mark_on_another_note, "the marks differ from the contract's"),
    (_mode_not_named_in_three, "no caption names La-mode"),
])
def test_broken_scenes_of_the_seven_modes_are_refused(kernel, contracts, scenes, breakage, message):
    broken, facts = copy.deepcopy(scenes), copy.deepcopy(kernel)
    breakage(broken, facts)
    errors = build.scene_errors(facts, broken, contracts)
    assert any(message in error for error in errors), errors


CIRCLES = "two_circles"


def _mode_beat(scenes, mode):
    return next(beat for beat in scenes["animatics"][CIRCLES]["beats"] if mode in beat["say"] and any(a["do"] == "press" for a in beat["actions"]))


def _circle_note_sung_without_its_arc(scenes, kernel):
    beat = _mode_beat(scenes, "Re-mode")
    beat["actions"] = [a for a in beat["actions"] if a["do"] not in ("arcs", "arc-undim") or (a.get("show") or a.get("arcs")) != ["seconds-2"]]


def _circle_walk_with_a_wrong_note(scenes, kernel):
    presses = [a for a in _mode_beat(scenes, "Mi-mode")["actions"] if a["do"] == "press"]
    presses[2]["note"] = presses[1]["note"]


def _mode_sung_on_the_button_field_and_not_on_the_circle(scenes, kernel):
    _mode_beat(scenes, "Do-mode")["actions"].insert(0, {"do": "ring", "show": None})


def _circle_note_lifted_from_another_note_button(scenes, kernel):
    home = scenes["animatics"][CIRCLES]["ring"]["home"]
    home["Do"] = dict(home["Re"])


def _arc_stated_by_the_scene(scenes, kernel):
    scenes["animatics"][CIRCLES]["ring"]["arcs"] = [{"from": "Re", "to": "Fa", "interval": "M2"}]


def _unknown_arc(scenes, kernel):
    scenes["animatics"][CIRCLES]["beats"][1]["actions"].append({"do": "arcs", "show": ["seconds-8"]})


def _unknown_circle(scenes, kernel):
    scenes["animatics"][CIRCLES]["beats"][1]["actions"].append({"do": "ring", "show": "fourths"})


def _circle_with_a_note_at_the_wrong_place(scenes, kernel):
    kernel["circles"]["seconds"]["notes"][2]["cents"] += 50.0


def _circle_that_does_not_start_on_re(scenes, kernel):
    notes = kernel["circles"]["thirds"]["notes"]
    notes[0], notes[1] = notes[1], notes[0]


def _circle_of_thirds_closed_after_one_octave(scenes, kernel):
    kernel["circles"]["thirds"]["total_cents"] = 1200.0


def _circle_not_named(scenes, kernel):
    for beat in scenes["animatics"][CIRCLES]["beats"]:
        beat["say"] = beat["say"].replace("Diatonic Circle of Thirds", "next circle")


@pytest.mark.parametrize("breakage, message", [
    (_circle_note_sung_without_its_arc, "no arc from the note before appears with Fa₋₁"),
    (_circle_walk_with_a_wrong_note, "must be sung"),
    (_mode_sung_on_the_button_field_and_not_on_the_circle, "must be sung on the Circle of seconds"),
    (_circle_note_lifted_from_another_note_button, "the note-buttons of the circle's notes differ from the contract's"),
    (_arc_stated_by_the_scene, "the note-buttons of the circle's notes differ from the contract's"),
    (_unknown_arc, "unknown arc seconds-8"),
    (_unknown_circle, "unknown circle fourths"),
    (_circle_with_a_note_at_the_wrong_place, "does not stand where the arcs before it end"),
    (_circle_that_does_not_start_on_re, "the Circle of thirds differs from the contract's"),
    (_circle_of_thirds_closed_after_one_octave, "the Circle of thirds must close after 2 P8"),
    (_circle_not_named, "no caption names Diatonic Circle of Thirds"),
])
def test_broken_scenes_of_the_two_circles_are_refused(kernel, contracts, scenes, breakage, message):
    broken, facts = copy.deepcopy(scenes), copy.deepcopy(kernel)
    breakage(broken, facts)
    errors = build.scene_errors(facts, broken, contracts)
    assert any(message in error for error in errors), errors


def test_the_circles_come_from_the_kernel_with_re_at_the_top(kernel, contracts):
    """Seconds: every White Note in scale order from Re, closing after one P8. Thirds: every other
    White Note from Re, closing after two P8. Each arc is one interval, named; no arc states cents."""
    vectors, cells = kernel["intervals"], {(c["name"], c["octave"]): c for c in kernel["cells"]}
    for wanted in contracts["animatics"][CIRCLES]["circles"]:
        circle = kernel["circles"][wanted["id"]]
        assert circle["notes"][0]["name"] == "Re" and circle["steps"] == wanted["steps"]
        assert sorted(n["name"] for n in circle["notes"]) == sorted(["Do", "Re", "Mi", "Fa", "So", "La", "Ti"])
        note, total = cells[("Re", -1)], {"nPer": 0, "nGen": 0}
        for step, after in zip(circle["steps"], circle["notes"][1:] + circle["notes"][:1]):
            note = next(c for c in kernel["cells"] if c["nPer"] == note["nPer"] + vectors[step]["nPer"] and c["nGen"] == note["nGen"] + vectors[step]["nGen"])
            assert note["name"] == after["name"] and note["white"]
            total = {k: total[k] + vectors[step][k] for k in total}
        assert total == {k: wanted["octaves"] * vectors["P8"][k] for k in total}


def test_no_caption_of_the_two_circles_states_a_width_in_cents(scenes):
    """Owner rule of 2026-11-26: an arc shows its interval's name, which holds in every tuning; a cents-width does not."""
    for beat in scenes["animatics"][CIRCLES]["beats"]:
        assert "cents" not in (beat["say"] + " " + (beat.get("caption") or "")).lower(), beat["id"]
        assert not any(a["do"] == "detail" and a.get("html") and "cents" in a["html"].lower() for a in beat["actions"]), beat["id"]


TRIADS = "the_triads"


def _triad_arrows(scenes, root):
    return [a for a in scenes["animatics"][TRIADS]["arrows"] if a["id"].startswith(f"triad-{root}-")]


def _silent_beats_with(scenes, word):
    return [beat for beat in scenes["animatics"][TRIADS]["beats"] if beat["silent"] and word in beat["caption"]]


def _one_fifth_arrow_in_place_of_two_thirds(scenes, kernel):
    """The combined-arrow mistake: Do to So drawn as one M5 arrow, not as an M3 and then an m3."""
    animatic = scenes["animatics"][TRIADS]
    first, second = _triad_arrows(scenes, "Do-1")
    first["interval"] = "M5"
    animatic["arrows"].remove(second)
    for beat in animatic["beats"]:
        for action in beat["actions"]:
            if action["do"] in ("arrows", "only"):
                action["show"] = [a for a in action["show"] if a != second["id"]]


def _triad_with_its_thirds_in_the_other_order(scenes, kernel):
    first, second = _triad_arrows(scenes, "Fa-1")
    first["interval"], second["interval"] = "m3", "M3"


def _triad_whose_second_third_starts_on_the_root(scenes, kernel):
    first, second = _triad_arrows(scenes, "So-1")
    second["from"] = dict(first["from"])


def _stack_with_a_member_of_another_interval(scenes, kernel):
    scenes["animatics"][TRIADS]["stacks"]["major-triad"]["members"][0]["interval"] = "m3"


def _stack_of_one_combined_arrow(scenes, kernel):
    members = scenes["animatics"][TRIADS]["stacks"]["major-triad"]["members"]
    members[0]["interval"] = "M5"
    del members[1]


def _stack_with_a_scale(scenes, kernel):
    scenes["animatics"][TRIADS]["stacks"]["minor-triad"]["scale"] = 1.1


def _stack_with_a_member_that_has_an_endpoint(scenes, kernel):
    scenes["animatics"][TRIADS]["stacks"]["minor-triad"]["members"][1]["to"] = {"nPer": 0, "nGen": 4}


def _stack_moved_to_another_note(scenes, kernel):
    stack = scenes["animatics"][TRIADS]["stacks"]["major-triad"]
    stack["route"][1] = dict(scenes["animatics"][TRIADS]["stacks"]["minor-triad"]["route"][1])


def _stack_whose_members_do_not_join(scenes, kernel):
    members = scenes["animatics"][TRIADS]["stacks"]["minor-triad"]["members"]
    members[1]["from"] = dict(members[0]["from"])


def _chord_whose_notes_do_not_sound_together(scenes, kernel):
    presses = [a for a in _silent_beats_with(scenes, "Mi₋₂")[0]["actions"] if a["do"] == "press"]
    presses[-1]["at"] = presses[-1]["at"] + 400


def _triad_sung_round_the_circle_without_its_arc(scenes, kernel):
    beat = _silent_beats_with(scenes, "So₋₂ Ti₋₂ Re₋₁")[0]
    undims = [a for a in beat["actions"] if a["do"] == "arc-undim"]
    beat["actions"].remove(undims[0])


def _triad_sung_on_the_button_field_without_its_arrows(scenes, kernel):
    beat = _silent_beats_with(scenes, "La₋₁ Do₀ Mi₀")[-1]
    next(a for a in beat["actions"] if a["do"] == "only")["show"].pop()


def _chord_sung_before_the_stack_arrives(scenes, kernel):
    beat = next(b for b in scenes["animatics"][TRIADS]["beats"] if b.get("key") == "triads.major-slide-two")
    beat["actions"] = [a for a in beat["actions"] if a["do"] != "stack"]


def _major_triad_not_named(scenes, kernel):
    for beat in scenes["animatics"][TRIADS]["beats"]:
        beat["say"] = beat["say"].replace("major triad", "happy chord")


@pytest.mark.parametrize("breakage, message", [
    (_one_fifth_arrow_in_place_of_two_thirds, "2 constituent interval-arrows required"),
    (_triad_with_its_thirds_in_the_other_order, "arrow 1: must be one M3, found m3"),
    (_triad_whose_second_third_starts_on_the_root, "arrow 2: does not start where the arrow before ends"),
    (_stack_with_a_member_of_another_interval, "member 1: must be one M3, found m3"),
    (_stack_of_one_combined_arrow, "major-triad: 2 constituent interval-arrows required"),
    (_stack_with_a_scale, "an arrow-stack states only its members and its route"),
    (_stack_with_a_member_that_has_an_endpoint, '"to" is not allowed'),
    (_stack_moved_to_another_note, "the route differs from the contract's"),
    (_stack_whose_members_do_not_join, "member 2: does not start where member 1 ends"),
    (_chord_whose_notes_do_not_sound_together, "the notes of the chord must sound together"),
    (_triad_sung_round_the_circle_without_its_arc, "no arc from the note before appears with Ti₋₂"),
    (_triad_sung_on_the_button_field_without_its_arrows, "is not on screen when the chord sounds"),
    (_chord_sung_before_the_stack_arrives, "must sound with the arrow-stack major-triad at stop 2"),
    (_major_triad_not_named, "no caption names major triad"),
])
def test_broken_scenes_of_the_triads_are_refused(kernel, contracts, scenes, breakage, message):
    broken, facts = copy.deepcopy(scenes), copy.deepcopy(kernel)
    breakage(broken, facts)
    errors = build.scene_errors(facts, broken, contracts)
    assert any(message in error for error in errors), errors


def test_a_contract_that_slides_the_major_stack_onto_a_minor_mode_is_refused(kernel, contracts, scenes):
    """An arrow-stack must fit at every stop: the thirds of the note it starts on are the stack's own thirds."""
    wrong, moved = copy.deepcopy(contracts), copy.deepcopy(scenes)
    wrong["animatics"][TRIADS]["stacks"][0]["route"][1] = ["Re", 0]
    moved["animatics"][TRIADS]["stacks"]["major-triad"]["route"][1] = dict(moved["animatics"][TRIADS]["stacks"]["minor-triad"]["route"][0])
    errors = build.scene_errors(kernel, moved, wrong)
    assert any("the arrow-stack does not fit on ['Re', 0]" in error for error in errors), errors


def test_each_triad_is_the_two_thirds_clockwise_on_the_circle_of_thirds(kernel, contracts):
    """Fa, Do and So start with M3 then m3; Re, La and Mi with m3 then M3; Ti with m3 then m3. Two thirds
    of the first two kinds add up to one M5, and Ti's to one m5: the Kernel's own vectors."""
    vectors = kernel["intervals"]
    add = lambda a, b: {k: vectors[a][k] + vectors[b][k] for k in ("nPer", "nGen")}
    expected = {"Fa": ["M3", "m3"], "Do": ["M3", "m3"], "So": ["M3", "m3"], "Re": ["m3", "M3"], "La": ["m3", "M3"], "Mi": ["m3", "M3"], "Ti": ["m3", "m3"]}
    for name, thirds in expected.items():
        assert build.thirds_from(kernel, name) == thirds
        assert add(*thirds) == vectors["m5" if name == "Ti" else "M5"]
    required = contracts["animatics"][TRIADS]
    for triad in required["ring_triads"] + required["triads"]:
        assert triad["thirds"] == expected[triad["root"][0]]
    # The triads on the circle go clockwise by thirds from the first root; on the button-field, up by seconds for one octave.
    roots = [t["root"][0] for t in required["ring_triads"]]
    circle = [n["name"] for n in kernel["circles"]["thirds"]["notes"]]
    start = circle.index(roots[0])
    assert roots == [circle[(start + i) % 7] for i in range(7)]
    assert [t["root"] for t in required["triads"]] == [[n, -1] for n in ("Do", "Re", "Mi", "Fa", "So", "La", "Ti")] + [["Do", 0]]


NAMES = "chord_names"


def _chord_arrow(scenes, arrow_id):
    return next(a for a in scenes["animatics"][NAMES]["arrows"] if a["id"] == arrow_id)


def _do5_drawn_as_one_fifth_arrow_alone(scenes, kernel):
    """The combined-arrow mistake again: the chord shown by the M5 it adds up to, with no M3 and no m3."""
    animatic = scenes["animatics"][NAMES]
    gone = {"chord-Do5-1", "chord-Do5-2"}
    animatic["arrows"] = [a for a in animatic["arrows"] if a["id"] not in gone]
    for beat in animatic["beats"]:
        for action in beat["actions"]:
            if action["do"] in ("arrows", "only"):
                action["show"] = [a for a in action["show"] if a not in gone]


def _span_of_do5_drawn_as_a_third(scenes, kernel):
    _chord_arrow(scenes, "chord-Do5-span")["interval"] = "M3"


def _do7_with_another_third_on_top(scenes, kernel):
    _chord_arrow(scenes, "chord-Do7-3")["interval"] = "m3"


def _chord_shape_applied_to_re_given_res_own_thirds(scenes, kernel):
    members = scenes["animatics"][NAMES]["stacks"]["So7"]["members"]
    members[0]["interval"], members[1]["interval"] = "m3", "M3"


def _secondary_dominant_not_named(scenes, kernel):
    for beat in scenes["animatics"][NAMES]["beats"]:
        beat["say"] = beat["say"].replace("secondary dominant", "special chord")


@pytest.mark.parametrize("breakage, message", [
    (_do5_drawn_as_one_fifth_arrow_alone, "chord Do5: 2 constituent interval-arrows required"),
    (_span_of_do5_drawn_as_a_third, "chord Do5: its span must be one M5"),
    (_do7_with_another_third_on_top, "chord Do7 arrow 3: must be one M3, found m3"),
    (_chord_shape_applied_to_re_given_res_own_thirds, "So7 member 1: must be one M3, found m3"),
    (_secondary_dominant_not_named, "no caption names secondary dominant"),
])
def test_broken_scenes_of_the_chord_names_are_refused(kernel, contracts, scenes, breakage, message):
    broken, facts = copy.deepcopy(scenes), copy.deepcopy(kernel)
    breakage(broken, facts)
    errors = build.scene_errors(facts, broken, contracts)
    assert any(message in error for error in errors), errors


def _contract_names_a_triad_do7(c):
    c["chords"][0]["name"] = "Do7"


def _contract_says_ti_needs_three_thirds(c):
    c["unique"][0].update(thirds=3, name="Ti7")


def _contract_says_the_shape_fits_re(c):
    c["stacks"][0]["applied"]["stops"] = []


def _contract_says_the_chord_borrows_another_note(c):
    c["stacks"][0]["applied"]["borrows"] = ["Di"]


def _contract_says_do5_spans_a_minor_fifth(c):
    c["chords"][0]["span"] = "m5"


@pytest.mark.parametrize("change, message", [
    (_contract_names_a_triad_do7, "a stack of 2 thirds on Do is named Do5"),
    (_contract_says_ti_needs_three_thirds, "the shortest stack of thirds that is Ti's alone has 2 thirds"),
    (_contract_says_the_shape_fits_re, "the arrow-stack does not fit on ['Re', 0]"),
    (_contract_says_the_chord_borrows_another_note, "the chord borrows Fi, the contract says Di"),
    (_contract_says_do5_spans_a_minor_fifth, "its thirds do not add up to one m5"),
])
def test_a_contract_that_misstates_a_chord_is_refused(kernel, contracts, scenes, change, message):
    """The contract's own claims are checked against the Kernel's Circle of Thirds and interval vectors."""
    wrong = copy.deepcopy(contracts)
    change(wrong["animatics"][NAMES])
    errors = build.scene_errors(kernel, scenes, wrong)
    assert any(message in error for error in errors), errors


def test_the_shortest_stack_of_thirds_that_belongs_to_one_mode_alone(kernel, contracts):
    """Ti5, So7, Mi9, Do11, Fa11, La13 and Re13: each stack becomes its mode's alone as it comes to hold both Ti and Fa."""
    lengths = build.unique_lengths(kernel)
    assert lengths == {"Ti": 2, "So": 3, "Mi": 4, "Do": 5, "Fa": 5, "La": 6, "Re": 6}
    assert [u["name"] for u in contracts["animatics"][NAMES]["unique"]] == ["Ti5", "So7", "Mi9", "Do11", "Fa11", "La13", "Re13"]
    for name, count in lengths.items():
        assert {"Ti", "Fa"} <= set(build.stack_notes(kernel, name, count))
        assert not {"Ti", "Fa"} <= set(build.stack_notes(kernel, name, count - 1))


def test_a_lesson_never_says_too_for_also():
    """Owner rule of 2026-11-26: write "also". A listener cannot tell "too" from "two"."""
    for field in ("caption", "spoken"):
        with pytest.raises(build.TextError, match="write “also”"):
            build.read_lesson_text(lines=["[a.b]", f"{field}: In So-mode the seventh is minor too."])
    assert build.read_lesson_text(lines=["[a.b]", "caption: In So-mode the seventh is also minor: two of six."])["a.b"]["caption"].endswith("two of six.")
    assert not [key for key, entry in build.read_lesson_text().items() if any(" too" in str(entry.get(f, "")).lower() for f in ("caption", "spoken"))]


def test_a_chord_name_is_kept_as_written_and_spoken_in_words():
    text = build.read_lesson_text(lines=["[a.b]", "caption: Do0 and Fa-1 are notes; Do5, So7, Do11 and Re:So7 are chord names."])
    assert text["a.b"]["caption"] == "Do₀ and Fa₋₁ are notes; Do5, So7, Do11 and Re:So7 are chord names."
    spoken = build.speakable(text["a.b"]["caption"], {})
    assert spoken == "Doh zero and Fah minus one are notes; Doh five, Soh seven, Doh eleven and Ray Soh seven are chord names."


TONNETZ = "the_tonnetz"


def _triad_actions(scenes):
    return [action for beat in scenes["animatics"][TONNETZ]["beats"] for action in beat["actions"] if action["do"] == "triads"]


def _triads_filled_in_from_another_triad(scenes, kernel):
    shown = _triad_actions(scenes)
    shown[0]["show"], shown[1]["show"] = shown[1]["show"], shown[0]["show"]


def _parallel_major_filled_in_before_parallel_minor(scenes, kernel):
    beats = scenes["animatics"][TONNETZ]["beats"]
    minor = next(i for i, b in enumerate(beats) if b.get("key") == "tonnetz.minor")
    beats[minor], beats[minor + 1] = beats[minor + 1], beats[minor]


def _triad_the_kernel_does_not_name(scenes, kernel):
    _triad_actions(scenes)[0]["show"].append("Do:Mi5")


def _tonnetz_drawn_on_the_phone(scenes, kernel):
    for beat in scenes["animatics"][TONNETZ]["beats"]:
        beat["actions"] = [a for a in beat["actions"] if a["do"] not in ("orient", "camera")]


def _triangle_on_another_note_button(scenes, kernel):
    triangle = next(t for t in kernel["tonnetz"]["triangles"] if t["name"] == "Do5")
    triangle["nodes"][1] = triangle["nodes"][2]


def _minor_triad_named_as_a_major_triad(scenes, kernel):
    next(t for t in kernel["tonnetz"]["triangles"] if t["name"] == "La5")["quality"] = "major"


def _edge_to_a_note_button_of_re_odd(scenes, kernel):
    edge = kernel["tonnetz"]["edges"][0]
    start = next(c for c in kernel["cells"] if c["label"] == edge["from"])
    edge["to"] = next(c["label"] for c in kernel["cells"] if c["wide"] and not c["even"] and abs(c["cy"] - start["cy"]) < 1e-6)


def _kernel_names_a_triad_otherwise(scenes, kernel):
    kernel["tonnetz"]["collections"][1]["triads"][0] = "Le5"


def _tonnetz_not_named(scenes, kernel):
    for beat in scenes["animatics"][TONNETZ]["beats"]:
        beat["say"] = beat["say"].replace("tonnetz", "web")


@pytest.mark.parametrize("breakage, message", [
    (_triads_filled_in_from_another_triad, "the triads must be shown in the contract's order, starting with Do5"),
    (_parallel_major_filled_in_before_parallel_minor, "the triads must be shown in the contract's order"),
    (_triad_the_kernel_does_not_name, "unknown triad Do:Mi5"),
    (_tonnetz_drawn_on_the_phone, "the tonnetz is drawn on the wider button-field"),
    (_triangle_on_another_note_button, "the triangle of Do5"),
    (_minor_triad_named_as_a_major_triad, "the triangle of La5"),
    (_edge_to_a_note_button_of_re_odd, "between Re[Even] note-buttons"),
    (_kernel_names_a_triad_otherwise, "the Kernel's triads of the three collections differ from the contract's"),
    (_tonnetz_not_named, "no caption names tonnetz"),
])
def test_broken_scenes_of_the_tonnetz_are_refused(kernel, contracts, scenes, breakage, message):
    broken, facts = copy.deepcopy(scenes), copy.deepcopy(kernel)
    breakage(broken, facts)
    errors = build.scene_errors(facts, broken, contracts)
    assert any(message in error for error in errors), errors


def test_the_kernel_names_the_eighteen_triads_of_the_three_collections(kernel, contracts):
    """The names of the reference figure (chord_research, Figure 3), each on its own triangle of Re[Even] note-buttons."""
    expected = {
        "White Notes": {"Do5", "Fa5", "So5", "Re5", "Mi5", "La5"},
        "Parallel Minor Notes": {"Do:La5", "Fa:Re5", "So:Mi5", "Me:Do5", "Le:Fa5", "Te:So5"},
        "Parallel Major Notes": {"La:Do5", "Re:Fa5", "Mi:So5", "Fi:La5", "Ti:Re5", "Di:Mi5"},
    }
    tonnetz, by_label = kernel["tonnetz"], {c["label"]: c for c in kernel["cells"]}
    assert {c["name"]: set(c["triads"]) for c in tonnetz["collections"]} == expected
    assert [c["name"] for c in contracts["animatics"][TONNETZ]["tonnetz"]["collections"]] == list(expected)
    assert contracts["animatics"][TONNETZ]["tonnetz"]["collections"][0]["order"][0] == "Do5"
    assert contracts["animatics"][TONNETZ]["tonnetz"]["collections"][1]["order"][0] == "Do:La5"
    for names in expected.values():
        for name in names:
            triangles = [t for t in tonnetz["triangles"] if t["name"] == name]
            assert triangles, name
            for triangle in triangles:
                classes = [by_label[label]["nGen"] for label in triangle["nodes"]]
                assert all(by_label[label]["even"] and by_label[label]["wide"] for label in triangle["nodes"])
                assert classes[2] - classes[0] == kernel["intervals"]["M5"]["nGen"]
    # The collections are seven consecutive fifths each: the White Notes, and the same scale three fifths flatward and sharpward.
    assert [c["note_classes"] for c in tonnetz["collections"]] == [[-3, 3], [-6, 0], [0, 6]]
    # Re0 is in Re[Even], at the centre; the wider button-field holds every landscape note-button but the two outermost note-classes.
    re0 = by_label["Re₀"]
    assert re0["even"] and re0["wide"] and (re0["cx"], re0["cy"]) == (0.0, 0.0)
    assert {c["label"] for c in kernel["cells"] if c["landscape"] and not c["wide"]} == {c["label"] for c in kernel["cells"] if c["landscape"] and abs(c["nGen"]) == 8}


@pytest.mark.parametrize("breakage, message", [
    (_combined_arrow, "7 constituent interval-arrows required"),
    (_first_arrow_is_another_interval, "must be one M2, found M3"),
    (_authored_endpoint, '"to" is not allowed'),
    (_multiplier, '"multiplier" is not allowed'),
    (_break_in_the_chain, "does not start where arrow 3 ends"),
    (_arrow_outside_every_construction, "belongs to no construction"),
    (_moving_arrow_with_a_scale, "a collection states only its member and its route"),
    (_moving_arrow_of_another_interval, "the member must be one M2"),
    (_moving_arrow_with_another_route, "the route differs from the contract's"),
    (_note_sung_without_its_arrow, "no interval-arrow from the note before appears with Fa₋₁"),
    (_wrong_note_sung, "Mi₋₁ must be sung"),
    (_key_change_shown_upright, "the key change must be shown with the phone held landscape"),
    (_key_change_to_another_note, "a key change must tap"),
    (_key_not_changed_back, "after the key change the page uses the wrong key"),
    (_note_sung_while_shift_is_held, "no note sounds while SHIFT is held"),
    (_mode_not_named, "no caption names Diatonic Do-mode"),
    (_app_shows_another_pitch_name, "Do₀ must show the pitch-name C4 at the start"),
])
def test_broken_scenes_are_refused(kernel, contracts, scenes, breakage, message):
    broken, facts = copy.deepcopy(scenes), copy.deepcopy(kernel)
    breakage(broken, facts)
    errors = build.scene_errors(facts, broken, contracts)
    assert any(message in error for error in errors), errors


def test_every_spoken_beat_has_a_checked_recording(scenes):
    """Each recording is named by the sentence it speaks; its words were heard as written, and
    its median pitch lies in the band of the owner's own voice."""
    script = json.loads((HERE / "narration-script.json").read_text(encoding="utf-8"))["beats"]
    report = json.loads((HERE / "narration" / "report.json").read_text(encoding="utf-8"))
    # Every page holds the recordings of its own beats.
    embedded = {k: v for page, _ in build.PAGES for k, v in _embedded("NARRATION", page).items()}
    for line in script:
        entry = report.get(line["recording"])
        assert line["recording"] == build.recording_name(line["speak"])
        assert entry is not None and (HERE / "narration" / f"{line['recording']}.flac").exists(), line["key"]
        assert entry["speak"] == line["speak"], f"[{line['key']}]: the recording was made from another sentence"
        assert entry["words_differ"] == 0, (line["key"], entry["heard"])
        assert 105.0 <= entry["median_hz"] <= 135.0, (line["key"], entry["median_hz"])
        assert line["id"] in embedded and embedded[line["id"]]["seconds"] > 0.5
    assert set(embedded) == {line["id"] for line in script}
    # No recording is left that no beat uses.
    assert {path.stem for path in (HERE / "narration").glob("*.flac")} == {line["recording"] for line in script}


# ---------------------------------------------------------------------------
# lesson-text.txt: the words of every beat, edited by the owner.
# ---------------------------------------------------------------------------
@pytest.fixture()
def text():
    return build.read_lesson_text()


def _recordings(kernel, text):
    return {line["key"]: line for line in build.narration_script(build.build_scenes(kernel, text), text)}


def test_the_text_file_holds_every_caption_and_every_title(kernel, text, scenes):
    spoken = [beat for animatic in scenes["animatics"].values() for beat in animatic["beats"] if not beat["silent"]]
    # A beat that sings a walk before its sentence shows the notes sung, then the sentence.
    sung_first = lambda beat: " ".join(a["note"] for a in beat["actions"] if a["do"] == "press") + ". "
    assert all(beat["say"] == (sung_first(beat) if beat.get("sayAt") else "") + text[beat["key"]]["caption"] for beat in spoken)
    assert [scenes["animatics"][a]["title"] for a in scenes["order"]] == [text[k]["title"] for k in ("lesson.meet", "lesson.do", "lesson.modes", "lesson.circles", "lesson.triads", "lesson.names", "lesson.tonnetz")]
    # Every entry of the file is used: a caption, a title, the unit words or the pronunciation list.
    # A line that is the caption of several beats with no narration has a "detail:" line alone.
    shared = [key for key, entry in text.items() if set(entry) == {"line", "detail"}]
    assert len(text) == len(spoken) + len(scenes["order"]) + 2 + len(shared)


def test_an_edit_to_one_sentence_asks_for_one_new_recording_and_changes_one_caption(kernel, text):
    """The owner's rule: an edit to one lesson's text regenerates only the relevant voice section
    of that lesson, and any related on-screen text."""
    before = _recordings(kernel, text)
    edited = copy.deepcopy(text)
    edited["meet.other-notes"]["caption"] = "The dark note-buttons are every other note."
    after = _recordings(kernel, edited)
    changed = [key for key in before if before[key]["recording"] != after[key]["recording"]]
    assert changed == ["meet.other-notes"]
    assert [key for key in before if before[key]["text"] != after[key]["text"]] == ["meet.other-notes"]
    assert after["meet.other-notes"]["lesson"] == text["lesson.meet"]["title"]
    # Every other beat keeps its recording, also in the same lesson.
    assert all(before[key]["recording"] == after[key]["recording"] for key in before if key != "meet.other-notes")


def test_an_edit_that_does_not_change_what_is_spoken_asks_for_no_recording(kernel, text):
    before = _recordings(kernel, text)
    edited = copy.deepcopy(text)
    # The caption gains the written interval name; the spoken sentence is stated and stays.
    assert "spoken" in edited["modes.fan-do"]
    edited["modes.fan-do"]["caption"] = edited["modes.fan-do"]["caption"].replace("m4.", "m4 (the minor fourth).")
    after = _recordings(kernel, edited)
    assert all(before[key]["recording"] == after[key]["recording"] for key in before)
    assert after["modes.fan-do"]["text"] != before["modes.fan-do"]["text"]


def test_a_lesson_title_and_a_line_under_a_caption_come_from_the_file(kernel, text):
    edited = copy.deepcopy(text)
    edited["lesson.do"]["title"] = "Do-mode of the diatonic scale"
    edited["do.cycle"]["detail"] = "The interval-cycle from Do: {steps}"
    scenes = build.build_scenes(kernel, edited)
    assert scenes["animatics"]["diatonic_do_mode"]["title"] == "Do-mode of the diatonic scale"
    shown = [a["html"] for beat in scenes["animatics"]["diatonic_do_mode"]["beats"] for a in beat["actions"] if a["do"] == "detail" and a["html"]]
    assert shown and shown[-1].startswith("The interval-cycle from Do: <span")
    # Neither edit asks for a recording.
    assert {l["recording"] for l in build.narration_script(scenes)} == {l["recording"] for l in _recordings(kernel, text).values()}


def test_the_pronunciation_list_respells_a_word_wherever_it_is_spoken(kernel, text):
    """The owner's rule of 2026-11-26: diatonic is always said dye-atonic."""
    words = build.pronunciations(text)
    assert words["diatonic"] == "dye-atonic" and words["MeloPresto"] == "Mellow Presto"
    assert build.speakable("That was Diatonic Do-mode, of the diatonic scale.", words) == "That was Dye-atonic Doh-mode, of the dye-atonic scale."
    script = build.narration_script(build.build_scenes(kernel, text), text)
    assert not any("diatonic" in line["speak"].lower() for line in script)
    assert sum("dye-atonic" in line["speak"].lower() for line in script) == sum("diatonic" in line["text"].lower() for line in script) > 0


def test_a_new_pronunciation_asks_for_recordings_of_the_beats_that_say_the_word_and_no_others(kernel, text):
    before = {line["key"]: line for line in build.narration_script(build.build_scenes(kernel, text), text)}
    edited = copy.deepcopy(text)
    edited["pronunciations"]["octave"] = "ock-tiv"
    after = {line["key"]: line for line in build.narration_script(build.build_scenes(kernel, edited), edited)}
    changed = {key for key in before if before[key]["recording"] != after[key]["recording"]}
    # A word is matched whole: "octaves" is another word and keeps its recording.
    assert changed == {key for key in before if re.search(r"\boctave\b", before[key]["speak"], re.IGNORECASE)} and changed
    assert any("octaves" in before[key]["speak"] for key in set(before) - changed)
    assert all(before[key]["text"] == after[key]["text"] for key in before)


def test_headings_and_notes_are_ignored_and_plain_octave_numbers_are_read():
    lines = ["# ==== Lesson 9: anything at all ====", "", "[x.one]", "# a note between lines", "caption: Play Do0, then Fa-1, in Do-mode. It's M2.", "spoken: Play it."]
    entries = build.read_lesson_text(lines=lines)
    assert list(entries) == ["x.one"]
    assert entries["x.one"]["caption"] == "Play Do₀, then Fa₋₁, in Do-mode. It’s M2."
    assert entries["x.one"]["spoken"] == "Play it."


@pytest.mark.parametrize("change, message", [
    (lambda t: t["modes.pitch-width"].update(caption=t["modes.pitch-width"]["caption"].replace("200", "two hundred")), "[modes.pitch-width]: the caption must say “200”"),
    (lambda t: t["meet.shift-tap-do"].update(caption=t["meet.shift-tap-do"]["caption"].replace("C4", "D4")), "the caption must say “C4”"),
    (lambda t: t["modes.fan-so"].update(caption=t["modes.fan-so"]["caption"].replace("seventh", "sixth")), "the caption must say “seventh”"),
    (lambda t: t.pop("do.play-on"), "no entry is named [do.play-on]"),
    (lambda t: t.update({"meet.extra": {"line": 999, "caption": "One more."}}), "[meet.extra] (line 999) is not the name of a beat"),
    (lambda t: t["do.cycle"].update(detail="Diatonic Do-mode."), "the detail: line must hold exactly {steps}"),
    (lambda t: t["lesson.meet"].pop("title"), "[lesson.meet] needs a title: line"),
])
def test_a_text_file_that_cannot_be_used_stops_the_build_and_says_where(kernel, text, change, message):
    edited = copy.deepcopy(text)
    change(edited)
    with pytest.raises(SystemExit) as stopped:
        build.build_scenes(kernel, edited)
    assert message in str(stopped.value), str(stopped.value)


@pytest.mark.parametrize("lines, message", [
    (["[a]", "caption: one", "[a]", "caption: two"], "the name [a] is written twice"),
    (["[a]", "caption: one", "caption: two"], "[a] has two caption: lines"),
    (["[a]", "words with no field"], "a line is a note (#)"),
    (["caption: before any name"], "a line is a note (#)"),
    (["[pronunciations]", "diatonic: dye-atonic", "diatonic: die-atonic"], "diatonic is listed twice"),
])
def test_a_malformed_text_file_is_refused_with_its_line(lines, message):
    with pytest.raises(SystemExit) as stopped:
        build.read_lesson_text(lines=lines)
    assert message in str(stopped.value) and "line " in str(stopped.value)


def test_the_word_check_allows_a_transcriber_s_spellings_and_no_wrong_word():
    spec = importlib.util.spec_from_file_location("narrate_beats", HERE / "narrate_beats.py")
    narrate = importlib.util.module_from_spec(spec)
    pytest.importorskip("parselmouth")
    spec.loader.exec_module(narrate)
    assert narrate.differences("Play Doh zero. Mellow Singer sings sol-fah.", "Play dough 0. MellowSinger sings solfa.") == 0
    assert narrate.differences("Tap Soh zero, which sounds G four.", "Tap so zero, which sounds G4.") == 0
    assert narrate.differences("Play Doh zero.", "Play due zero.") == 1
    assert narrate.differences("The M two arrows", "The M2 arrows") == 0
    assert narrate.differences("from Doh minus three to Mee three", "from Doe minus 3 to me 3") == 0
    # A word of the pronunciation list: the voice was told the respelling, the transcriber writes the word.
    narrate.WORDS.update({"diatonic": "dye-atonic"})
    assert narrate.differences("That was Dye-atonic Doh-mode.", "That was diatonic dough mode.") == 0
    assert narrate.differences("the dye-atonic scale", "the chromatic scale") == 1
    # A chord name: a transcriber writes the shape root and the numeral as one word.
    named = "are therefore named Tee five, Soh seven, Mee nine, Doh eleven, Fah eleven, Lah thirteen and Ray thirteen."
    assert narrate.differences(named, "are therefore named T5, SOA7, MI9, DO11, FA11, LA13, and RA13.") == 0
    assert narrate.differences(named, "are therefore named T5, SOA7, MI9, DO11, FA11, LA13, and RA11.") == 1
    assert narrate.differences("It reaches Fee, Lah and Doh. This chord's name is Ray Soh seven.", "it reaches Phi, La, and Do. This chord's name is Ray So7.") == 0
