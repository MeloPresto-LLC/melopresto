# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: the owner rulings of 2026-08-07 on corrected expansions.

Ruling 1a overturns the seven-position correction adopted at Medtner Op. 8
No. 1 m. 48 on 2026-08-06, because that correction asserted two note classes
the annotated span never sounds and left the chord unnameable, and adopts the
one-position correction, which lands entirely inside the span. Ruling 2a
adopts nineteen further corrections from the weaker tiers of the mirror and
augmented-sixth sweeps, each one where every corrected member that sounds
matches the staff, none is contradicted, and the corrected surface names.

These tests pin the Medtner case end to end and pin the committed records, so
neither the overturn nor the nineteen adoptions can be silently undone.
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.tims_to_melo.convert_dcml import adjudicated_surface_row
from tools.tims_to_melo.dcml import interpret_harmony_row

ADJUDICATIONS = (
    Path(__file__).resolve().parents[2] / "research" / "tims_to_melopresto" / "adjudications.json"
)

MEDTNER_LOCATION = "medtner_tales/harmonies/op08n01.harmonies.tsv:mc=48;mn=48;onset=3/8"
MEDTNER_RECORD_ID = "adj:medtner_tales-op08n01-mc48-mn48-onset3/8:corrected-expansion"

#: Medtner, Skazka Op. 8 No. 1, m. 48, fourth eighth: the source row verbatim.
MEDTNER_ROW = {
    "globalkey": "c",
    "localkey": "iv",
    "label": "#viio65/V",
    "numeral": "vii",
    "form": "o",
    "figbass": "65",
    "changes": "",
    "relativeroot": "V",
    "chord_tones": "3, 0, -3, 6",
    "root": "6",
    "bass_note": "3",
    "quarterbeats": "191/2",
    "duration_qb": "0.5",
}

#: The correction adopted on 2026-08-06 and overturned by ruling 1a: every
#: member, root, and bass seven stack-of-fifths positions sharpward, giving
#: D-sharp, F-sharp, A, B-sharp.
SEVEN_POSITION_ADOPTS = {
    "kind": "score_surface",
    "members_relative": [10, 7, 4, 13],
    "root_relative": 13,
    "bass_relative": 10,
}

#: The correction ruling 1a adopts in its place: one stack-of-fifths position
#: sharpward, giving E-flat, C, A, F-sharp, which the staff sounds exactly.
ONE_POSITION_ADOPTS = {
    "kind": "score_surface",
    "members_relative": [4, 1, -2, 7],
    "root_relative": 7,
    "bass_relative": 4,
}

#: The nineteen locations ruling 2a adopts, one corrected-expansion record each.
RULING_2A_LOCATIONS = frozenset(
    {
        "ABC/harmonies/n03op18-3_04.harmonies.tsv:mc=20;mn=19;onset=0",
        "ABC/harmonies/n04op18-4_02.harmonies.tsv:mc=124;mn=124;onset=1/8",
        "ABC/harmonies/n08op59-2_04.harmonies.tsv:mc=211;mn=211;onset=3/4",
        "ABC/harmonies/n12op127_02.harmonies.tsv:mc=34;mn=32;onset=1/4",
        "ABC/harmonies/n13op130_06.harmonies.tsv:mc=376;mn=371;onset=1/4",
        "cpe_bach_keyboard/harmonies/wq50n02c.harmonies.tsv:mc=84;mn=84;onset=1/4",
        "debussy_suite_bergamasque/harmonies/l075-04_suite_passepied.harmonies.tsv:mc=39;mn=39;onset=1/2",
        "debussy_suite_bergamasque/harmonies/l075-04_suite_passepied.harmonies.tsv:mc=41;mn=41;onset=1/2",
        "debussy_suite_bergamasque/harmonies/l075-04_suite_passepied.harmonies.tsv:mc=138;mn=138;onset=1/2",
        "debussy_suite_bergamasque/harmonies/l075-04_suite_passepied.harmonies.tsv:mc=140;mn=140;onset=1/2",
        "grieg_lyric_pieces/harmonies/op38n03.harmonies.tsv:mc=42;mn=42;onset=1/2",
        "grieg_lyric_pieces/harmonies/op68n06.harmonies.tsv:mc=56;mn=56;onset=0",
        "grieg_lyric_pieces/harmonies/op68n06.harmonies.tsv:mc=128;mn=128;onset=0",
        "liszt_pelerinage/harmonies/160.06_Vallee_dObermann.harmonies.tsv:mc=71;mn=68;onset=1/2",
        "liszt_pelerinage/harmonies/160.06_Vallee_dObermann.harmonies.tsv:mc=73;mn=70;onset=1/2",
        "liszt_pelerinage/harmonies/162.02_Canzone.harmonies.tsv:mc=57;mn=57;onset=0",
        "mahler_kindertotenlieder/harmonies/kindertotenlieder_03_wenn_dein_mutterlein.harmonies.tsv:mc=58;mn=58;onset=0",
        "medtner_tales/harmonies/op48n01.harmonies.tsv:mc=339;mn=338;onset=0",
        "mendelssohn_quartets/harmonies/02op13b.harmonies.tsv:mc=33;mn=33;onset=1/2",
    }
)


def _entries() -> list[dict]:
    return json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))["entries"]


def test_seven_position_correction_leaves_the_medtner_chord_unnameable() -> None:
    overturned = interpret_harmony_row(
        adjudicated_surface_row(MEDTNER_ROW, SEVEN_POSITION_ADOPTS)
    )
    assert overturned.normalizer_result["kind"] == "Unparseable"
    assert "field-crossing" in overturned.normalizer_result["detail"]


def test_one_position_correction_names_the_medtner_diminished_seventh() -> None:
    adopted = interpret_harmony_row(
        adjudicated_surface_row(MEDTNER_ROW, ONE_POSITION_ADOPTS)
    )
    assert adopted.normalizer_result["kind"] == "Named"
    assert adopted.normalizer_result["name"] == "Li:m3³/m3"


def test_ruling_1a_record_carries_the_one_position_correction() -> None:
    record = next(
        entry for entry in _entries() if entry["adjudication_id"] == MEDTNER_RECORD_ID
    )
    assert record["status"] == "adopted"
    assert record["attach"]["source_location"] == MEDTNER_LOCATION
    assert record["adopts"] == ONE_POSITION_ADOPTS
    assert "owner ruling 1a of 2026-08-07" in record["claim"].lower()


def test_ruling_2a_adoptions_are_committed_at_every_reviewed_location() -> None:
    adopted = {
        entry["attach"]["source_location"]
        for entry in _entries()
        if entry["adjudication_id"].endswith(":corrected-expansion")
        and entry.get("status") == "adopted"
        and "owner ruling 2a of 2026-08-07" in entry["claim"].lower()
    }
    assert adopted == RULING_2A_LOCATIONS


def test_ruling_2a_adoptions_are_score_surface_records_with_root_and_bass() -> None:
    for entry in _entries():
        if "owner ruling 2a of 2026-08-07" not in entry.get("claim", "").lower():
            continue
        adopts = entry["adopts"]
        assert adopts["kind"] == "score_surface"
        assert adopts["members_relative"]
        assert isinstance(adopts["root_relative"], int)
        assert isinstance(adopts["bass_relative"], int)
        assert entry["source_kind"] == "corpus_note_table"


def test_mendelssohn_correction_names_from_its_committed_record() -> None:
    """One ruling-2a adoption pinned end to end, through its committed record.

    Mendelssohn, Op. 13 second movement, m. 33, third eighth. The declared
    expansion asserts E, which the staff never sounds while it does sound the
    E-flat a chromatic semitone below; the adopted correction lowers that one
    member and the corrected surface names.
    """
    record = next(
        entry
        for entry in _entries()
        if entry["attach"].get("source_location")
        == "mendelssohn_quartets/harmonies/02op13b.harmonies.tsv:mc=33;mn=33;onset=1/2"
        and entry["adjudication_id"].endswith(":corrected-expansion")
    )
    row = {
        "globalkey": "F",
        "localkey": "vi",
        "label": "viio7(4)/VII",
        "numeral": "vii",
        "form": "o",
        "figbass": "7",
        "changes": "4",
        "relativeroot": "VII",
        "chord_tones": "3, 2, -3, -6",
        "root": "3",
        "bass_note": "3",
        "quarterbeats": "98",
        "duration_qb": "0.5",
    }
    declared = interpret_harmony_row(row)
    assert declared.normalizer_result["name"] == "Fi:Ti+4,5,d7"
    named = interpret_harmony_row(adjudicated_surface_row(row, record["adopts"]))
    assert named.normalizer_result["kind"] == "Named"
    assert named.normalizer_result["name"] == "Fi:Ti+d4,5,d7"
