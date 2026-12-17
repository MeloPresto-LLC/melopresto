# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for corpus-wide tonal-event inference."""

from tools.tims_to_melo.tonal_events import analyze_piece_rows


def row(**overrides: str) -> dict[str, str]:
    value = {
        "globalkey": "C",
        "localkey": "I",
        "label": "I",
        "numeral": "I",
        "relativeroot": "",
        "chord_tones": "0,4,1",
        "duration_qb": "1",
        "quarterbeats": "0",
        "cadence": "",
        "phraseend": "",
    }
    value.update(overrides)
    return value


def test_every_row_has_exactly_one_persistent_context() -> None:
    result = analyze_piece_rows([row(), row(quarterbeats="1"), row(quarterbeats="2")])
    assert len(result["persistent_events"]) == 1
    assert [context["persistent_event_id"] for context in result["row_contexts"]] == [
        "persistent:1",
        "persistent:1",
        "persistent:1",
    ]


def test_persistent_changes_are_typed_as_reference_pitch_mode_or_both() -> None:
    result = analyze_piece_rows(
        [
            row(),
            row(localkey="vi", quarterbeats="1"),
            row(localkey="V", quarterbeats="2"),
            row(localkey="iii", quarterbeats="3"),
        ]
    )
    assert [event["timeline_change"] for event in result["persistent_events"]] == [
        "initial_state",
        "mode_change",
        "reference_pitch_and_mode_change",
        "mode_change",
    ]


def test_applied_event_is_nested_and_does_not_change_the_persistent_timeline() -> None:
    result = analyze_piece_rows(
        [
            row(),
            row(label="V7/V", numeral="V", relativeroot="V", chord_tones="8,5,2,-1", quarterbeats="1"),
            row(label="I", quarterbeats="2"),
        ]
    )
    event = result["applied_events"][0]
    assert event["parent_event_id"] == "persistent:1"
    assert event["source_start_row"] == 1
    assert event["source_end_row"] == 1
    assert result["row_contexts"][1]["applied_event_id"] == event["event_id"]
    assert result["row_contexts"][2]["applied_event_id"] is None


def test_independent_parent_return_supports_tonicization() -> None:
    result = analyze_piece_rows(
        [
            row(label="V7/V", numeral="V", relativeroot="V", chord_tones="8,5,2,-1"),
            row(label="IV", numeral="IV", chord_tones="-1,3,0", quarterbeats="1"),
        ]
    )
    event = result["applied_events"][0]
    assert event["tonal_nature"] == "tonicization_supported_by_return"
    assert event["evidence"]["parent_favored_after"] >= 1


def test_cadential_target_without_return_remains_ambiguous() -> None:
    result = analyze_piece_rows(
        [
            row(label="V7/V", numeral="V", relativeroot="V", chord_tones="8,5,2,-1", cadence="HC", phraseend="}"),
        ]
    )
    event = result["applied_events"][0]
    assert event["tonal_nature"] == "tonicization_or_unnotated_modulation"
    assert event["end_boundary_status"] == "range_only"


def test_adoption_by_next_persistent_region_marks_modulation_preparation() -> None:
    result = analyze_piece_rows(
        [
            row(label="V7/V", numeral="V", relativeroot="V", chord_tones="8,5,2,-1"),
            row(localkey="V", label="I", numeral="I", chord_tones="0,4,1", quarterbeats="1"),
        ]
    )
    event = result["applied_events"][0]
    assert event["tonal_nature"] == "modulation_preparation"
    assert result["persistent_events"][1]["timeline_change"] == "reference_pitch_change"
    assert event["modulation_onset_status"] == "published_at_next_row; earlier_onset_unresolved"


def test_duration_alone_never_promotes_an_applied_event_to_modulation() -> None:
    result = analyze_piece_rows(
        [
            row(label="V/V", numeral="V", relativeroot="V", chord_tones="8,5,2,-1", duration_qb="16"),
            row(label="V7/V", numeral="V", relativeroot="V", chord_tones="8,5,2,-1", duration_qb="16", quarterbeats="16"),
        ]
    )
    assert result["applied_events"][0]["tonal_nature"] == (
        "source_notated_tonicization_candidate"
    )


def test_boundary_range_expands_through_target_support_and_stops_at_return() -> None:
    result = analyze_piece_rows(
        [
            row(label="V", numeral="V", chord_tones="2,6,3"),
            row(label="V7/V", numeral="V", relativeroot="V", chord_tones="2,6,3", quarterbeats="1"),
            row(label="IV", numeral="IV", chord_tones="-1,3,0", quarterbeats="2"),
        ]
    )
    event = result["applied_events"][0]
    assert event["start_boundary_range"] == [0, 1]
    assert event["end_boundary_range"] == [1, 1]
    assert result["row_contexts"][0]["candidate_applied_event_ids"] == [
        event["event_id"]
    ]
    assert result["row_contexts"][2]["candidate_applied_event_ids"] == []
