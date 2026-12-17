# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the La-mode residual diagnostic."""

from __future__ import annotations

from tools.tims_to_melo.residual_analysis import analyze, classify_residual


def token(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "work_id": "work-1",
        "corpus_id": "distant-listening-corpus",
        "mode": "La-mode",
        "normalizer_result": "Named",
        "canonical_melo_identity": "La5",
        "canonical_melo_name": "La5",
        "source_function_label": "i",
        "ambiguity_dimension": None,
        "member_ngens": [-2, 1, 2],
        "analytical_root_ngen": 1,
        "evidence_status": {"shape_root": "deterministically_derived"},
    }
    value.update(overrides)
    return value


def test_named_residual_distinguishes_explicit_change_from_plain_function() -> None:
    assert classify_residual(
        token(canonical_melo_identity="Mi:So+4,m6", source_function_label="V(64)")
    ) == "named_explicit_extension_or_alteration"
    assert classify_residual(
        token(canonical_melo_identity="Ti3+M5", source_function_label="ii")
    ) == "named_plain_function_noncore"
    assert classify_residual(token()) is None


def test_refusal_classes_preserve_the_evidence_boundary() -> None:
    assert classify_residual(
        token(normalizer_result="InsufficientInterpretation", ambiguity_dimension="chord_membership")
    ) == "source_missing_chord_membership"
    assert classify_residual(
        token(normalizer_result="InsufficientInterpretation", ambiguity_dimension="shape_root")
    ) == "legacy_shape_root_mapping_gap"
    assert classify_residual(
        token(normalizer_result="Unparseable", analytical_root_ngen=None)
    ) == "source_missing_analytical_root"
    assert classify_residual(
        token(normalizer_result="Unparseable", ambiguity_dimension="note_field")
    ) == "legacy_source_note_field_limit"


def test_functional_diminished_fold_is_a_normalizer_boundary_candidate() -> None:
    assert classify_residual(
        token(
            normalizer_result="Unparseable",
            canonical_melo_identity=None,
            source_function_label="viio/#VII",
            member_ngens=[-1, 5, 8],
            analytical_root_ngen=-1,
            evidence_status={"shape_root": "source_stated_applied_function"},
        )
    ) == "normalizer_field_fold_candidate"


def test_analysis_reports_mode_denominators_and_ranked_tail_excess() -> None:
    rows = [
        token(),
        token(work_id="work-2", canonical_melo_identity="Ti3+M5", source_function_label="ii"),
        token(
            work_id="work-3",
            mode="Do-mode",
            canonical_melo_identity="Do+4,5",
            canonical_melo_name="Do+4,5",
            source_function_label="I(4)",
        ),
    ]
    result = analyze(rows)
    assert result["mode_counts"]["La-mode"]["named_count"] == 2
    assert result["mode_counts"]["La-mode"]["named_noncore_count"] == 1
    assert result["la_mode_named_tail_clusters"][0]["shape_body"] == "Ti3+M5"
    assert result["la_minus_do_named_tail_excess"][0]["shape_body"] == "Ti3+M5"
