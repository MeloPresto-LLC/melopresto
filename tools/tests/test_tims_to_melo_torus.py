# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""d2 crossings and TORUS orbits (canon 9.3c, owner ruling 2026-08-11).

Trail notation is spelled, always; closure is a path property measured in net
d2 — the diminished second, the interval by which twelve M5's overshoot seven
octaves. Where a pitch-class-computed operation's held tones are respelled by
twelve fifths, the crossing is written on the separator, signed by the
spelling shift. A cycle of one operator closing only by accumulated d2 is a
TORUS orbit; a net-zero cycle is a circuit and takes no token.
"""

from __future__ import annotations

from tools.tims_to_melo.trail_probe_v2 import (
    StateV2,
    detect_torus_orbits,
    dom7_members,
    half_dim7_members,
    torus_token,
)
from tools.tims_to_melo.trail_tokens import parse_trail, render_trail


def hdim(root_fifths: int) -> StateV2:
    return StateV2(kind="seventh", cells=((root_fifths - 3, "min"),),
                   tones=tuple(sorted(half_dim7_members(root_fifths))),
                   rep=root_fifths, label=f"hdim@{root_fifths}", seventh="hdim")


#: The Ravel orbit's spelled roots: +3, +3, +3 fifths, then the fold to -9.
RAVEL_ROOTS = [-3, 0, 3, -6, -3, 0, 3]


def test_a_respelled_held_pair_renders_the_enharmonic_equals() -> None:
    """Owner ruling: the crossing shows the respelling in note syllables —
    `Re=Mu` for one tone, bare `=` where several respell at once."""
    class Duck:  # a minimal TrailV2Result
        states = [hdim(3), hdim(-6)]
        observations = []

    text = render_trail(Duck())
    assert " · = · " in text          # two held tones respell: bare equals
    assert "T.m3M3@" in text


def test_a_spelled_faithful_operation_carries_no_crossing() -> None:
    class Duck:
        states = [hdim(-3), hdim(0)]
        observations = []

    assert "d2" not in render_trail(Duck())


def test_the_crossing_round_trips() -> None:
    for text in ("Ti7 · = · T.m3M3@Le:Ti7", "La:Do5 · Re=Mu · T.m3m7@Te:Ti7"):
        assert render_trail(parse_trail(text)) == text


def test_the_ravel_orbit_is_detected_and_named() -> None:
    states = [hdim(r) for r in RAVEL_ROOTS]
    orbits = detect_torus_orbits(states)
    assert len(orbits) == 1
    orbit = orbits[0]
    assert orbit["operator"] == "T.m3M3"
    assert orbit["period"] == 4
    assert orbit["net_d2"] == -1
    assert orbit["wrap_from_ngen"] == 6 and orbit["wrap_to_ngen"] == -6
    # The wrap shows as a respelling: the fourth root is Si unfolded, Le on
    # the page. The d2 arithmetic stays in the data fields above.
    assert torus_token(orbit) == "TORUS[T.m3M3x4:Fa-Re-Ti-Si→Le]"


def test_a_net_zero_cycle_is_a_circuit_and_takes_no_token() -> None:
    # Alternate between two spelled-faithful stations: net 0, no orbit.
    states = [hdim(-3), hdim(0), hdim(-3), hdim(0), hdim(-3)]
    assert detect_torus_orbits(states) == []
