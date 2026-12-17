# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for an owner-decreed drop of a labelled member.

Owner ruling 4a of 2026-08-06 allowed a score-surface adjudication to drop a
labelled member only where an authoritative-engraving adjudication stood at the
same location, so that a human had read the printed page and seen the member
absent. That is one way to know a member does not sound; the owner's own decree
is another, and on 2026-08-08 the owner exercised it for Schulhoff's Waltz
m. 25, whose engraving cannot lawfully be read until 2027-01-01.

The two routes must stay distinguishable. A drop authorised by a decree must
never be recorded as though someone had read an engraving, because the whole
value of the provenance is that it says truthfully where the knowledge came
from.
"""

from __future__ import annotations

from tools.tims_to_melo.naming_pipeline import dropped_member_surface_is_authorized

LOCATION = "corpus/harmonies/piece.harmonies.tsv:mc=25;mn=25;onset=1/2"
DROPS = {"kind": "score_surface", "dropped_members_relative": [-7]}
DROPS_NOTHING = {"kind": "score_surface", "members_relative": [0, 4, 1]}


def test_a_surface_that_drops_nothing_needs_no_witness_at_all():
    assert dropped_member_surface_is_authorized(LOCATION, DROPS_NOTHING, set(), set())


def test_ruling_4a_still_refuses_a_drop_with_no_witness_and_no_decree():
    assert not dropped_member_surface_is_authorized(LOCATION, DROPS, set(), set())


def test_an_authoritative_engraving_authorises_a_drop_as_it_always_did():
    assert dropped_member_surface_is_authorized(LOCATION, DROPS, {LOCATION}, set())


def test_an_owner_decree_authorises_a_drop():
    """The owner may decree a drop directly, on evidence lawfully held."""
    assert dropped_member_surface_is_authorized(LOCATION, DROPS, set(), {LOCATION})


def test_a_witness_at_another_location_authorises_nothing():
    other = "corpus/harmonies/piece.harmonies.tsv:mc=99;mn=99;onset=0"
    assert not dropped_member_surface_is_authorized(LOCATION, DROPS, {other}, {other})
