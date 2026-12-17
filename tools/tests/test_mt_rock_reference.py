# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

from tools.musicxml_to_melo.mt_rock_reference import (
    build_experiment,
    evaluate_experiment,
    parse_timed_surface,
)


def _decision(candidate_id: str, outcome: str) -> dict:
    return {
        "candidate_id": candidate_id,
        "modulation_reading": ["The candidate tonic can govern the following progression."],
        "tonicization_reading": ["The progression remains coherent under the prior tonic."],
        "critic_evidence": ["The two readings were compared against the hidden-label chord packet."],
        "outcome": outcome,
        "confidence": 0.8,
        "reason_codes": ["synthetic-fixture"],
        "operational_state_change": outcome == "modulation",
    }


def _write_analysis(root: Path, stem: str, expanded: str, timed: str) -> None:
    expanded_root = root / "expanded"
    timed_root = root / "timed"
    expanded_root.mkdir(exist_ok=True)
    timed_root.mkdir(exist_ok=True)
    (expanded_root / f"{stem}.txt").write_text(expanded, encoding="utf-8")
    (timed_root / f"{stem}.clt").write_text(timed, encoding="utf-8")


def test_timed_surface_preserves_exact_beats_and_function_free_chord_evidence() -> None:
    events, end = parse_timed_surface(
        "0.000 0.00 I 0 1 0 0\n1.250 0.50 V7/V 2 2 0 2\n2.500 1.00 End\n"
    )
    assert end == Fraction(1)
    assert events[1].beat == Fraction(1, 2)
    assert events[1].root_pitch_class == 2
    assert events[1].key_pitch_class == 0
    assert events[1].quality == "major"
    assert events[1].surface_suffix == "7"


def test_builder_hides_answers_but_retains_each_analysts_human_reference(tmp_path: Path) -> None:
    expanded = "[C] I | V7/V | V | [G] I |"
    timed = (
        "0.000 0.00 I 0 1 0 0\n"
        "1.000 1.00 V7/V 2 2 0 2\n"
        "2.000 2.00 V 7 5 0 7\n"
        "3.000 3.00 I 0 1 7 7\n"
        "4.000 4.00 End\n"
    )
    _write_analysis(tmp_path, "fixture_dt", expanded, timed)
    _write_analysis(tmp_path, "fixture_tdc", expanded, timed)

    challenge, reference, manifest = build_experiment(tmp_path / "expanded", tmp_path / "timed")

    assert manifest["analysis_count"] == 2
    assert manifest["candidate_count"] == 4
    assert manifest["reference_counts"] == {"modulation": 2, "tonicization": 2}
    assert [row["label"] for row in reference["references"]] == [
        "tonicization",
        "modulation",
        "tonicization",
        "modulation",
    ]
    forbidden = {"label", "reference", "source_label", "source_key_claim", "slash"}
    for candidate in challenge["candidates"]:
        assert not forbidden.intersection(candidate)
        assert "work_id" not in candidate
        assert "analyst" not in candidate
        assert "candidate_duration_beats" not in candidate
        assert "candidate_duration_onsets" not in candidate
        assert "candidate_beat" not in candidate
        assert candidate["candidate_id"].startswith("rock-hidden:")
        assert candidate["prior_tonic_pitch_class"] == 0
        assert candidate["candidate_tonic_pitch_class"] == 7
        assert all(not forbidden.intersection(event) for event in candidate["harmonic_context"])
        assert all("duration_beats" not in event for event in candidate["harmonic_context"])
        assert all("offset_from_candidate_beats" not in event for event in candidate["harmonic_context"])
        assert all("/" not in str(value) for event in candidate["harmonic_context"] for value in event.values())


def test_evaluator_scores_analysts_and_consensus_without_treating_tokens_as_independent(tmp_path: Path) -> None:
    expanded = "[C] I | V7/V | V | [G] I |"
    timed = (
        "0.000 0.00 I 0 1 0 0\n"
        "1.000 1.00 V7/V 2 2 0 2\n"
        "2.000 2.00 V 7 5 0 7\n"
        "3.000 3.00 I 0 1 7 7\n"
        "4.000 4.00 End\n"
    )
    _write_analysis(tmp_path, "fixture_dt", expanded, timed)
    _write_analysis(tmp_path, "fixture_tdc", expanded, timed)
    challenge, reference, _ = build_experiment(tmp_path / "expanded", tmp_path / "timed")
    decisions = [_decision(row["candidate_id"], row["label"]) for row in reference["references"]]

    result = evaluate_experiment(challenge, reference, decisions, bootstrap_iterations=100)

    assert result["overall"]["balanced_accuracy"] == 1.0
    assert result["by_analyst"]["dt"]["balanced_accuracy"] == 1.0
    assert result["by_analyst"]["tdc"]["false_modulation_rate"] == 0.0
    assert result["human_comparison_strata"] == {
        "exact_consensus_reference_instances": 4,
        "exact_consensus_pairs": 2,
        "exact_disagreement_reference_instances": 0,
        "exact_disagreement_pairs": 0,
        "analyst_only_reference_instances": 0,
    }
    assert result["bootstrap"]["unit"] == "work"
    assert result["asymmetric_costs"]["false_modulation_cost_10"] == 0
    assert result["transparent_baselines"]["anchor_root_equals_candidate_tonic"]["balanced_accuracy"] == 1.0
    assert result["comparison_to_anchor_baseline"] == {
        "balanced_accuracy_delta": 0.0,
        "true_modulation_delta": 0,
        "false_modulation_delta": 0,
        "anchor_strictly_dominates_binary_confusion": False,
    }


def test_evaluator_rejects_reference_fields_in_answer_hidden_packet() -> None:
    challenge = {
        "schema": "melo.mt-rock-challenge.v1",
        "candidates": [{"candidate_id": "x", "label": "modulation"}],
    }
    reference = {
        "schema": "melo.mt-rock-reference.v1",
        "references": [{"candidate_id": "x", "work_id": "w", "analyst": "dt", "beat": "0", "candidate_tonic_pitch_class": 0, "label": "modulation"}],
    }
    try:
        evaluate_experiment(challenge, reference, [_decision("x", "modulation")], bootstrap_iterations=10)
    except ValueError as error:
        assert "answer-bearing" in str(error)
    else:
        raise AssertionError("answer-bearing challenge field was accepted")
