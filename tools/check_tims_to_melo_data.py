#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Validate the canonical TiMS-to-MeloPresto research authority offline."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any


SCHEMA_VERSION = "melo-tims-to-melo/v1"
TRANSFORMATION_VERSION = "tims-to-melo/v1"
DEFAULT_ROOT = pathlib.Path("research/tims_to_melopresto")
DATA_FILES = {
    "sources": "data/sources.json",
    "works": "data/works.json",
    "regions": "data/regions.json",
    "note_events": "data/note-events.json",
    "chord_tokens": "data/chord-tokens.json",
}
#: The trails dataset is optional so that authorities predating the trail
#: layer keep validating, but it is fully validated wherever it is present.
OPTIONAL_DATA_FILES = {
    "trails": "data/trails.json",
}
MODES = {f"{syllable}-mode" for syllable in ("Do", "Re", "Mi", "Fa", "So", "La", "Ti")}
STRATA = {"common_practice", "popular", "jazz"}
CONFIDENCE = {"high", "medium", "low", "unknown"}
EVIDENCE_STATUS = {"source_stated", "derived", "inferred", "contested", "unknown"}
ADJUDICATION_SOURCE_KINDS = {
    "published_literature",
    "literature_silence",
    "owner_decision",
    "corpus_note_table",
    "authoritative_engraving",
    "corpus_documentation",
    "source_recording",
    "independent_expert_analysis",
}
ADJUDICATION_STATUSES = {"recorded", "adopted", "dissent"}
#: Exactly one primary identifier per adjudication; text citations are derived
#: from these, never the other way around (owner decision, 2026-08-05).
ADJUDICATION_IDENTIFIER_KEYS = {
    "doi",
    "isbn",
    "urn",
    "proquest",
    "url",
    "ledger_event_id",
}
_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_ISBN_RE = re.compile(r"^(?:\d[- ]?){9}[\dXx]$|^(?:\d[- ]?){12}\d$")


def validate_adjudication_entry(entry: object, label: str, errors: list) -> None:
    """Validate one identifier-first adjudication record."""
    if not isinstance(entry, dict):
        errors.append(f"{label}: an adjudication entry must be an object")
        return
    if not isinstance(entry.get("adjudication_id"), str) or not entry.get("adjudication_id"):
        errors.append(f"{label}.adjudication_id: required non-empty string")
    if entry.get("source_kind") not in ADJUDICATION_SOURCE_KINDS:
        errors.append(
            f"{label}.source_kind: expected one of {sorted(ADJUDICATION_SOURCE_KINDS)}"
        )
    if entry.get("status") not in ADJUDICATION_STATUSES:
        errors.append(f"{label}.status: expected one of {sorted(ADJUDICATION_STATUSES)}")
    claim = entry.get("claim")
    if not isinstance(claim, str) or not claim.strip():
        errors.append(f"{label}.claim: required non-empty string")
    identifier = entry.get("identifier")
    if not isinstance(identifier, dict):
        errors.append(f"{label}.identifier: required object")
    else:
        keys = set(identifier) & ADJUDICATION_IDENTIFIER_KEYS
        unknown = set(identifier) - ADJUDICATION_IDENTIFIER_KEYS
        if unknown:
            errors.append(f"{label}.identifier: unknown keys {sorted(unknown)}")
        if len(keys) != 1:
            errors.append(
                f"{label}.identifier: exactly one of {sorted(ADJUDICATION_IDENTIFIER_KEYS)} required"
            )
        else:
            key = next(iter(keys))
            value = identifier[key]
            if not isinstance(value, str) or not value:
                errors.append(f"{label}.identifier.{key}: required non-empty string")
            elif key == "doi" and not _DOI_RE.match(value):
                errors.append(f"{label}.identifier.doi: malformed doi {value!r}")
            elif key == "isbn" and not _ISBN_RE.match(value):
                errors.append(f"{label}.identifier.isbn: malformed isbn {value!r}")
            elif key == "url" and not value.startswith(("http://", "https://")):
                errors.append(f"{label}.identifier.url: must be an http(s) URL")
    locus = entry.get("locus")
    if locus is not None:
        if not isinstance(locus, dict) or not all(
            isinstance(v, str) and v for v in locus.values()
        ):
            errors.append(f"{label}.locus: must be an object of non-empty strings")
    adopts = entry.get("adopts")
    if adopts is not None:
        if entry.get("status") != "adopted":
            errors.append(f"{label}.adopts: only an adopted entry may carry adopts")
        if not isinstance(adopts, dict) or adopts.get("kind") not in (
            "tonal_event_tonicization",
            "score_surface",
            "source_surface",
            "renotated_reading",
            "documented_nonfunctional",
            "functional_shape",
            "mode",
        ):
            errors.append(
                f"{label}.adopts.kind: unsupported machine-actionable evidence kind"
            )
        elif adopts.get("kind") == "renotated_reading":
            shift = adopts.get("shift_ngen")
            if not isinstance(shift, int) or isinstance(shift, bool) or shift % 12 != 0 or shift == 0:
                errors.append(
                    f"{label}.adopts.shift_ngen: required nonzero multiple of twelve"
                )
            shape = adopts.get("shape_root")
            if shape is not None and shape not in ("Do", "Re", "Mi", "Fa", "So", "La", "Ti"):
                errors.append(f"{label}.adopts.shape_root: must be a diatonic shape root")
        elif adopts.get("kind") in {"score_surface", "source_surface"}:
            members = adopts.get("members_relative")
            if not isinstance(members, list) or not members or not all(
                isinstance(v, int) and not isinstance(v, bool) for v in members
            ):
                errors.append(
                    f"{label}.adopts.members_relative: required non-empty integer list"
                )
            for optional_key in ("root_relative", "bass_relative"):
                value = adopts.get(optional_key)
                if value is not None and (
                    not isinstance(value, int) or isinstance(value, bool)
                ):
                    errors.append(f"{label}.adopts.{optional_key}: must be an integer")
            shape = adopts.get("shape_root")
            if shape is not None and shape not in (
                "Do", "Re", "Mi", "Fa", "So", "La", "Ti"
            ):
                errors.append(f"{label}.adopts.shape_root: must be a diatonic shape root")
            # Owner ruling 4a of 2026-08-06: a surface may drop a labelled
            # member, and the dropped member is named explicitly. Whether the
            # drop is authorized is a question about the evidence at the
            # location, so the converter enforces that; the shape is enforced
            # here.
            dropped = adopts.get("dropped_members_relative")
            if dropped is not None and (
                not isinstance(dropped, list)
                or not dropped
                or not all(
                    isinstance(v, int) and not isinstance(v, bool) for v in dropped
                )
            ):
                errors.append(
                    f"{label}.adopts.dropped_members_relative: "
                    "required non-empty integer list when present"
                )
            # An adopted surface may also state the frame its membership is
            # measured in, in the same sense `renotated_reading` uses. Unlike
            # that kind, the shift here need not be a multiple of twelve,
            # because this is a re-measurement of the frame rather than an
            # enharmonic respelling of the same pitches. It is fenced to the
            # range the corpus's own frame searches use, twenty-four
            # stack-of-fifths positions either way, so that a typo cannot
            # silently relocate a chord to an arbitrary corner of the lattice.
            shift = adopts.get("shift_ngen")
            if shift is not None and (
                not isinstance(shift, int)
                or isinstance(shift, bool)
                or shift == 0
                or abs(shift) > 24
            ):
                errors.append(
                    f"{label}.adopts.shift_ngen: must be a nonzero integer "
                    "within twenty-four stack-of-fifths positions"
                )
        elif adopts.get("kind") == "tonal_event_tonicization":
            # Owner instruction of 2026-08-06: the adjudication may name which
            # candidate applied event applies, and may supply the reviewed
            # shape root a label with an accidental cannot yield.
            event_id = adopts.get("applied_event_id")
            if event_id is not None and (
                not isinstance(event_id, str) or not event_id
            ):
                errors.append(
                    f"{label}.adopts.applied_event_id: must be a non-empty string"
                )
            shape = adopts.get("shape_root")
            if shape is not None and shape not in (
                "Do", "Re", "Mi", "Fa", "So", "La", "Ti"
            ):
                errors.append(f"{label}.adopts.shape_root: must be a diatonic shape root")
        elif adopts.get("kind") == "functional_shape":
            if adopts.get("shape_root") not in ("Do", "Re", "Mi", "Fa", "So", "La", "Ti"):
                errors.append(f"{label}.adopts.shape_root: must be a diatonic shape root")
        elif adopts.get("kind") == "mode":
            if adopts.get("mode") not in MODES:
                errors.append(f"{label}.adopts.mode: must be a MeloPresto mode")
    attach = entry.get("attach")
    if not isinstance(attach, dict) or len(attach) != 1 or not (
        set(attach) <= {"work_id", "source_location"}
    ):
        errors.append(
            f"{label}.attach: exactly one of work_id or source_location required"
        )
    elif not isinstance(next(iter(attach.values())), str) or not next(iter(attach.values())):
        errors.append(f"{label}.attach: target must be a non-empty string")
EQUIVALENCE_STATUS = {"not_tested", "equivalent", "disagrees", "not_applicable"}
REDISTRIBUTION = {"permitted", "restricted", "prohibited"}
ACQUISITION_KINDS = {"existing_local", "fork", "clone", "archive", "manifest_only"}
FORBIDDEN_KEY_FIELDS = {"key", "melo_key", "current_key", "derived_key", "key_signature"}
PROVENANCE_FIELDS = {
    "corpus_id",
    "citation",
    "rights",
    "transformation_version",
    "consumer",
}

SOURCE_FIELDS = {
    "corpus_id",
    "upstream_name",
    "upstream_url",
    "acquisition_kind",
    "fork_url",
    "upstream_commit",
    "content_manifest",
    "license",
    "redistribution",
    "rights_source",
    "retrieved_at",
    "notes",
}
WORK_FIELDS = {
    "work_id",
    "corpus_id",
    "source_work_id",
    "title",
    "composer",
    "stratum",
    "source_files",
    "rights",
    "analyses",
}
ANALYSIS_FIELDS = {
    "analysis_id",
    "analyst",
    "citation",
    "source_tims_key_claims",
    "source_mode_claims",
    "location_system",
}
REGION_FIELDS = {
    "region_id",
    "work_id",
    "analysis_id",
    "source_start",
    "source_end",
    "source_tims_key_claim",
    "diatonic_pitch_set_evidence",
    "mode",
    "reference_pitch_re0",
    "status",
    "confidence",
    "alternatives",
    "direct_transposition_equivalence",
    "provenance",
}
REGION_OPTIONAL_FIELDS = {
    "persistent_tonal_event_id",
    "reference_pitch_re0_spelling_ngen",
    "timeline_change",
}
NOTE_FIELDS = {
    "event_id",
    "work_id",
    "analysis_id",
    "source_location",
    "source_notation",
    "source_pitch_evidence",
    "voice",
    "lattice",
    "membership_status",
    "status",
    "confidence",
    "alternatives",
    "provenance",
}
CHORD_FIELDS = {
    "token_id",
    "analysis_id",
    "region_id",
    "work_id",
    "corpus_id",
    "source_location",
    "duration",
    "source_function_label",
    "source_chord_symbol",
    "source_bass_evidence",
    "mode",
    "member_ngens",
    "analytical_root_ngen",
    "analytical_root_sounded",
    "application_base_ngen",
    "bass_ngen",
    "shape_root_ngen",
    "borrowed_from_mode",
    "linear_status",
    "canonical_melo_identity",
    "canonical_melo_name",
    "normalizer_result",
    "ambiguity_dimension",
    "candidates",
    "folds",
    "evidence_status",
    "confidence",
    "alternatives",
    "provenance",
}
CHORD_OPTIONAL_FIELDS = {
    "construction_choice", "bass_basis", "chord_evidence", "observation_status",
    "adjudications",
    "persistent_tonal_event_id",
    "applied_tonal_event_id",
    "candidate_applied_tonal_event_ids",
    "tonal_context_nature",
    "tonal_event_decision_status",
    "evidence_supported_tonal_nature",
    "candidate_evidence_supported_tonal_natures",
}
TIMELINE_CHANGES = {
    "initial_state",
    "reference_pitch_change",
    "mode_change",
    "reference_pitch_and_mode_change",
}
TONAL_CONTEXT_NATURES = {
    "persistent_region",
    "tonicization_supported_by_return",
    "source_notated_tonicization_candidate",
    "tonicization_or_unnotated_modulation",
    "modulation_preparation",
    "tonicization_supported_by_score_return",
    "unnotated_modulation_supported_by_score",
}
TONAL_EVENT_DECISION_STATUSES = {
    "not_applicable",
    "source_only",
    "source_established",
    "resolved",
    "unresolved",
    "nature_supported_boundaries_unresolved",
}

#: The trails dataset (record schema `melo-trails/v1`, owner instruction of
#: 2026-08-06). A trail is a fitted harmonic journey over a span of chord
#: tokens; `chord_token_ids` is the load-bearing link back to those tokens.
TRAIL_SCHEMA_VERSION = "melo-trails/v1"
#: The v0.1 taxonomy — (a) closed circuit in window, (b) closed circuit with
#: excursion, (c) drift, (d) hybrid, (e) open. "open" became the canonical
#: fifth type by owner ruling 2a of 2026-08-06; it was the classifier's honest
#: extra value before that.
TRAIL_TYPES = {"a", "b", "c", "d", "open"}
TRAIL_TYPE_NAMES = {
    "a": "closed circuit in window",
    "b": "closed circuit with excursion",
    "c": "drift",
    "d": "hybrid",
    "open": "open",
}
TRAIL_SCOPES = {"residue_passage", "whole_piece"}
TRAIL_SEGMENT_KINDS = {"tonal_bookend", "trail_interior"}
TRAIL_SEAM_DIRECTIONS = {"departure", "return"}
TRAIL_FIELDS = {
    "trail_id",
    "trail_schema_version",
    "scope",
    "composition",
    "work_id",
    "analysis_id",
    "corpus_id",
    "row_interval",
    "source_location_start",
    "source_location_end",
    "mn_range",
    "n_chords",
    "token_string",
    "token_refusal",
    "trail_type",
    "trail_type_name",
    "type_note",
    "net_displacement_fifths",
    "out_leg",
    "home_leg",
    "corridor_transits",
    "pointset_stations",
    "segment_pattern",
    "notated_global_key",
    "segments",
    "seams",
    "cusp",
    "applicability",
    "torus_orbits",
    "chord_token_ids",
}
TRAIL_OPTIONAL_FIELDS = {"provenance"}
TRAIL_ORBIT_FIELDS = {
    "operator",
    "period",
    "net_d2",
    "roots_unfolded_ngen",
    "wrap_from_ngen",
    "wrap_to_ngen",
    "row_span",
    "token",
}
TRAIL_SEGMENT_FIELDS = {
    "kind",
    "role",
    "row_interval",
    "mn_range",
    "n_chords",
    "home_center_label",
    "notated_key",
    "notated_local_key",
    "token_string",
    "trail_type",
    "net_displacement_fifths",
    "chord_token_id_start",
    "chord_token_id_end",
}
TRAIL_SEAM_FIELDS = {
    "row_index",
    "mn",
    "onset",
    "direction",
    "home_center_label",
    "notated_key",
    "notated_local_key",
    "moved",
    "chord_token_id",
}


def read_json(path: pathlib.Path, errors: list[str]) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{path}: cannot read valid JSON: {exc}")
        return None


def require_fields(
    row: Any,
    required: set[str],
    label: str,
    errors: list[str],
    optional: set[str] | None = None,
) -> bool:
    if not isinstance(row, dict):
        errors.append(f"{label}: record must be an object")
        return False
    missing = sorted(required - set(row))
    if missing:
        errors.append(f"{label}: missing required fields: {', '.join(missing)}")
        return False
    extra = sorted(set(row) - required - (optional or set()))
    if extra:
        errors.append(f"{label}: unknown fields: {', '.join(extra)}")
        return False
    return True


def require_unique(rows: list[dict[str, Any]], field: str, label: str, errors: list[str]) -> set[str]:
    values: set[str] = set()
    for index, row in enumerate(rows):
        value = row.get(field)
        if not isinstance(value, str) or not value:
            errors.append(f"{label}[{index}].{field}: must be a non-empty string")
        elif value in values:
            errors.append(f"{label}: duplicate {field} {value!r}")
        else:
            values.add(value)
    return values


def reject_key_fields(value: Any, label: str, errors: list[str]) -> None:
    if isinstance(value, dict):
        for field, child in value.items():
            if field.lower() in FORBIDDEN_KEY_FIELDS:
                errors.append(f"{label}.{field}: forbidden MeloPresto key field")
            reject_key_fields(child, f"{label}.{field}", errors)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            reject_key_fields(child, f"{label}[{index}]", errors)


def validate_provenance(value: Any, label: str, corpus_ids: set[str], errors: list[str]) -> None:
    if not isinstance(value, dict):
        errors.append(f"{label}.provenance: must be an object")
        return
    missing = sorted(PROVENANCE_FIELDS - set(value))
    if missing:
        errors.append(f"{label}.provenance: missing fields: {', '.join(missing)}")
        return
    if value.get("corpus_id") not in corpus_ids:
        errors.append(f"{label}.provenance: unknown corpus_id {value.get('corpus_id')!r}")
    for field in ("citation", "rights", "consumer"):
        if not isinstance(value.get(field), str) or not value[field].strip():
            errors.append(f"{label}.provenance.{field}: must be a non-empty string")
    if value.get("transformation_version") != TRANSFORMATION_VERSION:
        errors.append(
            f"{label}.provenance.transformation_version: expected {TRANSFORMATION_VERSION!r}"
        )


def validate_contested(row: dict[str, Any], label: str, errors: list[str]) -> None:
    if row.get("status") == "contested" and not row.get("alternatives"):
        errors.append(f"{label}: contested record requires alternatives")


def load_authority(root: pathlib.Path, errors: list[str]) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]]:
    manifest = read_json(root / "manifest.json", errors)
    if not isinstance(manifest, dict):
        manifest = {}
    registered = manifest.get("data_files")
    present = dict(DATA_FILES)
    for name, relative in OPTIONAL_DATA_FILES.items():
        registered_here = isinstance(registered, dict) and name in registered
        if registered_here or (root / relative).is_file():
            present[name] = relative
    datasets: dict[str, list[dict[str, Any]]] = {}
    for name, relative in present.items():
        payload = read_json(root / relative, errors)
        if not isinstance(payload, dict):
            datasets[name] = []
            continue
        if set(payload) != {"schema_version", "rows"}:
            errors.append(f"{relative}: envelope must contain exactly schema_version and rows")
        if payload.get("schema_version") != SCHEMA_VERSION:
            errors.append(f"{relative}: unsupported schema_version")
        rows = payload.get("rows")
        if not isinstance(rows, list):
            errors.append(f"{relative}: rows must be an array")
            rows = []
        datasets[name] = rows
    return manifest, datasets


def validate_sources(rows: list[dict[str, Any]], errors: list[str]) -> set[str]:
    ids = require_unique(rows, "corpus_id", "sources", errors)
    for index, row in enumerate(rows):
        label = f"sources[{index}]"
        if not require_fields(row, SOURCE_FIELDS, label, errors):
            continue
        if row["acquisition_kind"] not in ACQUISITION_KINDS:
            errors.append(f"{label}.acquisition_kind: invalid value")
        if row["redistribution"] not in REDISTRIBUTION:
            errors.append(f"{label}.redistribution: invalid value")
        for field in ("upstream_name", "upstream_url", "upstream_commit", "license", "rights_source", "retrieved_at"):
            if not isinstance(row[field], str) or not row[field].strip():
                errors.append(f"{label}.{field}: must be a non-empty string")
        if not isinstance(row["content_manifest"], list):
            errors.append(f"{label}.content_manifest: must be an array")
        else:
            for item_index, item in enumerate(row["content_manifest"]):
                item_label = f"{label}.content_manifest[{item_index}]"
                if not isinstance(item, dict) or set(item) != {"path", "size", "sha256"}:
                    errors.append(f"{item_label}: requires exactly path, size, and sha256")
                    continue
                if not isinstance(item["size"], int) or item["size"] < 0:
                    errors.append(f"{item_label}.size: must be a non-negative integer")
                if not re.fullmatch(r"[0-9a-f]{64}", str(item["sha256"])):
                    errors.append(f"{item_label}.sha256: must be a lowercase SHA-256 digest")
    return ids


def validate_works(
    rows: list[dict[str, Any]], corpus_ids: set[str], errors: list[str]
) -> tuple[set[str], dict[str, str]]:
    work_ids = require_unique(rows, "work_id", "works", errors)
    analysis_to_work: dict[str, str] = {}
    for index, row in enumerate(rows):
        label = f"works[{index}]"
        if not require_fields(row, WORK_FIELDS, label, errors, optional={"adjudications"}):
            continue
        for j, adj in enumerate(row.get("adjudications") or []):
            validate_adjudication_entry(adj, f"{label}.adjudications[{j}]", errors)
        if row["corpus_id"] not in corpus_ids:
            errors.append(f"{label}: unknown corpus_id {row['corpus_id']!r}")
        if row["stratum"] not in STRATA:
            errors.append(f"{label}.stratum: invalid value")
        if not isinstance(row["analyses"], list) or not row["analyses"]:
            errors.append(f"{label}.analyses: must be a non-empty array")
            continue
        for analysis_index, analysis in enumerate(row["analyses"]):
            analysis_label = f"{label}.analyses[{analysis_index}]"
            if not require_fields(analysis, ANALYSIS_FIELDS, analysis_label, errors):
                continue
            analysis_id = analysis["analysis_id"]
            if analysis_id in analysis_to_work:
                errors.append(f"works: duplicate analysis_id {analysis_id!r}")
            else:
                analysis_to_work[analysis_id] = row["work_id"]
    return work_ids, analysis_to_work


def validate_regions(
    rows: list[dict[str, Any]], work_ids: set[str], analysis_to_work: dict[str, str],
    corpus_ids: set[str], errors: list[str]
) -> set[str]:
    region_ids = require_unique(rows, "region_id", "regions", errors)
    for index, row in enumerate(rows):
        label = f"regions[{index}]"
        reject_key_fields(row, label, errors)
        if not require_fields(
            row, REGION_FIELDS, label, errors, optional=REGION_OPTIONAL_FIELDS
        ):
            continue
        if row["work_id"] not in work_ids:
            errors.append(f"{label}: unknown work_id {row['work_id']!r}")
        if row["analysis_id"] not in analysis_to_work:
            errors.append(f"{label}: unknown analysis_id {row['analysis_id']!r}")
        elif analysis_to_work[row["analysis_id"]] != row["work_id"]:
            errors.append(f"{label}: analysis_id belongs to another work")
        unknown_mode = row["mode"] is None and row["status"] == "unknown"
        if row["mode"] not in MODES and not unknown_mode:
            errors.append(f"{label}.mode: expected a MeloPresto mode or explicit unknown region")
        if row["status"] not in EVIDENCE_STATUS or row["confidence"] not in CONFIDENCE:
            errors.append(f"{label}: invalid status or confidence")
        if row["direct_transposition_equivalence"] not in EQUIVALENCE_STATUS:
            errors.append(f"{label}.direct_transposition_equivalence: invalid value")
        if "timeline_change" in row and row["timeline_change"] not in TIMELINE_CHANGES:
            errors.append(f"{label}.timeline_change: invalid value")
        if "reference_pitch_re0_spelling_ngen" in row and (
            not isinstance(row["reference_pitch_re0_spelling_ngen"], int)
            or isinstance(row["reference_pitch_re0_spelling_ngen"], bool)
        ):
            errors.append(
                f"{label}.reference_pitch_re0_spelling_ngen: must be an integer"
            )
        if "persistent_tonal_event_id" in row and (
            not isinstance(row["persistent_tonal_event_id"], str)
            or not row["persistent_tonal_event_id"]
        ):
            errors.append(f"{label}.persistent_tonal_event_id: must be non-empty")
        validate_contested(row, label, errors)
        validate_provenance(row["provenance"], label, corpus_ids, errors)
    return region_ids


def validate_notes(
    rows: list[dict[str, Any]], work_ids: set[str], analysis_to_work: dict[str, str],
    corpus_ids: set[str], errors: list[str]
) -> None:
    require_unique(rows, "event_id", "note-events", errors)
    for index, row in enumerate(rows):
        label = f"note-events[{index}]"
        reject_key_fields(row, label, errors)
        if not require_fields(row, NOTE_FIELDS, label, errors):
            continue
        if row["work_id"] not in work_ids:
            errors.append(f"{label}: unknown work_id {row['work_id']!r}")
        if row["analysis_id"] not in analysis_to_work:
            errors.append(f"{label}: unknown analysis_id {row['analysis_id']!r}")
        lattice = row["lattice"]
        if not isinstance(lattice, dict) or set(lattice) != {"nPer", "nGen"}:
            errors.append(f"{label}.lattice: requires exactly nPer and nGen")
        elif not all(isinstance(lattice[field], int) and not isinstance(lattice[field], bool) for field in ("nPer", "nGen")):
            errors.append(f"{label}.lattice: lattice coordinates must be integers")
        if row["status"] not in EVIDENCE_STATUS or row["confidence"] not in CONFIDENCE:
            errors.append(f"{label}: invalid status or confidence")
        validate_contested(row, label, errors)
        validate_provenance(row["provenance"], label, corpus_ids, errors)


def validate_chords(
    rows: list[dict[str, Any]], work_ids: set[str], analysis_to_work: dict[str, str],
    region_ids: set[str], corpus_ids: set[str], errors: list[str]
) -> None:
    require_unique(rows, "token_id", "chord-tokens", errors)
    for index, row in enumerate(rows):
        label = f"chord-tokens[{index}]"
        reject_key_fields(row, label, errors)
        if not require_fields(
            row, CHORD_FIELDS, label, errors, optional=CHORD_OPTIONAL_FIELDS
        ):
            continue
        if "bass_basis" in row and row["bass_basis"] not in {"source_declared", "score_observed", "unavailable"}:
            errors.append(f"{label}: invalid bass evidence basis")
        choice = row.get("construction_choice")
        if choice is not None and (not isinstance(choice, dict) or set(choice) != {"shape_root", "basis"}
                                   or not choice.get("basis") or choice.get("shape_root") not in {"Do", "Re", "Mi", "Fa", "So", "La", "Ti"}):
            errors.append(f"{label}: invalid explicit construction choice")
        if row.get("chord_evidence") is not None:
            from tools.tims_to_melo.chord_evidence import validate_sequence
            try:
                evidence = row["chord_evidence"]
                validate_sequence(evidence)
                if row.get("observation_status") != evidence["observation_status"]:
                    raise ValueError("record observation status differs from its evidence")
            except (KeyError, TypeError, ValueError) as error:
                errors.append(f"{label}: invalid chord evidence: {error}")
        for j, adj in enumerate(row.get("adjudications") or []):
            validate_adjudication_entry(adj, f"{label}.adjudications[{j}]", errors)
        if row["corpus_id"] not in corpus_ids:
            errors.append(f"{label}: unknown corpus_id {row['corpus_id']!r}")
        if row["work_id"] not in work_ids:
            errors.append(f"{label}: unknown work_id {row['work_id']!r}")
        if row["analysis_id"] not in analysis_to_work:
            errors.append(f"{label}: unknown analysis_id {row['analysis_id']!r}")
        if row["region_id"] not in region_ids:
            errors.append(f"{label}: unknown region_id {row['region_id']!r}")
        unknown_mode = (row["mode"] is None
                        and row["normalizer_result"] in {"Unparseable", "InsufficientInterpretation", "OutOfScope"}
                        and row["canonical_melo_name"] is None)
        if row["mode"] not in MODES and not unknown_mode:
            errors.append(f"{label}.mode: expected a MeloPresto mode for a named chord")
        if "tonal_context_nature" in row and (
            row["tonal_context_nature"] not in TONAL_CONTEXT_NATURES
        ):
            errors.append(f"{label}.tonal_context_nature: invalid value")
        if "evidence_supported_tonal_nature" in row and (
            row["evidence_supported_tonal_nature"] is not None
            and row["evidence_supported_tonal_nature"]
            not in TONAL_CONTEXT_NATURES
        ):
            errors.append(f"{label}.evidence_supported_tonal_nature: invalid value")
        if "tonal_event_decision_status" in row and (
            row["tonal_event_decision_status"]
            not in TONAL_EVENT_DECISION_STATUSES
        ):
            errors.append(f"{label}.tonal_event_decision_status: invalid value")
        if "candidate_evidence_supported_tonal_natures" in row and (
            not isinstance(
                row["candidate_evidence_supported_tonal_natures"], list
            )
            or not all(
                value in TONAL_CONTEXT_NATURES
                for value in row[
                    "candidate_evidence_supported_tonal_natures"
                ]
            )
        ):
            errors.append(
                f"{label}.candidate_evidence_supported_tonal_natures: invalid value"
            )
        if "persistent_tonal_event_id" in row and (
            not isinstance(row["persistent_tonal_event_id"], str)
            or not row["persistent_tonal_event_id"]
        ):
            errors.append(f"{label}.persistent_tonal_event_id: must be non-empty")
        if "applied_tonal_event_id" in row and row["applied_tonal_event_id"] is not None and (
            not isinstance(row["applied_tonal_event_id"], str)
            or not row["applied_tonal_event_id"]
        ):
            errors.append(f"{label}.applied_tonal_event_id: must be null or non-empty")
        if "candidate_applied_tonal_event_ids" in row and (
            not isinstance(row["candidate_applied_tonal_event_ids"], list)
            or not all(
                isinstance(value, str) and value
                for value in row["candidate_applied_tonal_event_ids"]
            )
        ):
            errors.append(
                f"{label}.candidate_applied_tonal_event_ids: must contain strings"
            )
        members = row["member_ngens"]
        if not isinstance(members, list) or not all(isinstance(value, int) and not isinstance(value, bool) for value in members):
            errors.append(f"{label}.member_ngens: must contain only integer lattice note classes")
        root = row["analytical_root_ngen"]
        root_sounded = row["analytical_root_sounded"]
        folded_source_conflict = row.get("ambiguity_dimension") == "note_field"
        # Rule 17's documented-unknown `?@notelist` name attributes no
        # analytical root at all: it spells the sounding surface and records
        # that no function was found despite a diligent search. Every
        # analytical-root agreement rule below tests an attributed root against
        # the name, the members, or the bass, so none of them has anything to
        # test on such a row, whose residual analytical-root fields are a
        # pre-naming candidate rather than a claim. Field types are still
        # checked; only the agreement rules stand down.
        documented_unknown = isinstance(
            row.get("canonical_melo_name"), str
        ) and row["canonical_melo_name"].startswith("?@")
        if root is None:
            if root_sounded is not None:
                errors.append(
                    f"{label}.analytical_root_sounded: must be null when the root is unknown"
                )
        elif not isinstance(root_sounded, bool):
            errors.append(
                f"{label}.analytical_root_sounded: must be boolean when the root is known"
            )
        elif documented_unknown:
            pass
        elif root_sounded and root not in members and not folded_source_conflict:
            errors.append(f"{label}: sounded analytical root is not a chord member")
        elif not root_sounded and root in members and not folded_source_conflict:
            errors.append(f"{label}: omitted analytical root occurs among chord members")
        elif (
            not root_sounded
            and (row["bass_ngen"] is None or row["bass_ngen"] == root)
            and not folded_source_conflict
            and (
                row.get("application_base_ngen") is None
                or row["application_base_ngen"] == root
            )
        ):
            # With `Rr@`, the application base still sounds and supplies the
            # default bass, so only a silent default root demands an explicit
            # bass. A silent root may never itself be the bass.
            errors.append(
                f"{label}: omitted analytical root requires a different explicit bass"
            )
        base = row.get("application_base_ngen")
        if (
            base is not None
            and isinstance(base, int)
            and not isinstance(base, bool)
            and not folded_source_conflict
            and members
            and base not in members
            and not (base == root and root_sounded is False)
        ):
            errors.append(
                f"{label}: application base is not a chord member"
            )
        if (
            row.get("normalizer_result") == "Named"
            and isinstance(row.get("canonical_melo_name"), str)
            and not documented_unknown
            and row["canonical_melo_name"].startswith("!") != (root_sounded is False)
        ):
            errors.append(
                f"{label}: canonical name and analytical-root sounding status disagree"
            )
        for field in ("analytical_root_ngen", "application_base_ngen", "bass_ngen", "shape_root_ngen"):
            if row[field] is not None and (not isinstance(row[field], int) or isinstance(row[field], bool)):
                errors.append(f"{label}.{field}: must be an integer or null")
        if row["borrowed_from_mode"] is not None and row["borrowed_from_mode"] not in MODES:
            errors.append(f"{label}.borrowed_from_mode: expected a MeloPresto mode or null")
        if row["linear_status"] not in {"pedal", "cadential-64", "passing-64", "suspension", "common-tone-dim7", "none", "unknown"}:
            errors.append(f"{label}.linear_status: invalid value")
        if row["confidence"] not in CONFIDENCE:
            errors.append(f"{label}.confidence: invalid value")
        validate_provenance(row["provenance"], label, corpus_ids, errors)


def _trail_token_parser():
    """The canonical trail-token parser, or None when it cannot be imported."""
    repo_root = str(pathlib.Path(__file__).resolve().parents[1])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    try:
        from tools.tims_to_melo.trail_tokens import TrailTokenError, parse_trail
    except Exception:  # pragma: no cover - exercised only without the tools tree
        return None, None
    return parse_trail, TrailTokenError


def _trail_torus_renderer():
    """The canonical TORUS-token renderer, or its import error."""
    repo_root = str(pathlib.Path(__file__).resolve().parents[1])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    try:
        from tools.tims_to_melo.trail_probe_v2 import torus_token
    except Exception as error:  # pragma: no cover - simulated by a unit test
        return None, error
    return torus_token, None


def _validate_trail_orbit(
    orbit: Any,
    label: str,
    n_chords: Any,
    torus_renderer: Any,
    renderer_error: Exception | None,
    errors: list[str],
) -> None:
    if not require_fields(orbit, TRAIL_ORBIT_FIELDS, label, errors):
        return

    initial_error_count = len(errors)
    operator = orbit["operator"]
    if not isinstance(operator, str) or not operator.strip():
        errors.append(f"{label}.operator: must be a non-empty string")

    period = orbit["period"]
    period_is_valid = (
        isinstance(period, int) and not isinstance(period, bool) and period >= 2
    )
    if not period_is_valid:
        errors.append(f"{label}.period: must be an integer of at least two")

    net_d2 = orbit["net_d2"]
    if (
        not isinstance(net_d2, int)
        or isinstance(net_d2, bool)
        or net_d2 == 0
    ):
        errors.append(f"{label}.net_d2: must be a nonzero integer")

    roots = orbit["roots_unfolded_ngen"]
    roots_are_integers = isinstance(roots, list) and all(
        isinstance(root, int) and not isinstance(root, bool) for root in roots
    )
    if not roots_are_integers:
        errors.append(f"{label}.roots_unfolded_ngen: must be an integer array")
    elif period_is_valid and len(roots) != period:
        errors.append(
            f"{label}.roots_unfolded_ngen: must contain exactly {period} roots"
        )

    wrap_from = orbit["wrap_from_ngen"]
    wrap_to = orbit["wrap_to_ngen"]
    wrap_from_is_valid = wrap_from is None or (
        isinstance(wrap_from, int) and not isinstance(wrap_from, bool)
    )
    wrap_to_is_valid = wrap_to is None or (
        isinstance(wrap_to, int) and not isinstance(wrap_to, bool)
    )
    if not wrap_from_is_valid:
        errors.append(f"{label}.wrap_from_ngen: must be an integer or null")
    if not wrap_to_is_valid:
        errors.append(f"{label}.wrap_to_ngen: must be an integer or null")
    if (
        wrap_from_is_valid
        and wrap_to_is_valid
        and ((wrap_from is None) != (wrap_to is None))
    ):
        errors.append(
            f"{label}.wrap_from_ngen/.wrap_to_ngen: must both be null or "
            "both be integers"
        )

    row_span = orbit["row_span"]
    if (
        not isinstance(row_span, list)
        or len(row_span) != 2
        or not all(
            isinstance(position, int) and not isinstance(position, bool)
            for position in row_span
        )
        or not isinstance(n_chords, int)
        or isinstance(n_chords, bool)
        or not 0 <= row_span[0] < row_span[1] < n_chords
    ):
        errors.append(f"{label}.row_span: expected 0 <= start < end < n_chords")

    token = orbit["token"]
    if not isinstance(token, str) or not token.strip():
        errors.append(f"{label}.token: must be a non-empty string")

    if len(errors) != initial_error_count:
        return
    if torus_renderer is None:
        errors.append(
            f"{label}.token: cannot render canonical token: {renderer_error}"
        )
        return
    try:
        canonical_token = torus_renderer(orbit)
    except Exception as error:
        errors.append(f"{label}.token: cannot render canonical token: {error}")
        return
    if token != canonical_token:
        errors.append(
            f"{label}.token: expected canonical token {canonical_token!r}"
        )


def _validate_trail_segment(
    segment: Any, label: str, token_ids: set[str], errors: list[str]
) -> None:
    if not require_fields(segment, TRAIL_SEGMENT_FIELDS, label, errors):
        return
    if segment["kind"] not in TRAIL_SEGMENT_KINDS:
        errors.append(
            f"{label}.kind: expected one of {sorted(TRAIL_SEGMENT_KINDS)}"
        )
    interval = segment["row_interval"]
    if (
        not isinstance(interval, list)
        or len(interval) != 2
        or not all(isinstance(value, int) and not isinstance(value, bool) for value in interval)
        or interval[0] > interval[1]
    ):
        errors.append(f"{label}.row_interval: expected an ordered integer pair")
    if segment["trail_type"] is not None and segment["trail_type"] not in TRAIL_TYPES:
        errors.append(f"{label}.trail_type: expected one of {sorted(TRAIL_TYPES)} or null")
    if segment["kind"] == "trail_interior" and segment["trail_type"] is None:
        errors.append(f"{label}.trail_type: a trail interior requires a trail type")
    for field in ("chord_token_id_start", "chord_token_id_end"):
        value = segment[field]
        if value is not None and value not in token_ids:
            errors.append(f"{label}.{field}: unknown chord token {value!r}")


def _validate_trail_seam(
    seam: Any, label: str, token_ids: set[str], errors: list[str]
) -> None:
    if not require_fields(seam, TRAIL_SEAM_FIELDS, label, errors):
        return
    if not isinstance(seam["row_index"], int) or isinstance(seam["row_index"], bool):
        errors.append(f"{label}.row_index: must be an integer")
    if seam["direction"] not in TRAIL_SEAM_DIRECTIONS:
        errors.append(
            f"{label}.direction: expected one of {sorted(TRAIL_SEAM_DIRECTIONS)}"
        )
    if seam["chord_token_id"] is None:
        errors.append(f"{label}.chord_token_id: a seam must name its chord token")
    elif seam["chord_token_id"] not in token_ids:
        errors.append(
            f"{label}.chord_token_id: unknown chord token {seam['chord_token_id']!r}"
        )


def validate_trails(
    rows: list[dict[str, Any]],
    work_ids: set[str],
    analysis_to_work: dict[str, str],
    corpus_ids: set[str],
    token_ids: set[str],
    errors: list[str],
) -> None:
    """Validate the trails dataset against the taxonomy and the chord tokens."""
    seen: set[str] = set()
    parse_trail, TrailTokenError = _trail_token_parser()
    torus_renderer, torus_renderer_error = _trail_torus_renderer()
    for index, row in enumerate(rows):
        label = f"trails[{index}]"
        reject_key_fields(row, label, errors)
        if not require_fields(
            row, TRAIL_FIELDS, label, errors, optional=TRAIL_OPTIONAL_FIELDS
        ):
            continue
        trail_id = row["trail_id"]
        if not isinstance(trail_id, str) or not trail_id:
            errors.append(f"{label}.trail_id: must be a non-empty string")
        elif trail_id in seen:
            errors.append(f"trails: duplicate trail_id {trail_id!r}")
        else:
            seen.add(trail_id)
        if row["trail_schema_version"] != TRAIL_SCHEMA_VERSION:
            errors.append(
                f"{label}.trail_schema_version: expected {TRAIL_SCHEMA_VERSION!r}"
            )
        if row["scope"] not in TRAIL_SCOPES:
            errors.append(f"{label}.scope: expected one of {sorted(TRAIL_SCOPES)}")
        if row["corpus_id"] not in corpus_ids:
            errors.append(f"{label}: unknown corpus_id {row['corpus_id']!r}")
        if row["work_id"] not in work_ids:
            errors.append(f"{label}: unknown work_id {row['work_id']!r}")
        if row["analysis_id"] not in analysis_to_work:
            errors.append(f"{label}: unknown analysis_id {row['analysis_id']!r}")
        elif analysis_to_work[row["analysis_id"]] != row["work_id"]:
            errors.append(f"{label}: analysis_id belongs to another work")
        if row["trail_type"] not in TRAIL_TYPES:
            errors.append(f"{label}.trail_type: expected one of {sorted(TRAIL_TYPES)}")
        elif row["trail_type_name"] != TRAIL_TYPE_NAMES[row["trail_type"]]:
            errors.append(
                f"{label}.trail_type_name: expected "
                f"{TRAIL_TYPE_NAMES[row['trail_type']]!r} for type {row['trail_type']!r}"
            )
        interval = row["row_interval"]
        if (
            not isinstance(interval, list)
            or len(interval) != 2
            or not all(
                isinstance(value, int) and not isinstance(value, bool)
                for value in interval
            )
            or interval[0] > interval[1]
        ):
            errors.append(f"{label}.row_interval: expected an ordered integer pair")
        for field in ("composition", "source_location_start", "source_location_end"):
            if not isinstance(row[field], str) or not row[field]:
                errors.append(f"{label}.{field}: must be a non-empty string")
        if not isinstance(row["n_chords"], int) or isinstance(row["n_chords"], bool) or row["n_chords"] < 1:
            errors.append(f"{label}.n_chords: must be a positive integer")
        if row["net_displacement_fifths"] is not None and (
            not isinstance(row["net_displacement_fifths"], int)
            or isinstance(row["net_displacement_fifths"], bool)
        ):
            errors.append(f"{label}.net_displacement_fifths: must be an integer or null")
        token_string = row["token_string"]
        if token_string is None:
            if not isinstance(row["token_refusal"], str) or not row["token_refusal"]:
                errors.append(
                    f"{label}.token_refusal: a trail without a token string must "
                    "record why the grammar refused it"
                )
        elif not isinstance(token_string, str) or not token_string.strip():
            errors.append(f"{label}.token_string: must be a non-empty string or null")
        elif parse_trail is not None:
            try:
                parse_trail(token_string)
            except TrailTokenError as error:
                errors.append(f"{label}.token_string: the trail grammar refuses it: {error}")
        references = row["chord_token_ids"]
        if not isinstance(references, list) or not references or not all(
            isinstance(value, str) and value for value in references
        ):
            errors.append(f"{label}.chord_token_ids: required non-empty string array")
        else:
            if len(references) != row["n_chords"]:
                errors.append(
                    f"{label}.chord_token_ids: {len(references)} references for "
                    f"{row['n_chords']} chords"
                )
            for reference in references:
                if reference not in token_ids:
                    errors.append(f"{label}: unknown chord token {reference!r}")
        segments = row["segments"]
        if not isinstance(segments, list):
            errors.append(f"{label}.segments: must be an array")
        else:
            for segment_index, segment in enumerate(segments):
                _validate_trail_segment(
                    segment, f"{label}.segments[{segment_index}]", token_ids, errors
                )
        seams = row["seams"]
        if not isinstance(seams, list):
            errors.append(f"{label}.seams: must be an array")
        else:
            for seam_index, seam in enumerate(seams):
                _validate_trail_seam(
                    seam, f"{label}.seams[{seam_index}]", token_ids, errors
                )
        torus_orbits = row["torus_orbits"]
        if not isinstance(torus_orbits, list):
            errors.append(f"{label}.torus_orbits: must be an array")
        else:
            for orbit_index, orbit in enumerate(torus_orbits):
                _validate_trail_orbit(
                    orbit,
                    f"{label}.torus_orbits[{orbit_index}]",
                    row["n_chords"],
                    torus_renderer,
                    torus_renderer_error,
                    errors,
                )
        for field in ("cusp", "applicability"):
            if not isinstance(row[field], dict):
                errors.append(f"{label}.{field}: must be an object")
        if "provenance" in row:
            validate_provenance(row["provenance"], label, corpus_ids, errors)


def validate(root: pathlib.Path = DEFAULT_ROOT, mode: str = "incremental") -> list[str]:
    errors: list[str] = []
    manifest, datasets = load_authority(pathlib.Path(root), errors)
    if manifest.get("schema_version") != SCHEMA_VERSION:
        errors.append("manifest.json: unsupported schema_version")
    if manifest.get("transformation_version") != TRANSFORMATION_VERSION:
        errors.append("manifest.json: unsupported transformation_version")
    registered = manifest.get("data_files")
    if not isinstance(registered, dict):
        errors.append("manifest.json: data_files must be an object")
    else:
        expected = dict(DATA_FILES)
        for name, relative in OPTIONAL_DATA_FILES.items():
            if name in registered:
                expected[name] = relative
        if registered != expected:
            errors.append(
                "manifest.json: data_files does not match the canonical five-family "
                "layout plus the optional trails dataset"
            )
    normalizer = manifest.get("normalizer_commit")
    if not isinstance(normalizer, str) or not re.fullmatch(r"[0-9a-f]{40}", normalizer):
        errors.append("manifest.json: normalizer_commit must be a full Git commit identifier")

    corpus_ids = validate_sources(datasets["sources"], errors)
    work_ids, analysis_to_work = validate_works(datasets["works"], corpus_ids, errors)
    region_ids = validate_regions(
        datasets["regions"], work_ids, analysis_to_work, corpus_ids, errors
    )
    validate_notes(datasets["note_events"], work_ids, analysis_to_work, corpus_ids, errors)
    validate_chords(
        datasets["chord_tokens"], work_ids, analysis_to_work, region_ids, corpus_ids, errors
    )
    if "trails" in datasets:
        token_ids = {
            row["token_id"]
            for row in datasets["chord_tokens"]
            if isinstance(row, dict) and isinstance(row.get("token_id"), str)
        }
        validate_trails(
            datasets["trails"], work_ids, analysis_to_work, corpus_ids, token_ids, errors
        )

    if mode == "final":
        for name in ("sources", "works", "regions", "chord_tokens"):
            if not datasets[name]:
                errors.append(f"{name}: final mode requires at least one record")
        if manifest.get("authority_status") != "final":
            errors.append("manifest.json: final mode requires authority_status 'final'")
    elif mode != "incremental":
        errors.append(f"unsupported validation mode {mode!r}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=pathlib.Path, default=DEFAULT_ROOT)
    parser.add_argument("--mode", choices=("incremental", "final"), default="incremental")
    args = parser.parse_args(argv)
    errors = validate(args.root, args.mode)
    if errors:
        print("TiMS-to-MeloPresto data validation failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print(f"TiMS-to-MeloPresto data validation passed ({args.mode})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
