# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: the two structural blockers cleared on 2026-08-07.

Both chords already had an established, owner-adopted staff surface, and both
were blocked only by the adapter's own machinery.  Evidence and rationale:
`research/tims_to_melopresto/reports/adapter-label-mappings.md`.

- `bvii` in La-mode, minor quality, takes the same shape as the reviewed `vii`
  family: `Re` borrowed from Mi-mode.  The corpus holds three chords in the
  family, and at the only one where the family decides a name — Beethoven
  Op. 59 No. 1 first movement m. 163 — the adopted score surface is the
  subtonic minor triad So-Te-Re that the `vii` family names.

- A symmetric row whose membership has been replaced by an adopted
  score-surface adjudication is score-established already.  Where the
  annotated span alone cannot re-derive every member, the adopted members are
  the score-established surface and the contiguous stack base is read off
  them, so the `@` analytical-root operator names the chord.  Chopin's
  Mazurka Op. 56 No. 3 m. 186 is the corpus chord this clears; a row the span
  CAN establish keeps its span-derived spellings, which is locked below.

- Grieg's Lyric Piece Op. 47 No. 7 needs neither change.  Its six occurrences
  of one sonority name under the existing rules once the C.F. Peters engraving
  authorises dropping the labelled G-sharp the printed page does not show and
  correcting its A-double-sharp to the engraved A-sharp.

Source rows appear here verbatim as literals rather than being read from the
restricted corpus partition, following `test_tims_to_melo_rulings_20260807.py`;
rule `PRIV-002` forbids this unit from naming the restricted partition's path
at all.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.tims_to_melo.convert_dcml import adjudicated_surface_row
from tools.tims_to_melo.dcml import interpret_harmony_row
from tools.tims_to_melo.score_spelling_repair import score_established_symmetric_row

ADJUDICATIONS = (
    Path(__file__).resolve().parents[2] / "research" / "tims_to_melopresto" / "adjudications.json"
)


def row(**overrides: str) -> dict[str, str]:
    base = {
        "globalkey": "a",
        "localkey": "i",
        "label": "",
        "numeral": "",
        "form": "",
        "figbass": "",
        "changes": "",
        "relativeroot": "",
        "chord_tones": "",
        "root": "",
        "bass_note": "",
        "quarterbeats": "4",
        "duration_qb": "1",
    }
    return base | overrides


def entries() -> list[dict]:
    return json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))["entries"]


def adopts_at(adjudication_id: str) -> dict:
    for entry in entries():
        if entry.get("adjudication_id") == adjudication_id:
            return entry["adopts"]
    raise AssertionError(f"no adjudication record {adjudication_id}")


# ---------------------------------------------------------------------------
# The `bvii` family
# ---------------------------------------------------------------------------

#: Beethoven, Quartet Op. 59 No. 1, first movement, m. 163, second half: the
#: source row verbatim.  Local key F minor; the expansion spells G-double-flat,
#: E-double-flat and B-double-flat, none of which the staff sounds.
BEETHOVEN_ROW = {
    "globalkey": "F",
    "localkey": "i",
    "label": "bvii6",
    "numeral": "bvii",
    "form": "",
    "figbass": "6",
    "changes": "",
    "relativeroot": "",
    "chord_tones": "-12, -8, -9",
    "root": "-9",
    "bass_note": "-12",
    "quarterbeats": "650",
    "duration_qb": "2.0",
}

#: The correction adopted on 2026-08-06 from the corpus note table: every
#: member seven stack-of-fifths positions sharpward, giving the E-flat minor
#: triad in first inversion the staff sounds.
BEETHOVEN_ADOPTS = {
    "kind": "score_surface",
    "members_relative": [-5, -2, -1],
    "root_relative": -2,
    "bass_relative": -5,
}


def test_lowered_subtonic_bvii_takes_the_reviewed_vii_shape() -> None:
    interpretation = interpret_harmony_row(
        row(label="bvii", numeral="bvii", chord_tones="-2,-5,-1", root="-2", bass_note="-2")
    )
    assert interpretation.shape_root == "Re"
    assert interpretation.borrowed_from_mode == "Mi-mode"
    assert interpretation.function_status == "reviewed_owner_mapping"
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "So:Re5"


def test_bvii_in_major_stays_contested() -> None:
    """The mapping is reviewed for La-mode only; Do-mode must keep refusing."""
    interpretation = interpret_harmony_row(
        row(
            globalkey="C",
            localkey="I",
            label="bvii",
            numeral="bvii",
            chord_tones="-2,-5,-1",
            root="-2",
            bass_note="-2",
        )
    )
    assert interpretation.function_status != "reviewed_owner_mapping"


def test_beethoven_op59_no1_m163_names_from_its_adopted_surface() -> None:
    interpretation = interpret_harmony_row(
        adjudicated_surface_row(BEETHOVEN_ROW, BEETHOVEN_ADOPTS)
    )
    assert interpretation.shape_root == "Re"
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "So:Re5/3"


def test_beethoven_surface_record_still_stands_as_committed() -> None:
    assert (
        adopts_at("adj:n07op59-1_01-m163-1_2:rebuilt-surface") == BEETHOVEN_ADOPTS
    )


# ---------------------------------------------------------------------------
# A symmetric row the annotated span cannot re-derive but an adjudication has
# ---------------------------------------------------------------------------

#: Chopin, Mazurka Op. 56 No. 3, m. 186, second quarter: the source row
#: verbatim.  Local key C minor; the label states a diminished seventh applied
#: to the Neapolitan, with its root replaced by the lowered second.
CHOPIN_ROW = {
    "globalkey": "c",
    "localkey": "i",
    "label": "viio65(b2)/bII",
    "numeral": "vii",
    "form": "o",
    "figbass": "65",
    "changes": "b2",
    "relativeroot": "bII",
    "chord_tones": "-3, -6, -9, -12",
    "root": "0",
    "bass_note": "-3",
    "quarterbeats": "557",
    "duration_qb": "1.0",
}

#: The note table for the chord's span and its neighbourhood, verbatim.  The
#: span is quarterbeats 557 to 558; C and G-flat sound only within one
#: quarterbeat beside it, which is why the span alone cannot establish the
#: surface and the adopted adjudication must.
CHOPIN_NOTES = [
    {"quarterbeats": "553", "duration_qb": "3.0", "tpc": "1", "midi": "43"},
    {"quarterbeats": "553", "duration_qb": "3.0", "tpc": "-2", "midi": "58"},
    {"quarterbeats": "554", "duration_qb": "2.0", "tpc": "4", "midi": "52"},
    {"quarterbeats": "555", "duration_qb": "1.0", "tpc": "7", "midi": "61"},
    {"quarterbeats": "556", "duration_qb": "0.75", "tpc": "1", "midi": "43"},
    {"quarterbeats": "556", "duration_qb": "2.0", "tpc": "3", "midi": "57"},
    {"quarterbeats": "556", "duration_qb": "2.0", "tpc": "-5", "midi": "61"},
    {"quarterbeats": "2227/4", "duration_qb": "0.25", "tpc": "6", "midi": "42"},
    {"quarterbeats": "557", "duration_qb": "1.0", "tpc": "-3", "midi": "51"},
    {"quarterbeats": "558", "duration_qb": "1.0", "tpc": "-6", "midi": "42"},
    {"quarterbeats": "558", "duration_qb": "1.0", "tpc": "0", "midi": "60"},
    {"quarterbeats": "559", "duration_qb": "1.0", "tpc": "-1", "midi": "41"},
    {"quarterbeats": "559", "duration_qb": "3.0", "tpc": "-4", "midi": "56"},
    {"quarterbeats": "559", "duration_qb": "0.5", "tpc": "0", "midi": "60"},
    {"quarterbeats": "1119/2", "duration_qb": "0.5", "tpc": "-5", "midi": "61"},
]

#: The engraving-confirmed surface adopted on 2026-08-06: C, E-flat, G-flat and
#: A-natural, with the published analytical root C and the bass E-flat.
CHOPIN_ADOPTS = {
    "kind": "score_surface",
    "members_relative": [-6, -3, 0, 3],
    "root_relative": 0,
    "bass_relative": -3,
}


def test_unadjudicated_row_the_span_cannot_establish_still_refuses() -> None:
    """Only an adopted score surface may substitute for the span."""
    _, status = score_established_symmetric_row(CHOPIN_ROW, CHOPIN_NOTES)
    assert status == "one_or_more_members_absent_from_score_span"


def test_span_established_symmetric_surface_is_unchanged() -> None:
    """Regression lock: where the span establishes the surface, it still wins.

    Every member of this synthetic row sounds in the annotated span, so the
    fallback must not fire: the row keeps `score_span_spelling` membership
    evidence and the published status.
    """
    source = row(
        label="viio7",
        numeral="vii",
        form="o",
        figbass="7",
        chord_tones="5,2,-1,-4",
        root="5",
        bass_note="5",
        quarterbeats="0",
        duration_qb="1",
    )
    notes = [
        {"quarterbeats": "0", "duration_qb": "1.0", "tpc": str(tpc), "midi": "60"}
        for tpc in (8, 5, 2, -1)
    ]
    adopted = adjudicated_surface_row(
        source,
        {
            "kind": "score_surface",
            "members_relative": [5, 2, -1, -4],
            "root_relative": 5,
            "bass_relative": 5,
        },
    )
    established, status = score_established_symmetric_row(adopted, notes)
    assert status == "score_established_symmetric_surface"
    assert established["_melo_membership_evidence"] == "score_span_spelling"


def test_chopin_op56_no3_m186_names_from_its_adopted_surface() -> None:
    adopted = adjudicated_surface_row(CHOPIN_ROW, CHOPIN_ADOPTS)
    established, status = score_established_symmetric_row(adopted, CHOPIN_NOTES)
    assert status == "adjudicated_established_symmetric_surface"
    assert established["_melo_application_base_evidence"] == (
        "adjudicated_score_surface_contiguous_stack"
    )
    interpretation = interpret_harmony_row(established)
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "La@Fi:m3³/m5"


def test_chopin_surface_record_still_stands_as_committed() -> None:
    assert adopts_at("adj:bi153-3op56-3-m186-1_4:note-table") == CHOPIN_ADOPTS


# ---------------------------------------------------------------------------
# Grieg Op. 47 No. 7: the engraved three-note surface names without new rules
# ---------------------------------------------------------------------------

#: Grieg, Lyric Piece Op. 47 No. 7 "Elegi", the recurring sonority: the source
#: row verbatim, identical at mm. 7, 15, 45, 53, 84 and 92 apart from its
#: position in time.  Local key B minor; the expansion spells E-sharp,
#: G-sharp, A-double-sharp and D.
GRIEG_ROW = {
    "globalkey": "b",
    "localkey": "i",
    "label": "viio7(#4)/V",
    "numeral": "vii",
    "form": "o",
    "figbass": "7",
    "changes": "#4",
    "relativeroot": "V",
    "chord_tones": "6, 3, 12, -3",
    "root": "6",
    "bass_note": "6",
    "quarterbeats": "12",
    "duration_qb": "2.0",
}

#: The surface the C.F. Peters engraving warrants: G-sharp dropped because the
#: printed page does not show it, and A-double-sharp corrected seven
#: stack-of-fifths positions flatward to the engraved A-sharp.
GRIEG_ADOPTS = {
    "kind": "score_surface",
    "members_relative": [6, 5, -3],
    "root_relative": 6,
    "bass_relative": 6,
    "dropped_members_relative": [3],
}


def test_grieg_op47_no7_engraved_surface_names() -> None:
    interpretation = interpret_harmony_row(
        adjudicated_surface_row(GRIEG_ROW, GRIEG_ADOPTS)
    )
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "Ri:Ti+4,d7"


def test_grieg_label_expansion_alone_still_refuses() -> None:
    """Without the engraving the label's own expansion names nothing."""
    interpretation = interpret_harmony_row(GRIEG_ROW)
    assert interpretation.normalizer_result["kind"] != "Named"


@pytest.mark.parametrize("measure", ["7", "15", "45", "53", "84", "92"])
def test_grieg_records_stand_at_all_six_measures(measure: str) -> None:
    """Each occurrence carries both the engraving record and the surface it warrants."""
    location = (
        "grieg_lyric_pieces/harmonies/op47n07.harmonies.tsv:"
        f"mc={measure};mn={measure};onset=0"
    )
    at_location = [
        entry
        for entry in entries()
        if (entry.get("attach") or {}).get("source_location") == location
    ]
    kinds = {entry["source_kind"] for entry in at_location}
    assert "authoritative_engraving" in kinds
    assert adopts_at(f"adj:op47n07-m{measure}-0:engraved-surface") == GRIEG_ADOPTS
