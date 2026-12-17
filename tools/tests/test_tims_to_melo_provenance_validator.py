# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the layered DCML-to-MeloPresto provenance validator."""

from __future__ import annotations

from tools.tims_to_melo.provenance_validator import build_provenance_audit


TOKEN = "dcml:example:piece:published:row:1"


def audit_row(*, adjudication="engraved_score_confirms_score_natural"):
    return {
        "token_id": TOKEN,
        "work_id": "dcml:example:piece",
        "corpus_id": "example",
        "source_location": "example/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0",
        "source_label": "bVI(^#2)/III",
        "published_tpc": "11",
        "score_tpc": "4",
        "raw_score_encoding_status": "score_tpc_present_in_raw_mscx_measure",
        "adjudication": adjudication,
        "evidence_note": "The engraving confirms E-natural.",
    }


def ms3_row():
    return {
        "token_id": TOKEN,
        "replacement_validation_status": "replacement_tone_absent_from_score_segment",
        "expansion_reproduction_status": "stored_expansion_matches_current_ms3",
        "stored_chord_tpcs": "-5,-4,11",
        "recomputed_chord_tpcs": "-5,-4,11",
        "asserted_replacement_tpcs": "11",
        "observed_tpcs": "-5,-4,4",
        "missing_replacement_tpcs": "11",
    }


def harmonic_detail():
    return {
        "token_id": TOKEN,
        "source_spelling_evidence": {
            "published_absolute_tpcs": [-5, -4, 11],
            "observed_absolute_tpcs": [-5, -4, 4],
            "unambiguous_substitutions": [
                {"published_tpc": 11, "score_tpc": 4}
            ],
        },
        "published_surface_result": "Unnameable",
        "score_surface_result": "Named",
    }


def test_confirmed_engraving_locates_first_failure_after_ms3_expansion():
    result = build_provenance_audit(
        [audit_row()], [ms3_row()], [harmonic_detail()]
    )

    row = result["rows"][0]
    assert row["first_failing_boundary"] == "dcml_annotation_semantics_to_score"
    assert row["engraving_to_raw_score_status"] == "confirmed_equal"
    assert row["raw_score_to_notes_table_status"] == "confirmed_equal"
    assert row["stored_to_current_ms3_expansion_status"] == "confirmed_equal"
    assert row["upstream_to_melo_evidence_status"] == "confirmed_preserved"


def test_unreviewed_engraving_keeps_the_same_boundary_as_a_candidate():
    result = build_provenance_audit(
        [audit_row(adjudication="needs_source_score_review")],
        [ms3_row()],
        [harmonic_detail()],
    )

    assert (
        result["rows"][0]["first_failing_boundary"]
        == "dcml_annotation_semantics_to_score_candidate"
    )
    assert result["summary"]["engraved_confirmation_count"] == 0


def test_missing_layer_never_gets_silently_promoted_to_confirmation():
    result = build_provenance_audit([audit_row()], [], [harmonic_detail()])

    row = result["rows"][0]
    assert row["first_failing_boundary"] == "ms3_validation_evidence_missing"
    assert row["stored_to_current_ms3_expansion_status"] == "not_tested"
