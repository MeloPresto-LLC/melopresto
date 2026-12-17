# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the TiMS-to-MeloPresto stratified pilot report."""

from __future__ import annotations

from tools.tims_to_melo.pilot import summarize


def test_summary_separates_strata_and_result_kinds() -> None:
    rows = [
        {
            "stratum": "common_practice",
            "mode": "Do-mode",
            "transposition_equivalent": True,
            "normalizer_result": {"kind": "Named"},
        },
        {
            "stratum": "common_practice",
            "mode": "La-mode",
            "transposition_equivalent": True,
            "normalizer_result": {"kind": "InsufficientInterpretation"},
        },
        {
            "stratum": "jazz",
            "mode": "La-mode",
            "transposition_equivalent": False,
            "normalizer_result": {"kind": "Named"},
        },
    ]
    summary = summarize(rows)
    assert summary["case_count"] == 3
    assert summary["equivalent_count"] == 2
    assert summary["by_stratum"]["common_practice"]["Named"] == 1
    assert summary["by_stratum"]["common_practice"]["InsufficientInterpretation"] == 1
    assert summary["by_mode"] == {"Do-mode": 1, "La-mode": 2}
