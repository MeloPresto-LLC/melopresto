# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for the cusp metric (owner ruling replacing gate 3).

The cusp metric compares two description lengths for one passage under the
existing v2 machinery: the FREE TRAIL reading (journeys allowed, probe v2 as
it stands) and a STATIC-FRAME baseline (the whole passage decoded against
ONE fixed tonal center, every chord addressed from that center, no moves
implying a center change). The metric is (static-frame description length
minus free-trail description length) per chord: positive means the journey
model genuinely explains the music better; zero is the exact cusp; negative
means a single key frame suffices.

Pre-registered synthetic oracles (from the task order): a planing chain must
come out strongly positive; a diatonic I-IV-V-I loop must come out at or
below zero.
"""

from tools.tims_to_melo.trail_probe import Observation, major_triad, minor_triad
from tools.tims_to_melo.trail_probe_v2 import TrailV2Params, fit_trail_v2
from tools.tims_to_melo.trail_cusp import (
    best_static_frame,
    candidate_centers,
    cusp_metric,
    static_frame_fit,
)


def _cell_obs(root: int, quality: str) -> Observation:
    tones = major_triad(root) if quality == "maj" else minor_triad(root)
    return Observation(
        members=tuple(sorted(tones)), bass=root, label=f"{quality}{root}"
    )


def _planing_chain(length: int = 12, step: int = 2) -> list:
    """Major triads marching by a constant fifths step: a journey by design."""
    return [_cell_obs(step * i, "maj") for i in range(length)]


def _diatonic_loop(repeats: int = 3) -> list:
    """I-IV-V ... I in fifths (0, -1, +1): tonic-orbiting by design."""
    chords = []
    for _ in range(repeats):
        chords.extend([_cell_obs(0, "maj"), _cell_obs(-1, "maj"), _cell_obs(1, "maj")])
    chords.append(_cell_obs(0, "maj"))
    return chords


# --------------------------------------------------------------------------
# The two pre-registered synthetic oracles
# --------------------------------------------------------------------------


def test_planing_chain_is_strongly_cusp_positive() -> None:
    result = cusp_metric(_planing_chain())
    assert result["cusp_per_chord"] > 0.1, (
        "a planing chain is a journey; the static frame must pay far more "
        f"to describe it, got cusp {result['cusp_per_chord']}"
    )


def test_diatonic_loop_is_at_or_below_the_cusp() -> None:
    result = cusp_metric(_diatonic_loop())
    assert result["cusp_per_chord"] <= 1e-9, (
        "a I-IV-V-I loop orbits one tonic; the single fixed frame must "
        f"describe it at least as cheaply, got cusp {result['cusp_per_chord']}"
    )


def test_pure_repetition_sits_at_the_cusp_not_above_it() -> None:
    """A repeated tonic chord is frame-neutral: both models compress it the
    same way, so the cusp must not be pushed positive by bookkeeping."""
    observations = [_cell_obs(0, "maj") for _ in range(8)]
    result = cusp_metric(observations)
    assert result["cusp_per_chord"] <= 1e-9


# --------------------------------------------------------------------------
# Static-frame mechanics
# --------------------------------------------------------------------------


def test_static_frame_picks_the_tonic_center_for_the_diatonic_loop() -> None:
    params = TrailV2Params()
    best = best_static_frame(_diatonic_loop(), params)
    assert best["center"] == (0, "maj"), (
        "the cheapest single frame for a I-IV-V-I loop is its own tonic, "
        f"got {best['center']}"
    )


def test_candidate_centers_cover_the_observed_range_both_qualities() -> None:
    centers = candidate_centers(_planing_chain(length=3, step=2))
    roots = {root for root, _ in centers}
    qualities = {quality for _, quality in centers}
    # Members span 0..8 (roots 0, 2, 4 plus triad tones up to 4+4).
    assert min(roots) < 0 and max(roots) > 8
    assert qualities == {"maj", "min"}


def test_static_frame_charges_no_move_tokens_and_reports_its_center() -> None:
    params = TrailV2Params()
    observations = _diatonic_loop(repeats=1)
    fit = static_frame_fit(observations, params, (0, "maj"))
    assert fit["center"] == (0, "maj")
    # One address token per chord after the first (the opening station is
    # free in BOTH models, so the comparison is token-for-token fair).
    assert len(fit["tokens"]) == len(observations) - 1
    assert all(token[0] == "addr" for token in fit["tokens"])


def test_address_tokens_carry_shape_not_member_content() -> None:
    """Two different non-tertian verticals at the same address must share
    one address token: member content is priced on the emission side in
    both models, and the free trail's move tokens are exactly this coarse
    (a kind pair plus a fifths delta), so a finer static token would bias
    the cusp against the static frame."""
    params = TrailV2Params()
    observations = [
        Observation(members=(0, 5, 6), bass=0, label="ps1"),
        Observation(members=(1, 5, 11), bass=1, label="ps2"),
    ]
    fit = static_frame_fit(observations, params, (0, "maj"))
    assert [state.kind for state in fit["states"]] == ["pointset", "pointset"]
    token = fit["tokens"][0]
    assert token[0] == "addr"
    assert all(not isinstance(part, tuple) or len(part) == 0 for part in token[3:]), (
        "the address token must not carry the member tones"
    )


def test_cusp_metric_is_deterministic_and_reports_both_lengths() -> None:
    observations = _planing_chain(length=6)
    first = cusp_metric(observations)
    second = cusp_metric(observations)
    assert first == second
    assert first["static_description_length"] >= 0
    assert first["free_description_length"] >= 0
    assert first["n_chords"] == 6
    expected = (
        first["static_description_length"] - first["free_description_length"]
    ) / 6
    # Reported values are rounded to six decimal places, so the identity
    # holds to that precision.
    assert abs(first["cusp_per_chord"] - expected) < 1e-6


def test_cusp_metric_accepts_a_precomputed_free_fit() -> None:
    """The fleet computes the free fit once per passage and must be able to
    reuse it, so the cusp call must not silently refit with other params."""
    params = TrailV2Params()
    observations = _diatonic_loop()
    free = fit_trail_v2(observations, params=params)
    result = cusp_metric(observations, params=params, free_result=free)
    assert result["free_description_length"] == round(free.total_cost, 6)
