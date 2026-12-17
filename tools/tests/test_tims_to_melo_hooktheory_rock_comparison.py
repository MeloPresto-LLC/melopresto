# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for HookTheory/Rock Corpus analytical comparison."""

from __future__ import annotations

from tools.tims_to_melo.hooktheory_rock_comparison import (
    alignment_is_accepted,
    classify_pair,
    classify_name_difference,
    local_align_roots,
)


def test_local_alignment_finds_an_excerpt_inside_a_full_analysis() -> None:
    alignment = local_align_roots([10, 6, 3, 11, 9], [2, 10, 6, 3, 11, 9, 10])
    assert alignment.pairs == ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5))
    assert alignment.root_agreement == 1.0


def test_classification_separates_quality_from_root_disagreement() -> None:
    assert classify_pair(0, {0, 4, 7}, 0, {0, 3, 7}) == (
        "root_agrees_third_membership_differs"
    )
    assert classify_pair(0, {0, 4, 7}, 2, {2, 6, 9}) == "root_differs"
    assert classify_pair(0, {0, 4, 7}, 0, {0, 4, 7}) == "pitch_class_surface_agrees"


def test_alignment_gate_refuses_short_or_weak_coincidences() -> None:
    strong = local_align_roots([0, 5, 7, 0], [9, 0, 5, 7, 0, 2])
    short = local_align_roots([0, 5, 7], [9, 0, 5, 7, 2])
    assert alignment_is_accepted(strong, excerpt_length=4)
    assert not alignment_is_accepted(short, excerpt_length=3)


def test_name_difference_keeps_mode_function_and_coverage_separate() -> None:
    assert classify_name_difference("Do5", "La5", "Do-mode", "La-mode", -2, 1) == "name_differs_mode"
    assert classify_name_difference("Do5", "So:Do5", "Do-mode", "Do-mode", -2, -2) == "name_differs_function_shape"
    assert classify_name_difference(None, "Do5", "Do-mode", "Do-mode", None, -2) == "naming_coverage_differs"
    assert classify_name_difference(
        "Do5", "So5", "Do-mode", "Do-mode", -2, -1, 0, 7
    ) == "name_differs_tonal_center"


def test_comparison_ignores_other_corpora_in_shared_authority(tmp_path):
    from tools.tims_to_melo.compare_hooktheory_rock import compare, _named
    from tools.tims_to_melo.stream_rows import write
    data = tmp_path / 'data'
    write(data / 'works.json', [{'corpus_id': 'distant-listening-corpus', 'work_id': 'dcml:piece'}])
    write(data / 'chord-tokens.json', [{'corpus_id': 'distant-listening-corpus', 'source_location': 'not a Hooktheory ordinal'}])
    write(data / 'regions.json', [])
    _, summary = compare(tmp_path, tmp_path)
    assert summary['hooktheory_chord_count'] == 0
    assert summary['overlap_identity_count'] == 0
    assert _named({'normalizer_result': 'DocumentedUnknown', 'canonical_melo_name': '?@TeReFa'}) == '?@TeReFa'
