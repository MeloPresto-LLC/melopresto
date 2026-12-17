# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for exact-field assessment of return-supported tonicizations."""

from tools.tims_to_melo.tonicization_field_analysis import (
    absent_tone_diagnosis,
    field_status,
    fold_delta_pattern,
    spelling_evidence_status,
    tonal_event_reaudit_status,
)


def test_flatward_crossing_requires_interval_damaging_independent_folds() -> None:
    positions = [-11, -8, -5, -2]

    assert fold_delta_pattern(positions) == (0, 12)
    assert field_status(positions) == "mixed_fold_would_change_lattice_intervals"


def test_sharpward_crossing_requires_interval_damaging_independent_folds() -> None:
    positions = [5, 7, 8, 11]

    assert fold_delta_pattern(positions) == (-12, 0)
    assert field_status(positions) == "mixed_fold_would_change_lattice_intervals"


def test_in_field_event_chord_needs_no_repair() -> None:
    positions = [-8, -5, -2, 1]

    assert fold_delta_pattern(positions) == (0,)
    assert field_status(positions) == "exactly_representable"


def test_score_confirmed_remote_spelling_is_distinct_from_folded_enharmonic() -> None:
    assert spelling_evidence_status({11}, {11}) == "score_confirmed_remote"
    assert spelling_evidence_status({11}, {-1}) == "score_confirmed_near_enharmonic"
    assert spelling_evidence_status({11}, {-1, 11}) == "score_confirmed_remote_and_enharmonic"
    assert spelling_evidence_status({11}, {0}) == "expanded_tone_absent"


def test_absent_root_is_an_analytical_skeleton_case() -> None:
    assert absent_tone_diagnosis(
        remote_positions={11},
        expected_positions={-7, -4, 0, 4, 11},
        observed_positions={-7, -4, 0, 4},
        analytical_root=11,
        adjacent_positions=set(),
    ) == "omitted_analytical_root"


def test_adjacent_missing_tone_is_a_span_alignment_candidate() -> None:
    assert absent_tone_diagnosis(
        remote_positions={-11},
        expected_positions={-11, -4, 0, 3},
        observed_positions={-4, 0, 3},
        analytical_root=0,
        adjacent_positions={-11},
    ) == "span_alignment_candidate"


def test_isolated_absent_member_is_an_incomplete_surface_sonority() -> None:
    assert absent_tone_diagnosis(
        remote_positions={12},
        expected_positions={-2, 1, 5, 12},
        observed_positions={-2, 1, 5},
        analytical_root=-2,
        adjacent_positions=set(),
    ) == "omitted_chord_member"


def test_remote_spelling_reaudit_distinguishes_return_and_modulation() -> None:
    assert tonal_event_reaudit_status(
        {"evidence_supported_nature": "tonicization_supported_by_score_return"}
    ) == "return_confirmed_tonicization"
    assert tonal_event_reaudit_status(
        {"evidence_supported_nature": "unnotated_modulation_supported_by_score"}
    ) == "unnotated_modulation_candidate"
    assert tonal_event_reaudit_status(
        {"evidence_supported_nature": "tonicization_supported_by_return"}
    ) == "tonal_event_evidence_unresolved"
