# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: tonicization-frame re-centering for field-crossing rows.

Jim's decision 2a of 2026-08-05: the off-field residue is attacked through
tonal-event adjudication, not by widening the note field. A chord whose exact
spelling crosses the 21-class field in the parent frame, but which sits inside
an applied tonicization event that the evidence has already established, is
re-measured from the event's published target tonic. The parent-frame refusal
and the re-centering are both preserved as evidence. Rows outside established
tonicization events are left exactly as they were.
"""

from __future__ import annotations

from tools.tims_to_melo.convert_dcml import recentered_interpretation
from tools.tims_to_melo.dcml import interpret_harmony_row


def row(**overrides: str) -> dict[str, str]:
    base = {
        "globalkey": "a",
        "localkey": "i",
        "label": "",
        "numeral": "",
        "form": "",
        "figbass": "",
        "changes": "",
        "relativeroot": "",
        "chord_tones": "",
        "root": "",
        "bass_note": "",
        "quarterbeats": "4",
        "duration_qb": "1",
    }
    return base | overrides


# A dominant-seventh chord spelled eleven-to-fourteen positions sharp of the
# La-mode tonic: off the field in the parent frame, ordinary in a frame
# centered twelve positions up (the published target of an applied event).
REMOTE = row(
    label="V7/#iii",
    numeral="V",
    relativeroot="#iii",
    chord_tones="11,15,12,9",
    root="11",
    bass_note="11",
)

EVENT = {
    "event_id": "persistent:1:applied:1",
    "target_state": {"source_tonic_spelling_ngen": 15, "mode": "La-mode"},
    "tonal_nature": "tonicization_supported_by_return",
    "adjudication": {"decision_status": "source_established"},
}


def test_frame_override_measures_from_the_target_tonic() -> None:
    parent = interpret_harmony_row(REMOTE)
    assert parent.normalizer_result.get("detail") == (
        "legacy-source-field-crossing-changes-lattice-intervals"
    )
    recentered = interpret_harmony_row(
        REMOTE, frame_override=(15, "La-mode")
    )
    # Same absolute spellings, measured from the target: every native position
    # moves twelve steps flatward and lands on the field.
    parent_notes = sorted(parent.native_input["notes_ngen"])
    target_notes = sorted(recentered.native_input["notes_ngen"])
    assert [a - b for a, b in zip(parent_notes, target_notes)] == [12, 12, 12, 12]
    assert recentered.normalizer_result["kind"] == "Named"


def test_established_tonicization_recenters_and_names() -> None:
    parent = interpret_harmony_row(REMOTE)
    context = {"applied_event_id": "persistent:1:applied:1"}
    adopted, marker = recentered_interpretation(
        REMOTE, parent, context, {"persistent:1:applied:1": EVENT}
    )
    assert adopted is not None
    assert adopted.normalizer_result["kind"] == "Named"
    assert marker["applied_tonal_event_id"] == "persistent:1:applied:1"
    assert marker["target_mode"] == "La-mode"


def test_unresolved_events_do_not_recenter() -> None:
    parent = interpret_harmony_row(REMOTE)
    context = {"applied_event_id": "persistent:1:applied:1"}
    undecided = dict(EVENT) | {"adjudication": {"decision_status": "unresolved"}}
    adopted, marker = recentered_interpretation(
        REMOTE, parent, context, {"persistent:1:applied:1": undecided}
    )
    assert adopted is None and marker is None


def test_rows_without_an_event_do_not_recenter() -> None:
    parent = interpret_harmony_row(REMOTE)
    adopted, marker = recentered_interpretation(REMOTE, parent, {"applied_event_id": None}, {})
    assert adopted is None and marker is None


def test_a_candidate_event_recenters_only_when_an_adjudication_names_it() -> None:
    """Owner instruction of 2026-08-06, Mendelssohn Op. 80 iii m. 72.

    A row that sits inside an applied event's end-boundary range carries no
    assigned `applied_event_id`, only candidates. Where an adopted
    tonal-event adjudication names one of those candidates, the row is
    re-measured from that event's published target; where no adjudication
    names it, nothing happens.
    """
    parent = interpret_harmony_row(REMOTE)
    context = {
        "applied_event_id": None,
        "candidate_applied_event_ids": ["persistent:1:applied:1"],
    }
    events = {"persistent:1:applied:1": EVENT}
    unadjudicated, marker = recentered_interpretation(REMOTE, parent, context, events)
    assert unadjudicated is None and marker is None
    adopted, marker = recentered_interpretation(
        REMOTE,
        parent,
        context,
        events,
        externally_adjudicated=True,
        adjudicated_event_id="persistent:1:applied:1",
    )
    assert adopted is not None
    assert adopted.normalizer_result["kind"] == "Named"
    assert marker["applied_tonal_event_id"] == "persistent:1:applied:1"


def test_an_adjudicated_event_id_must_be_one_of_the_row_s_candidates() -> None:
    parent = interpret_harmony_row(REMOTE)
    context = {
        "applied_event_id": None,
        "candidate_applied_event_ids": ["persistent:1:applied:2"],
    }
    adopted, marker = recentered_interpretation(
        REMOTE,
        parent,
        context,
        {"persistent:1:applied:1": EVENT},
        externally_adjudicated=True,
        adjudicated_event_id="persistent:1:applied:1",
    )
    assert adopted is None and marker is None


def test_an_adjudicated_shape_root_completes_a_contested_label() -> None:
    """A label whose numeral carries an accidental has no derivable shape root.

    Measured from the tonicization target the vertical is the plain tonic
    triad, so the adjudication may supply the reviewed shape root the label
    itself cannot yield.
    """
    contested = row(
        label="#II",
        numeral="#II",
        chord_tones="9,13,10",
        root="9",
        bass_note="9",
        globalkey="Ab",
        localkey="I",
    )
    parent = interpret_harmony_row(contested)
    assert parent.normalizer_result["kind"] != "Named"
    event = {
        "event_id": "persistent:3:applied:46",
        "target_state": {"source_tonic_spelling_ngen": 5, "mode": "Do-mode"},
        "tonal_nature": "tonicization_supported_by_return",
    }
    context = {
        "applied_event_id": None,
        "candidate_applied_event_ids": ["persistent:3:applied:46"],
    }
    adopted, marker = recentered_interpretation(
        contested,
        parent,
        context,
        {"persistent:3:applied:46": event},
        externally_adjudicated=True,
        adjudicated_event_id="persistent:3:applied:46",
        shape_root="Do",
    )
    assert adopted is not None
    assert adopted.normalizer_result["kind"] == "Named"
    assert adopted.normalizer_result["name"] == "Do5"


def test_in_field_rows_are_never_touched() -> None:
    ordinary = row(label="V7", numeral="V", chord_tones="1,4,-2,2", root="1")
    parent = interpret_harmony_row(ordinary)
    assert parent.normalizer_result["kind"] == "Named"
    context = {"applied_event_id": "persistent:1:applied:1"}
    adopted, marker = recentered_interpretation(
        ordinary, parent, context, {"persistent:1:applied:1": EVENT}
    )
    assert adopted is None and marker is None
