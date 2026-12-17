# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Regression lock for field-consistent canonical chord structure."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tools.tims_to_melo.canonical_records import canonical_structure_fields
from tools.tims_to_melo.convert_dcml import _chord_record
from tools.tims_to_melo.convert_jht import _token as _jht_token
from tools.tims_to_melo.convert_rock import _token_record as _rock_token
from tools.tims_to_melo.jht import JhtInterpretation
from tools.tims_to_melo.naming_pipeline import AdoptedEvidence, name_chord
from tools.tims_to_melo.naming_seam import (
    ChordInterpretation,
    ChordNeighbourhood,
    NamingChord,
    NamingEvidence,
)
from tools.tims_to_melo.rock import ModeDecision, RockInterpretation, RockToken


def _extended_interpretation(
    *,
    name: str,
    notes: list[int],
    root: int,
    base: int | None,
    bass: int,
    shape_root: str | None,
    root_sounded: bool = True,
) -> SimpleNamespace:
    return SimpleNamespace(
        native_input={
            "notes_ngen": notes,
            "mode": "Do-mode",
            "analytical_root_ngen": root,
            "analytical_root_sounded": root_sounded,
            "application_base_ngen": base,
            "bass_ngen": bass,
        },
        normalizer_result={
            "kind": "Named",
            "name": name,
            "identity": name,
            "candidates": (),
            "folds": 0,
        },
        shape_root=shape_root,
        borrowed_from_mode=None,
        function_status="documented_test_fixture",
        transposition_equivalent=True,
        naming_field="extended",
    )


def _serialize_dcml(interpretation: SimpleNamespace) -> dict[str, object]:
    record, _ = _chord_record(
        row={"label": "test"},
        work_id="work:test",
        analysis_id="analysis:test",
        region_id="region:test",
        source_locator="fixture:mc=1;mn=1;onset=0",
        source_row_ordinal=0,
        interpretation=interpretation,
        tonal_context={"persistent_event_id": "persistent:test"},
        applied_events={},
    )
    return record


def _interpretation(
    *,
    native_input: dict[str, object],
    normalizer_result: dict[str, object],
    naming_field: str = "inner",
) -> ChordInterpretation:
    return ChordInterpretation(
        source_global_key_claim="C",
        source_local_key_claim="I",
        source_function_label="fixture",
        source_local_tonic_ngen=-2,
        mode="Do-mode",
        shape_root=(native_input.get("function") or {}).get("shape_root"),
        borrowed_from_mode=None,
        function_status="fixture",
        native_notes_ngen=tuple(native_input["notes_ngen"]),
        native_input=native_input,
        normalizer_result=normalizer_result,
        transposition_ngen=0,
        transposition_equivalent=True,
        naming_field=naming_field,
    )


def _adopted_nonfunctional(location: str) -> AdoptedEvidence:
    return AdoptedEvidence(
        surfaces={},
        readings={},
        event_adoptions={},
        event_resolutions=set(),
        nonfunctional={location},
        literature_locations={location},
        displacement_resolved=set(),
    )


def test_chord_interpretation_defaults_to_the_inner_field() -> None:
    interpretation = _interpretation(
        native_input={"notes_ngen": [], "mode": "Do-mode"},
        normalizer_result={"kind": "InsufficientInterpretation", "folds": 0},
    )
    assert interpretation.naming_field == "inner"


def test_chord_interpretation_rejects_an_unknown_field() -> None:
    with pytest.raises(ValueError, match="unknown chord-naming field"):
        _interpretation(
            native_input={"notes_ngen": [], "mode": "Do-mode"},
            normalizer_result={"kind": "InsufficientInterpretation", "folds": 0},
            naming_field="global",
        )


def test_the_extended_functional_route_marks_its_selected_field() -> None:
    location = "fixture:extended-functional"
    interpretation = _interpretation(
        native_input={
            "notes_ngen": [-11, -9, -8, -5],
            "mode": "Do-mode",
            "bass_ngen": -9,
            "analytical_root_ngen": -9,
            "analytical_root_sounded": True,
            "application_base_ngen": -9,
            "function": {"shape_root": "So", "borrowed_from_mode": None},
        },
        normalizer_result={"kind": "InsufficientInterpretation", "folds": 1},
    )
    outcome = name_chord(
        ChordNeighbourhood(
            (NamingChord(location, 0, interpretation, None),),
            0,
        ),
        NamingEvidence(adjudications=_adopted_nonfunctional(location)),
    )
    assert outcome.interpretation is not None
    assert outcome.interpretation.normalizer_result["name"] == "De:So7"
    assert outcome.interpretation.naming_field == "extended"


def test_the_documented_nonfunctional_route_marks_its_selected_field() -> None:
    location = "fixture:documented-nonfunctional"
    interpretation = _interpretation(
        native_input={
            "notes_ngen": [10, 11, 14],
            "mode": "Do-mode",
            "bass_ngen": 11,
            "analytical_root_ngen": 10,
            "analytical_root_sounded": True,
            "application_base_ngen": 10,
            "function": None,
        },
        normalizer_result={"kind": "InsufficientInterpretation", "folds": 2},
    )
    outcome = name_chord(
        ChordNeighbourhood(
            (NamingChord(location, 0, interpretation, None),),
            0,
        ),
        NamingEvidence(adjudications=_adopted_nonfunctional(location)),
    )
    assert outcome.interpretation is not None
    assert outcome.interpretation.normalizer_result["name"] == "?@FyTyRy"
    assert outcome.interpretation.naming_field == "extended"


def test_an_ordinary_named_interpretation_stays_on_the_inner_field() -> None:
    interpretation = _interpretation(
        native_input={"notes_ngen": [-1, 0, 3, 6], "mode": "Do-mode"},
        normalizer_result={"kind": "Named", "name": "So7", "folds": 0},
    )
    outcome = name_chord(
        ChordNeighbourhood(
            (NamingChord("fixture:inner", 0, interpretation, None),),
            0,
        ),
        NamingEvidence.empty(),
    )
    assert outcome.interpretation is not None
    assert outcome.interpretation.naming_field == "inner"


@pytest.mark.parametrize(
    ("case", "interpretation", "expected"),
    [
        (
            "De:So7",
            _extended_interpretation(
                name="De:So7",
                notes=[-11, -9, -8, -5],
                root=-9,
                base=-9,
                bass=-9,
                shape_root="So",
            ),
            {
                "member_ngens": [-11, -9, -8, -5],
                "analytical_root_ngen": -9,
                "application_base_ngen": -9,
                "bass_ngen": -9,
                "shape_root_ngen": -1,
            },
        ),
        (
            "Grieg Op. 68 No. 6 m. 60",
            _extended_interpretation(
                name="!Ly@Dy:m3³/m3",
                notes=[3, 6, 9, 12],
                root=15,
                base=12,
                bass=9,
                shape_root=None,
                root_sounded=False,
            ),
            {
                "member_ngens": [3, 6, 9, 12],
                "analytical_root_ngen": 15,
                "application_base_ngen": 12,
                "bass_ngen": 9,
                "shape_root_ngen": None,
            },
        ),
        (
            "Grieg Op. 68 No. 6 m. 132",
            _extended_interpretation(
                name="!Ly@Dy:m3³/m3",
                notes=[3, 6, 9, 12],
                root=15,
                base=12,
                bass=9,
                shape_root=None,
                root_sounded=False,
            ),
            {
                "member_ngens": [3, 6, 9, 12],
                "analytical_root_ngen": 15,
                "application_base_ngen": 12,
                "bass_ngen": 9,
                "shape_root_ngen": None,
            },
        ),
        (
            "Medtner Op. 35 No. 1 m. 70",
            _extended_interpretation(
                name="!Tu:Fa+AA2,4,A6,A7/4",
                notes=[-5, -1, 1, 5],
                root=-11,
                base=-11,
                bass=-5,
                shape_root="Fa",
                root_sounded=False,
            ),
            {
                "member_ngens": [-5, -1, 1, 5],
                "analytical_root_ngen": -11,
                "application_base_ngen": -11,
                "bass_ngen": -5,
                "shape_root_ngen": -3,
            },
        ),
        (
            "?@FyTyRy",
            _extended_interpretation(
                name="?@FyTyRy",
                notes=[10, 11, 14],
                root=10,
                base=10,
                bass=11,
                shape_root=None,
            ),
            {
                "member_ngens": [10, 11, 14],
                "analytical_root_ngen": 10,
                "application_base_ngen": 10,
                "bass_ngen": 11,
                "shape_root_ngen": None,
            },
        ),
    ],
)
def test_dcml_serializes_structure_under_the_selected_extended_field(
    case: str,
    interpretation: SimpleNamespace,
    expected: dict[str, object],
) -> None:
    record = _serialize_dcml(interpretation)
    assert record["canonical_melo_name"] == interpretation.normalizer_result["name"], case
    assert {key: record[key] for key in expected} == expected, case
    assert "naming_field" not in record


STRUCTURE_KEYS = (
    "member_ngens",
    "analytical_root_ngen",
    "application_base_ngen",
    "bass_ngen",
    "shape_root_ngen",
)


def _serialize_all_writers(interpretation: SimpleNamespace) -> list[dict[str, object]]:
    rock = _rock_token(
        RockInterpretation(
            RockToken(0, "C", "I"),
            ModeDecision("Do-mode", "fixture", ()),
            interpretation,
            None,
        ),
        work_id="work:test",
        analysis_id="analysis:test",
        region_id="region:test",
        source_file="fixture.txt",
    )
    jht = _jht_token(
        JhtInterpretation("C", "Do-mode", interpretation, None),
        work_id="work:test",
        analysis_id="analysis:test",
        region_id="region:test",
        tree_index=0,
        leaf_index=0,
    )
    return [_serialize_dcml(interpretation), rock, jht]


def test_all_three_writers_share_extended_field_serialization() -> None:
    interpretation = _extended_interpretation(
        name="!Ly@Dy:m3³/m3",
        notes=[3, 6, 9, 12],
        root=15,
        base=12,
        bass=9,
        shape_root=None,
        root_sounded=False,
    )
    expected = {
        "member_ngens": [3, 6, 9, 12],
        "analytical_root_ngen": 15,
        "application_base_ngen": 12,
        "bass_ngen": 9,
        "shape_root_ngen": None,
    }
    for record in _serialize_all_writers(interpretation):
        assert {key: record[key] for key in STRUCTURE_KEYS} == expected
        assert "naming_field" not in record


def test_all_three_writers_preserve_inner_field_folding() -> None:
    interpretation = _extended_interpretation(
        name="Re5",
        notes=[3, 6, 9, 12],
        root=15,
        base=12,
        bass=9,
        shape_root=None,
        root_sounded=False,
    )
    interpretation.naming_field = "inner"
    expected = {
        "member_ngens": [0, 3, 6, 9],
        "analytical_root_ngen": 3,
        "application_base_ngen": 0,
        "bass_ngen": 9,
        "shape_root_ngen": None,
    }
    for record in _serialize_all_writers(interpretation):
        assert {key: record[key] for key in STRUCTURE_KEYS} == expected


def test_shared_serializer_rejects_an_unknown_field() -> None:
    interpretation = _extended_interpretation(
        name="invalid-control",
        notes=[0, 1],
        root=0,
        base=0,
        bass=0,
        shape_root=None,
    )
    interpretation.naming_field = "global"
    with pytest.raises(ValueError, match="unknown chord-naming field"):
        canonical_structure_fields(interpretation)
