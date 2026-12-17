# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for the trail probe: fitting chord sequences as map trails.

The map's cells are triads at (root nGen, quality); adjacency is the shared
two-tone edge (the neo-Riemannian P/L/R neighborhood); seventh chords that are
unions of two edge-adjacent cells fit as edge-pairs; exact symmetric stacks
(diminished sevenths, augmented triads) fit as located edge-segments whose
exits are every cell sharing two tones with the stack.
"""

from tools.tims_to_melo.trail_probe import (
    Observation,
    cell_distance,
    fit_trail,
    major_triad,
    minor_triad,
    stack_state_tones,
)


def _cells(result) -> list:
    return [state.kind for state in result.states]


def test_planing_chain_of_parallel_triads_fits_constant_drift_trail() -> None:
    """Parallel major triads stepping by a constant M2 fit one straight trail."""
    roots = [0, 2, 4, 6, 8]
    observations = [
        Observation(members=tuple(sorted(major_triad(root))), bass=root, label=f"maj{root}")
        for root in roots
    ]

    result = fit_trail(observations)

    assert [state.kind for state in result.states] == ["cell"] * 5
    assert [state.cells[0] for state in result.states] == [(root, "maj") for root in roots]
    steps = [b.rep - a.rep for a, b in zip(result.states, result.states[1:])]
    assert steps == [2, 2, 2, 2]
    assert result.classification["net_displacement"] == 8


def test_out_and_back_circuit_classifies_type_a_with_distinct_legs() -> None:
    """An I-vi-IV-V-I circuit is a closed in-window trail with unequal legs."""
    tonic = (0, "maj")
    observations = [
        Observation(members=tuple(sorted(major_triad(0))), bass=0, label="I"),
        Observation(members=tuple(sorted(minor_triad(3))), bass=3, label="vi"),
        Observation(members=tuple(sorted(major_triad(-1))), bass=-1, label="IV"),
        Observation(members=tuple(sorted(major_triad(1))), bass=1, label="V"),
        Observation(members=tuple(sorted(major_triad(0))), bass=0, label="I"),
    ]

    result = fit_trail(observations, anchor_start=tonic, anchor_end=tonic)

    classification = result.classification
    assert classification["type"] == "a"
    assert classification["net_displacement"] == 0
    assert classification["window_excursions"] == []
    out_leg = classification["out_leg"]
    home_leg = classification["home_leg"]
    assert out_leg[0] == result.states[0].label
    assert home_leg[-1] == result.states[-1].label
    assert out_leg != home_leg


def test_diminished_seventh_is_fitted_as_edge_segment_transit() -> None:
    """A dim7 between two mutually distant flanking triads fits as a segment.

    The m3-stack {1, 4, 7, 10} flanks both the (0, maj) and (6, maj) cells, so
    the trail crosses it as one discounted edge-segment transit rather than
    wandering cell to cell across the six-step lattice gap.
    """
    stack = (1, 4, 7, 10)
    observations = [
        Observation(members=tuple(sorted(major_triad(0))), bass=0, label="I"),
        Observation(members=stack, bass=1, label="dim7"),
        Observation(members=tuple(sorted(major_triad(6))), bass=6, label="distant"),
    ]
    assert cell_distance((0, "maj"), (6, "maj")) >= 4

    result = fit_trail(observations)

    kinds = [state.kind for state in result.states]
    assert kinds == ["cell", "segment", "cell"]
    assert set(stack_state_tones(result.states[1])) == set(stack)
    transit = result.classification["segment_transits"]
    assert len(transit) == 1
    assert transit[0]["index"] == 1


def test_four_tone_seventh_chord_becomes_edge_pair() -> None:
    """A minor-seventh set is the union of its two edge-adjacent cells."""
    members = (0, 1, 3, 4)  # an m7: the (0, maj) and (3, min) cells' union

    result = fit_trail([Observation(members=members, bass=3, root=3, label="m7")])

    state = result.states[0]
    assert state.kind == "pair"
    assert set(state.cells) == {(0, "maj"), (3, "min")}


def test_margin_is_reported_against_a_distinct_runner_up() -> None:
    """The decode reports its cost margin over a genuinely different trail."""
    observations = [
        Observation(members=tuple(sorted(major_triad(0))), bass=0, label="I"),
        Observation(members=(0, 1, 2), bass=1, label="sus"),
        Observation(members=tuple(sorted(major_triad(0))), bass=0, label="I"),
    ]

    result = fit_trail(observations)

    assert result.runner_up_cost is not None
    assert result.runner_up_cost >= result.total_cost
    assert result.margin == result.runner_up_cost - result.total_cost
