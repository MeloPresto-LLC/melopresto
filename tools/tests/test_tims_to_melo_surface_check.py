# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: does an adopted score surface assert a class the score writes?

Owner principle of 2026-08-07: where the staff and the tonal context support a
valid JiMS chord name, name it, and a prior adjudication is superseded where the
staff says otherwise. The defect this module exists to catch is the one that
produced the fifty-two ruling-8a corrections of 2026-08-06: a correction was
verified by matching pitch classes rather than note classes, so twenty-three of
them assert a note class the score never writes. A note class is a position on
the stack of fifths, so two spellings that sound alike are different objects
there, and a pitch-class test cannot tell them apart.

These tests pin the check itself and the committed records the supersession pass
rewrote.
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.tims_to_melo import surface_check

ADJUDICATIONS = (
    Path(__file__).resolve().parents[2] / "research" / "tims_to_melopresto" / "adjudications.json"
)


# --------------------------------------------------------------------------
# The check itself
# --------------------------------------------------------------------------


def test_a_surface_whose_members_all_sound_exactly_is_clean() -> None:
    report = surface_check.check_surface(
        members=(0, 4, 1), in_span=(0, 1, 4, 5), beside_span=(0, 1, 4, 5)
    )
    assert report["verdict"] == surface_check.EVERY_MEMBER_IN_SPAN
    assert report["unwritten"] == []


def test_a_member_sounding_only_beside_the_span_is_admitted_not_flagged() -> None:
    """The alignment admission of owner decision 2a of 2026-08-05."""
    report = surface_check.check_surface(
        members=(0, 4, 1), in_span=(0, 4), beside_span=(0, 1, 4)
    )
    assert report["verdict"] == surface_check.SURVIVES_UNDER_ALIGNMENT_ADMISSION
    assert report["unwritten"] == []
    assert report["beside_only"] == [1]


def test_a_class_the_score_never_writes_is_flagged_with_the_staff_spelling() -> None:
    """The ruling-8a defect: the pitch sounds, spelled some other way."""
    report = surface_check.check_surface(
        members=(0, 4, -12), in_span=(0, 4, 0), beside_span=(0, 4)
    )
    assert report["verdict"] == surface_check.ASSERTS_CLASS_THE_SCORE_NEVER_WRITES
    assert report["unwritten"] == [-12]
    assert report["staff_spelling"][-12] == 0


def test_a_chromatic_semitone_neighbour_is_not_a_respelling() -> None:
    """Regression lock on the pitch-class conflation of 2026-08-06.

    Seven stack-of-fifths positions is the chromatic semitone (the augmented
    unison, A1) and twelve is the enharmonic comma. A member seven positions
    from a sounding class is a different pitch, so it is neither written nor
    respellable, and no staff spelling may be offered for it.
    """
    report = surface_check.check_surface(
        members=(0, 4, 7), in_span=(0, 4), beside_span=(0, 4)
    )
    assert report["verdict"] == surface_check.ASSERTS_CLASS_THE_SCORE_NEVER_WRITES
    assert report["unwritten"] == [7]
    assert report["staff_spelling"].get(7) is None


def test_two_sounding_spellings_leave_the_respelling_ambiguous() -> None:
    report = surface_check.check_surface(
        members=(0, 4, -12), in_span=(0, 4, -12 + 24), beside_span=()
    )
    assert report["verdict"] == surface_check.ASSERTS_CLASS_THE_SCORE_NEVER_WRITES
    assert report["staff_spelling"].get(-12) is None


def test_respelling_that_duplicates_an_existing_member_is_refused() -> None:
    """Op. 48 No. 2 m. 116: the respelling of the flagged member is already a member."""
    report = surface_check.check_surface(
        members=(0, 4, 16), in_span=(0, 4), beside_span=()
    )
    assert report["verdict"] == surface_check.ASSERTS_CLASS_THE_SCORE_NEVER_WRITES
    assert report["respelled_members"] is None
    assert report["respelling_refused"] == surface_check.RESPELLING_DUPLICATES_A_MEMBER


def test_a_clean_respelling_reports_the_whole_corrected_surface() -> None:
    report = surface_check.check_surface(
        members=(0, 4, -11), in_span=(0, 4, 1), beside_span=()
    )
    assert report["respelled_members"] == [0, 4, 1]
    assert report["respelling_refused"] is None


# --------------------------------------------------------------------------
# The committed records the supersession pass of 2026-08-07 rewrote
# --------------------------------------------------------------------------


def _adopted_surface_entries() -> list:
    doc = json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))
    return [
        entry
        for entry in doc["entries"]
        if (entry.get("adopts") or {}).get("kind") == "score_surface"
        and entry.get("status") == "adopted"
    ]


def _adopted_surfaces() -> dict:
    """The record the converter would apply at each location: the last one."""
    return {
        str(entry["attach"]["source_location"]): entry
        for entry in _adopted_surface_entries()
    }


def test_every_superseded_record_spells_its_members_as_the_staff_does() -> None:
    """Forty-five records are superseded and still adopted; each carries
    distinct staff classes.

    The supersession pass of 2026-08-07 superseded forty-seven. Two of those
    forty-seven were the earlier halves of the two duplicate pairs collapsed on
    the same day, at Bach BWV 1002 Double m. 27 and Schumann Op. 39 No. 10
    m. 25: a second adopted surface stood at each location, agreeing with the
    survivor in root, bass and membership but not in list order, and the
    converter silently used whichever came last. Each is now demoted to a
    recorded historical claim, so it no longer carries an adoption and no
    longer appears in this population. No emitted name changed, because the
    record left standing at each location is the one the converter was already
    using.
    """
    superseded = [
        entry
        for entry in _adopted_surface_entries()
        if (entry.get("claim") or "").startswith("SUPERSEDED")
    ]
    assert len(superseded) == 45
    from_ruling_8a = [
        entry for entry in superseded if "owner ruling 8a," in (entry.get("claim") or "")
    ]
    assert len(from_ruling_8a) == 21
    for entry in superseded:
        members = entry["adopts"]["members_relative"]
        assert len(set(members)) == len(members), entry["adjudication_id"]


def test_the_name_costing_records_stand_with_their_finding_recorded() -> None:
    """Seven surfaces are left as they were because respelling costs a name."""
    held = [
        entry
        for entry in _adopted_surface_entries()
        if "FINDING OF THE SUPERSESSION PASS OF 2026-08-07" in (entry.get("claim") or "")
    ]
    assert len(held) == 7


def test_beethoven_op95_fourth_movement_m104_carries_the_written_surface() -> None:
    entry = _adopted_surfaces()[
        "ABC/harmonies/n11op95_04.harmonies.tsv:mc=105;mn=104;onset=0"
    ]
    assert sorted(entry["adopts"]["members_relative"]) == [-2, 0, 1, 4]


def test_beethoven_op131_first_movement_m60_carries_the_sharpened_surface() -> None:
    entry = _adopted_surfaces()[
        "ABC/harmonies/n14op131_01.harmonies.tsv:mc=61;mn=60;onset=3/4"
    ]
    assert sorted(entry["adopts"]["members_relative"]) == [1, 4, 5, 7]
    assert entry["adopts"]["bass_relative"] == 1


def test_medtner_op48_no2_m116_carries_the_analyser_substitution() -> None:
    entry = _adopted_surfaces()[
        "medtner_tales/harmonies/op48n02.harmonies.tsv:mc=117;mn=116;onset=0"
    ]
    assert sorted(entry["adopts"]["members_relative"]) == [-8, -7, -4, -2, 2]


def test_a_respelling_may_be_admitted_from_beside_the_span() -> None:
    """The alignment admission also admits the unique respelling beside the span."""
    assert surface_check.staff_spelling(-12, in_span=(4,), beside_span=(0, 4)) == 0
    assert surface_check.staff_spelling(-12, in_span=(4,), beside_span=(4,)) is None
