# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The interval-arrow contract of the lesson page Lessons/FaTi_Traversal.html.

The Kernel facts are read from the tracked, generated page, so these tests need no Rust build.
"""
import copy
import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
LESSONS = ROOT / "Lessons"
CHAIN = "FaTi_Diatonic_Traversal"
FAN = "FaTi_Interval_Traversal"

_spec = importlib.util.spec_from_file_location("build_lessons", LESSONS / "build_lessons.py")
build_lessons = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_lessons)


def _embedded(name: str) -> dict:
    prefix = f"const {name} = "
    for line in (LESSONS / "FaTi_Traversal.html").read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            return json.loads(line[len(prefix):].rstrip().rstrip(";").replace("<\\/", "</"))
    raise AssertionError(f"{name} is not embedded in the generated page")


@pytest.fixture(scope="module")
def kernel():
    return _embedded("KERNEL")


@pytest.fixture(scope="module")
def contracts():
    return json.loads((LESSONS / "lesson-contracts.json").read_text(encoding="utf-8"))


@pytest.fixture()
def scenes(kernel):
    return build_lessons.build_scenes(kernel)


def test_generated_page_holds_the_current_contract_and_scenes(kernel, contracts, scenes):
    assert _embedded("CONTRACTS") == contracts
    assert _embedded("BUILT_SCENES") == scenes


def test_built_scenes_keep_the_contract(kernel, contracts, scenes):
    assert build_lessons.scene_errors(scenes, contracts, kernel) == []
    chain = scenes[CHAIN]
    cycle = ["M2", "M2", "M2", "m2", "M2", "M2", "m2"]
    assert [arrow["interval"] for arrow in chain["arrows"]] == [cycle[index % 7] for index in range(31)]
    assert [step["mode"] for step in chain["steps"]] == [f"{name}-mode" for name in ("Fa", "Do", "So", "Re", "La", "Mi", "Ti")]
    assert all(set(step) == {"tonic", "mode"} for step in chain["steps"])
    assert all(len(step["arrows"]) == 6 for step in scenes[FAN]["steps"])


def _combined_arrow(scenes):
    arrows = scenes[CHAIN]["arrows"]
    arrows[0:2] = [{"id": "combined", "interval": "M3", "direction": 1, "from": arrows[0]["from"]}]


def _first_arrow_is_another_interval(scenes):
    scenes[CHAIN]["arrows"][0]["interval"] = "M3"


def _authored_endpoint(scenes):
    scenes[CHAIN]["arrows"][2]["to"] = {"nPer": 0, "nGen": 0}


def _multiplier(scenes):
    scenes[CHAIN]["arrows"][1]["multiplier"] = 2


def _break_in_the_chain(scenes):
    arrows = scenes[CHAIN]["arrows"]
    arrows[3]["from"] = dict(arrows[0]["from"])


def _step_changes_an_arrow(scenes):
    scenes[CHAIN]["steps"][1]["changes"] = [{"idx": 2, "newName": "m2"}]


def _tonic_off_the_circle(scenes):
    scenes[CHAIN]["steps"][1]["tonic"]["nPer"] += 1


def _tonics_up_an_m5_and_down_an_m4_by_turns(scenes):
    """The defect of 2026-11-23: the tonics folded into one P8 instead of stacked by M5."""
    for lesson in (CHAIN, FAN):
        for index, step in enumerate(scenes[lesson]["steps"]):
            step["tonic"]["nPer"] -= index // 2


def _arrow_stack_stops_below_the_last_tonics_p8(scenes):
    del scenes[CHAIN]["arrows"][-3:]


def _fan_tonic_one_p8_below_the_stack(scenes):
    step = scenes[FAN]["steps"][2]
    step["tonic"]["nPer"] -= 1
    for arrow in step["arrows"]:
        arrow["from"] = dict(step["tonic"])


def _fan_arrow_with_another_interval(scenes):
    scenes[FAN]["steps"][0]["arrows"][2]["interval"] = "m4"


def _fan_arrow_not_from_the_tonic(scenes):
    steps = scenes[FAN]["steps"]
    steps[1]["arrows"][0]["from"] = dict(steps[0]["tonic"])


def _fan_with_five_arrows(scenes):
    scenes[FAN]["steps"][3]["arrows"].pop()


def _fan_arrow_downward(scenes):
    scenes[FAN]["steps"][2]["arrows"][1]["direction"] = -1


@pytest.mark.parametrize("breakage, message", [
    (_combined_arrow, "30 arrows drawn, 31 constituent intervals required"),
    (_first_arrow_is_another_interval, "must be one M2, found M3"),
    (_authored_endpoint, '"to" is not allowed'),
    (_multiplier, '"multiplier" is not allowed'),
    (_break_in_the_chain, "does not start where arrow 3 ends"),
    (_step_changes_an_arrow, "only the tonic indicator moves"),
    (_tonic_off_the_circle, "the tonic is not the tonic the contract requires"),
    (_tonics_up_an_m5_and_down_an_m4_by_turns, "FaTi_Diatonic_Traversal step 3: the tonic is not the tonic the contract requires; the tonics are one stack of M5s from Fa up to Ti"),
    (_tonics_up_an_m5_and_down_an_m4_by_turns, "FaTi_Interval_Traversal step 3: the tonic is not the tonic the contract requires; the tonics are one stack of M5s from Fa up to Ti"),
    (_arrow_stack_stops_below_the_last_tonics_p8, "28 arrows drawn, 31 constituent intervals required"),
    (_fan_tonic_one_p8_below_the_stack, "FaTi_Interval_Traversal step 3: the tonic is not the tonic the contract requires"),
    (_fan_arrow_with_another_interval, "must be one M4 upward, found m4"),
    (_fan_arrow_not_from_the_tonic, "must start on the tonic"),
    (_fan_with_five_arrows, "6 interval-arrows required"),
    (_fan_arrow_downward, "upward"),
])
def test_broken_scenes_are_refused(kernel, contracts, scenes, breakage, message):
    broken = copy.deepcopy(scenes)
    breakage(broken)
    errors = build_lessons.scene_errors(broken, contracts, kernel)
    assert any(message in error for error in errors), errors


def test_the_tonics_are_one_stack_of_m5s_from_fa_up_to_ti(kernel, scenes):
    """The traversal starts on Fa and goes up to Ti along one M5-line: each tonic is one M5 above the tonic before."""
    m5 = kernel["intervals"]["M5"]
    names = {(cell["nPer"], cell["nGen"]): cell["name"] for cell in kernel["cells"]}
    for lesson in (CHAIN, FAN):
        tonics = [(step["tonic"]["nPer"], step["tonic"]["nGen"]) for step in scenes[lesson]["steps"]]
        assert [names[tonic] for tonic in tonics] == ["Fa", "Do", "So", "Re", "La", "Mi", "Ti"]
        for below, above in zip(tonics, tonics[1:]):
            assert (above[0] - below[0], above[1] - below[1]) == (m5["nPer"], m5["nGen"]), (lesson, names[below], names[above])
