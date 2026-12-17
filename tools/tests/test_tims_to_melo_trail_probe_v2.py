# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for trail probe v2: pattern-aware (MDL) scoring.

MDL is the minimum-description-length principle: the best reading of a
passage is the one that compresses it most. v2 redefines trail cost as
description length, so repeated units compress, pattern-fitting readings win
ties decisively, ambiguity is a trail-level judgment, staff-attested breaks
survive the pattern prior (the engraved-surprise guard), non-tertian
sonorities become point-set stations, and 4-27 sevenths (dominant and
half-diminished) gain first-class stations in two published extension styles
(deletion-based and analogy-based, the Childs family) behind a comparison
flag. Pre-registration: research/tims_to_melopresto/trail-preregistration.md,
gates 1, 2, 4, 5.
"""

import pytest

from tools.tims_to_melo.trail_probe import Observation, major_triad, minor_triad
from tools.tims_to_melo.trail_probe_v2 import (
    TrailV2Params,
    compressed_move_costs,
    dom7_members,
    enumerate_states_v2,
    fit_trail_v2,
    half_dim7_members,
    scramble_members,
    scramble_frame_shift,
    scramble_shuffle,
    transition_cost_v2,
)


def _cell_obs(root: int, quality: str, bass=None) -> Observation:
    tones = major_triad(root) if quality == "maj" else minor_triad(root)
    return Observation(
        members=tuple(sorted(tones)),
        bass=root if bass is None else bass,
        label=f"{quality}{root}",
    )


# --------------------------------------------------------------------------
# Gate 2: repeated units compress; first statement full price
# --------------------------------------------------------------------------


def test_repeated_move_tokens_compress_and_first_statement_is_full_price() -> None:
    params = TrailV2Params()
    base = [0.1] * 6
    repeated = compressed_move_costs(["A", "B", "A", "B", "A", "B"], base, params)
    distinct = compressed_move_costs(["A", "B", "C", "D", "E", "F"], base, params)

    assert repeated[0] == pytest.approx(0.1)  # first statement: full price
    assert repeated[4] < 0.05  # a repeat reference, not full price
    assert repeated[4] < repeated[2]  # discounts deepen as the unit re-runs
    assert sum(repeated) < sum(distinct)
    assert sum(distinct) == pytest.approx(0.6)  # all-novel: nothing compresses


# --------------------------------------------------------------------------
# Gate 2: tie dissolution — the pattern disambiguates a local near-tie
# --------------------------------------------------------------------------


def _tie_passage() -> list:
    """An L-alternation (maj0, min4)*4 whose sixth chord is a bare dyad.

    The dyad {1, 4} with bass 4 reads equally well (identical emission cost)
    as the pattern-fitting min4 and as a pattern-breaking maj0 stay; only
    the established alternation decides.
    """
    observations = []
    for index in range(9):
        if index == 5:
            observations.append(Observation(members=(1, 4), bass=4, label="dyad"))
        elif index % 2 == 0:
            observations.append(_cell_obs(0, "maj"))
        else:
            observations.append(_cell_obs(4, "min"))
    return observations


def test_tie_dissolves_decisively_toward_the_established_pattern() -> None:
    params = TrailV2Params(abstain_threshold=0.02)

    result = fit_trail_v2(_tie_passage(), params=params)

    assert result.states[5].kind == "cell"
    assert result.states[5].cells[0] == (4, "min")  # the pattern-fitting reading
    assert result.margin is not None and result.margin >= 0.04  # decisive, not 0.01
    assert result.ambiguous is False
    assert result.alternative is not None
    assert any(d["index"] == 5 for d in result.alternative["differs_at"])
    assert not result.pattern_findings  # nothing here is an engraved break


def test_ambiguity_is_reported_at_trail_level_only() -> None:
    params = TrailV2Params(abstain_threshold=0.02)
    observations = [Observation(members=(0, 4), bass=None, label="ambiguous-dyad")]

    result = fit_trail_v2(observations, params=params)

    assert result.margin == pytest.approx(0.0)
    assert result.ambiguous is True
    assert result.alternative is not None and result.alternative["differs_at"]
    assert not hasattr(result, "station_ambiguities")


# --------------------------------------------------------------------------
# Gate 4: the engraved-surprise guard — never overwrite an engraved surprise
# --------------------------------------------------------------------------


def _break_passage() -> list:
    """A +2/-2 planing sawtooth with a staff-attested wrong-note surprise.

    Chords alternate maj0, maj2; at index 6 the engraved surface is an exact
    min3 triad where the pattern expects maj0. The pattern must not smooth it.
    """
    observations = []
    for index in range(10):
        if index == 6:
            observations.append(_cell_obs(3, "min"))
        elif index % 2 == 0:
            observations.append(_cell_obs(0, "maj"))
        else:
            observations.append(_cell_obs(2, "maj"))
    return observations


def test_engraved_break_is_kept_and_flagged_not_smoothed() -> None:
    result = fit_trail_v2(_break_passage(), params=TrailV2Params())

    assert result.states[6].cells[0] == (3, "min")  # the surprise survives
    breaks = [f for f in result.pattern_findings if f["kind"] == "engraved_break"]
    assert len(breaks) == 1
    assert breaks[0]["index"] == 6


def test_engraved_break_survives_an_arbitrarily_strong_pattern_prior() -> None:
    # novelty_floor 0.0 makes every repeated move free: the strongest prior
    # the cost function can express. The guard must still keep the surprise.
    params = TrailV2Params(novelty_floor=0.0)

    result = fit_trail_v2(_break_passage(), params=params)

    assert result.states[6].cells[0] == (3, "min")
    assert any(f["kind"] == "engraved_break" for f in result.pattern_findings)


def test_guard_excludes_surface_incompatible_states_from_candidates() -> None:
    params = TrailV2Params()
    # An exact min3 triad: the smoothing rival maj0 shares only two tones and
    # misses the bass, an emission gap wider than the guard allows.
    observation = _cell_obs(3, "min")

    candidates = enumerate_states_v2(observation, params)

    kinds = {(state.kind, state.cells) for state, _ in candidates}
    assert (("cell", ((3, "min"),))) in kinds
    assert all(cells != ((0, "maj"),) for _, cells in kinds)


# --------------------------------------------------------------------------
# Gate 5: point-set stations for non-tertian sonorities
# --------------------------------------------------------------------------


def test_non_tertian_clusters_fit_as_exact_point_set_stations() -> None:
    params = TrailV2Params()
    cluster_a = (0, 2, 4, 6)  # M2-spaced fifths run: contains no triad
    cluster_b = (1, 3, 5, 7)
    observations = [
        Observation(members=cluster_a, bass=0, label="cluster-a"),
        Observation(members=cluster_b, bass=1, label="cluster-b"),
        Observation(members=cluster_a, bass=0, label="cluster-a"),
    ]

    result = fit_trail_v2(observations, params=params)

    assert [state.kind for state in result.states] == ["pointset"] * 3
    assert tuple(result.states[0].tones) == cluster_a
    assert all(
        cost == pytest.approx(params.pointset_cost) for cost in result.emission_costs
    )
    assert all(state.operator_silent for state in result.states)


def test_point_set_endpoints_do_not_define_net_displacement() -> None:
    """A located point-set asserts no map role, so flanking clusters must not
    move the measured endpoints of the harmonic journey (Liszt regression)."""
    params = TrailV2Params()
    cluster = Observation(members=(0, 2, 4, 6), bass=0, label="cluster")
    observations = [
        cluster,
        _cell_obs(0, "maj"),
        _cell_obs(2, "maj"),
        _cell_obs(4, "maj"),
        cluster,
    ]

    result = fit_trail_v2(observations, params=params)

    classification = result.classification
    assert result.states[0].kind == "pointset"
    assert result.states[4].kind == "pointset"
    assert classification["net_measured_between"] == [1, 3]
    assert classification["net_displacement"] == 4


def test_point_set_station_leaves_the_surrounding_trail_unchanged() -> None:
    params = TrailV2Params()
    plain = [_cell_obs(0, "maj"), _cell_obs(3, "min")]
    with_cluster = [
        _cell_obs(0, "maj"),
        Observation(members=(0, 2, 4, 6), bass=0, label="cluster"),
        _cell_obs(3, "min"),
    ]

    bare = fit_trail_v2(plain, params=params)
    threaded = fit_trail_v2(with_cluster, params=params)

    assert threaded.states[1].kind == "pointset"
    assert threaded.states[0] == bare.states[0]
    assert threaded.states[2] == bare.states[1]


# --------------------------------------------------------------------------
# Ruling 16a: the 4-27 variant, both published extension styles
# --------------------------------------------------------------------------


def test_dom7_and_half_dim_member_helpers() -> None:
    assert set(dom7_members(0)) == {-2, 0, 1, 4}
    assert set(half_dim7_members(3)) == {-3, 0, 1, 3}


def test_analogy_style_fits_4_27_as_seventh_stations_with_childs_moves() -> None:
    params = TrailV2Params(seventh_style="analogy")
    observations = [
        Observation(members=dom7_members(0), bass=0, root=0, label="dom7"),
        Observation(members=half_dim7_members(3), bass=3, root=3, label="hdim7"),
    ]

    result = fit_trail_v2(observations, params=params)

    assert [state.kind for state in result.states] == ["seventh", "seventh"]
    assert result.states[0].rep == 0
    assert result.states[1].rep == 3
    # The Childs single move holds two common tones: edge-priced.
    move = transition_cost_v2(result.states[0], result.states[1], params)
    assert move == pytest.approx(params.edge_eps)


def test_analogy_style_prices_a_common_toneless_seventh_move_above_edge() -> None:
    params = TrailV2Params(seventh_style="analogy")
    observations = [
        Observation(members=dom7_members(0), bass=0, root=0, label="dom7-a"),
        Observation(members=dom7_members(7), bass=7, root=7, label="dom7-b"),
    ]

    result = fit_trail_v2(observations, params=params)

    move = transition_cost_v2(result.states[0], result.states[1], params)
    assert move > params.edge_eps


def test_deletion_style_fits_4_27_as_licensed_embedded_cells() -> None:
    params = TrailV2Params(seventh_style="deletion")
    observations = [
        Observation(members=dom7_members(0), bass=0, root=0, label="dom7"),
        Observation(members=half_dim7_members(3), bass=3, root=3, label="hdim7"),
    ]

    result = fit_trail_v2(observations, params=params)

    assert [state.kind for state in result.states] == ["cell", "cell"]
    assert result.states[0].cells[0] == (0, "maj")  # dom7 deletes its seventh
    assert result.states[1].cells[0] == (0, "min")  # half-dim deletes its root
    assert result.emission_costs[0] == pytest.approx(0.0)
    assert result.emission_costs[1] == pytest.approx(0.1)


# --------------------------------------------------------------------------
# Gate 3 support: freezing the abstain threshold from the separation
# --------------------------------------------------------------------------


def test_threshold_freezes_at_the_separation_midpoint() -> None:
    from tools.tims_to_melo.trail_gates_v2 import freeze_threshold

    frozen = freeze_threshold(known_correct=[0.02, 0.05], scrambles=[0.001, 0.004])

    assert frozen["separated"] is True
    assert frozen["threshold"] == pytest.approx((0.004 + 0.02) / 2)
    assert frozen["known_min"] == pytest.approx(0.02)
    assert frozen["scramble_max"] == pytest.approx(0.004)


def test_threshold_freeze_reports_non_separation_honestly() -> None:
    from tools.tims_to_melo.trail_gates_v2 import freeze_threshold

    frozen = freeze_threshold(known_correct=[0.002, 0.05], scrambles=[0.001, 0.01])

    assert frozen["separated"] is False
    assert frozen["threshold"] is None


# --------------------------------------------------------------------------
# Gate 1 support: the scramble generators used by the rejection suite
# --------------------------------------------------------------------------


def test_scramble_shuffle_preserves_the_member_multiset() -> None:
    observations = [_cell_obs(root, "maj") for root in (0, 2, 4, 6, 8)]

    scrambled = scramble_shuffle(observations, seed=7)

    assert sorted(o.members for o in scrambled) == sorted(
        o.members for o in observations
    )
    assert [o.members for o in scrambled] != [o.members for o in observations]
    assert scramble_shuffle(observations, seed=7) == scrambled  # deterministic


def test_scramble_members_substitutes_tones_but_keeps_sizes() -> None:
    observations = [_cell_obs(root, "maj") for root in (0, 2, 4)]

    scrambled = scramble_members(observations, seed=3)

    assert [len(o.members) for o in scrambled] == [3, 3, 3]
    assert [o.members for o in scrambled] != [o.members for o in observations]
    assert scramble_members(observations, seed=3) == scrambled


def test_scramble_frame_shift_displaces_a_tail_block() -> None:
    observations = [_cell_obs(root, "maj") for root in (0, 1, 0, 1, 0, 1)]

    scrambled = scramble_frame_shift(observations, seed=5)

    assert len(scrambled) == len(observations)
    changed = [
        i
        for i, (a, b) in enumerate(zip(observations, scrambled))
        if a.members != b.members
    ]
    assert changed  # some tail block moved
    offsets = {
        b.members[0] - a.members[0]
        for a, b in zip(observations, scrambled)
        if a.members != b.members
    }
    assert len(offsets) == 1 and 0 not in offsets  # one rigid nonzero shift
