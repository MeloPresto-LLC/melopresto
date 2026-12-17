# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for provenance-preserving recovery of missing DCML chord structure."""

from __future__ import annotations

from tools.tims_to_melo.source_structure import (
    recover_missing_chord_structures,
    structural_outlier_reason,
)


def row(**overrides: str) -> dict[str, str]:
    value = {
        "mc": "1",
        "mc_onset": "0",
        "quarterbeats": "0",
        "duration_qb": "1",
        "label": "I",
        "globalkey": "C",
        "localkey": "I",
        "numeral": "I",
        "form": "",
        "figbass": "",
        "changes": "",
        "relativeroot": "",
        "special": "",
        "chord_tones": "",
        "root": "",
        "bass_note": "",
    }
    value.update(overrides)
    return value


def test_frescobaldi_analysis_is_an_explicit_structural_outlier(tmp_path) -> None:
    harmony_path = tmp_path / "frescobaldi_fiori_musicali" / "harmonies" / (
        "12.16_Toccata_cromaticha_per_l’elevatione_phrygian.harmonies.tsv"
    )

    reason = structural_outlier_reason(tmp_path, harmony_path)

    assert reason is not None
    assert "entire analysis" in reason


def test_other_analyses_are_not_structural_outliers(tmp_path) -> None:
    harmony_path = tmp_path / "sample" / "harmonies" / "piece.harmonies.tsv"

    assert structural_outlier_reason(tmp_path, harmony_path) is None


def test_invalid_half_diminished_syntax_uses_the_observed_score_span(tmp_path) -> None:
    harmony_path = tmp_path / "sample" / "harmonies" / "piece.harmonies.tsv"
    notes_path = tmp_path / "sample" / "notes" / "piece.notes.tsv"
    notes_path.parent.mkdir(parents=True)
    notes_path.write_text(
        "quarterbeats\tduration_qb\ttpc\tmidi\n"
        "0\t1\t2\t50\n"
        "0\t1\t3\t45\n"
        "0\t1\t5\t47\n"
        "0\t1\t0\t72\n",
        encoding="utf-8",
    )
    malformed = row(
        label="ii%6(9)/i",
        globalkey="D",
        localkey="V",
        numeral="ii",
        form="%",
        figbass="6",
        changes="9",
        relativeroot="i",
    )

    recovered = recover_missing_chord_structures(
        tmp_path, harmony_path, [malformed]
    )[0]

    assert set(recovered["chord_tones"].split(",")) == {"-3", "-1", "0", "2"}
    assert recovered["root"] == "2"
    assert recovered["bass_note"] == "0"
    assert recovered["_melo_membership_evidence"] == "score_span_observation"
    assert recovered["_melo_analytical_root_evidence"] == "label_derived"
    assert recovered["_melo_bass_evidence"] == "score_span_observation"


def test_phrase_marker_does_not_acquire_score_structure(tmp_path) -> None:
    recovered = recover_missing_chord_structures(
        tmp_path,
        tmp_path / "sample" / "harmonies" / "piece.harmonies.tsv",
        [row(label="\\\\", numeral="")],
    )[0]

    assert recovered["chord_tones"] == ""
