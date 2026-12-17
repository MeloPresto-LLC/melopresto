# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the declared-versus-inferred mode sensitivity pass."""

from __future__ import annotations

from tools.tims_to_melo.mode_sensitivity import infer_nearest_tonic_modes, tonic_quality


def test_tonic_quality_ignores_applied_and_altered_claims() -> None:
    assert tonic_quality({"numeral": "I", "special": "", "relativeroot": ""}) == "Do-mode"
    assert tonic_quality({"numeral": "i", "special": "", "relativeroot": ""}) == "La-mode"
    assert tonic_quality({"numeral": "I", "special": "", "relativeroot": "V"}) is None
    assert tonic_quality({"numeral": "bI", "special": "", "relativeroot": ""}) is None


def test_nearest_tonic_quality_can_change_mode_inside_one_pitch_frame() -> None:
    rows = [
        {"numeral": "I", "special": "", "relativeroot": ""},
        {"numeral": "V", "special": "", "relativeroot": ""},
        {"numeral": "i", "special": "", "relativeroot": ""},
    ]
    assert infer_nearest_tonic_modes(rows) == [
        ("Do-mode", "nearest_tonic_quality"),
        (None, "equidistant_conflicting_tonic_quality"),
        ("La-mode", "nearest_tonic_quality"),
    ]


def test_no_tonic_quality_evidence_is_an_abstention() -> None:
    assert infer_nearest_tonic_modes([{"numeral": "V"}]) == [
        (None, "no_tonic_quality_evidence")
    ]
