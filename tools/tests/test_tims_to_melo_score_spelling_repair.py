# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for score-confirmed repair of remote analytical spellings."""

from tools.tims_to_melo.dcml import interpret_harmony_row
from tools.tims_to_melo.score_spelling_repair import (
    score_confirmed_field_spelling_row,
)


def harmony_row() -> dict[str, str]:
    return {
        "globalkey": "C",
        "localkey": "I",
        "label": "I",
        "numeral": "I",
        "form": "",
        "figbass": "",
        "changes": "",
        "relativeroot": "",
        "chord_tones": "1,5,13",
        "root": "1",
        "bass_note": "13",
        "quarterbeats": "4",
        "duration_qb": "1",
    }


def score_note(tpc: int, midi: int) -> dict[str, str]:
    return {
        "quarterbeats": "4",
        "duration_qb": "1",
        "tpc": str(tpc),
        "midi": str(midi),
    }


def test_score_confirmed_enharmonic_repairs_membership_and_bass() -> None:
    row, status = score_confirmed_field_spelling_row(
        harmony_row(),
        [score_note(1, 48), score_note(5, 60)],
    )

    assert status == "score_confirmed_field_spelling_repair"
    assert row["chord_tones"] == "1,5"
    assert row["bass_note"] == "1"
    assert row["root"] == "1"
    assert row["_melo_membership_evidence"] == "score_span_spelling"
    assert row["_melo_bass_evidence"] == "score_span_spelling"
    assert row["_melo_published_chord_tones"] == "1,5,13"


def test_remote_score_spelling_is_not_overwritten() -> None:
    original = harmony_row()
    row, status = score_confirmed_field_spelling_row(
        original,
        [score_note(13, 48), score_note(5, 60)],
    )

    assert status == "published_remote_spelling_retained"
    assert row == original


def test_bass_disagreement_blocks_automatic_repair() -> None:
    original = harmony_row()
    row, status = score_confirmed_field_spelling_row(
        original,
        [score_note(1, 60), score_note(5, 48)],
    )

    assert status == "score_bass_disagrees_with_respelled_published_bass"
    assert row == original


def test_every_member_is_respelled_to_the_score_not_only_the_remote_member() -> None:
    row = harmony_row() | {
        "globalkey": "d",
        "localkey": "i",
        "label": "vii%2/#VII",
        "numeral": "vii",
        "form": "%",
        "figbass": "2",
        "relativeroot": "#VII",
        "chord_tones": "8,10,7,4",
        "root": "10",
        "bass_note": "8",
    }
    repaired, status = score_confirmed_field_spelling_row(
        row,
        [
            score_note(-2, 34),
            score_note(-6, 54),
            score_note(0, 60),
            score_note(-3, 63),
        ],
    )

    assert status == "score_confirmed_field_spelling_repair"
    assert repaired["chord_tones"] == "-8,-5,-4,-2"
    assert repaired["root"] == "-2"
    assert repaired["bass_note"] == "-4"
    assert interpret_harmony_row(repaired).normalizer_result["name"] == "So:Ti7/7"


def test_bass_is_rechecked_when_an_in_field_source_bass_is_respelled() -> None:
    row = harmony_row() | {
        "label": "vii/bii",
        "numeral": "vii",
        "relativeroot": "bii",
        "chord_tones": "-7,-10,-6",
        "root": "-7",
        "bass_note": "-7",
    }
    repaired, status = score_confirmed_field_spelling_row(
        row,
        [score_note(6, 54), score_note(5, 59), score_note(2, 74)],
    )

    assert status == "score_bass_disagrees_with_respelled_published_bass"
    assert repaired == row


def test_augmented_triad_repair_no_longer_overwrites_the_published_root() -> None:
    """The old workaround replaced the published analytical root with the
    contiguous stack base. The root is now preserved verbatim; symmetric rows
    are routed through `score_established_symmetric_row`, which records the
    stack base independently and yields `Fi@Te:M3²` (see
    test_tims_to_melo_symmetric_surface.py)."""
    row = harmony_row() | {
        "globalkey": "a",
        "localkey": "i",
        "label": "#VI+6",
        "numeral": "#VI",
        "form": "+",
        "figbass": "6",
        "chord_tones": "7,11,3",
        "root": "3",
        "bass_note": "7",
    }
    repaired, status = score_confirmed_field_spelling_row(
        row,
        [score_note(-2, 58), score_note(2, 62), score_note(6, 66)],
    )

    assert status == "score_confirmed_field_spelling_repair"
    assert repaired["chord_tones"] == "-5,-1,3"
    assert repaired["root"] == "3"
    assert repaired["bass_note"] == "-5"
    assert "_melo_published_root" not in repaired
    assert "_melo_published_functional_identity" not in repaired
    assert "_melo_published_functional_name" not in repaired
