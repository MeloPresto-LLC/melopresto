# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the published RockCorpus adapter."""

from __future__ import annotations

from tools.tims_to_melo.rock import infer_modes, interpret_expanded, parse_expanded
from tools.tims_to_melo.convert_rock import _take_equivalences


def test_expanded_parser_keeps_pitch_changes_and_skips_meter_and_rests() -> None:
    tokens = parse_expanded("Warning: unused rule\n% title\n[G] [4/4] I R | V . . | [E] i |")
    assert [(row.source_key_claim, row.label) for row in tokens] == [("G", "I"), ("G", "V"), ("E", "i")]


def test_mode_is_inferred_from_nearest_tonic_quality() -> None:
    tokens = parse_expanded("[A] i | iv | I | V |")
    decisions = infer_modes(tokens)
    assert [decision.mode for decision in decisions] == ["La-mode", "Do-mode", "Do-mode", "Do-mode"]
    assert decisions[1].status == "contested_equidistant_tonic_quality"
    assert decisions[1].alternatives == ("Do-mode", "La-mode")


def test_span_without_tonic_evidence_preserves_mode_alternatives() -> None:
    decisions = infer_modes(parse_expanded("[F] IV | V |"))
    assert all(decision.status == "inferred_without_tonic_evidence" for decision in decisions)
    assert decisions[0].alternatives == ("Do-mode", "La-mode")


def test_applied_dominant_becomes_melo_transplant() -> None:
    result = interpret_expanded("[C] I | V7/V |")[1]
    assert result.failure is None
    assert result.interpretation is not None
    assert result.interpretation.normalizer_result["name"] == "Re:So7"


def test_inversion_preserves_member_bass() -> None:
    result = interpret_expanded("[C] I | V65 |")[1]
    assert result.interpretation is not None
    assert result.interpretation.normalizer_result["name"] == "So7/3"


def test_explicit_sharp_ninth_is_parsed_as_an_altered_dominant() -> None:
    result = interpret_expanded("[C] I | Id7#9 |", analyst_code="tdc")[1]
    assert result.failure is None
    assert result.interpretation is not None
    assert result.interpretation.native_input["notes_ngen"] == [-4, -2, -1, 2, 7]


def test_documented_v11_is_iv_triad_over_scale_degree_five_bass() -> None:
    result = interpret_expanded("[C] I | V11 |")[1]
    assert result.failure is None
    assert result.interpretation is not None
    native = result.interpretation.native_input
    assert native["notes_ngen"] == [-3, -2, -1, 1]
    assert native["analytical_root_ngen"] == -1
    assert native["bass_ngen"] == -1


def test_bare_ninth_and_alterations_are_typed_separately() -> None:
    fixtures = {
        "Id9": [-4, -2, -1, 0, 2],
        "IV9": [-3, -2, -1, 1, 2],
        "V9": [-3, -1, 0, 1, 3],
        "i9": [-2, -1, 1, 2, 3],
        "V7b9": [-6, -3, -1, 0, 3],
        "bVIb5": [-12, -6, -2],
    }
    for label, expected in fixtures.items():
        result = interpret_expanded(f"[C] I | {label} |", analyst_code="tdc")[1]
        assert result.failure is None, label
        assert result.interpretation is not None, label
        assert result.interpretation.native_input["notes_ngen"] == expected, label


def test_plus_extensions_are_added_not_augmented_or_full_stacks() -> None:
    for label, expected in {
        "V+11": [-2, -1, 0, 3],
        "bIII+9": [-5, -4, -3, -1],
    }.items():
        analyst = "dt" if label == "v11" else "tdc"
        result = interpret_expanded(
            f"[C] I | {label} |", analyst_code=analyst
        )[1]
        assert result.failure is None, label
        assert result.interpretation is not None, label
        assert result.interpretation.native_input["notes_ngen"] == expected, label


def test_lowercase_v11_is_a_minor_eleventh_not_the_corpus_v11_special() -> None:
    result = interpret_expanded("[C] I | v11 |", analyst_code="dt")[1]
    assert result.failure is None
    assert result.interpretation is not None
    assert result.interpretation.native_input["notes_ngen"] == [-4, -3, -2, -1, 0, 1]


def test_analyst_specific_extensions_are_refused_outside_their_dialect() -> None:
    assert interpret_expanded("[C] I | V+11 |", analyst_code="dt")[1].interpretation is None
    assert interpret_expanded("[C] I | ii11 |", analyst_code="dt")[1].interpretation is None
    assert interpret_expanded("[C] I | v11 |", analyst_code="tdc")[1].interpretation is None


def test_living_for_the_city_sharp_ninth_requires_location_evidence() -> None:
    result = interpret_expanded("[C] I | I#9 |", analyst_code="tdc")[1]
    assert result.interpretation is None
    assert "song-specific reviewed surface" in str(result.failure)


def test_unknown_or_contradictory_suffix_remains_an_explicit_refusal() -> None:
    for label in ("V+9b9", "I+11", "ii+9", "V7+11", "I11", "iv11", "II#9", "Ib9", "V11b5"):
        result = interpret_expanded(
            f"[C] I | {label} |", analyst_code="tdc"
        )[1]
        assert result.interpretation is None, label
        assert result.failure is not None, label


def test_fixed_major_flat_seven_becomes_native_seventh_degree_in_la_mode() -> None:
    result = interpret_expanded("[A] i | bVII |")[1]
    assert result.interpretation is not None
    assert result.interpretation.mode == "La-mode"
    assert result.interpretation.normalizer_result["name"] == "So5"


def test_private_equivalence_marker_is_removed_from_refusals_too() -> None:
    tokens = [
        {"normalizer_result": "Named", "_equivalent": True},
        {"normalizer_result": "Unparseable", "_equivalent": False},
    ]
    assert _take_equivalences(tokens) == [True]
    assert all("_equivalent" not in token for token in tokens)
