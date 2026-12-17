# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for score-based tonal-event evidence enrichment."""

from tools.tims_to_melo.tonal_event_evidence import (
    _form_fingerprint,
    adjudicate_evidence,
    cadence_destination,
    score_window_evidence,
)


def harmony(**overrides: str) -> dict[str, str]:
    value = {
        "quarterbeats": "0",
        "duration_qb": "4",
        "globalkey": "C",
        "localkey": "I",
        "relativeroot": "",
        "cadence": "",
        "root": "0",
        "bass_note": "0",
    }
    value.update(overrides)
    return value


def note(*, onset: str, duration: str, tpc: int, midi: int) -> dict[str, str]:
    return {
        "quarterbeats": onset,
        "duration_qb": duration,
        "tpc": str(tpc),
        "midi": str(midi),
    }


def test_score_window_measures_scale_bass_and_melody_support() -> None:
    evidence = score_window_evidence(
        [
            note(onset="0", duration="2", tpc=6, midi=42),
            note(onset="0", duration="2", tpc=6, midi=78),
            note(onset="2", duration="2", tpc=1, midi=43),
            note(onset="2", duration="2", tpc=1, midi=79),
        ],
        start=0,
        end=4,
        parent_state=(0, "Do-mode"),
        target_state=(1, "Do-mode"),
    )
    assert evidence["available"] is True
    assert evidence["scale_target_advantage"] > 0
    assert evidence["bass_target_center_advantage"] > 0
    assert evidence["melody_target_center_advantage"] > 0


def test_cadence_destination_distinguishes_target_and_parent_closure() -> None:
    target = cadence_destination(
        [harmony(cadence="PAC", root="1", bass_note="1")],
        source_start=0,
        source_end=0,
        parent_state=(0, "Do-mode"),
        target_state=(1, "Do-mode"),
    )
    parent = cadence_destination(
        [harmony(cadence="PAC", root="0", bass_note="0")],
        source_start=0,
        source_end=0,
        parent_state=(0, "Do-mode"),
        target_state=(1, "Do-mode"),
    )
    assert target["destination"] == "target"
    assert parent["destination"] == "parent"


def test_modulation_requires_three_independent_evidence_families() -> None:
    result = adjudicate_evidence(
        original_nature="tonicization_or_unnotated_modulation",
        cadence={"destination": "target"},
        post_score={
            "available": True,
            "window_duration": 8.0,
            "total_note_duration": 16.0,
            "discriminating_duration": 8.0,
            "scale_target_advantage": 0.5,
            "bass_target_center_advantage": 0.5,
            "melody_target_center_advantage": 0.0,
        },
        independent_prediction="target",
        form_parallel_prediction="unavailable",
    )
    assert result["adjudicated_nature"] == "tonicization_or_unnotated_modulation"
    assert result["evidence_supported_nature"] == (
        "unnotated_modulation_supported_by_score"
    )
    assert result["decision_status"] == "nature_supported_boundaries_unresolved"


def test_duration_and_cadence_without_independent_agreement_remain_unresolved() -> None:
    result = adjudicate_evidence(
        original_nature="tonicization_or_unnotated_modulation",
        cadence={"destination": "target"},
        post_score={
            "available": True,
            "window_duration": 32.0,
            "total_note_duration": 64.0,
            "discriminating_duration": 32.0,
            "scale_target_advantage": 0.8,
            "bass_target_center_advantage": 0.8,
            "melody_target_center_advantage": 0.8,
        },
        independent_prediction="other",
        form_parallel_prediction="unavailable",
    )
    assert result["adjudicated_nature"] == "tonicization_or_unnotated_modulation"
    assert result["decision_status"] == "unresolved"


def test_parent_return_requires_independent_and_score_agreement() -> None:
    result = adjudicate_evidence(
        original_nature="source_notated_tonicization_candidate",
        cadence={"destination": "none"},
        post_score={
            "available": True,
            "window_duration": 8.0,
            "total_note_duration": 16.0,
            "discriminating_duration": 8.0,
            "scale_target_advantage": -0.6,
            "bass_target_center_advantage": -0.5,
            "melody_target_center_advantage": -0.2,
        },
        independent_prediction="parent",
        form_parallel_prediction="unavailable",
    )
    assert result["adjudicated_nature"] == "tonicization_supported_by_score_return"
    assert result["decision_status"] == "resolved"


def test_form_parallel_cannot_decide_an_event_by_itself() -> None:
    result = adjudicate_evidence(
        original_nature="source_notated_tonicization_candidate",
        cadence={"destination": "none"},
        post_score={"available": False},
        independent_prediction="abstain",
        form_parallel_prediction="target",
    )
    assert result["decision_status"] == "unresolved"


def test_parent_form_parallel_vetoes_a_modulation_claim() -> None:
    result = adjudicate_evidence(
        original_nature="tonicization_or_unnotated_modulation",
        cadence={"destination": "target"},
        post_score={
            "available": True,
            "window_duration": 8.0,
            "total_note_duration": 16.0,
            "discriminating_duration": 8.0,
            "scale_target_advantage": 0.5,
            "bass_target_center_advantage": 0.5,
            "melody_target_center_advantage": 0.0,
        },
        independent_prediction="target",
        form_parallel_prediction="parent",
    )
    assert result["decision_status"] == "unresolved"


def test_target_form_parallel_vetoes_a_tonicization_claim() -> None:
    result = adjudicate_evidence(
        original_nature="source_notated_tonicization_candidate",
        cadence={"destination": "none"},
        post_score={
            "available": True,
            "window_duration": 8.0,
            "total_note_duration": 16.0,
            "discriminating_duration": 8.0,
            "scale_target_advantage": -0.6,
            "bass_target_center_advantage": -0.5,
            "melody_target_center_advantage": -0.2,
        },
        independent_prediction="parent",
        form_parallel_prediction="target",
    )
    assert result["decision_status"] == "unresolved"


def test_form_fingerprint_is_independent_of_tonic_spelling() -> None:
    event = {"source_start_row": 0, "source_end_row": 1}
    first = [
        harmony(numeral="V", relativeroot="V", globalkey="C"),
        harmony(numeral="I", relativeroot="V", cadence="PAC", globalkey="C"),
    ]
    transposed = [
        harmony(numeral="V", relativeroot="V", globalkey="D"),
        harmony(numeral="I", relativeroot="V", cadence="PAC", globalkey="D"),
    ]
    assert _form_fingerprint(first, event) == _form_fingerprint(transposed, event)
