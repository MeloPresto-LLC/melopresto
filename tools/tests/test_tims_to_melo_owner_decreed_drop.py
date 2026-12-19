# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for a direct-decree drop of a labelled member.

A score-surface adjudication may drop a labelled member where an
authoritative-engraving adjudication stands at the same location, confirming
from the printed page that the member does not sound. A direct decree record
provides a separate, distinguishable authorization route where an engraving
cannot yet be consulted (e.g., Schulhoff's Waltz m. 25, whose engraving enters
the public domain on 2027-01-01).

The two routes must stay distinguishable. A drop authorised by a decree must
never be recorded as though someone had read an engraving, because provenance
must state truthfully where the evidence came from.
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
    """A direct decree record authorises a drop on evidence lawfully held."""
    assert dropped_member_surface_is_authorized(LOCATION, DROPS, set(), {LOCATION})


def test_a_witness_at_another_location_authorises_nothing():
    other = "corpus/harmonies/piece.harmonies.tsv:mc=99;mn=99;onset=0"
    assert not dropped_member_surface_is_authorized(LOCATION, DROPS, {other}, {other})
