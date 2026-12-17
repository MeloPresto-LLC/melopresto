# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from collections import Counter

from tools.musicxml_to_melo.option3_experiment import (
    COHORT_COUNTS,
    TREATMENTS,
    _assign_exact,
)


def test_exact_assignment_keeps_related_scores_together() -> None:
    groups = []
    for group_index, size in enumerate([3, 2, 2, *([1] * 13)]):
        groups.append(
            [
                {
                    "work_id": f"work-{group_index}-{item}",
                    "related_group": f"group-{group_index}",
                }
                for item in range(size)
            ]
        )
    _assign_exact(groups, {"a": 7, "b": 7, "c": 6}, "cohort")
    rows = [row for group in groups for row in group]
    assert Counter(row["cohort"] for row in rows) == Counter({"a": 7, "b": 7, "c": 6})
    assert all(len({row["cohort"] for row in group}) == 1 for group in groups)


def test_preregistered_counts_are_exact() -> None:
    assert sum(COHORT_COUNTS.values()) == 400
    assert COHORT_COUNTS == {"calibration": 40, "learning": 260, "confirmation": 100}
    assert len(TREATMENTS) == 4
