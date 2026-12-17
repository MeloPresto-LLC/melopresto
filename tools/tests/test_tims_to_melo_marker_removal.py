# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Complete marker-state transport preserves deletion as well as addition."""

from tools.tims_to_melo.canonical_records import merge_naming_markers


def test_strip_and_merge_removes_a_marker_cleared_by_the_pipeline() -> None:
    row = {
        "source": "kept",
        "_melo_uniform_displacement_conflict": "12",
        "_melo_membership_evidence": "old",
    }
    merged = merge_naming_markers(
        row,
        {"_melo_membership_evidence": "new", "_melo_displacement_resolved_by_evidence": "true"},
    )
    assert merged == {
        "source": "kept",
        "_melo_membership_evidence": "new",
        "_melo_displacement_resolved_by_evidence": "true",
    }
