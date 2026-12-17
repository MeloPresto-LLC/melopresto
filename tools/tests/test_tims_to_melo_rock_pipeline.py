# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""RockCorpus traversal of the shared naming cascade."""

from dataclasses import replace
from pathlib import Path

import pytest

from tools.tims_to_melo.convert_rock import _name_analysis, _token_record
from tools.tims_to_melo.naming_pipeline import build_adopted_evidence
from tools.tims_to_melo.naming_pipeline import (
    ROUTE_DOCUMENTED_UNKNOWN,
    ROUTE_EXTENDED_FIELD,
)
from tools.tims_to_melo.rock import interpret_expanded


def test_rock_token_does_not_claim_label_generated_members_as_performed() -> None:
    row = interpret_expanded("[C] I |")[0]
    token = _token_record(
        row,
        work_id="rock:test",
        analysis_id="rock:test:dt",
        region_id="rock:test:dt:region:1",
        source_file="test_dt.txt",
    )
    assert token["evidence_status"]["membership"] == (
        "analyst_encoded_quality_not_performed_surface"
    )
    assert token["evidence_status"]["spelling"] == (
        "analyst_encoded_spelling_not_performed_surface"
    )


@pytest.mark.parametrize(
    ("label", "analyst_code", "pre_adjudication"),
    [
        ("#IV", "dt", "named"),
        ("I#9", "tdc", "surface_evidence"),
        ("II", "dt", "named"),
        ("II6", "tdc", "named"),
        ("IV9", "tdc", "named"),
        ("Id7#9", "tdc", "named"),
        ("Id9", "tdc", "named"),
        ("V+11", "tdc", "named"),
        ("V11", "dt", "named"),
        ("V11/IV", "tdc", "named"),
        ("V7b9", "tdc", "named"),
        ("V9", "tdc", "named"),
        ("V9/IV", "tdc", "named"),
        ("VI9", "tdc", "note_list"),
        ("VId9", "tdc", "named"),
        ("bIII+9", "tdc", "named"),
        ("bVI64/ii", "tdc", "note_list"),
        ("bVII9", "tdc", "note_list"),
        ("bVIb5", "tdc", "note_list"),
        ("bVId7/ii", "tdc", "named"),
        ("bVb5", "dt", "note_list"),
        ("i9", "tdc", "named"),
        ("ii11", "tdc", "named"),
        ("ii9", "tdc", "named"),
        ("v11", "dt", "note_list"),
        ("vi9", "tdc", "named"),
        ("vii", "tdc", "note_list"),
        ("viix7/ii", "tdc", "named"),
    ],
)
def test_every_baseline_residual_label_has_a_pinned_route(
    label: str, analyst_code: str, pre_adjudication: str
) -> None:
    source = f"[A] i | {label} |" if label == "vii" else f"[C] I | {label} |"
    row = interpret_expanded(source, analyst_code=analyst_code)[1]
    named, _ = _name_analysis([row], [f"rock:residual:{analyst_code}:{label}"])
    result = named[0].interpretation
    if pre_adjudication == "surface_evidence":
        assert result is None
    elif pre_adjudication == "function_evidence":
        assert result is not None
        assert result.normalizer_result["kind"] == "InsufficientInterpretation"
    elif pre_adjudication == "note_list":
        # The source states no shape root and no Kernel rule chooses one:
        # the chord takes the `?@` note-list name.
        assert result is not None
        assert result.normalizer_result["kind"] == "DocumentedUnknown"
        assert result.normalizer_result["name"].startswith("?@")
        assert result.normalizer_result["folds"] == 0
        assert result.function_status == "shape_root_not_established"
    else:
        assert result is not None
        assert result.normalizer_result["kind"] == "Named"
        assert result.normalizer_result["folds"] == 0


def test_rock_uses_native_values_and_traverses_evidence_free_gates() -> None:
    row = interpret_expanded("[C] I |")[0]
    assert row.interpretation is not None
    assert row.reinterpret is not None
    refused = replace(
        row,
        interpretation=replace(
            row.interpretation,
            normalizer_result={"kind": "Unparseable", "detail": "synthetic refusal"},
        ),
    )
    _, outcomes = _name_analysis([refused], ["rock:test:0"])
    assert ROUTE_EXTENDED_FIELD in outcomes[0].attempted_routes
    assert ROUTE_DOCUMENTED_UNKNOWN in outcomes[0].attempted_routes
    source = Path("tools/tims_to_melo/rock.py").read_text(encoding="utf-8")
    assert "tims_to_melo.dcml" not in source
    assert '"chord_tones"' not in source
    assert '"bass_note"' not in source


def test_rock_adopts_zero_fold_35_class_names_without_rule17_evidence() -> None:
    fixtures = {
        "[Eb] i | #IV |": "Ri:So5",
        "[G] I | bVId7/ii |": "Tu:So7",
        "[Bb] I | viix7/ii |": "Do:m3³",
    }
    for source, expected in fixtures.items():
        row = interpret_expanded(source)[1]
        assert row.interpretation is not None
        assert row.interpretation.normalizer_result["kind"] != "Named"
        named, outcomes = _name_analysis([row], [f"rock:test:{expected}"])
        result = named[0].interpretation
        assert result is not None
        assert result.normalizer_result["kind"] == "Named"
        assert result.normalizer_result["name"] == expected
        assert result.normalizer_result["folds"] == 0
        assert ROUTE_EXTENDED_FIELD in outcomes[0].attempted_routes
        assert outcomes[0].selected_route == ROUTE_EXTENDED_FIELD


def test_rock_adopted_thirdless_surface_emits_documented_unknown() -> None:
    location = "expanded/rs200_harmony_exp/test_dt.txt:token=1"
    row = interpret_expanded("[A] i | vii |")[1]
    payload = {
        "entries": [
            {
                "adjudication_id": "adj:test-surface",
                "source_kind": "source_recording",
                "identifier": {"url": "https://example.test/recording"},
                "claim": "The passage sounds a thirdless root-fifth dyad.",
                "status": "adopted",
                "attach": {"source_location": location},
                "adopts": {
                    "kind": "source_surface",
                    "members_relative": [6, 7],
                    "root_relative": 6,
                    "bass_relative": 6,
                },
            },
            {
                "adjudication_id": "adj:test-literature",
                "source_kind": "published_literature",
                "identifier": {"doi": "10.4324/9780203940044"},
                "claim": "The power-chord motion is functionally indeterminate.",
                "status": "recorded",
                "attach": {"source_location": location},
            },
            {
                "adjudication_id": "adj:test-nonfunctional",
                "source_kind": "independent_expert_analysis",
                "identifier": {"ledger_event_id": "TiMS_to_JiMS-test"},
                "claim": "Preserve the exact dyad without a shape claim.",
                "status": "adopted",
                "attach": {"source_location": location},
                "adopts": {"kind": "documented_nonfunctional"},
            },
        ]
    }
    adopted = build_adopted_evidence(payload)
    named, _ = _name_analysis([row], [location], adopted=adopted)
    result = named[0].interpretation
    assert result is not None
    assert result.normalizer_result["name"] == "?@SiRi"
    assert result.normalizer_result["folds"] == 0


def test_rock_adopts_living_for_the_city_surface_in_the_native_frame() -> None:
    location = "expanded/rs200_harmony_exp/living_for_the_city_tdc.txt:token=0"
    row = interpret_expanded("[Gb] I#9 |", analyst_code="tdc")[0]
    payload = {
        "entries": [
            {
                "adjudication_id": "adj:test-i-sharp-nine",
                "source_kind": "independent_expert_analysis",
                "identifier": {"url": "https://shigepiano.shisyou.com/living_for_the_city.html"},
                "claim": "The source establishes Gb7 sharp nine over Gb bass.",
                "status": "adopted",
                "attach": {"source_location": location},
                "adopts": {
                    "kind": "source_surface",
                    "members_relative": [-4, -2, -1, 2, 7],
                    "root_relative": -2,
                    "bass_relative": -2,
                    "shape_root": "Do",
                },
            }
        ]
    }
    adopted = build_adopted_evidence(payload)
    named, outcomes = _name_analysis([row], [location], adopted=adopted)
    result = named[0].interpretation
    assert result is not None
    assert result.native_input["notes_ngen"] == [-4, -2, -1, 2, 7]
    assert result.native_input["analytical_root_ngen"] == -2
    assert result.native_input["bass_ngen"] == -2
    assert result.normalizer_result["name"] == "Do5+m7,A9"
    assert result.normalizer_result["folds"] == 0
    assert outcomes[0].selected_route == "adjudicated_source_surface"
