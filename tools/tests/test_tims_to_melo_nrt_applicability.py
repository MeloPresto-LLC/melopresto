# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for the NRT-applicability heuristic wiring (rulings 14a/15a).

NRT is neo-Riemannian theory, the transformational analysis of triads via
P/L/R edge-flips. The heuristic scores 10-chord windows (50 percent overlap,
per the calibration study's window = max unit 8 + 2 rule) with the
triadic-surface gate at the empirical minima (strict 0.143, lenient 0.333)
acting as a non-triadic-surface SCREEN only, plus the eight weighted
indicators and three contra-indicators of the derived heuristic
(Temp/literature/nrt/applicability-heuristic.md section 5). The indicators,
not the gate, must separate amenable from control passages.
"""

import pytest

from tools.tims_to_melo.trail_probe import Observation, major_triad, minor_triad
from tools.tims_to_melo.nrt_applicability import (
    ApplicabilityParams,
    INDICATOR_WEIGHTS,
    is_hexatonic_pole,
    is_slide,
    score_passage,
    score_window,
    voice_leading_distance_12tet,
    window_spans,
)


def _obs(members, bass=None, root=None, label="", localkey="") -> Observation:
    return Observation(
        members=tuple(sorted(members)),
        bass=bass,
        root=root,
        label=label,
        localkey=localkey,
    )


def _cell_obs(root: int, quality: str, localkey: str = "") -> Observation:
    tones = major_triad(root) if quality == "maj" else minor_triad(root)
    return _obs(tones, bass=root, root=root, label=f"{quality}{root}", localkey=localkey)


def _hexatonic_passage() -> list:
    """A PL-chain up the M3 axis, closing enharmonically twelve fifths high."""
    cells = [
        (0, "maj"), (4, "min"), (4, "maj"), (8, "min"),
        (8, "maj"), (12, "min"), (12, "maj"), (0, "maj"),
    ]
    return [_cell_obs(root, quality) for root, quality in cells]


def _diatonic_passage() -> list:
    """A functional I-vi-IV-V loop, monotonal, cadential."""
    pattern = [(0, "maj"), (3, "min"), (-1, "maj"), (1, "maj")]
    cells = pattern * 2 + [(0, "maj"), (0, "maj")]
    return [_cell_obs(root, quality, localkey="I") for root, quality in cells]


# --------------------------------------------------------------------------
# Windows: 10 chords, 50 percent overlap
# --------------------------------------------------------------------------


def test_window_spans_are_ten_chords_with_half_overlap() -> None:
    assert window_spans(25) == [(0, 10), (5, 15), (10, 20), (15, 25)]
    assert window_spans(12) == [(0, 10), (2, 12)]
    assert window_spans(10) == [(0, 10)]
    assert window_spans(8) == [(0, 8)]


# --------------------------------------------------------------------------
# The gate: a non-triadic-surface screen only
# --------------------------------------------------------------------------


def test_gate_screens_out_non_triadic_surfaces_only() -> None:
    params = ApplicabilityParams()
    clusters = [_obs((0, 2, 4, 6), bass=0) for _ in range(10)]

    screened = score_window(clusters, params)

    assert screened.screened_out is True
    assert screened.score is None
    assert screened.gate_strict == pytest.approx(0.0)
    assert "non_triadic_surface" in screened.notes


def test_gate_passes_a_diatonic_control_it_is_not_an_amenability_detector() -> None:
    params = ApplicabilityParams()

    window = score_window(_diatonic_passage(), params)

    assert window.screened_out is False  # the control clears the floor easily
    assert window.gate_strict >= params.gate_strict_min


def test_gate_thresholds_are_the_frozen_empirical_minima() -> None:
    params = ApplicabilityParams()
    assert params.gate_strict_min == pytest.approx(0.143)
    assert params.gate_lenient_min == pytest.approx(0.333)


# --------------------------------------------------------------------------
# The eight indicators and three contra-indicators (section 5 weights)
# --------------------------------------------------------------------------


def test_indicator_weights_match_the_derived_heuristic() -> None:
    assert INDICATOR_WEIGHTS == {
        "chromatic_parsimony": 3,
        "chromatic_third": 3,
        "equal_division_run": 3,
        "equal_division_cycle": 6,
        "pole_or_slide": 2,
        "enharmonic_seam": 2,
        "symmetric_pivot": 1,
        "centricity_suspension": 2,
        "dominant_absence": 2,
    }


def test_hexatonic_pole_and_slide_detectors() -> None:
    assert is_hexatonic_pole((0, "maj"), (-4, "min")) is True
    assert is_hexatonic_pole((-4, "min"), (0, "maj")) is True
    assert is_hexatonic_pole((0, "maj"), (3, "min")) is False  # R, not H
    assert is_slide((0, "maj"), (7, "min")) is True
    assert is_slide((7, "min"), (0, "maj")) is True
    assert is_slide((0, "maj"), (0, "min")) is False  # P, not SLIDE


def test_voice_leading_distance_counts_12tet_steps() -> None:
    # P: one voice by one step.
    assert voice_leading_distance_12tet(major_triad(0), minor_triad(0)) == 1
    # Hexatonic pole: three voices by one step each.
    assert voice_leading_distance_12tet(major_triad(0), minor_triad(-4)) == 3
    # Identity: zero.
    assert voice_leading_distance_12tet(major_triad(0), major_triad(0)) == 0


def test_indicators_separate_amenable_from_control_not_the_gate() -> None:
    params = ApplicabilityParams()

    amenable = score_window(_hexatonic_passage(), params)
    control = score_window(_diatonic_passage(), params)

    # Both clear the gate; only the indicators separate them.
    assert amenable.screened_out is False and control.screened_out is False
    assert amenable.score is not None and control.score is not None
    assert amenable.score > control.score
    assert amenable.score >= 0.35
    assert control.score <= 0.15

    fired = {name for name, ind in amenable.indicators.items() if ind["fired"]}
    assert {"chromatic_third", "equal_division_run"} <= fired
    assert "enharmonic_seam" in fired  # the twelve-fifths return

    control_contras = {
        name for name, contra in control.contras.items() if contra["fired"]
    }
    assert {"functional_cadence", "monotonal_diatonic"} <= control_contras
    assert control.vetoed is True  # two contras together veto
    assert amenable.vetoed is False


def test_score_passage_emits_scores_firing_indicators_and_seams() -> None:
    params = ApplicabilityParams()
    passage = _diatonic_passage() + _hexatonic_passage() + _hexatonic_passage()[:2]

    report = score_passage(passage, params)

    assert len(report.windows) == len(window_spans(len(passage)))
    for window in report.windows:
        assert window.span[1] - window.span[0] <= 10
    assert report.seams  # the diatonic-to-hexatonic junction is a seam
    assert all(5 <= seam <= 16 for seam in report.seams)
    flags = [window.pan_triadic_flag for window in report.windows]
    assert flags[0] is False and flags[-1] is True
