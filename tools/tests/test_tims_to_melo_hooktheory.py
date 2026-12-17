# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the licensed Sheet Sage HookTheory adapter."""

from __future__ import annotations

from tools.tims_to_melo.hooktheory import (
    interpret_harmony,
    mode_from_scale_intervals,
    spelling_candidates,
)


def test_the_seven_diatonic_interval_patterns_map_to_melo_modes() -> None:
    assert mode_from_scale_intervals([2, 2, 1, 2, 2, 2]) == "Do-mode"
    assert mode_from_scale_intervals([2, 1, 2, 2, 2, 1]) == "Re-mode"
    assert mode_from_scale_intervals([2, 1, 2, 2, 1, 2]) == "La-mode"


def test_non_diatonic_scale_is_retained_as_an_explicit_refusal() -> None:
    assert mode_from_scale_intervals([2, 2, 2, 2, 2, 1]) is None


def test_pitch_class_spelling_exposes_enharmonic_alternatives() -> None:
    candidates = spelling_candidates(6)
    assert -6 in candidates
    assert 6 in candidates


def test_major_triad_is_an_analytical_encoding_not_a_performed_surface() -> None:
    result = interpret_harmony(
        {
            "onset": 0,
            "offset": 2,
            "root_pitch_class": 10,
            "root_position_intervals": [4, 3],
            "inversion": 0,
        },
        tonic_pitch_class=10,
        scale_degree_intervals=[2, 2, 1, 2, 2, 2],
    )
    assert result.failure is None
    assert result.interpretation is not None
    assert result.interpretation.normalizer_result["name"] == "Do5"
    assert result.membership_status == "annotator_encoded_harmony_not_performed_surface"
    assert result.spelling_status == "inferred_from_pitch_class"


def test_non_diatonic_root_fifth_keeps_the_third_absent_and_exposes_name_gap() -> None:
    result = interpret_harmony(
        {
            "onset": 0,
            "offset": 1,
            "root_pitch_class": 9,
            "root_position_intervals": [7],
            "inversion": 0,
        },
        tonic_pitch_class=10,
        scale_degree_intervals=[2, 1, 2, 2, 1, 2],
    )
    assert result.failure is None
    assert result.interpretation is not None
    assert result.interpretation.native_input["notes_ngen"] == [6, 7]
    assert result.interpretation.native_input["analytical_root_ngen"] == 6
    assert result.interpretation.normalizer_result["kind"] == "DocumentedUnknown"
    assert result.interpretation.normalizer_result["name"].startswith("?@")


def test_bad_inversion_refuses_instead_of_guessing_a_bass() -> None:
    result = interpret_harmony(
        {
            "onset": 0,
            "offset": 1,
            "root_pitch_class": 0,
            "root_position_intervals": [4, 3],
            "inversion": 4,
        },
        tonic_pitch_class=0,
        scale_degree_intervals=[2, 2, 1, 2, 2, 2],
    )
    assert result.interpretation is None
    assert "inversion" in (result.failure or "")
