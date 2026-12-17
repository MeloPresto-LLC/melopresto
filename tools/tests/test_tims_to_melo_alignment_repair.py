# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: the alignment evidence-rule (owner decision 2a, 2026-08-05).

A chord-member pitch class that sounds only within one quarterbeat of the
annotated span counts as sounding in the span, using its unique staff
spelling; the produced name is marked inferred alignment at medium
confidence. The rule admits and respells only — it never substitutes a
different pitch class (that remains adjudication territory), it refuses
ambiguous spellings and absent pitch classes, and it abstains entirely when
every member already sounds in the span. Fixture: Beethoven Op. 59/1/iii
m. 87, `V(#7b64)` in F minor — the declared F-flat member sounds as G one
quarterbeat after the span, and admission names the chord Mi:So+4,5.
"""

from __future__ import annotations

from tools.tims_to_melo.alignment_repair import alignment_admitted_row
from tools.tims_to_melo.dcml import interpret_harmony_row


def row(**overrides: str) -> dict[str, str]:
    base = {
        "globalkey": "f",
        "localkey": "i",
        "label": "V(#7b64)",
        "numeral": "V",
        "form": "",
        "figbass": "",
        "changes": "#7b64",
        "relativeroot": "",
        "chord_tones": "1, 0, -10",
        "root": "1",
        "bass_note": "1",
        "quarterbeats": "175",
        "duration_qb": "0.5",
    }
    return base | overrides


def note(tpc: str, quarterbeats: str, duration_qb: str, midi: str) -> dict[str, str]:
    return {
        "tpc": tpc,
        "quarterbeats": quarterbeats,
        "duration_qb": duration_qb,
        "midi": midi,
    }


IN_SPAN = [note("0", "175", "0.5", "48"), note("-1", "175", "0.25", "65")]
NEARBY_G = note("1", "703/4", "0.25", "67")


def test_nearby_member_is_admitted_and_names() -> None:
    corrected, marker = alignment_admitted_row(row(), IN_SPAN + [NEARBY_G])
    assert corrected is not None
    assert corrected["chord_tones"] == "1,0,2"
    assert corrected["_melo_published_chord_tones"] == "1, 0, -10"
    assert marker["admitted"] == 1
    result = interpret_harmony_row(corrected)
    assert result.normalizer_result["kind"] == "Named"
    assert result.normalizer_result["name"] == "Mi+4,5"
    assert result.normalizer_result["shape_root_from"] == "notes"


def test_absent_pitch_class_refuses_without_substitution() -> None:
    corrected, reason = alignment_admitted_row(row(), IN_SPAN)
    assert corrected is None
    assert reason == "member_pitch_class_absent"


def test_ambiguous_window_spelling_refuses() -> None:
    both_spellings = IN_SPAN + [NEARBY_G, note("-11", "704/4", "0.25", "64")]
    corrected, reason = alignment_admitted_row(row(), both_spellings)
    assert corrected is None
    assert reason == "ambiguous_staff_spelling"


def test_all_members_in_span_abstains() -> None:
    g_in_span = IN_SPAN + [note("1", "175", "0.25", "67")]
    corrected, reason = alignment_admitted_row(row(), g_in_span)
    assert corrected is None
    assert reason == "no_nearby_member"
