# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for separating symmetric-stack base, analytical root, and bass."""

from tools.tims_to_melo.symmetric_stack_analysis import (
    classify_bass_relationship,
    classify_root_relationship,
    contiguous_stack_base,
    symmetric_family,
)


def test_augmented_stack_has_an_independent_written_base() -> None:
    members = (-4, 0, 4)

    assert symmetric_family(members) == "M3²"
    assert contiguous_stack_base(members, "M3²") == -4
    assert classify_root_relationship(members, -4, 4) == (
        "analytical_root_is_nonbase_stack_member"
    )


def test_diminished_stack_runs_leftward_from_its_written_base() -> None:
    members = (-4, -1, 2, 5)

    assert symmetric_family(members) == "m3³"
    assert contiguous_stack_base(members, "m3³") == 5
    assert classify_root_relationship(members, 5, 5) == (
        "analytical_root_equals_stack_base"
    )


def test_noncontiguous_enharmonic_spelling_has_no_written_stack_base() -> None:
    members = (-4, 11, 2, 5)

    assert symmetric_family(members) == "m3³"
    assert contiguous_stack_base(members, "m3³") is None
    assert classify_root_relationship(members, None, 2) == (
        "score_spelling_has_no_contiguous_stack_base"
    )


def test_matching_root_and_stack_base_are_reported_separately_from_bass() -> None:
    members = (-4, 0, 4)

    assert classify_root_relationship(members, -4, -4) == (
        "analytical_root_equals_stack_base"
    )
    assert classify_bass_relationship(members, -4, 4) == (
        "bass_is_nonbase_stack_member"
    )
