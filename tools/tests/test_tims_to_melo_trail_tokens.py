# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for trail-token serialization (pre-registration gate 7).

The canonical grammar is section 9 of MeloPresto_Chord_Naming.md (chord_research),
mirrored in research/tims_to_melopresto/downstream-interpretation-contract.md:
trail := token ("·" token)*, token := [flip "@"] chordname, and the amended
flip word flip := ("P"|"L"|"R")+ read first-applied-left. Stations carry the
ordinary local-frame JiMS chord names (cells as Xx:Do5 or Xx:La5 shapes,
sevenths as Xx:So7 or Xx:Ti7, corridor stacks as Xx:m3³ or Xx:M3², rule-17
point-sets as ?@notelist); operator-silent stations render a bare chordname.
"""

import pytest

from tools.tims_to_melo.trail_probe import Observation, major_triad, minor_triad
from tools.tims_to_melo.trail_probe_v2 import (
    TrailV2Params,
    dom7_members,
    fit_trail_v2,
    half_dim7_members,
)
from tools.tims_to_melo.trail_tokens import (
    classify_parsed,
    parse_trail,
    render_trail,
)


def _cell_obs(root: int, quality: str) -> Observation:
    tones = major_triad(root) if quality == "maj" else minor_triad(root)
    return Observation(members=tuple(sorted(tones)), bass=root, label=f"{quality}{root}")


def test_cell_stations_render_base_shape_names_and_single_flip_words() -> None:
    # La minor tonic, Mi major dominant, then R to the relative of Mi.
    observations = [_cell_obs(1, "min"), _cell_obs(2, "maj"), _cell_obs(5, "min")]

    result = fit_trail_v2(observations, params=TrailV2Params())
    text = render_trail(result)

    # The fifth-move tonic-to-dominant stays flip-silent (canon 9.8);
    # the single edge-flip R into the relative is written.
    assert text == "La5 · Mi:Do5 · R@Di:La5"


def test_hexatonic_pole_renders_its_unique_three_flip_word() -> None:
    observations = [_cell_obs(0, "maj"), _cell_obs(-4, "min")]

    result = fit_trail_v2(observations, params=TrailV2Params())
    text = render_trail(result)

    assert text == "Re:Do5 · PLP@Te:La5"


def test_corridor_stack_and_point_set_stations_are_operator_silent() -> None:
    observations = [
        _cell_obs(0, "maj"),
        Observation(members=(1, 4, 7, 10), bass=1, label="dim7"),
        Observation(members=(0, 2, 4, 6), bass=0, label="cluster"),
    ]

    result = fit_trail_v2(observations, params=TrailV2Params())
    text = render_trail(result)
    tokens = [token.strip() for token in text.split("·")]

    assert tokens[0] == "Re:Do5"
    assert len(tokens[1]) == 6 and tokens[1][0].isupper() and tokens[1][1].islower()
    assert tokens[1].endswith(":m3³")
    assert "@" not in tokens[1]  # corridor transit: flip-silent
    assert tokens[2].startswith("?@")  # rule-17 spelled surface
    assert "@" not in tokens[2][2:]


def test_seventh_stations_render_so7_and_ti7_shapes() -> None:
    params = TrailV2Params(seventh_style="analogy")
    observations = [
        Observation(members=dom7_members(0), bass=0, root=0, label="dom7"),
        Observation(members=half_dim7_members(3), bass=3, root=3, label="hdim7"),
    ]

    result = fit_trail_v2(observations, params=params)
    text = render_trail(result)

    # Canon 9.3b (2026-08-11): two seventh stations related by exactly one
    # Childs operation carry it — this pair is his S5(6), Figure 5's F7 -> D
    # half-diminished transposed.
    assert text == "Re:So7 · F.M5m5@Ti7"


def test_point_set_names_list_bass_first_then_ascending_generic_degree() -> None:
    observations = [Observation(members=(0, 1, 2), bass=0, label="cluster")]

    result = fit_trail_v2(observations, params=TrailV2Params())
    text = render_trail(result)

    # Bass Re, then Mi (degree 2 above Re), then La (degree 5 above Re).
    assert text == "?@ReMiLa"


def test_parse_preserves_multi_letter_flip_words_byte_exactly() -> None:
    text = "La5 · PLP@Mi:Do5 · Ti:m3³ · ?@ReMiLa"

    parsed = parse_trail(text)

    assert [station.flip for station in parsed.stations] == ["", "PLP", "", ""]
    assert parsed.stations[0].kind == "cell"
    assert parsed.stations[1].kind == "cell"
    assert parsed.stations[2].kind == "segment"
    assert parsed.stations[3].kind == "pointset"
    assert render_trail(parsed) == text  # byte-exact round trip


def test_fit_render_parse_render_round_trip_is_byte_exact() -> None:
    observations = [
        _cell_obs(1, "min"),
        _cell_obs(2, "maj"),
        Observation(members=(0, 3, 6, 9), bass=0, label="dim7"),
        _cell_obs(1, "min"),
    ]

    result = fit_trail_v2(observations, params=TrailV2Params())
    text = render_trail(result)
    parsed = parse_trail(text)

    assert render_trail(parsed) == text
    reparsed = parse_trail(render_trail(parsed))
    assert [s.kind for s in reparsed.stations] == [s.kind for s in parsed.stations]
    assert [s.tones for s in reparsed.stations] == [s.tones for s in parsed.stations]
    assert [s.flip for s in reparsed.stations] == [s.flip for s in parsed.stations]


def test_parsed_trail_carries_the_classification_inputs() -> None:
    observations = [
        _cell_obs(1, "min"),
        _cell_obs(2, "maj"),
        _cell_obs(5, "min"),
        _cell_obs(2, "maj"),
        _cell_obs(1, "min"),
    ]

    result = fit_trail_v2(
        observations, anchor_start=(1, "min"), anchor_end=(1, "min"),
        params=TrailV2Params(),
    )
    parsed = parse_trail(render_trail(result))
    summary = classify_parsed(parsed, anchor_start=(1, "min"), anchor_end=(1, "min"))

    assert summary["net_displacement"] == result.classification["net_displacement"]
    assert summary["type"] == result.classification["type"]
    assert summary["mode_parity"] in ("same", "flipped")
    assert summary["mode_parity"] == "same"


def test_malformed_trails_are_refused() -> None:
    for bad in ("Q@La5", "La5 ·· Mi:Do5", "PLp@Mi:Do5", ""):
        with pytest.raises(ValueError):
            parse_trail(bad)


def test_a_station_is_an_ordinary_chord_name() -> None:
    """A station on its own shape root is written without a base (`La5`), and
    the base-first form `La:La5`, which the Kernel refuses, is refused here."""
    parsed = parse_trail("La5 · Mi:Do5 · L@Si:La5 · Ri:So7")
    assert [station.name for station in parsed.stations] == ["La5", "Mi:Do5", "Si:La5", "Ri:So7"]
    assert parsed.stations[2].flip == "L"
    for refused in ("La:La5", "La5 · L@So:So7"):
        with pytest.raises(ValueError):
            parse_trail(refused)
