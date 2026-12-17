# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: inferred enharmonic re-notation frames (owner decision 1a).

A chord with no notated tonal event whose exact spelling crosses the 21-class
field may be measured in the declared frame respelled twelve fifths over — the
enharmonic comma — but only on span-level evidence: the respelled frame must
name the chord AND every off-field neighbor in its window under the same
shift, with at least one such neighbor. Single-chord success is not evidence
of a re-notation passage and infers nothing. The inference is marked as such:
medium confidence, with the declared-frame refusal preserved.
"""

from __future__ import annotations

from tools.tims_to_melo.convert_dcml import respelled_interpretation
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


REMOTE = row(
    label="V7",
    numeral="V",
    chord_tones="11,15,12,9",
    root="11",
    bass_note="11",
)
IN_FIELD = row(label="i", numeral="i", chord_tones="0,-3,1", root="0", bass_note="0")
BROKEN = row(
    label="iv",
    numeral="iv",
    chord_tones="-11,-14,-10",
    root="-11",
    bass_note="-11",
)


def test_span_coherent_respelling_is_inferred() -> None:
    rows = [dict(REMOTE), dict(REMOTE), IN_FIELD]
    parent = interpret_harmony_row(rows[0])
    adopted, marker = respelled_interpretation(
        rows, 0, parent, {"applied_event_id": None}
    )
    assert adopted is not None
    assert adopted.normalizer_result["kind"] == "Named"
    assert marker["shift_ngen"] in (12, -12)


def test_an_isolated_offfield_chord_infers_nothing() -> None:
    rows = [IN_FIELD, dict(REMOTE), IN_FIELD]
    parent = interpret_harmony_row(rows[1])
    adopted, marker = respelled_interpretation(
        rows, 1, parent, {"applied_event_id": None}
    )
    assert adopted is None and marker is None


def test_a_neighbor_the_shift_breaks_blocks_the_inference() -> None:
    rows = [dict(REMOTE), dict(REMOTE), dict(BROKEN)]
    parent = interpret_harmony_row(rows[0])
    adopted, marker = respelled_interpretation(
        rows, 0, parent, {"applied_event_id": None}
    )
    assert adopted is None and marker is None


def test_rows_inside_notated_events_are_left_to_recentering() -> None:
    rows = [dict(REMOTE), dict(REMOTE)]
    parent = interpret_harmony_row(rows[0])
    adopted, marker = respelled_interpretation(
        rows, 0, parent, {"applied_event_id": "persistent:1:applied:1"}
    )
    assert adopted is None and marker is None


def test_in_field_rows_are_never_touched() -> None:
    rows = [IN_FIELD, dict(REMOTE)]
    parent = interpret_harmony_row(rows[0])
    adopted, marker = respelled_interpretation(
        rows, 0, parent, {"applied_event_id": None}
    )
    assert adopted is None and marker is None
