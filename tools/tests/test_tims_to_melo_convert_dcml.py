# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the full Distant Listening conversion driver."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.tims_to_melo.canonical_records import _normalizer_fields, _replace_corpus_rows
from tools.tims_to_melo.convert_dcml import (
    CORPUS_ID,
    _linear_status,
    _structure_evidence_status,
    _tonal_context_fields,
)


def test_replacing_regions_uses_nested_provenance_corpus_id(tmp_path) -> None:
    path = tmp_path / "regions.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": "melo-tims-to-melo/v1",
                "rows": [
                    {"region_id": "keep", "provenance": {"corpus_id": "another-corpus"}},
                    {"region_id": "old", "provenance": {"corpus_id": CORPUS_ID}},
                ]
            }
        ),
        encoding="utf-8",
    )

    _replace_corpus_rows(
        path,
        [{"region_id": "new", "provenance": {"corpus_id": CORPUS_ID}}],
    )

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert [row["region_id"] for row in payload["rows"]] == ["keep", "new"]


def test_replacing_chords_uses_top_level_corpus_id(tmp_path) -> None:
    path = tmp_path / "chords.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": "melo-tims-to-melo/v1",
                "rows": [
                    {"token_id": "keep", "corpus_id": "another-corpus"},
                    {"token_id": "old", "corpus_id": CORPUS_ID},
                ]
            }
        ),
        encoding="utf-8",
    )

    _replace_corpus_rows(path, [{"token_id": "new", "corpus_id": CORPUS_ID}])

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert [row["token_id"] for row in payload["rows"]] == ["keep", "new"]


def test_replacement_can_target_an_independent_corpus(tmp_path) -> None:
    path = tmp_path / "works.json"
    path.write_text(
        json.dumps({"schema_version": "melo-tims-to-melo/v1", "rows": [{"work_id": "old", "corpus_id": "rock-corpus"}]}),
        encoding="utf-8",
    )
    _replace_corpus_rows(
        path,
        [{"work_id": "new", "corpus_id": "rock-corpus"}],
        corpus_id="rock-corpus",
    )
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["rows"] == [{"work_id": "new", "corpus_id": "rock-corpus"}]


def test_linear_status_does_not_turn_an_unmarked_token_into_false_evidence() -> None:
    assert _linear_status({"pedal": ""}) == "unknown"
    assert _linear_status({"pedal": "V"}) == "pedal"


def test_source_field_crossing_has_a_typed_ambiguity_dimension() -> None:
    fields = _normalizer_fields(
        {
            "kind": "Unparseable",
            "detail": "legacy-source-field-crossing-changes-lattice-intervals",
            "folds": 1,
        }
    )
    assert fields["ambiguity_dimension"] == "note_field"


def test_recovered_structure_preserves_per_field_evidence() -> None:
    status = _structure_evidence_status(
        {
            "_melo_membership_evidence": "score_span_observation",
            "_melo_analytical_root_evidence": "label_derived",
            "_melo_bass_evidence": "score_span_observation",
        },
        has_membership=True,
        analytical_root=2,
        bass=-1,
        application_base_evidence="defaulted_to_analytical_root",
        function_status="mapped",
    )

    assert status == {
        "membership": "score_span_observation",
        "analytical_root": "label_derived",
        "application_base": "defaulted_to_analytical_root",
        "bass": "score_span_observation",
        "shape_root": "mapped",
    }


def test_every_converted_chord_carries_persistent_and_optional_applied_context() -> None:
    fields = _tonal_context_fields(
        analysis_id="analysis",
        context={
            "persistent_event_id": "persistent:1",
            "applied_event_id": "persistent:1:applied:1",
            "candidate_applied_event_ids": ["persistent:1:applied:1"],
        },
        applied_events={
            "persistent:1:applied:1": {
                "tonal_nature": "tonicization_supported_by_return"
            }
        },
    )
    assert fields == {
        "persistent_tonal_event_id": "analysis:persistent:1",
        "applied_tonal_event_id": "analysis:persistent:1:applied:1",
        "candidate_applied_tonal_event_ids": [
            "analysis:persistent:1:applied:1"
        ],
        "tonal_context_nature": "tonicization_supported_by_return",
        "tonal_event_decision_status": "source_only",
        "evidence_supported_tonal_nature": "tonicization_supported_by_return",
        "candidate_evidence_supported_tonal_natures": [
            "tonicization_supported_by_return"
        ],
    }


def test_supported_modulation_does_not_change_state_without_boundaries() -> None:
    fields = _tonal_context_fields(
        analysis_id="analysis",
        context={
            "persistent_event_id": "persistent:1",
            "applied_event_id": "persistent:1:applied:1",
            "candidate_applied_event_ids": ["persistent:1:applied:1"],
        },
        applied_events={
            "persistent:1:applied:1": {
                "tonal_nature": "tonicization_or_unnotated_modulation",
                "adjudication": {
                    "adjudicated_nature": "tonicization_or_unnotated_modulation",
                    "evidence_supported_nature": (
                        "unnotated_modulation_supported_by_score"
                    ),
                    "decision_status": "nature_supported_boundaries_unresolved",
                },
            }
        },
    )
    assert fields["tonal_context_nature"] == (
        "tonicization_or_unnotated_modulation"
    )
    assert fields["evidence_supported_tonal_nature"] == (
        "unnotated_modulation_supported_by_score"
    )
    assert fields["tonal_event_decision_status"] == (
        "nature_supported_boundaries_unresolved"
    )


def test_replacing_corpus_streams_existing_evidence_and_sorts_all_rows(tmp_path, monkeypatch):
    path = tmp_path / "chord-tokens.json"
    payload = {"schema_version": "melo-tims-to-melo/v1", "rows": [
        {"token_id": "z", "corpus_id": "other", "chord_evidence": {"proof": "x" * 70000}},
        {"token_id": "old", "corpus_id": CORPUS_ID},
        {"token_id": "a", "corpus_id": "other"},
    ]}
    path.write_text(json.dumps(payload))
    read_text = Path.read_text

    def guarded_read(self, *args, **kwargs):
        if self == path:
            raise AssertionError("whole evidence partition loaded into memory")
        return read_text(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_text", guarded_read)
        _replace_corpus_rows(path, [{"token_id": "m", "corpus_id": CORPUS_ID}])
    result = json.loads(path.read_text())["rows"]
    assert [row["token_id"] for row in result] == ["a", "m", "z"]
    assert result[-1]["chord_evidence"] == payload["rows"][0]["chord_evidence"]


def test_corrupt_existing_partition_is_not_replaced(tmp_path):
    path = tmp_path / "chord-tokens.json"
    original = '{"rows":[{"token_id":"old","corpus_id":"other"}],"schema_version":"unknown"}'
    path.write_text(original)
    with pytest.raises(ValueError, match="metadata"):
        _replace_corpus_rows(path, [{"token_id": "new", "corpus_id": CORPUS_ID}])
    assert path.read_text() == original
    assert not list(tmp_path.glob(".corpus-rows-*"))
