# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the TiMS-to-MeloPresto research-data authority."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_ROOT = REPO_ROOT / "research" / "tims_to_melopresto"


def load_validator():
    module_path = REPO_ROOT / "tools" / "check_tims_to_melo_data.py"
    spec = importlib.util.spec_from_file_location("check_tims_to_melo_data", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def copy_authority(tmp_path: Path) -> Path:
    destination = tmp_path / "authority"
    shutil.copytree(CANONICAL_ROOT, destination)
    return destination


def load_rows(root: Path, name: str) -> dict:
    return json.loads((root / "data" / name).read_text(encoding="utf-8"))


def write_rows(root: Path, name: str, payload: dict) -> None:
    (root / "data" / name).write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def source_row() -> dict:
    return {
        "corpus_id": "fixture-corpus",
        "upstream_name": "Fixture Corpus",
        "upstream_url": "https://example.invalid/fixture",
        "acquisition_kind": "manifest_only",
        "fork_url": None,
        "upstream_commit": "sha256:fixture-snapshot",
        "content_manifest": [],
        "license": "unknown",
        "redistribution": "restricted",
        "rights_source": "Fixture rights statement",
        "retrieved_at": "2026-08-02T00:00:00Z",
        "notes": "Synthetic test fixture; no third-party content.",
    }


def work_row() -> dict:
    return {
        "work_id": "fixture-work",
        "corpus_id": "fixture-corpus",
        "source_work_id": "work-1",
        "title": "Fixture Work",
        "composer": None,
        "stratum": "common_practice",
        "source_files": [],
        "rights": "restricted",
        "analyses": [
            {
                "analysis_id": "fixture-analysis",
                "analyst": "Fixture Analyst",
                "citation": "Synthetic fixture citation",
                "source_tims_key_claims": ["C major"],
                "source_mode_claims": ["major"],
                "location_system": "measure_beat",
            }
        ],
    }


def region_row() -> dict:
    return {
        "region_id": "fixture-region",
        "work_id": "fixture-work",
        "analysis_id": "fixture-analysis",
        "source_start": "1:1",
        "source_end": "2:1",
        "source_tims_key_claim": "C major",
        "diatonic_pitch_set_evidence": ["source key declaration"],
        "mode": "Do-mode",
        "reference_pitch_re0": None,
        "status": "source_stated",
        "confidence": "high",
        "alternatives": [],
        "direct_transposition_equivalence": "not_tested",
        "provenance": {
            "corpus_id": "fixture-corpus",
            "citation": "Synthetic fixture citation",
            "rights": "restricted",
            "transformation_version": "tims-to-melo/v1",
            "consumer": "compression_and_transcription",
        },
    }


def chord_row() -> dict:
    return {
        "token_id": "fixture-token",
        "analysis_id": "fixture-analysis",
        "region_id": "fixture-region",
        "work_id": "fixture-work",
        "corpus_id": "fixture-corpus",
        "source_location": "1:1",
        "duration": None,
        "source_function_label": "V",
        "source_chord_symbol": "G",
        "source_bass_evidence": "G",
        "mode": "Do-mode",
        "member_ngens": [1, 5, 9],
        "analytical_root_ngen": 1,
        "analytical_root_sounded": True,
        "application_base_ngen": 1,
        "bass_ngen": 1,
        "shape_root_ngen": 1,
        "borrowed_from_mode": None,
        "linear_status": "unknown",
        "canonical_melo_identity": "So:M3²",
        "canonical_melo_name": "So:M3²",
        "normalizer_result": "NamedChord",
        "ambiguity_dimension": None,
        "candidates": [],
        "folds": 0,
        "evidence_status": {
            "analytical_root": "source_stated",
            "bass": "source_stated",
            "shape_root": "derived",
        },
        "confidence": "high",
        "alternatives": [],
        "provenance": {
            "corpus_id": "fixture-corpus",
            "citation": "Synthetic fixture citation",
            "rights": "restricted",
            "transformation_version": "tims-to-melo/v1",
            "consumer": "compression_and_transcription",
        },
    }


def populate_minimal(root: Path) -> None:
    for filename, row in (
        ("sources.json", source_row()),
        ("works.json", work_row()),
        ("regions.json", region_row()),
        ("chord-tokens.json", chord_row()),
    ):
        payload = load_rows(root, filename)
        payload["rows"] = [row]
        write_rows(root, filename, payload)


def test_empty_canonical_authority_validates_incrementally() -> None:
    validator = load_validator()
    assert validator.validate(CANONICAL_ROOT, mode="incremental") == []


def test_final_mode_rejects_empty_authority() -> None:
    validator = load_validator()
    errors = validator.validate(CANONICAL_ROOT, mode="final")
    assert any("final mode" in error for error in errors)


def test_minimal_linked_records_validate(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    assert validator.validate(root, mode="incremental") == []


def test_optional_tonal_event_context_validates(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    regions = load_rows(root, "regions.json")
    regions["rows"][0].update(
        {
            "persistent_tonal_event_id": "fixture-analysis:persistent:1",
            "reference_pitch_re0_spelling_ngen": 2,
            "timeline_change": "initial_state",
        }
    )
    write_rows(root, "regions.json", regions)
    chords = load_rows(root, "chord-tokens.json")
    chords["rows"][0].update(
        {
            "persistent_tonal_event_id": "fixture-analysis:persistent:1",
            "applied_tonal_event_id": None,
            "candidate_applied_tonal_event_ids": [],
            "tonal_context_nature": "persistent_region",
            "tonal_event_decision_status": "not_applicable",
            "evidence_supported_tonal_nature": None,
            "candidate_evidence_supported_tonal_natures": [],
        }
    )
    write_rows(root, "chord-tokens.json", chords)
    assert validator.validate(root, mode="incremental") == []


@pytest.mark.parametrize("forbidden", ["key", "melo_key", "current_key"])
def test_derived_records_reject_melo_key_fields(tmp_path: Path, forbidden: str) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    payload = load_rows(root, "regions.json")
    payload["rows"][0][forbidden] = "C"
    write_rows(root, "regions.json", payload)
    assert any("forbidden MeloPresto key field" in error for error in validator.validate(root))


def test_source_tims_key_claim_is_preserved_and_allowed(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    assert validator.validate(root) == []


def test_missing_rights_and_provenance_are_rejected(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    source_payload = load_rows(root, "sources.json")
    del source_payload["rows"][0]["rights_source"]
    write_rows(root, "sources.json", source_payload)
    chord_payload = load_rows(root, "chord-tokens.json")
    del chord_payload["rows"][0]["provenance"]
    write_rows(root, "chord-tokens.json", chord_payload)
    errors = validator.validate(root)
    assert any("rights_source" in error for error in errors)
    assert any("provenance" in error for error in errors)


def test_broken_foreign_key_is_rejected(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    payload = load_rows(root, "chord-tokens.json")
    payload["rows"][0]["region_id"] = "missing-region"
    write_rows(root, "chord-tokens.json", payload)
    assert any("unknown region_id" in error for error in validator.validate(root))


def test_invalid_lattice_coordinate_is_rejected(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    payload = load_rows(root, "note-events.json")
    payload["rows"] = [
        {
            "event_id": "fixture-note",
            "work_id": "fixture-work",
            "analysis_id": "fixture-analysis",
            "source_location": "1:1",
            "source_notation": "G4",
            "source_pitch_evidence": "MIDI 67",
            "voice": "soprano",
            "lattice": {"nPer": 0, "nGen": 1.5},
            "membership_status": "chord_member",
            "status": "derived",
            "confidence": "high",
            "alternatives": [],
            "provenance": chord_row()["provenance"],
        }
    ]
    write_rows(root, "note-events.json", payload)
    assert any("lattice coordinates must be integers" in error for error in validator.validate(root))


def test_analytical_root_must_be_a_member_when_known(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    payload = load_rows(root, "chord-tokens.json")
    payload["rows"][0]["analytical_root_ngen"] = 2
    write_rows(root, "chord-tokens.json", payload)
    assert any("sounded analytical root is not a chord member" in error for error in validator.validate(root))


def test_an_omitted_analytical_root_requires_bang_and_a_different_bass(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    payload = load_rows(root, "chord-tokens.json")
    chord = payload["rows"][0]
    chord["analytical_root_sounded"] = False
    chord["member_ngens"] = [5, 9]
    chord["bass_ngen"] = 5
    chord["canonical_melo_identity"] = "!So:M3²"
    chord["canonical_melo_name"] = "!So:M3²/M3"
    chord["normalizer_result"] = "Named"
    write_rows(root, "chord-tokens.json", payload)
    assert validator.validate(root) == []


def test_documented_unknown_name_is_exempt_from_the_bang_rule(tmp_path: Path) -> None:
    """A `?@` name attributes no analytical root, so no leading `!` is owed.

    The `!` marker says "the analytical root this name attributes does not
    sound." A rule-17 documented-unknown `?@notelist` name attributes no
    analytical root at all — it spells the sounding surface and asserts that no
    function was found despite looking — so the marker has nothing to mark and
    the rule does not apply. This row is modelled on the real Distant Listening
    row `dcml:ABC:n03op18-3_02:published:row:245`.
    """
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    payload = load_rows(root, "chord-tokens.json")
    chord = payload["rows"][0]
    chord["member_ngens"] = [-1, 0, 3, 6]
    chord["analytical_root_ngen"] = -3
    chord["analytical_root_sounded"] = False
    chord["application_base_ngen"] = -3
    chord["bass_ngen"] = 0
    chord["shape_root_ngen"] = 3
    chord["canonical_melo_identity"] = "?@ReSoSiTi"
    chord["canonical_melo_name"] = "?@ReSoSiTi"
    chord["normalizer_result"] = "Named"
    write_rows(root, "chord-tokens.json", payload)
    assert validator.validate(root) == []


def test_documented_unknown_name_may_hold_an_unsounded_root_among_its_members(
    tmp_path: Path,
) -> None:
    """The same exemption covers the root-versus-members agreement rule.

    Where the name attributes no analytical root, the row's residual
    analytical-root fields are a pre-naming candidate rather than an
    attribution, so an unsounded candidate that happens to lie among the
    sounding members contradicts nothing. This row is modelled on the real
    Distant Listening row `dcml:grieg_lyric_pieces:op68n06:published:row:137`.
    """
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    payload = load_rows(root, "chord-tokens.json")
    chord = payload["rows"][0]
    chord["member_ngens"] = [0, 3, 6, 9]
    chord["analytical_root_ngen"] = 3
    chord["analytical_root_sounded"] = False
    chord["application_base_ngen"] = 0
    chord["bass_ngen"] = 9
    chord["shape_root_ngen"] = None
    chord["canonical_melo_identity"] = "?@MySiTiDy"
    chord["canonical_melo_name"] = "?@MySiTiDy"
    chord["normalizer_result"] = "Named"
    write_rows(root, "chord-tokens.json", payload)
    assert validator.validate(root) == []


def test_bang_rule_still_binds_a_name_that_does_attribute_a_root(
    tmp_path: Path,
) -> None:
    """The exemption is narrow: an ordinary name still owes its `!`."""
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    payload = load_rows(root, "chord-tokens.json")
    chord = payload["rows"][0]
    chord["member_ngens"] = [5, 9]
    chord["analytical_root_sounded"] = False
    chord["bass_ngen"] = 5
    chord["canonical_melo_identity"] = "So:M3²"
    chord["canonical_melo_name"] = "So:M3²/M3"
    chord["normalizer_result"] = "Named"
    write_rows(root, "chord-tokens.json", payload)
    assert any(
        "canonical name and analytical-root sounding status disagree" in error
        for error in validator.validate(root)
    )


def test_contested_record_requires_alternatives(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    payload = load_rows(root, "regions.json")
    payload["rows"][0]["status"] = "contested"
    write_rows(root, "regions.json", payload)
    assert any("contested record requires alternatives" in error for error in validator.validate(root))


# --------------------------------------------------------------------------
# Trails dataset (schema melo-trails/v1, owner instruction of 2026-08-06)
# --------------------------------------------------------------------------


def trail_row() -> dict:
    tokens = "Mi:Do5 · Mi:So7 · La5"
    return {
        "trail_id": "trail:fixture-analysis:passage:0-2",
        "trail_schema_version": "melo-trails/v1",
        "scope": "residue_passage",
        "composition": "fixture_corpus/fixture_piece",
        "work_id": "fixture-work",
        "analysis_id": "fixture-analysis",
        "corpus_id": "fixture-corpus",
        "row_interval": [0, 2],
        "source_location_start": "1:1",
        "source_location_end": "1:3",
        "mn_range": ["1", "2"],
        "n_chords": 3,
        "token_string": tokens,
        "token_refusal": None,
        "trail_type": "b",
        "trail_type_name": "closed circuit with excursion",
        "type_note": "closed circuit with one window excursion",
        "net_displacement_fifths": 0,
        "out_leg": ["Mi:Do5", "Mi:So7"],
        "home_leg": ["Mi:So7", "La5"],
        "corridor_transits": [],
        "pointset_stations": [],
        "segment_pattern": "all_trail",
        "notated_global_key": "C",
        "segments": [
            {
                "kind": "trail_interior",
                "role": "whole",
                "row_interval": [0, 2],
                "mn_range": ["1", "2"],
                "n_chords": 3,
                "home_center_label": None,
                "notated_key": None,
                "notated_local_key": None,
                "token_string": tokens,
                "trail_type": "b",
                "net_displacement_fifths": 0,
                "chord_token_id_start": "fixture-token",
                "chord_token_id_end": "fixture-token",
            }
        ],
        "seams": [],
        "cusp": {
            "passage_cusp_per_chord": 0.033,
            "passage_cusp_total": 0.1,
            "free_description_length": 1.0,
            "static_description_length": 1.1,
            "static_center_label": "Do",
            "composition_cusp_per_chord": 0.033,
            "composition_cusp_basis": "residue_passages",
        },
        "applicability": {
            "seams": [],
            "score": None,
            "score_basis": "not persisted by the fitting run",
            "literature_verdict": "SILENT",
            "literature_source": "no literature verdict",
            "owner_listed": False,
            "cusp_cutoff": 0.008292,
        },
        "torus_orbits": [],
        "chord_token_ids": ["fixture-token", "fixture-token", "fixture-token"],
        "provenance": {
            "corpus_id": "fixture-corpus",
            "citation": "Synthetic fixture citation",
            "rights": "restricted",
            "transformation_version": "tims-to-melo/v1",
            "consumer": "trail_interpretation",
        },
    }


def register_trails(root: Path, rows: list) -> None:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    manifest["data_files"]["trails"] = "data/trails.json"
    (root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    write_rows(
        root, "trails.json", {"schema_version": "melo-tims-to-melo/v1", "rows": rows}
    )


def test_authority_without_a_trails_dataset_still_validates(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    (root / "data" / "trails.json").unlink(missing_ok=True)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    manifest["data_files"].pop("trails", None)
    (root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    assert validator.validate(root, mode="incremental") == []


def test_trails_dataset_validates_when_present(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    register_trails(root, [trail_row()])
    assert validator.validate(root, mode="incremental") == []


def test_trail_with_an_unresolvable_chord_token_is_rejected(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    row = trail_row()
    row["chord_token_ids"] = ["fixture-token", "no-such-token", "fixture-token"]
    register_trails(root, [row])
    assert any(
        "unknown chord token" in error for error in validator.validate(root)
    )


def test_trail_type_outside_the_taxonomy_is_rejected(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    row = trail_row()
    row["trail_type"] = "e"
    register_trails(root, [row])
    assert any("trail_type" in error for error in validator.validate(root))


@pytest.mark.parametrize("trail_type", ["a", "b", "c", "d", "open"])
def test_every_canonical_trail_type_is_accepted(tmp_path: Path, trail_type: str) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    row = trail_row()
    row["trail_type"] = trail_type
    row["trail_type_name"] = {
        "a": "closed circuit in window",
        "b": "closed circuit with excursion",
        "c": "drift",
        "d": "hybrid",
        "open": "open",
    }[trail_type]
    row["segments"][0]["trail_type"] = trail_type
    register_trails(root, [row])
    assert validator.validate(root, mode="incremental") == []


def test_duplicate_trail_identifiers_are_rejected(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    register_trails(root, [trail_row(), trail_row()])
    assert any("duplicate trail_id" in error for error in validator.validate(root))


def test_unparseable_trail_token_string_is_rejected(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    row = trail_row()
    row["token_string"] = "Mi:Do5 · Zz:Not-A-Shape"
    register_trails(root, [row])
    assert any("token_string" in error for error in validator.validate(root))


def test_trail_chord_token_count_must_match_the_chord_count(tmp_path: Path) -> None:
    validator = load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    row = trail_row()
    row["chord_token_ids"] = ["fixture-token"]
    register_trails(root, [row])
    assert any("chord_token_ids" in error for error in validator.validate(root))


def ravel_torus_orbit() -> dict:
    from tools.tims_to_melo.trail_probe_v2 import (
        StateV2,
        detect_torus_orbits,
        half_dim7_members,
        torus_token,
    )

    def hdim(root_fifths: int) -> StateV2:
        return StateV2(
            kind="seventh",
            cells=((root_fifths - 3, "min"),),
            tones=tuple(sorted(half_dim7_members(root_fifths))),
            rep=root_fifths,
            label=f"hdim@{root_fifths}",
            seventh="hdim",
        )

    states = [hdim(root) for root in (-3, 0, 3, -6, -3, 0, 3)]
    detected = detect_torus_orbits(states)
    assert len(detected) == 1
    orbit = dict(detected[0])
    orbit["row_span"] = list(orbit["row_span"])
    orbit["token"] = torus_token(orbit)
    assert orbit["row_span"] == [0, 6]
    return orbit


def trail_orbit_errors(tmp_path: Path, row: dict, validator=None) -> list[str]:
    validator = validator or load_validator()
    root = copy_authority(tmp_path)
    populate_minimal(root)
    register_trails(root, [row])
    return validator.validate(root, mode="incremental")


def populated_torus_trail() -> dict:
    row = trail_row()
    row["n_chords"] = 7
    row["row_interval"] = [0, 6]
    row["chord_token_ids"] = ["fixture-token"] * 7
    row["torus_orbits"] = [ravel_torus_orbit()]
    return row


def test_empty_torus_orbits_array_is_valid(tmp_path: Path) -> None:
    assert trail_orbit_errors(tmp_path, trail_row()) == []


def test_detected_ravel_torus_orbit_is_valid(tmp_path: Path) -> None:
    assert trail_orbit_errors(tmp_path, populated_torus_trail()) == []


def test_torus_orbit_unknown_key_is_rejected(tmp_path: Path) -> None:
    row = populated_torus_trail()
    row["torus_orbits"][0]["unexpected"] = True
    errors = trail_orbit_errors(tmp_path, row)
    assert any("torus_orbits[0]" in error and "unknown fields" in error for error in errors)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("operator", ""),
        ("period", True),
        ("net_d2", False),
        ("roots_unfolded_ngen", [-3, 0, True, 6]),
        ("wrap_from_ngen", True),
        ("wrap_to_ngen", False),
        ("row_span", [0, True]),
        ("token", 7),
    ],
)
def test_torus_orbit_wrong_types_and_booleans_are_rejected(
    tmp_path: Path, field: str, value: object
) -> None:
    row = populated_torus_trail()
    row["torus_orbits"][0][field] = value
    errors = trail_orbit_errors(tmp_path, row)
    assert any(f"torus_orbits[0].{field}" in error for error in errors)


def test_torus_orbit_period_must_be_at_least_two(tmp_path: Path) -> None:
    row = populated_torus_trail()
    row["torus_orbits"][0]["period"] = 1
    row["torus_orbits"][0]["roots_unfolded_ngen"] = [-3]
    errors = trail_orbit_errors(tmp_path, row)
    assert any("torus_orbits[0].period" in error for error in errors)


def test_torus_orbit_net_d2_must_be_nonzero(tmp_path: Path) -> None:
    row = populated_torus_trail()
    row["torus_orbits"][0]["net_d2"] = 0
    errors = trail_orbit_errors(tmp_path, row)
    assert any("torus_orbits[0].net_d2" in error for error in errors)


def test_torus_orbit_root_count_must_match_period(tmp_path: Path) -> None:
    row = populated_torus_trail()
    row["torus_orbits"][0]["roots_unfolded_ngen"] = [-3, 0, 3]
    errors = trail_orbit_errors(tmp_path, row)
    assert any("torus_orbits[0].roots_unfolded_ngen" in error for error in errors)


@pytest.mark.parametrize(
    ("wrap_from", "wrap_to"),
    [(6, None), (None, -6)],
)
def test_torus_orbit_wrap_positions_must_be_paired(
    tmp_path: Path, wrap_from: int | None, wrap_to: int | None
) -> None:
    row = populated_torus_trail()
    row["torus_orbits"][0]["wrap_from_ngen"] = wrap_from
    row["torus_orbits"][0]["wrap_to_ngen"] = wrap_to
    errors = trail_orbit_errors(tmp_path, row)
    assert any("torus_orbits[0].wrap_" in error for error in errors)


@pytest.mark.parametrize("row_span", [[0, 7], [3, 3], [4, 2]])
def test_torus_orbit_row_span_must_be_ordered_and_in_range(
    tmp_path: Path, row_span: list[int]
) -> None:
    row = populated_torus_trail()
    row["torus_orbits"][0]["row_span"] = row_span
    errors = trail_orbit_errors(tmp_path, row)
    assert any("torus_orbits[0].row_span" in error for error in errors)


def test_torus_orbit_token_must_be_canonical(tmp_path: Path) -> None:
    row = populated_torus_trail()
    row["torus_orbits"][0]["token"] = "TORUS[not-canonical]"
    errors = trail_orbit_errors(tmp_path, row)
    assert any("torus_orbits[0].token" in error and "canonical" in error for error in errors)


def test_torus_orbit_missing_key_is_rejected(tmp_path: Path) -> None:
    row = populated_torus_trail()
    del row["torus_orbits"][0]["net_d2"]
    errors = trail_orbit_errors(tmp_path, row)
    assert any(
        "torus_orbits[0]" in error and "missing required fields" in error
        for error in errors
    )


def test_torus_orbits_must_be_an_array(tmp_path: Path) -> None:
    row = trail_row()
    row["torus_orbits"] = {}
    errors = trail_orbit_errors(tmp_path, row)
    assert any("torus_orbits" in error and "array" in error for error in errors)


def test_torus_orbit_renderer_import_failure_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    validator = load_validator()
    monkeypatch.setattr(
        validator,
        "_trail_torus_renderer",
        lambda: (None, ImportError("synthetic renderer import failure")),
        raising=False,
    )
    errors = trail_orbit_errors(tmp_path, populated_torus_trail(), validator)
    assert any(
        "torus_orbits[0].token: cannot render canonical token" in error
        for error in errors
    )


def test_torus_orbit_renderer_execution_failure_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    validator = load_validator()

    def fail_to_render(orbit: dict) -> str:
        raise RuntimeError("synthetic renderer execution failure")

    monkeypatch.setattr(
        validator,
        "_trail_torus_renderer",
        lambda: (fail_to_render, None),
        raising=False,
    )
    errors = trail_orbit_errors(tmp_path, populated_torus_trail(), validator)
    assert any(
        "torus_orbits[0].token: cannot render canonical token" in error
        for error in errors
    )
