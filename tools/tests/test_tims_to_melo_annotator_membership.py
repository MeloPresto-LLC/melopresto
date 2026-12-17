# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The annotator-membership fallback for documented-nonfunctional names.

Owner reframing of 2026-08-06: when a labelled chord's span also contains
linear motion, the question is not which notes of the passage constitute the
chord — the analyst has already stated that — but whether the chord performs a
tonal function. A `?@notelist` name attributes no function, so it does not
need a score-established spelling; it needs the analyst's own chord tones.
Score-surface verification exists to protect functional claims, where a wrong
spelling means a wrong function, and it must not veto a name that makes no
functional claim. These tests pin that behaviour so the class of chords it
governs never has to be hand-adjudicated chord by chord again.
"""

from __future__ import annotations

from tools.tims_to_melo.naming_pipeline import documented_nonfunctional_result
from tools.tims_to_melo.dcml import interpret_harmony_row


def row(**overrides: str) -> dict[str, str]:
    base = {
        "globalkey": "a",
        "localkey": "i",
        "label": "#viio7/#iii",
        "numeral": "#vii",
        "form": "o",
        "figbass": "7",
        "changes": "",
        "relativeroot": "#iii",
        "chord_tones": "9, 6, 3, 0",
        "root": "9",
        "bass_note": "9",
        "quarterbeats": "4",
        "duration_qb": "1.5",
    }
    return base | overrides


def test_analyst_chord_tones_carry_a_documented_nonfunctional_name() -> None:
    interpretation = interpret_harmony_row(row())
    result = documented_nonfunctional_result(interpretation)
    assert result is not None
    assert result["kind"] == "Named"
    assert result["name"].startswith("?@")


def test_the_name_lists_only_the_analysts_chord_tones() -> None:
    interpretation = interpret_harmony_row(row())
    result = documented_nonfunctional_result(interpretation)
    assert result is not None
    # Four stated chord tones yield a four-syllable note-list: the linear
    # motion filling the labelled span contributes nothing to the name.
    syllables = result["name"][len("?@") :]
    assert len(syllables) == 8


def test_off_field_and_bassless_surfaces_still_refuse() -> None:
    # The fallback widens which membership may be used; it does not weaken the
    # rule's own limits.
    assert documented_nonfunctional_result(
        interpret_harmony_row(row(chord_tones="9", root="9", bass_note="9"))
    ) is None
