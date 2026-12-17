# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The one-time translator writes earlier-spelling names as the Kernel names the chords now."""

from __future__ import annotations

import json

from tools import chord_name_translate as translator

CHORDS = json.loads(translator.LOOKUP.read_text(encoding="utf-8"))["names"]


def test_tail_syllables_and_syllable_basses_become_intervals():
    assert translator.translate("Ti:m3³/Le", CHORDS)["now"] == "Ti:m3³/d7"
    assert translator.translate("Re:Fa5+Me/3", CHORDS)["now"] == "Re:Fa5+m7/3"
    assert translator.translate("Ti:Fa3+De,Me/Fa", CHORDS)["now"] == "Ti:Fa3+m5,m7/m5"


def test_a_name_without_a_syllable_is_named_as_before():
    assert translator.translate("Do5/5", CHORDS)["now"] == "Do5/5"


def test_a_name_outside_the_lookup_is_reported():
    assert translator.translate("Mi:So7+m9", CHORDS) == {"now": None, "result": "not_in_lookup", "code": None}


def test_every_name_in_the_lookup_has_a_name_now():
    assert len(CHORDS) >= 170
    missing = [name for name in CHORDS if translator.translate(name, CHORDS)["now"] is None]
    assert missing == []
