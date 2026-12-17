# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for TiMS source-frame interpretation and transposition equivalence."""

from __future__ import annotations

from tools.chord_normalizer.adapter import TiMSChordInput
from tools.chord_normalizer.normalize import FunctionalStatement
from tools.tims_to_melo.source_frame import (
    interpret_global_key,
    interpret_local_key,
    normalize_direct_and_via_c,
    pitch_spelling_ngen,
)


def test_pitch_spellings_are_stack_of_fifths_positions() -> None:
    assert pitch_spelling_ngen("C") == 0
    assert pitch_spelling_ngen("G") == 1
    assert pitch_spelling_ngen("F") == -1
    assert pitch_spelling_ngen("Bb") == -2
    assert pitch_spelling_ngen("F#") == 6


def test_global_key_claim_yields_source_tonic_and_melo_mode() -> None:
    assert interpret_global_key("F") == (-1, "Do-mode")
    assert interpret_global_key("c#") == (7, "La-mode")
    assert interpret_global_key("e.phrygian") == (4, "Mi-mode")


def test_local_key_is_evaluated_right_to_left() -> None:
    assert interpret_local_key(0, "Do-mode", "V/V") == (2, "Do-mode")
    assert interpret_local_key(-1, "Do-mode", "v") == (0, "La-mode")
    assert interpret_local_key(0, "La-mode", "bII") == (-5, "Do-mode")


def test_direct_and_transposed_to_c_routes_are_identical() -> None:
    source = TiMSChordInput(
        notes_ngen=(-1, 0, 3),
        tonic_ngen=-1,
        mode="Do-mode",
        bass_ngen=-1,
        analytical_root_ngen=-1,
        function=FunctionalStatement(shape_root="Do"),
    )
    proof = normalize_direct_and_via_c(source)
    assert proof.equivalent
    assert proof.direct_input == proof.via_c_input
    assert proof.direct_result == proof.via_c_result
    assert proof.transposition_ngen == 1


def test_transposition_proof_retains_mode() -> None:
    source = TiMSChordInput(
        notes_ngen=(0, 1, -3),
        tonic_ngen=0,
        mode="La-mode",
        analytical_root_ngen=0,
        function=FunctionalStatement(shape_root="La"),
    )
    proof = normalize_direct_and_via_c(source)
    assert proof.equivalent
    assert proof.direct_input["mode"] == "La-mode"


def test_source_boundary_crossing_refuses_to_change_lattice_intervals() -> None:
    source = TiMSChordInput(
        notes_ngen=(5, 8, 11),
        tonic_ngen=1,
        mode="La-mode",
        bass_ngen=11,
        analytical_root_ngen=11,
        function=FunctionalStatement(shape_root="Ti"),
    )
    proof = normalize_direct_and_via_c(source)
    assert proof.equivalent
    assert proof.direct_result["kind"] == "Unparseable"
    assert proof.direct_result["detail"] == "legacy-source-field-crossing-changes-lattice-intervals"
