# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Conformance tests for the TiMS-to-MeloPresto boundary of the chord-naming client.

The naming rules are the Kernel's and are tested in Rust
(`Libraries/melo/crates/melo-api/tests/chord_name_cases.rs`); these tests check the
Python adapter and command line around them."""

from chord_normalizer import tables
from chord_normalizer.adapter import TiMSChordInput, to_melo_chord_input
from chord_normalizer.normalize import (
    ChordInput,
    InsufficientInterpretation,
    Named,
    normalize,
    result_to_fields,
)


def test_native_command_input_rejects_tims_tonic_evidence():
    from chord_normalizer import cli

    result = cli.normalize_record(
        {
            "mode": "Do-mode",
            "tonic_nGen": -2,
            "notes_nGen": [-2, -1, 2],
            "analytical_root_nGen": -2,
        }
    )
    assert result["melo_result"] == "Unparseable"
    assert "TiMS source evidence" in result["detail"]


def test_tims_pitch_frame_conversion_is_invariant_under_source_transposition():
    expected = None
    for source_shift in (-7, 0, 5):
        adapted = to_melo_chord_input(
            TiMSChordInput(
                notes_ngen=[-2 + source_shift, 2 + source_shift, -1 + source_shift],
                tonic_ngen=-2 + source_shift,
                mode="Do-mode",
                analytical_root_ngen=-2 + source_shift,
            )
        )
        assert adapted.notes_ngen == [-2, -1, 2]
        result = normalize(adapted)
        assert isinstance(result, Named)
        expected = expected or result.name
        assert result.name == expected == "Do5"


def test_reversible_transposition_to_c_does_not_change_the_melo_result():
    direct = to_melo_chord_input(
        TiMSChordInput(
            notes_ngen=[-5, -1, -4],
            tonic_ngen=-5,
            mode="Do-mode",
            analytical_root_ngen=-5,
        )
    )
    transposed_to_c = to_melo_chord_input(
        TiMSChordInput(
            notes_ngen=[-2, 2, -1],
            tonic_ngen=-2,
            mode="Do-mode",
            analytical_root_ngen=-2,
        )
    )
    assert direct == transposed_to_c
    assert normalize(direct).name == normalize(transposed_to_c).name == "Do5"


def test_a_missing_analytical_root_is_given_by_the_kernels_rules():
    record = ChordInput(
        notes_ngen=[tables.class_ngen(name) for name in ("Do", "Mi", "So")],
        mode="Do-mode",
        bass_ngen=tables.class_ngen("Mi"),
    )
    result = normalize(record)
    assert result == Named("Do5/3", "Do5", 0)
    assert result.analytical_root_from == "stack-of-thirds"
    assert result_to_fields(result)["analytical_root_from"] == "stack-of-thirds"


def test_no_stack_of_thirds_and_no_bass_is_explicitly_insufficient():
    record = ChordInput(notes_ngen=[tables.class_ngen(name) for name in ("Fa", "Do", "So")], mode="Do-mode")
    result = normalize(record)
    assert isinstance(result, InsufficientInterpretation)
    assert result.field == "analytical_root_nGen"
    assert result.candidates == ("Fa", "Do", "So")
    fields = result_to_fields(result)
    assert fields["melo_result"] == "InsufficientInterpretation"
    assert fields["detail"] == "analytical_root_nGen"


def test_transplanted_diminished_triad_obeys_the_symmetric_tie_rule():
    result = normalize(
        ChordInput(
            notes_ngen=[
                tables.class_ngen("Fi"),
                tables.class_ngen("La"),
                tables.class_ngen("Do"),
            ],
            mode="Do-mode",
            analytical_root_ngen=tables.class_ngen("Fi"),
        )
    )
    assert isinstance(result, Named)
    assert result.name == "Fi:m3²"
