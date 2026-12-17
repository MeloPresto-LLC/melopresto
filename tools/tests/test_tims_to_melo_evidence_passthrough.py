# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Absent score evidence is a working provider, never a pipeline stop."""

from tools.tims_to_melo.naming_pipeline import name_chord
from tools.tims_to_melo.naming_seam import (
    ChordInterpretation,
    ChordNeighbourhood,
    NamingChord,
    NamingEvidence,
)


def test_empty_evidence_supplies_a_working_absent_provider() -> None:
    evidence = NamingEvidence.empty()
    assert evidence.adjudications is None
    assert evidence.score is not None
    assert evidence.score.surface(None, None) is None
    assert evidence.score.symmetric(None) is None
    assert evidence.score.field_spelling(None) is None
    assert evidence.score.recenter(None, None) is None
    assert evidence.score.respell(None) is None
    assert evidence.score.alignment(None) is None
    assert evidence.score.arpeggiation(None) is None


def test_empty_evidence_passes_through_to_the_late_functional_gates() -> None:
    interpretation = ChordInterpretation(
        source_global_key_claim="source frame",
        source_local_key_claim="source region",
        source_function_label="source function",
        source_local_tonic_ngen=0,
        mode="Do-mode",
        shape_root=None,
        borrowed_from_mode=None,
        function_status="contested",
        native_notes_ngen=(0, 2),
        native_input={
            "notes_ngen": [0, 2],
            "mode": "Do-mode",
            "bass_ngen": 0,
            "analytical_root_ngen": None,
            "analytical_root_sounded": True,
            "application_base_ngen": None,
            "function": None,
        },
        normalizer_result={"kind": "Unparseable", "detail": "test refusal", "folds": 0},
        transposition_ngen=0,
        transposition_equivalent=True,
    )
    chord = NamingChord("test:1", 0, interpretation, None)
    outcome = name_chord(ChordNeighbourhood((chord,), 0), NamingEvidence.empty())
    assert outcome.interpretation is not None
    assert outcome.interpretation.normalizer_result["kind"] == "Unparseable"
    assert "extended_field" in outcome.attempted_routes
    assert "documented_unknown" in outcome.attempted_routes
