# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for finite-field boundary diagnostics."""

from tools.tims_to_melo.field_fold_analysis import diagnose_positions


def test_in_field_stack_needs_no_fold():
    result = diagnose_positions(notes=[3, 0, -3], root=3, bass=3)
    assert result["classification"] == "in_field"
    assert result["individual_fold_changes_intervals"] is False
    assert result["common_scope_shifts"] == [0]


def test_uniformly_displaced_stack_folds_without_changing_intervals():
    result = diagnose_positions(notes=[15, 12, 11], root=15, bass=15)
    assert result["classification"] == "uniform_fold_preserves_intervals"
    assert result["individual_fold_changes_intervals"] is False
    assert result["individual_folded_notes"] == [3, 0, -1]
    assert result["common_scope_shifts"] == [-12]


def test_boundary_crossing_stack_is_not_equivalent_to_independent_folding():
    result = diagnose_positions(notes=[11, 8, 5], root=11, bass=11)
    assert result["classification"] == "mixed_fold_changes_intervals"
    assert result["individual_fold_changes_intervals"] is True
    assert result["individual_folded_notes"] == [-1, 8, 5]
    assert result["common_scope_shifts"] == [-12]
    assert result["common_shifted_notes"] == [-1, -4, -7]


def test_a_wider_source_set_has_no_coherent_representative_in_the_field():
    result = diagnose_positions(notes=[-10, 11], root=-10, bass=-10)
    assert result["classification"] == "no_common_field_representative"
    assert result["individual_fold_changes_intervals"] is True
    assert result["common_scope_shifts"] == []
    assert result["common_shifted_notes"] is None


def test_an_in_field_lattice_set_is_not_respelt_to_match_another_shape():
    result = diagnose_positions(notes=[-1, 8, 5], root=-1, bass=-1)
    assert result["classification"] == "in_field"
    assert result["individual_folded_notes"] == [-1, 8, 5]
    assert result["common_scope_shifts"] == [0]
