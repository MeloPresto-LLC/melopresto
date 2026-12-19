# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tools.musicxml_to_melo.mt_adjudication import (
    RivalReading,
    TransitionDecision,
    adjudicate_state_timeline,
    operational_state_change,
)
from tools.musicxml_to_melo.mt_benchmark import parse_key_modulation_dataset, summarize_benchmark
from tools.musicxml_to_melo.mt_baselines import (
    build_transition_examples,
    evaluate_leave_one_family_out,
)
from tools.musicxml_to_melo.mt_benchmark import BenchmarkRecord
from tools.musicxml_to_melo.mt_satb_corpus import select_challenge
from tools.musicxml_to_melo.mt_challenger import validate_decisions
from tools.musicxml_to_melo.decision_contract import PACKET_SCHEMA, packet_digest, response_from_review, validate_response


_EXTERNAL_ROOT = os.environ.get("MELO_EXTERNAL_CORPUS_ROOT")
_BENCHMARK_ENV = os.environ.get("MELO_KEY_MODULATION_DATASET")
BENCHMARK = (
    Path(_BENCHMARK_ENV)
    if _BENCHMARK_ENV
    else (Path(_EXTERNAL_ROOT) / "key_modulation_dataset" if _EXTERNAL_ROOT else None)
)
DECISION_FIXTURES = Path(__file__).parent / "fixtures" / "mt_decision_contract"
INVALID_RESPONSE_CASES = json.loads((DECISION_FIXTURES / "invalid-response-cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [
        ("modulation", True),
        ("tonicization", False),
        ("ambiguous", False),
        ("insufficient-evidence", False),
    ],
)
def test_operational_mapping_changes_state_only_for_modulation(outcome: str, expected: bool) -> None:
    assert operational_state_change(outcome) is expected


def test_unresolved_decision_requires_both_completed_readings_and_reasons() -> None:
    with pytest.raises(ValueError, match="both rival readings"):
        TransitionDecision(candidate_id="x", outcome="ambiguous", reason_codes=("conflict",))
    with pytest.raises(ValueError, match="reason code"):
        TransitionDecision(
            candidate_id="x",
            outcome="insufficient-evidence",
            modulation_reading=RivalReading("modulation", ("cadence absent",)),
            tonicization_reading=RivalReading("tonicization", ("return present",)),
        )


def test_unresolved_decision_is_auditable_and_defaults_to_no_state_change() -> None:
    decision = TransitionDecision(
        candidate_id="m12-b3",
        outcome="ambiguous",
        reason_codes=("cadence-and-form-conflict",),
        modulation_reading=RivalReading("modulation", ("destination PAC",)),
        tonicization_reading=RivalReading("tonicization", ("immediate return",)),
    )
    assert not decision.state_change
    assert decision.defaulted_to_tonicization


@pytest.mark.skipif(BENCHMARK is None or not BENCHMARK.exists(), reason="external benchmark is not installed")
def test_released_key_modulation_dataset_is_fully_accounted_for() -> None:
    records = parse_key_modulation_dataset(BENCHMARK)
    summary = summarize_benchmark(records)
    assert summary["totals"] == {
        "files": 201,
        "onset_labels": 2002,
        "key_declarations": 552,
        "post_initial_key_declarations": 351,
        "local_key_changes": 353,
        "tonicized_onsets": 207,
    }
    assert summary["by_source_family"]["aldwell"]["files"] == 7
    assert summary["by_source_family"]["kostka-payne"]["onset_labels"] == 554
    assert summary["by_source_family"]["reger"]["files"] == 117
    assert summary["by_source_family"]["rimsky-korsakov"]["tonicized_onsets"] == 112
    assert summary["by_source_family"]["tchaikovsky"]["key_declarations"] == 85


@pytest.mark.skipif(BENCHMARK is None or not BENCHMARK.exists(), reason="external benchmark is not installed")
def test_benchmark_uses_exact_offsets_and_separate_reference_keys() -> None:
    records = parse_key_modulation_dataset(BENCHMARK)
    example = next(
        record
        for record in records
        if record.source_family == "rimsky-korsakov"
        and record.example_id == "3-17b"
        and record.annotation == "V7/V"
    )
    assert example.offset.denominator == 1
    assert example.modulation_key == "F major"
    assert example.tonicization_key == "C major"
    assert example.is_tonicized


def test_transition_examples_separate_local_key_changes_from_applied_spans() -> None:
    records = (
        BenchmarkRecord("test", "x", "test/x.krn", 0, __import__("fractions").Fraction(0), __import__("fractions").Fraction(1), "C=>:I", "I", "C major", "C major", True, True, False),
        BenchmarkRecord("test", "x", "test/x.krn", 1, __import__("fractions").Fraction(1), __import__("fractions").Fraction(1), "V/V", "V/V", "C major", "G major", False, False, False),
        BenchmarkRecord("test", "x", "test/x.krn", 2, __import__("fractions").Fraction(2), __import__("fractions").Fraction(1), "V", "V", "C major", "C major", False, False, False),
        BenchmarkRecord("test", "x", "test/x.krn", 3, __import__("fractions").Fraction(3), __import__("fractions").Fraction(2), "G=>:I", "I", "G major", "G major", True, False, True),
    )
    examples = build_transition_examples(records)
    assert [item.label for item in examples] == ["tonicization", "modulation"]
    assert examples[0].duration_quarter_notes == 1.0
    assert examples[0].returns_to_prior
    assert examples[1].boundary_on_tonic


@pytest.mark.skipif(BENCHMARK is None or not BENCHMARK.exists(), reason="external benchmark is not installed")
def test_leave_one_family_out_baselines_have_disjoint_partitions() -> None:
    examples = build_transition_examples(parse_key_modulation_dataset(BENCHMARK))
    results = evaluate_leave_one_family_out(examples)
    assert set(results["folds"]) == {
        "aldwell",
        "kostka-payne",
        "reger",
        "rimsky-korsakov",
        "tchaikovsky",
    }
    assert all(fold["source_family_disjoint"] for fold in results["folds"].values())
    assert results["aggregate"]["source_annotation_oracle"]["balanced_accuracy"] == 1.0


def test_challenge_selection_is_deterministic_and_disjoint() -> None:
    candidates = [
        {
            "candidate_id": f"work:transition:{index:03d}",
            "returns_to_prior": index % 2 == 0,
            "region_duration_quarter_notes": "2/1" if index % 3 else "8/1",
            "region_onset_count": 1 if index % 5 else 6,
            "mid_measure": index % 7 == 0,
            "boundary_on_tonic": index % 4 == 0,
            "cadential_close_in_candidate_state": index % 6 == 0,
        }
        for index in range(40)
    ]
    first = select_challenge(candidates, probability_count=10, enriched_count=10)
    second = select_challenge(reversed(candidates), probability_count=10, enriched_count=10)
    assert first == second
    assert first["selected_count"] == 20
    ids = [item["candidate_id"] for item in first["candidates"]]
    assert len(ids) == len(set(ids))


def _event(offset: int, tonic: str) -> dict:
    from tools.musicxml_to_melo.analysis import StandardPitch

    return {
        "offset": __import__("fractions").Fraction(offset),
        "tonic": StandardPitch(tonic, 0, 4),
        "conventional_tonic": tonic,
        "mode": "major",
        "mode_rotation": 0,
        "melo_mode": "ionian",
    }


def test_adjudication_seam_suppresses_tonicization_and_retains_modulation() -> None:
    events = [_event(0, "C"), _event(1, "G"), _event(2, "G"), _event(3, "D")]
    decisions = [
        TransitionDecision("x:transition:001", "tonicization", confidence=0.9),
        TransitionDecision("x:transition:002", "modulation", confidence=0.8),
    ]
    timeline, diagnostics = adjudicate_state_timeline(events, decisions, mode="adjudicated")
    assert [item["conventional_tonic"] for item in timeline] == ["C", "D"]
    assert [item["emitted_state_change"] for item in diagnostics] == [False, True]


def test_adjudication_seam_does_not_emit_redundant_return_after_rejected_excursion() -> None:
    events = [_event(0, "C"), _event(1, "G"), _event(2, "C")]
    decisions = [
        TransitionDecision("x:transition:001", "tonicization"),
        TransitionDecision("x:transition:002", "modulation"),
    ]
    timeline, diagnostics = adjudicate_state_timeline(events, decisions, mode="adjudicated")
    assert [item["conventional_tonic"] for item in timeline] == ["C"]
    assert diagnostics[1]["operational_state_change"]
    assert not diagnostics[1]["emitted_state_change"]


def test_adjudicated_mode_rejects_missing_decisions() -> None:
    with pytest.raises(ValueError, match="missing adjudication decision"):
        adjudicate_state_timeline([_event(0, "C"), _event(1, "G")], mode="adjudicated")


def test_adjudicated_mode_rejects_positionally_swapped_decisions() -> None:
    events = [_event(0, "C"), _event(1, "G"), _event(2, "D")]
    decisions = [
        TransitionDecision("work:transition:002", "modulation"),
        TransitionDecision("work:transition:001", "tonicization"),
    ]
    with pytest.raises(ValueError, match="does not identify source transition 1"):
        adjudicate_state_timeline(events, decisions, mode="adjudicated")


def test_mode_aliases_with_the_same_rotation_do_not_create_false_transitions() -> None:
    events = [_event(0, "C"), _event(1, "C")]
    events[1]["mode"] = "ionian"
    timeline, diagnostics = adjudicate_state_timeline(events, mode="literal-source")
    assert len(timeline) == 1
    assert diagnostics == []


def test_ai_decision_validation_rejects_unresolved_catch_all() -> None:
    challenge = {"candidates": [{"candidate_id": "x"}]}
    batch = {
        "decisions": [
            {
                "candidate_id": "x",
                "modulation_reading": ["new tonic cadence"],
                "tonicization_reading": ["return to parent"],
                "critic_evidence": ["signals conflict"],
                "outcome": "ambiguous",
                "confidence": 0.5,
                "reason_codes": [],
                "operational_state_change": False,
            }
        ]
    }
    with pytest.raises(ValueError, match="lacks reasons"):
        validate_decisions(challenge, [batch])


def test_resolved_ai_decision_may_have_no_plausible_losing_reading() -> None:
    challenge = {"candidates": [{"candidate_id": "x"}]}
    batch = {
        "decisions": [
            {
                "candidate_id": "x",
                "modulation_reading": [],
                "tonicization_reading": ["the prior tonic remains continuously governing"],
                "critic_evidence": ["no arrival or persistence supports a new tonic"],
                "outcome": "tonicization",
                "confidence": 0.95,
                "reason_codes": ["no-plausible-modulation-reading"],
                "operational_state_change": False,
            }
        ]
    }

    assert validate_decisions(challenge, [batch])[0]["modulation_reading"] == []


def _decision_packet() -> dict:
    timings = [
        {"measure_number": 2, "beat": "1", "offset_quarter_notes": "4", "mid_measure": False},
        {"measure_number": 3, "beat": "2", "offset_quarter_notes": "9/2", "mid_measure": True},
        {"measure_number": 4, "beat": "1", "offset_quarter_notes": "8", "mid_measure": False},
        {"measure_number": 5, "beat": "1", "offset_quarter_notes": "12", "mid_measure": False},
    ]
    packet = {
        "schema": PACKET_SCHEMA,
        "input_kind": "fixture",
        "input_digest": "a" * 64,
        "inputs": [],
        "candidate_count": 4,
        "candidates": [
            {"candidate_id": f"fixture:transition:{index:03d}", "work_id": "fixture", "timing": timing, "context": {}}
            for index, timing in enumerate(timings, start=1)
        ],
        "instructions": {},
    }
    packet["packet_sha256"] = packet_digest(packet)
    return packet


def _valid_response(packet: dict) -> dict:
    response = json.loads((DECISION_FIXTURES / "response-all-outcomes.json").read_text(encoding="utf-8"))
    response["packet_sha256"] = packet["packet_sha256"]
    response["input_digest"] = packet["input_digest"]
    return response


def test_versioned_response_accepts_every_result_class_and_defaults_unresolved_results() -> None:
    packet = _decision_packet()
    decisions, receipt = validate_response(packet, _valid_response(packet))
    assert [item["outcome"] for item in decisions] == ["modulation", "tonicization", "ambiguous", "insufficient-evidence"]
    assert [item["operational_state_change"] for item in decisions] == [True, False, False, False]
    assert receipt["validated"] and receipt["decision_count"] == 4


@pytest.mark.parametrize("case", INVALID_RESPONSE_CASES, ids=lambda case: case["name"])
def test_versioned_response_rejects_stale_missing_duplicate_timing_and_state_mutations(case: dict) -> None:
    packet = _decision_packet()
    response = _valid_response(packet)
    mutation = case["mutation"]
    if mutation == "stale-hash":
        response["packet_sha256"] = "0" * 64
    elif mutation == "stale-input-hash":
        response["input_digest"] = "0" * 64
    elif mutation == "missing-candidate":
        response["decisions"].pop()
    elif mutation == "duplicate-candidate":
        response["decisions"].append(deepcopy(response["decisions"][0]))
    elif mutation == "invalid-timing":
        response["decisions"][0]["timing"]["beat"] = "3"
    elif mutation == "unsupported-state-change":
        response["decisions"][1]["operational_state_change"] = True
    else:
        raise AssertionError(f"unknown fixture mutation {mutation}")
    with pytest.raises(ValueError, match=case["error"]):
        validate_response(packet, response)


def test_versioned_response_requires_a_substantive_reason() -> None:
    packet = _decision_packet()
    response = _valid_response(packet)
    response["decisions"][0]["reason"] = "cadence"
    with pytest.raises(ValueError, match="not substantive"):
        validate_response(packet, response)


def test_accepted_review_register_translates_to_a_valid_versioned_response() -> None:
    packet = _decision_packet()
    outcomes = ("modulation", "tonicization", "ambiguous", "insufficient-evidence")
    review = {
        "transitions": [
            {
                "transition_id": candidate["candidate_id"],
                "final_outcome": outcome,
                "confidence": 0.8,
                "reasons": ["accepted-review"],
                "musical_review": {"notes": ["The accepted musical evidence supports this recorded classification."]},
            }
            for candidate, outcome in zip(packet["candidates"], outcomes)
        ]
    }
    response = response_from_review(packet, review, DECISION_FIXTURES / "response-all-outcomes.json")
    decisions, receipt = validate_response(packet, response)
    assert [item["outcome"] for item in decisions] == list(outcomes)
    assert receipt["validated"] and receipt["decision_count"] == 4
