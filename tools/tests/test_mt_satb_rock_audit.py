# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

from music21 import meter, note, stream

from tools.musicxml_to_melo.mt_satb_rock_audit import (
    build_blind_case,
    compare_decisions,
    extract_score_evidence,
    load_aligned_transition_context,
    replay_state_timeline,
    score_surface_outcome,
)


def _candidate(candidate_id: str, *, boundary_on_tonic: bool) -> dict:
    return {
        "candidate_id": candidate_id,
        "work_id": candidate_id.split(":", 1)[0],
        "composer": "Hidden Composer",
        "title": "Hidden Title",
        "score_path": "/private/score.mxl",
        "analysis_path": "/private/analysis.txt",
        "offset_quarter_notes": "4/1",
        "measure_number": 2,
        "beat": "1.0",
        "mid_measure": False,
        "prior_state": "F major",
        "candidate_state": "C major",
        "following_state": "F major",
        "returns_to_prior": True,
        "region_duration_quarter_notes": "4/1",
        "region_onset_count": 4,
        "boundary_figure": "I" if boundary_on_tonic else "V7/IV",
        "boundary_on_tonic": boundary_on_tonic,
        "cadential_close_in_candidate_state": False,
        "applied_figure_count": 1,
        "prior_context_figures": ["I", "V"],
        "candidate_context_figures": ["I", "IV"],
    }


def _decision(candidate_id: str, outcome: str) -> dict:
    return {
        "candidate_id": candidate_id,
        "outcome": outcome,
        "operational_state_change": outcome == "modulation",
    }


def test_compare_decisions_separates_agreements_and_both_disagreement_directions() -> None:
    candidates = [
        _candidate("w1:transition:001", boundary_on_tonic=True),
        _candidate("w2:transition:001", boundary_on_tonic=False),
        _candidate("w3:transition:001", boundary_on_tonic=False),
        _candidate("w4:transition:001", boundary_on_tonic=True),
    ]
    decisions = [
        _decision("w1:transition:001", "modulation"),
        _decision("w2:transition:001", "tonicization"),
        _decision("w3:transition:001", "modulation"),
        _decision("w4:transition:001", "ambiguous"),
    ]

    result = compare_decisions(candidates, decisions)

    assert result["agreement_count"] == 2
    assert result["disagreement_count"] == 2
    assert result["comparison_counts"] == {
        "ai_modulation__rock_modulation": 1,
        "ai_modulation__rock_tonicization": 1,
        "ai_tonicization__rock_modulation": 1,
        "ai_tonicization__rock_tonicization": 1,
    }
    assert result["unresolved_defaulted_to_tonicization_count"] == 1


def test_score_evidence_preserves_overlap_and_exact_boundary_onsets() -> None:
    score = stream.Score()
    for part_id, before, after in (
        ("S", "G4", "A4"),
        ("A", "E4", "F4"),
        ("T", "C4", "C4"),
        ("B", "C3", "F3"),
    ):
        part = stream.Part(id=part_id)
        part.append(meter.TimeSignature("4/4"))
        part.insert(0, note.Note(before, quarterLength=4))
        part.insert(4, note.Note(after, quarterLength=4))
        score.insert(0, part)

    evidence = extract_score_evidence(
        score,
        boundary=Fraction(4),
        region_duration=Fraction(4),
        before=Fraction(1),
        after=Fraction(1),
    )

    assert evidence["sounding_immediately_before"] == {
        "soprano": ["G4"],
        "alto": ["E4"],
        "tenor": ["C4"],
        "bass": ["C3"],
    }
    assert evidence["sounding_at_boundary"] == {
        "soprano": ["A4"],
        "alto": ["F4"],
        "tenor": ["C4"],
        "bass": ["F3"],
    }
    assert evidence["sounding_immediately_before_region_end"]["bass"] == ["F3"]
    assert evidence["parts"][0]["events"][0]["relative_offset"] == "-4/1"
    assert evidence["parts"][0]["events"][1]["relative_offset"] == "0/1"


def test_blind_case_hides_identity_paths_and_competing_answers() -> None:
    candidate = _candidate("w1:transition:001", boundary_on_tonic=True)
    result = build_blind_case(
        candidate,
        {
            "parts": [],
            "boundary_root_estimate": {"estimated_root": "C"},
            "sounding_immediately_before_region_end": {"bass": ["C3"]},
            "sonorities": [{"relative_offset": "0/1", "root_estimate": {"estimated_root": "C"}}],
        },
        case_number=7,
    )

    assert result["case_id"] == "SATB-MT-007"
    encoded = repr(result)
    for hidden in (
        "boundary_on_tonic",
        "composer",
        "title",
        "score_path",
        "analysis_path",
        "boundary_figure",
        "ai_outcome",
        "rock_outcome",
        "estimated_root",
        "sounding_immediately_before_region_end",
    ):
        assert hidden not in encoded
    assert result["prior_tonal_hypothesis"] == "F major"


def test_score_surface_rule_uses_sounding_notes_not_roman_figure() -> None:
    score = stream.Score()
    for pitch_name in ("E4", "C4", "G3", "C3"):
        part = stream.Part()
        part.insert(0, note.Note(pitch_name, quarterLength=4))
        score.insert(0, part)
    evidence = extract_score_evidence(
        score,
        boundary=Fraction(0),
        region_duration=Fraction(4),
    )
    candidate = _candidate("w1:transition:001", boundary_on_tonic=False)

    result = score_surface_outcome(candidate, evidence)

    assert result["outcome"] == "modulation"
    assert result["reason"] == "reliable_onset_root_matches_candidate_tonic"


def test_score_surface_rule_defaults_mode_only_and_incomplete_sonorities_to_tonicization() -> None:
    score = stream.Score()
    for pitch_name in ("C4", "G3", "C3", "C2"):
        part = stream.Part()
        part.insert(0, note.Note(pitch_name, quarterLength=4))
        score.insert(0, part)
    evidence = extract_score_evidence(
        score,
        boundary=Fraction(0),
        region_duration=Fraction(4),
    )
    candidate = _candidate("w1:transition:001", boundary_on_tonic=True)
    candidate["prior_state"] = "C minor"

    result = score_surface_outcome(candidate, evidence)

    assert result["outcome"] == "tonicization"
    assert result["decision_status"] == "unknown"
    assert result["reason"] == "mode_only_transition_not_decidable_by_root"


def test_real_scaled_bach_alignment_uses_score_ticks_not_raw_analysis_offsets() -> None:
    import os
    import pytest

    external_root = os.environ.get("MELO_EXTERNAL_CORPUS_ROOT")
    if not external_root:
        pytest.skip("MELO_EXTERNAL_CORPUS_ROOT is not set")
    project = Path(external_root)
    score_path = project / ".venv/lib/python3.13/site-packages/music21/corpus/bach/bwv248.23-s.mxl"
    analysis_path = (
        project
        / "Sources"
        / "TiMS_to_MeloPresto/When-in-Rome/Corpus/Early_Choral/Bach,_Johann_Sebastian/Chorales/344/analysis.txt"
    )
    if not score_path.exists() or not analysis_path.exists():
        pytest.skip("External Bach alignment fixtures are absent")

    _, transitions, alignment = load_aligned_transition_context(score_path, analysis_path)

    assert [item["offset"] for item in transitions] == [Fraction(39, 2), Fraction(24)]
    assert alignment["scale"] == "2/3"


def test_replay_does_not_emit_a_return_to_an_already_governing_state() -> None:
    first = _candidate("w1:transition:001", boundary_on_tonic=False)
    second = _candidate("w1:transition:002", boundary_on_tonic=False)
    second.update({"prior_state": "C major", "candidate_state": "F major"})

    result = replay_state_timeline(
        [first, second],
        {
            first["candidate_id"]: "tonicization",
            second["candidate_id"]: "modulation",
        },
    )

    assert result["emitted_state_change_count"] == 0
    assert result["candidates"][1]["emitted_state_change"] is False
