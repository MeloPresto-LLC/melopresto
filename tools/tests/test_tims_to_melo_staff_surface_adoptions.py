# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: staff-spelling surface adoptions (owner decision 1a, 2026-08-05).

Thirteen enharmonic-divergence chains from the data-chain audit sound every
expansion pitch class with exactly one staff spelling in the annotated span.
Adopting that spelling through score_surface adjudication records names each
chord in bounds; without adoption the declared expansion refuses. These tests
pin the flagship Grieg case end to end and the committed adjudication records.
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.tims_to_melo.convert_dcml import adjudicated_surface_row
from tools.tims_to_melo.dcml import interpret_harmony_row

ADJUDICATIONS = (
    Path(__file__).resolve().parents[2] / "research" / "tims_to_melopresto" / "adjudications.json"
)

GRIEG_ROW = {
    "globalkey": "e",
    "localkey": "i",
    "label": "viio7/#VII",
    "numeral": "vii",
    "form": "o",
    "figbass": "7",
    "changes": "",
    "relativeroot": "#VII",
    "chord_tones": "10, 7, 4, 1",
    "root": "10",
    "bass_note": "10",
    "quarterbeats": "84",
    "duration_qb": "6.0",
}

GRIEG_ADOPTS = {
    "kind": "score_surface",
    "members_relative": [-2, -5, -8, -11],
    "root_relative": -2,
    "bass_relative": -2,
}


def test_declared_grieg_expansion_refuses_as_field_crossing() -> None:
    declared = interpret_harmony_row(GRIEG_ROW)
    assert declared.normalizer_result["kind"] == "Unparseable"
    assert "field-crossing" in declared.normalizer_result["detail"]


def test_adopted_grieg_staff_surface_names_the_minor_third_stack() -> None:
    adopted = interpret_harmony_row(adjudicated_surface_row(GRIEG_ROW, GRIEG_ADOPTS))
    assert adopted.normalizer_result["kind"] == "Named"
    assert adopted.normalizer_result["name"] == "So:m3³"


def test_note_table_surface_adoption_records_are_committed() -> None:
    doc = json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))
    note_table = [
        entry
        for entry in doc["entries"]
        if entry["adjudication_id"].endswith(":note-table")
        and entry.get("source_kind") == "corpus_note_table"
        and (entry.get("adopts") or {}).get("kind") == "score_surface"
    ]
    # Nine Medtner Op. 42/1 mm. 51-54 records, the thirteen staff-spelling
    # adoptions, and the five contradicted-chain staff repairs of 2026-08-05,
    # plus the thirty rebuilt staff surfaces of the residue walk of 2026-08-06
    # (`research/tims_to_melopresto/reports/residue-walk.md`).
    assert len(note_table) == 57
    assert all(entry["status"] == "adopted" for entry in note_table)
    locations = {entry["attach"]["source_location"] for entry in note_table}
    assert (
        "grieg_lyric_pieces/harmonies/op54n05.harmonies.tsv:mc=29;mn=29;onset=0"
        in locations
    )
