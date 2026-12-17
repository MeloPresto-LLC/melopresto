# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import pytest

from tools.musicxml_to_melo.mt_satb_review_results import aggregate_reviews, validate_reviews


def _decision(case_id: str, outcome: str) -> dict:
    return {
        "case_id": case_id,
        "outcome": outcome,
        "modulation_reading": ["candidate tonic persists in the sounding harmony"],
        "tonicization_reading": ["the prior tonic remains structurally governing"],
        "critic_evidence": ["the selected reading better explains the closing bass"],
        "reason_codes": ["bass-closure"],
        "confidence": 0.75,
    }


def test_review_validation_requires_exact_case_coverage_and_a_supported_selected_reading() -> None:
    packet = {"cases": [{"case_id": "SATB-MT-001"}, {"case_id": "SATB-MT-002"}]}
    reviews = [{"reviewer": "r1", "decisions": [_decision("SATB-MT-001", "modulation")]}]

    with pytest.raises(ValueError, match="coverage mismatch"):
        validate_reviews(packet, reviews)

    invalid = _decision("SATB-MT-002", "tonicization")
    invalid["tonicization_reading"] = []
    reviews[0]["decisions"].append(invalid)
    with pytest.raises(ValueError, match="tonicization_reading"):
        validate_reviews(packet, reviews)


@pytest.mark.parametrize(
    ("outcome", "empty_field"),
    [("tonicization", "modulation_reading"), ("modulation", "tonicization_reading")],
)
def test_resolved_review_does_not_have_to_invent_a_losing_reading(
    outcome: str, empty_field: str
) -> None:
    packet = {"cases": [{"case_id": "SATB-MT-001"}]}
    decision = _decision("SATB-MT-001", outcome)
    decision[empty_field] = []

    validated = validate_reviews(packet, [{"reviewer": "r1", "decisions": [decision]}])

    assert validated[0][empty_field] == []


def test_aggregate_detects_duplicate_drift_and_defaults_ambiguity_to_tonicization() -> None:
    key = {
        "cases": [
            {
                "case_id": "SATB-MT-001",
                "candidate_id": "w:transition:001",
                "selection_stratum": "ai-score-surface-disagreement",
                "prior_ai_outcome": "modulation",
                "score_surface_outcome": "tonicization",
            },
            {
                "case_id": "SATB-MT-002",
                "candidate_id": "w:transition:001",
                "selection_stratum": "reviewer-consistency-duplicate",
                "prior_ai_outcome": "modulation",
                "score_surface_outcome": "tonicization",
            },
        ]
    }
    reviews = [
        {
            "reviewer": "r1",
            "decisions": [
                _decision("SATB-MT-001", "ambiguous"),
                _decision("SATB-MT-002", "modulation"),
            ],
        }
    ]

    decisions = validate_reviews({"cases": [{"case_id": item["case_id"]} for item in key["cases"]]}, reviews)
    result = aggregate_reviews(key, decisions)

    assert result["duplicate_pair_count"] == 1
    assert result["duplicate_outcome_match_count"] == 0
    assert result["duplicate_drift_count"] == 1
    assert result["candidates"][0]["review_operational_outcome"] == "tonicization"
    assert result["candidates"][0]["requires_frontier_review"] is True
