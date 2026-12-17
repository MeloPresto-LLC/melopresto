# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the frozen Rock/HookTheory identity overlap."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.tims_to_melo.hooktheory_overlap import (
    ROCK_OVERLAP_IDS,
    normalized_slug,
    pair_identity_map,
    resolve_overlap,
)


def test_overlap_population_is_preregistered_at_120_identities() -> None:
    assert len(ROCK_OVERLAP_IDS) == 120
    assert len(set(ROCK_OVERLAP_IDS)) == 120


def test_normalization_does_not_mistake_apostrophe_for_a_word_boundary() -> None:
    assert normalized_slug("A Hard Day's Night") == "a-hard-days-night"


def test_resolution_retains_duplicate_source_slugs_for_one_identity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rock_id = ROCK_OVERLAP_IDS[0]
    rock_list = tmp_path / "rs200.txt"
    rock_list.write_text(f"{rock_id}\t1\t1999\tPrince\t1982\t*\n", encoding="utf-8")
    items = [
        {"hooktheory": {"artist": "prince", "song": "1999"}},
        {"hooktheory": {"artist": "the-prince", "song": "1999"}},
    ]
    # Limit the preregistered population only inside this unit fixture.
    from tools.tims_to_melo import hooktheory_overlap

    monkeypatch.setattr(hooktheory_overlap, "ROCK_OVERLAP_IDS", (rock_id,))
    songs = resolve_overlap(rock_list, items)
    assert len(songs) == 1
    assert len(songs[0].hooktheory_pairs) == 2
    assert set(pair_identity_map(songs).values()) == {rock_id}
