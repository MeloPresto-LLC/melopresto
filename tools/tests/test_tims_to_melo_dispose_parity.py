# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the disposition-parity measurement.

The measurement exists because the disposition tool was found on 2026-08-08 to
be missing four rules the converter applies, and reported chords as unnameable
that the corpus had named. These tests pin that the measurement notices each
way the two front ends can disagree.
"""

from __future__ import annotations

import json

from tools.tims_to_melo.dispose_parity import compare, expected_names, main

LOC_A = "a/harmonies/p.harmonies.tsv:mc=1;mn=1;onset=0"
LOC_B = "a/harmonies/p.harmonies.tsv:mc=2;mn=2;onset=0"
LOC_C = "a/harmonies/p.harmonies.tsv:mc=3;mn=3;onset=0"

#: Comparison is keyed by token identifier, never by source location. A
#: location is not unique: 49 of them in the Distant Listening conversion carry
#: two harmony rows, sharing measure, measure number and onset while differing
#: in staff or duration.
TOK_A, TOK_B, TOK_C = "w:published:row:1", "w:published:row:2", "w:published:row:3"


def _record(token_id, name, location=LOC_A, **extra):
    disposition = {"name": name, "outcome": "named" if name else "refused"}
    disposition.update(extra)
    return {
        "chord_id": token_id,
        "source_location": location,
        "disposition": disposition,
    }


def test_an_agreeing_tool_scores_full_marks():
    result = compare(
        [_record(TOK_A, "De:So7"), _record(TOK_B, "Fy:m33")],
        {TOK_A: "De:So7", TOK_B: "Fy:m33"},
    )
    assert result["agreed"] == 2
    assert result["disagreed"] == 0
    assert result["agreement"] == 1.0


def test_a_tool_that_refuses_a_named_chord_is_counted_and_explained():
    """The exact failure of 2026-08-08: a confident wrong answer."""
    result = compare(
        [_record(TOK_A, None, failing_condition="off_field_member")],
        {TOK_A: "De:So7"},
    )
    assert result["agreed"] == 0
    assert result["causes"] == {"off_field_member": 1}
    assert result["disagreements"][0]["corpus_name"] == "De:So7"


def test_a_tool_that_gives_a_different_name_is_counted_separately():
    """A different name is a different failure from no name at all."""
    result = compare([_record(TOK_A, "?@DeMeSeTu")], {TOK_A: "De:So7"})
    assert result["causes"] == {"different_name": 1}


def test_chords_the_corpus_has_not_named_are_not_compared():
    """The residue is not a parity failure; there is nothing to agree with."""
    result = compare([_record(TOK_C, None)], {TOK_A: "De:So7"})
    assert result["compared"] == 0
    assert result["agreement"] is None


def test_expected_names_reads_the_canonical_partition(tmp_path):
    tokens = tmp_path / "chord-tokens.json"
    tokens.write_text(
        json.dumps(
            {
                "schema_version": "melo-tims-to-melo/v1", "rows": [
                    {"token_id": TOK_A, "canonical_melo_name": "De:So7"},
                    {"token_id": TOK_B, "canonical_melo_name": None},
                ]
            }
        ),
        encoding="utf-8",
    )
    assert expected_names(tokens, [TOK_A, TOK_B]) == {TOK_A: "De:So7"}


def test_the_gate_fails_below_the_required_agreement(tmp_path, capsys):
    records = tmp_path / "records.json"
    records.write_text(json.dumps({"schema_version": "melo-tims-to-melo/v1", "rows": [_record(TOK_A, "wrong")]}), encoding="utf-8")
    tokens = tmp_path / "chord-tokens.json"
    tokens.write_text(
        json.dumps({"schema_version": "melo-tims-to-melo/v1", "rows": [{"token_id": TOK_A, "canonical_melo_name": "De:So7"}]}),
        encoding="utf-8",
    )
    assert main([str(records), str(tokens), "--require-agreement", "0.9"]) == 1
    assert "below the required" in capsys.readouterr().err


def test_the_gate_passes_at_or_above_the_required_agreement(tmp_path):
    records = tmp_path / "records.json"
    records.write_text(json.dumps({"schema_version": "melo-tims-to-melo/v1", "rows": [_record(TOK_A, "De:So7")]}), encoding="utf-8")
    tokens = tmp_path / "chord-tokens.json"
    tokens.write_text(
        json.dumps({"schema_version": "melo-tims-to-melo/v1", "rows": [{"token_id": TOK_A, "canonical_melo_name": "De:So7"}]}),
        encoding="utf-8",
    )
    assert main([str(records), str(tokens), "--require-agreement", "1.0"]) == 0


def test_two_rows_sharing_a_location_are_compared_separately():
    """The measurement bug found on 2026-08-08 by a random corpus-wide probe.

    Mahler's Kindertotenlieder I, m. 67 onset 0, carries two harmony rows. The
    tool named one of them and the measurement compared that name against the
    other row's, reporting the only disagreement in an 800-chord sample. It was
    an artefact of the measurement, not a divergence in the pipeline.
    """
    result = compare(
        [
            _record(TOK_A, "La+4,5/4", location=LOC_A),
            _record(TOK_B, "La5/3", location=LOC_A),
        ],
        {TOK_A: "La+4,5/4", TOK_B: "La5/3"},
    )
    assert result["agreed"] == 2
    assert result["disagreed"] == 0
