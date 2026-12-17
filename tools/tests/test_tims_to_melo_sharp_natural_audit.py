# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the focused DCML sharp-versus-natural audit."""

from __future__ import annotations

from tools.tims_to_melo.sharp_natural_audit import (
    build_inventory,
    sharp_natural_direction,
)


def detail(published_tpc: int, score_tpc: int, *, status: str = "source_score_tone_conflict_candidate"):
    return {
        "source_spelling_status": status,
        "source_spelling_evidence": {
            "unambiguous_substitutions": [
                {
                    "published_tpc": published_tpc,
                    "score_tpc": score_tpc,
                    "score_tone_sounding_at_start": True,
                    "score_tone_first_attack_offset_qb": "0",
                }
            ]
        },
        "token_id": "dcml:example:piece:published:row:1",
        "work_id": "dcml:example:piece",
        "source_location": "example/harmonies/piece.harmonies.tsv:mc=12;mn=12;onset=3/8",
        "source_label": "bVI(^#2)/III",
    }


def test_exact_sharp_natural_pairs_are_selected_in_both_directions():
    assert sharp_natural_direction(detail(11, 4)) == "published_sharp_score_natural"
    assert sharp_natural_direction(detail(4, 11)) == "published_natural_score_sharp"


def test_other_accidental_and_non_candidate_pairs_are_rejected():
    assert sharp_natural_direction(detail(-3, 4)) is None
    assert sharp_natural_direction(detail(10, 2)) is None
    assert sharp_natural_direction(detail(11, 4, status="no_conflict")) is None


def test_inventory_is_review_ready_and_summarized():
    result = build_inventory({"details": [detail(11, 4), detail(4, 11)]})
    assert result["token_count"] == 2
    assert result["work_count"] == 1
    assert result["direction_counts"] == {
        "published_natural_score_sharp": 1,
        "published_sharp_score_natural": 1,
    }
    assert result["change_annotation_counts"] == {
        "explicit_sharp_in_change_annotation": 1,
        "sharp_present_in_score_only": 1,
    }
    assert result["score_timing_counts"] == {"sounding_at_harmony_start": 2}
    assert result["rows"][0]["adjudication"] == "needs_source_score_review"
    assert result["rows"][0]["corpus_id"] == "example"


def test_root_accidental_is_not_mistaken_for_change_annotation_accidental():
    root_sharp = detail(8, 1)
    root_sharp["source_label"] = "#ivo43(4)"
    result = build_inventory({"details": [root_sharp]})
    assert result["change_annotation_counts"] == {"sharp_implied_by_dcml_expansion": 1}


def test_source_score_adjudication_is_applied_without_replacing_provenance():
    candidate = detail(11, 4)
    result = build_inventory(
        {"details": [candidate]},
        {
            candidate["token_id"]: {
                "adjudication": "engraved_score_confirms_score_natural",
                "evidence_note": "The printed note is E-natural.",
            }
        },
    )
    assert result["adjudication_counts"] == {"engraved_score_confirms_score_natural": 1}
    assert result["rows"][0]["published_tpc"] == 11
    assert result["rows"][0]["score_tpc"] == 4


def test_raw_musescore_encoding_independently_confirms_score_tpc(tmp_path):
    candidate = detail(11, 4)
    score_path = tmp_path / "example" / "MS3" / "piece.mscx"
    score_path.parent.mkdir(parents=True)
    score_path.write_text(
        "<museScore><Score><Staff id='1'>"
        + "".join("<Measure/>" for _ in range(11))
        + "<Measure><voice><Chord><Note><tpc>18</tpc></Note></Chord></voice></Measure>"
        + "</Staff></Score></museScore>",
        encoding="utf-8",
    )
    result = build_inventory({"details": [candidate]}, dcml_root=tmp_path)
    assert result["raw_score_encoding_counts"] == {
        "score_tpc_present_in_raw_mscx_measure": 1
    }
