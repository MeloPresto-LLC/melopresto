# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import pytest

from tools.musicxml_to_melo.mt_satb_frontier_results import (
    build_final_decisions,
    revise_frontier_decisions,
    validate_frontier_reviews,
)


def _frontier(candidate_id: str, outcome: str, disposition: str) -> dict:
    return {
        "candidate_id": candidate_id,
        "outcome": outcome,
        "modulation_reading": ["candidate state persists"],
        "tonicization_reading": ["prior state remains governing"],
        "critic_evidence": ["cadential evidence decides the case"],
        "reason_codes": ["cadential-evidence"],
        "confidence": 0.8,
        "disposition": disposition,
    }


def _prior(candidate_id: str, outcome: str) -> dict:
    return {
        "candidate_id": candidate_id,
        "outcome": outcome,
        "modulation_reading": ["old modulation reading"],
        "tonicization_reading": ["old tonicization reading"],
        "critic_evidence": ["old critic evidence"],
        "reason_codes": ["old"],
        "confidence": 0.7,
        "operational_state_change": outcome == "modulation",
    }


def test_frontier_validation_enforces_coverage_and_disposition() -> None:
    queue = {"cases": [{"candidate_id": "w:transition:001", "prior_ai_decision": _prior("w:transition:001", "modulation")}]}
    with pytest.raises(ValueError, match="coverage mismatch"):
        validate_frontier_reviews(queue, [])

    wrong = {"reviewer": "frontier", "decisions": [_frontier("w:transition:001", "tonicization", "retain-prior")]}
    with pytest.raises(ValueError, match="disposition"):
        validate_frontier_reviews(queue, [wrong])


def test_final_decisions_replace_only_frontier_cases_and_default_unresolved() -> None:
    prior = [
        _prior("w:transition:001", "modulation"),
        _prior("w:transition:002", "tonicization"),
    ]
    frontier = [_frontier("w:transition:001", "ambiguous", "default-tonicization")]

    result = build_final_decisions(prior, frontier)

    assert result[0]["outcome"] == "ambiguous"
    assert result[0]["operational_state_change"] is False
    assert result[0]["decision_source"] == "frontier-review"
    assert result[1]["outcome"] == "tonicization"
    assert result[1]["decision_source"] == "frozen-prior-ai"


def test_resolved_frontier_review_may_record_no_plausible_losing_reading() -> None:
    queue = {"cases": [{"candidate_id": "w:transition:001", "prior_ai_decision": _prior("w:transition:001", "modulation")}]}
    decision = _frontier("w:transition:001", "tonicization", "accept-correction")
    decision["modulation_reading"] = []

    validated = validate_frontier_reviews(
        queue, [{"reviewer": "frontier", "decisions": [decision]}]
    )

    assert validated[0]["modulation_reading"] == []


def test_source_revision_replaces_only_named_frontier_decisions() -> None:
    original = [
        _frontier("w:transition:001", "modulation", "retain-prior"),
        _frontier("w:transition:002", "insufficient-evidence", "default-tonicization"),
    ]
    revised = [_frontier("w:transition:002", "modulation", "retain-prior")]

    result = revise_frontier_decisions(original, revised)

    assert result[0] == original[0]
    assert result[1] == revised[0]


def test_source_revision_rejects_case_outside_original_frontier() -> None:
    original = [_frontier("w:transition:001", "modulation", "retain-prior")]
    revised = [_frontier("w:transition:002", "modulation", "retain-prior")]

    with pytest.raises(ValueError, match="outside the original frontier"):
        revise_frontier_decisions(original, revised)
