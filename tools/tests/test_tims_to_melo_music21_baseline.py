# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for baseline ground-truth parsing and abstention accounting."""

from __future__ import annotations

from tools.tims_to_melo.music21_baseline import first_declared_key, measure_start_keys


def test_first_key_maps_tims_minor_to_la_mode() -> None:
    assert first_declared_key("m1 g: i V") == ("G", "La-mode")


def test_measure_start_key_keeps_mid_measure_change_for_next_measure() -> None:
    truth, changes = measure_start_keys("m1 C: I\nm2 V b3 g: V\nm3 i")
    assert truth == {1: ("C", "Do-mode"), 2: ("C", "Do-mode"), 3: ("G", "La-mode")}
    assert changes == 1


def test_repetition_directive_is_not_fabricated_as_fresh_analysis() -> None:
    truth, _ = measure_start_keys("m1 C: I\nm2 V\nm3-4 = m1-2\nm5 I")
    assert truth == {1: ("C", "Do-mode"), 2: ("C", "Do-mode"), 5: ("C", "Do-mode")}
