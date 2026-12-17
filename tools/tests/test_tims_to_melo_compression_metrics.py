# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for chord-compression metric definitions."""

from __future__ import annotations

from collections import Counter

from tools.tims_to_melo.compression_metrics import _coverage_counts, is_apriori


def test_apriori_inventory_accepts_placement_but_not_tails() -> None:
    assert is_apriori("Do5")
    assert is_apriori("Re:So7")
    assert is_apriori("Fi:m3²")
    assert is_apriori("Ti:m3³")
    assert is_apriori("!So7")
    assert not is_apriori("Do5+6")


def test_coverage_counts_use_token_frequency() -> None:
    counts = _coverage_counts(Counter({"Do5": 90, "So7": 9, "Fa5": 1}))
    assert counts == {"N90": 1, "N99": 2, "N100": 3}
