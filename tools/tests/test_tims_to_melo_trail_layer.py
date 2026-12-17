# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for the trails layer of the canonical authority.

Owner instruction of 2026-08-06: trails must become first-class corpus data
alongside chord names, not merely report files. This module tests the
generator that turns fitted trail artifacts into `data/trails.json` records
of schema `melo-trails/v1`.

Pre-registered oracles:

- a record's token string must round-trip byte-exactly through the trail
  token parser of `tools/tims_to_melo/trail_tokens.py`;
- a record must carry, in order, one chord-token identifier per chord it
  covers, so a chord resolves to its station and a trail to its chords;
- a fitted passage whose strict token grammar refused a station must keep
  the refusal and emit no token string, rather than smoothing either away;
- a whole-piece segmentation profile with no trail interior is not a trail
  and must be refused rather than recorded as one.
"""

from __future__ import annotations

import pytest

from tools.tims_to_melo.trail_layer import (
    TRAIL_SCHEMA_VERSION,
    WorkLink,
    passage_trail_record,
    trail_identifier,
    whole_piece_trail_record,
)
from tools.tims_to_melo.trail_tokens import parse_trail, render_trail


TOKENS = "Mi:Do5 · Mi:So7 · La5 · Ti:Do5 · Ti:So7 · Mi:La5"
STATES = ["Mi:Do5", "Mi:So7", "La5", "Ti:Do5", "Ti:So7", "Mi:La5"]


def link(count: int = 6, first_row: int = 0) -> WorkLink:
    """A synthetic work link: one token identifier per whole-piece row."""
    return WorkLink(
        composition="fixture_corpus/fixture_piece",
        work_id="dcml:fixture_corpus:fixture_piece",
        analysis_id="dcml:fixture_corpus:fixture_piece:published",
        corpus_id="fixture-corpus",
        provenance={
            "corpus_id": "fixture-corpus",
            "citation": "Synthetic fixture citation",
            "rights": "restricted",
            "transformation_version": "tims-to-melo/v1",
            "consumer": "trail_interpretation",
        },
        token_ids=[
            f"dcml:fixture_corpus:fixture_piece:published:row:{index}"
            for index in range(first_row + count)
        ],
        source_locations=[
            f"fixture_corpus/harmonies/fixture_piece.harmonies.tsv:"
            f"mc={index + 1};mn={index + 1};onset=0"
            for index in range(first_row + count)
        ],
    )


def fitted(row_interval=(0, 5), tokens: str | None = TOKENS) -> dict:
    return {
        "schema_version": "melo-trail-fleet/v1",
        "composition": "fixture_corpus/fixture_piece",
        "row_interval": list(row_interval),
        "mn_range": ["1", "6"],
        "n_chords": 6,
        "trail_tokens": tokens,
        "trail_token_refusal": (
            None if tokens else "station tone nGen -19 lies outside the field"
        ),
        "trail_type": "b",
        "trail_type_name": "closed circuit with excursion",
        "type_note": "closed circuit with one window excursion",
        "net_displacement_fifths": 0,
        "out_leg": STATES[:4],
        "home_leg": STATES[3:],
        "corridor_transits": [],
        "pointset_stations": [],
        "applicability_seams": [],
        "cusp": {
            "n_chords": 6,
            "free_description_length": 1.0,
            "static_description_length": 1.2,
            "static_center": [0, "maj"],
            "static_center_label": "Do",
            "cusp_total": 0.2,
            "cusp_per_chord": 0.033,
        },
    }


def segmented(row_interval=(0, 5)) -> dict:
    return {
        "schema_version": "melo-trail-segments/v2",
        "n_chords": 6,
        "notated_global_key": "C",
        "pattern": "all_trail",
        "composition": "fixture_corpus/fixture_piece",
        "row_interval": list(row_interval),
        "mn_range": ["1", "6"],
        "segments": [
            {
                "kind": "trail_interior",
                "role": "whole",
                "row_interval": [0, 5],
                "mn_range": ["1", "6"],
                "n_chords": 6,
                "trail_tokens": TOKENS,
                "trail_token_refusal": None,
                "trail_type": "b",
                "net_displacement_fifths": 0,
                "token_string": TOKENS,
                "states": STATES,
            }
        ],
        "seams": [],
        "segmented_token_string": f"[trail] {TOKENS}",
    }


def whole_profile(pattern: str = "bookends") -> dict:
    if pattern == "bookends":
        segments = [
            {
                "kind": "tonal_bookend",
                "role": "opening",
                "row_interval": [0, 1],
                "mn_range": ["1", "2"],
                "n_chords": 2,
                "home_center": [0, "maj"],
                "home_center_label": "Do5",
                "notated_key": "C major",
                "notated_local_key": None,
                "chord_names": STATES[:2],
                "name_refusals": [],
                "trail_tokens": None,
                "token_string": " · ".join(STATES[:2]),
            },
            {
                "kind": "trail_interior",
                "role": "interior",
                "row_interval": [2, 3],
                "mn_range": ["3", "4"],
                "n_chords": 2,
                "trail_tokens": " · ".join(STATES[2:4]),
                "trail_token_refusal": None,
                "trail_type": "open",
                "net_displacement_fifths": -3,
                "token_string": " · ".join(STATES[2:4]),
            },
            {
                "kind": "tonal_bookend",
                "role": "closing",
                "row_interval": [4, 5],
                "mn_range": ["5", "6"],
                "n_chords": 2,
                "home_center": [1, "min"],
                "home_center_label": "La5",
                "notated_key": "C major",
                "notated_local_key": None,
                "chord_names": STATES[4:],
                "name_refusals": [],
                "trail_tokens": None,
                "token_string": " · ".join(STATES[4:]),
            },
        ]
        seams = [
            {
                "row_index": 2,
                "mn": "3",
                "onset": "0",
                "direction": "departure",
                "home_center_label": "Do5",
                "notated_key": "C major",
                "notated_local_key": None,
                "moved": False,
            },
            {
                "row_index": 4,
                "mn": "5",
                "onset": "0",
                "direction": "return",
                "home_center_label": "La5",
                "notated_key": "C major",
                "notated_local_key": None,
                "moved": True,
            },
        ]
    else:
        segments = [
            {
                "kind": "tonal_bookend",
                "role": "whole",
                "row_interval": [0, 5],
                "mn_range": ["1", "6"],
                "n_chords": 6,
                "home_center": [0, "maj"],
                "home_center_label": "Do5",
                "notated_key": "C major",
                "notated_local_key": None,
                "chord_names": STATES,
                "name_refusals": [],
                "trail_tokens": None,
                "token_string": TOKENS,
            }
        ]
        seams = []
    return {
        "schema_version": "melo-trail-segments/v2",
        "n_chords": 6,
        "notated_global_key": "C",
        "pattern": pattern,
        "composition": "fixture_corpus/fixture_piece",
        "mm_range_requested": None,
        "segments": segments,
        "seams": seams,
        "segmented_token_string": "…",
    }


def context() -> dict:
    return {
        "composition": "fixture_corpus/fixture_piece",
        "basis": "residue_passages",
        "cusp_per_chord": 0.033,
        "verdict": "SILENT",
        "source": "no literature verdict",
        "owner_listed": False,
    }


def test_passage_record_token_string_round_trips() -> None:
    record = passage_trail_record(fitted(), segmented(), link(), context(), 0.008292)
    assert record["trail_schema_version"] == TRAIL_SCHEMA_VERSION
    assert record["token_string"] == TOKENS
    assert render_trail(parse_trail(record["token_string"])) == record["token_string"]


def test_passage_record_links_every_covered_chord_in_order() -> None:
    record = passage_trail_record(fitted(), segmented(), link(), context(), 0.008292)
    assert record["chord_token_ids"] == [
        f"dcml:fixture_corpus:fixture_piece:published:row:{index}"
        for index in range(6)
    ]
    assert len(record["chord_token_ids"]) == record["n_chords"]
    assert record["source_location_start"].endswith("mc=1;mn=1;onset=0")
    assert record["source_location_end"].endswith("mc=6;mn=6;onset=0")


def test_passage_record_carries_identity_and_classification() -> None:
    record = passage_trail_record(fitted(), segmented(), link(), context(), 0.008292)
    assert record["trail_id"] == trail_identifier(
        "dcml:fixture_corpus:fixture_piece:published", "residue_passage", (0, 5)
    )
    assert record["work_id"] == "dcml:fixture_corpus:fixture_piece"
    assert record["analysis_id"] == "dcml:fixture_corpus:fixture_piece:published"
    assert record["scope"] == "residue_passage"
    assert record["trail_type"] == "b"
    assert record["trail_type_name"] == "closed circuit with excursion"
    assert record["net_displacement_fifths"] == 0
    assert record["mn_range"] == ["1", "6"]
    assert record["applicability"]["cusp_cutoff"] == 0.008292
    assert record["cusp"]["composition_cusp_per_chord"] == 0.033


def test_passage_record_preserves_a_token_grammar_refusal() -> None:
    record = passage_trail_record(
        fitted(tokens=None), segmented(), link(), context(), 0.008292
    )
    assert record["token_string"] is None
    assert "outside the field" in record["token_refusal"]


def test_passage_record_offsets_segments_into_absolute_rows() -> None:
    record = passage_trail_record(
        fitted(row_interval=(10, 15)), segmented(row_interval=(10, 15)), link(6, 10),
        context(), 0.008292,
    )
    assert record["row_interval"] == [10, 15]
    assert record["segments"][0]["row_interval"] == [10, 15]
    assert record["chord_token_ids"][0].endswith(":row:10")
    # The segment's own chord references must name the same absolute rows,
    # not the passage-relative ones.
    assert record["segments"][0]["chord_token_id_start"].endswith(":row:10")
    assert record["segments"][0]["chord_token_id_end"].endswith(":row:15")
    assert record["segments"][0]["chord_token_id_start"] == record["chord_token_ids"][0]
    assert record["segments"][0]["chord_token_id_end"] == record["chord_token_ids"][-1]


def test_passage_record_offsets_seams_into_absolute_rows() -> None:
    profile = whole_profile()
    fitted_passage = fitted(row_interval=(10, 15))
    segmented_passage = segmented(row_interval=(10, 15))
    segmented_passage["segments"] = profile["segments"]
    segmented_passage["seams"] = profile["seams"]
    segmented_passage["pattern"] = "bookends"
    record = passage_trail_record(
        fitted_passage, segmented_passage, link(6, 10), context(), 0.008292
    )
    assert [seam["row_index"] for seam in record["seams"]] == [12, 14]
    assert [seam["chord_token_id"] for seam in record["seams"]] == [
        "dcml:fixture_corpus:fixture_piece:published:row:12",
        "dcml:fixture_corpus:fixture_piece:published:row:14",
    ]


def test_whole_piece_record_carries_bookends_and_chord_exact_seams() -> None:
    record = whole_piece_trail_record(whole_profile(), link(), context(), 0.008292)
    assert record["scope"] == "whole_piece"
    kinds = [segment["kind"] for segment in record["segments"]]
    assert kinds == ["tonal_bookend", "trail_interior", "tonal_bookend"]
    assert record["segments"][0]["home_center_label"] == "Do5"
    assert record["segments"][0]["notated_key"] == "C major"
    assert [seam["chord_token_id"] for seam in record["seams"]] == [
        "dcml:fixture_corpus:fixture_piece:published:row:2",
        "dcml:fixture_corpus:fixture_piece:published:row:4",
    ]
    assert record["trail_type"] == "open"
    assert record["net_displacement_fifths"] == -3


def test_whole_piece_profile_without_a_trail_interior_is_refused() -> None:
    assert (
        whole_piece_trail_record(
            whole_profile("all_functional"), link(), context(), 0.008292
        )
        is None
    )


def test_trail_identifier_separates_scopes_and_spans() -> None:
    analysis = "dcml:fixture_corpus:fixture_piece:published"
    assert trail_identifier(analysis, "residue_passage", (0, 5)) != trail_identifier(
        analysis, "whole_piece", (0, 5)
    )
    assert trail_identifier(analysis, "residue_passage", (0, 5)) != trail_identifier(
        analysis, "residue_passage", (6, 11)
    )


def test_passage_record_refuses_a_short_token_link() -> None:
    with pytest.raises(ValueError):
        passage_trail_record(fitted(), segmented(), link(3), context(), 0.008292)
