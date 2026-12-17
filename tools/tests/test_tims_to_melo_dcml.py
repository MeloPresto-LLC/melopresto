# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the Distant Listening Corpus pilot adapter."""

from __future__ import annotations

from tools.tims_to_melo import canonical_records
from tools.tims_to_melo.dcml import interpret_harmony_row, interpret_tonal_region


def row(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "globalkey": "F",
        "localkey": "I",
        "label": "I",
        "numeral": "I",
        "special": "",
        "chord_tones": "0, 4, 1",
        "root": "0",
        "bass_note": "0",
    }
    value.update(overrides)
    return value


def test_major_tonic_row_becomes_native_do_chord() -> None:
    interpretation = interpret_harmony_row(row())
    assert interpretation.mode == "Do-mode"
    assert interpretation.native_notes_ngen == (-2, -1, 2)
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "Do5"
    assert interpretation.transposition_equivalent


def test_inversion_preserves_member_bass() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="V65",
            numeral="V",
            chord_tones="5, 2, -1, 1",
            root="1",
            bass_note="5",
        )
    )
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "So7/3"


def test_minor_local_region_changes_mode_without_creating_a_melo_key() -> None:
    interpretation = interpret_harmony_row(
        row(
            localkey="v",
            label="i",
            numeral="i",
            chord_tones="0, -3, 1",
            root="0",
            bass_note="0",
        )
    )
    assert interpretation.source_local_tonic_ngen == 0
    assert interpretation.mode == "La-mode"
    assert "key" not in interpretation.native_input
    assert interpretation.normalizer_result["name"] == "La5"


def test_independent_mode_override_preserves_tonic_pitch_frame() -> None:
    interpretation = interpret_harmony_row(
        row(
            localkey="i",
            label="I",
            numeral="I",
            chord_tones="0, 4, 1",
            root="0",
            bass_note="0",
        ),
        mode_override="Do-mode",
    )
    assert interpretation.source_local_tonic_ngen == -1
    assert interpretation.mode == "Do-mode"
    assert interpretation.normalizer_result["name"] == "Do5"


def test_unclassified_chromatic_function_requires_an_explicit_shape_root_override() -> None:
    interpretation = interpret_harmony_row(
        row(label="N", numeral="I", special="N")
    )
    assert interpretation.shape_root is None
    assert interpretation.function_status == "contested"
    assert interpretation.normalizer_result["kind"] == "InsufficientInterpretation"
    assert interpretation.normalizer_result["field"] == "shape_root"


def test_unapplied_dominant_seventh_quality_establishes_the_so_shape() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="A",
            localkey="i",
            label="II7",
            numeral="II",
            figbass="7",
            chord_tones="2, 6, 3, 0",
            root="2",
            bass_note="2",
        )
    )
    assert interpretation.shape_root == "So"
    assert interpretation.function_status == "source_stated_seventh_shape"
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "Ti:So7"


def test_seventh_quality_precedes_a_triangular_borrowed_shape_match() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="A",
            localkey="I",
            label="bIV7(b9^b6^4)}{",
            numeral="bIV",
            figbass="7",
            changes="b9^b6^4",
            chord_tones="-8, -4, 5, -5",
            root="-8",
            bass_note="-8",
        )
    )
    assert interpretation.shape_root == "So"
    assert interpretation.function_status == "source_stated_seventh_shape"


def test_altered_half_diminished_function_keeps_the_ti_shape() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="E",
            localkey="vi",
            label="#vii%7(4)",
            numeral="#vii",
            form="%",
            figbass="7",
            changes="4",
            chord_tones="5, -3, -1, 3",
            root="5",
            bass_note="5",
        )
    )
    assert interpretation.shape_root == "Ti"
    assert interpretation.function_status == "source_stated_half_diminished_function"
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "Si:Ti+d4,5,7"


def test_neapolitan_function_uses_the_published_do_shape() -> None:
    interpretation = interpret_harmony_row(
        row(label="bII6", numeral="bII", chord_tones="-5, -1, -4", root="-5", bass_note="-1")
    )
    assert interpretation.shape_root == "Do"
    assert interpretation.function_status == "source_stated_neapolitan_function"
    assert interpretation.normalizer_result["name"] == "Ra:Do5/3"


def test_published_augmented_sixth_family_uses_fa_shape() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="Fr43",
            numeral="vii",
            form="o",
            figbass="43",
            changes="b3",
            relativeroot="I",
            special="Fr",
            chord_tones="-4,0,2,6",
            root="2",
            bass_note="-4",
        )
    )
    assert interpretation.shape_root == "Fa"
    assert interpretation.function_status == "source_stated_augmented_sixth_function"
    assert interpretation.native_input["analytical_root_ngen"] == -6
    assert interpretation.normalizer_result["name"] == "Le:Fa3+4,A6"


def test_applied_augmented_sixth_moves_the_analytical_root_with_its_target() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="Ger6/V",
            numeral="vii",
            form="o",
            figbass="65",
            changes="b3",
            relativeroot="V",
            special="Ger",
            chord_tones="-3,1,-2,7",
            root="7",
            bass_note="-3",
        )
    )
    assert interpretation.shape_root == "Fa"
    assert interpretation.native_input["analytical_root_ngen"] == -5
    assert interpretation.normalizer_result["name"] == "Me:Fa5+A6"


def test_augmented_triad_form_is_not_misread_as_ordinary_major() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="a",
            localkey="i",
            label="#VI+6",
            numeral="#VI",
            form="+",
            figbass="6",
            chord_tones="-5,-1,3",
            root="-5",
            bass_note="-5",
        )
    )

    assert interpretation.shape_root is None
    assert interpretation.function_status == "symmetric_no_shape_root"
    assert interpretation.normalizer_result["name"] == "Te:M3²"


def test_augmented_seventh_keeps_its_source_root_without_a_diatonic_shape() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="C",
            localkey="I",
            label="V+65",
            numeral="V",
            form="+",
            figbass="65",
            chord_tones="5,9,-1,1",
            root="1",
            bass_note="5",
        )
    )

    assert interpretation.shape_root is None
    assert interpretation.function_status == "source_stated_augmented_triad"
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "So3+A5,7/3"


def test_parallel_minor_mixture_delegates_shape_root_to_kernel() -> None:
    interpretation = interpret_harmony_row(
        row(label="iv", numeral="iv", chord_tones="-1, -4, 0", root="-1", bass_note="-1")
    )
    assert interpretation.shape_root is None
    assert interpretation.borrowed_from_mode is None
    assert interpretation.function_status == "kernel_rule_parallel_mode"
    assert interpretation.normalizer_result["name"] == "Fa:Re5"


def test_la_mode_minor_supertonic_delegates_complete_shape_to_kernel() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="a",
            localkey="i",
            label="ii",
            numeral="ii",
            chord_tones="2, -1, 3",
            root="2",
            bass_note="2",
        )
    )
    assert interpretation.shape_root is None
    assert interpretation.borrowed_from_mode is None
    assert interpretation.function_status == "kernel_rule_parallel_mode"
    assert interpretation.normalizer_result["name"] == "Ti:Re5"


def test_degree_only_minor_triad_uses_note_list_when_kernel_has_no_shape_rule() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="C",
            localkey="I",
            label="vii",
            numeral="vii",
            chord_tones="5, 2, 6",
            root="5",
            bass_note="5",
        )
    )
    assert interpretation.shape_root is None
    assert interpretation.borrowed_from_mode is None
    assert interpretation.normalizer_result["name"] == "?@TiReFi"


def test_applied_dominant_states_so_shape_in_minor_too() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="a",
            localkey="i",
            label="V7/iv",
            numeral="V",
            relativeroot="iv",
            chord_tones="0, 4, 1, -2",
            root="0",
            bass_note="0",
        )
    )
    assert interpretation.shape_root == "So"
    assert interpretation.function_status == "source_stated_applied_function"


def test_published_diminished_triad_preserves_ti_shape() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="viio",
            numeral="vii",
            special="o",
            chord_tones="5, 2, -1",
            root="5",
            bass_note="5",
        )
    )
    assert interpretation.shape_root == "Ti"
    assert interpretation.function_status == "source_stated_diminished_function"
    assert interpretation.normalizer_result["name"] == "Ti5"


def test_published_applied_diminished_triad_uses_transplanted_ti_shape() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="#viio6/ii",
            numeral="#vii",
            special="o",
            relativeroot="ii",
            chord_tones="4, 1, 7",
            root="7",
            bass_note="4",
        )
    )
    assert interpretation.shape_root == "Ti"
    assert interpretation.function_status == "source_stated_applied_function"
    assert interpretation.normalizer_result["name"] == "Di:Ti5/3"


def test_published_half_diminished_seventh_preserves_ti_shape() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="a",
            localkey="i",
            label="ii%7",
            numeral="ii",
            special="%",
            chord_tones="2, -1, -4, 0",
            root="2",
            bass_note="2",
        )
    )
    assert interpretation.shape_root == "Ti"
    assert interpretation.function_status == "source_stated_half_diminished_function"
    assert interpretation.normalizer_result["name"] == "Ti7"


def test_symmetric_diminished_chord_needs_no_shape_root() -> None:
    interpretation = interpret_harmony_row(
        row(label="viio7", numeral="vii", chord_tones="3, 0, -3, -6", root="3", bass_note="3")
    )
    assert interpretation.shape_root is None
    assert interpretation.function_status == "symmetric_no_shape_root"
    assert interpretation.normalizer_result["kind"] == "Named"


def test_symmetric_diminished_chord_stays_shape_free_across_twelve_tone_wrap() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="viio7(4)",
            numeral="vii",
            form="o",
            figbass="7",
            changes="4",
            chord_tones="-4,-7,-10,-1",
            root="-4",
            bass_note="-4",
        )
    )
    assert interpretation.shape_root is None
    assert interpretation.function_status == "symmetric_no_shape_root"
    assert interpretation.normalizer_result["kind"] == "Unparseable"
    assert (
        interpretation.normalizer_result["detail"]
        == "legacy-source-field-crossing-changes-lattice-intervals"
    )


def test_exact_diminished_score_set_is_shape_free_even_if_source_says_german_sixth() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="Ger6",
            numeral="vii",
            form="o",
            figbass="65",
            changes="b3",
            relativeroot="V",
            special="Ger",
            chord_tones="-3,0,3,6",
            root="6",
            bass_note="-3",
        )
    )
    assert interpretation.shape_root is None
    assert interpretation.function_status == "symmetric_no_shape_root"
    assert interpretation.normalizer_result["kind"] == "Named"


def test_altered_diminished_seventh_retains_functional_ti_shape() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="viio43(#7)",
            numeral="vii",
            form="o",
            figbass="43",
            changes="#7",
            chord_tones="-4, -1, 2, 10",
            root="5",
            bass_note="-1",
        )
    )
    assert interpretation.shape_root == "Ti"
    assert interpretation.function_status == "source_stated_diminished_function"
    assert interpretation.normalizer_result["name"] == "!Ti5+d7,M7/5"


def test_boundary_crossing_symmetric_chord_keeps_interval_loss_refusal() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="viio7/ii",
            numeral="vii",
            chord_tones="13, 10, 7, 4",
            root="13",
            bass_note="13",
        )
    )
    assert interpretation.normalizer_result["kind"] == "Unparseable"
    assert (
        interpretation.normalizer_result["detail"]
        == "legacy-source-field-crossing-changes-lattice-intervals"
    )




def test_a_missing_analytical_root_is_given_by_a_kernel_rule() -> None:
    interpretation = interpret_harmony_row(row(root=""))
    result = interpretation.normalizer_result
    assert (result["kind"], result["name"]) == ("Named", "Do5")
    assert (result["analytical_root"], result["analytical_root_from"]) == ("Do", "stack-of-thirds")
    structure = canonical_records.canonical_structure_fields(interpretation, native_input=interpretation.native_input)
    assert structure["analytical_root_ngen"] == -2


def test_explicit_phrygian_tonic_region_is_not_collapsed_to_minor() -> None:
    assert interpret_tonal_region("e.phrygian", "i") == (4, "Mi-mode")
