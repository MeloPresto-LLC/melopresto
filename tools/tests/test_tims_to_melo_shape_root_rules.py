# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""A converter states a shape root only when the source states one. For every
other chord the Kernel's rules for an unstated shape root choose (the next
chord, the parallel mode, fifths above the tonic), or the chord takes the `?@`
note-list name."""

from __future__ import annotations

from tools.tims_to_melo.jht import interpret_symbols
from tools.tims_to_melo.naming_seam import (
    SHAPE_ROOT_NOT_STATED,
    function_shape,
    next_application_bases,
    source_application_base,
)
from tools.tims_to_melo.rock import interpret_expanded


def _named(source: str, index: int) -> tuple[str, str, str | None]:
    interpretation = interpret_expanded(source)[index].interpretation
    assert interpretation is not None
    result = interpretation.normalizer_result
    return result["kind"], result["name"], interpretation.function_status


def test_the_converter_rule_no_longer_chooses_a_shape_root_the_source_does_not_state() -> None:
    for numeral, mode, species in [("bII", "La-mode", "major"), ("bVII", "Do-mode", "major"), ("II", "Do-mode", "major"),
                                   ("v", "Do-mode", "minor"), ("bVI", "Do-mode", "major")]:
        assert function_shape(numeral=numeral, mode=mode, source_species=species) == (None, None, SHAPE_ROOT_NOT_STATED)
    # A chord of the mode keeps its own White Note, and an applied dominant keeps So.
    assert function_shape(numeral="IV", mode="Do-mode", source_species="major") == ("Fa", None, "deterministically_derived")
    assert function_shape(numeral="V", mode="Do-mode", source_species="major", relative_root=True) == (
        "So", None, "source_stated_applied_function")


def test_the_next_chord_a_fifth_below_names_a_major_triad_so() -> None:
    assert _named("[C] I | II | V |", 1) == ("Named", "Re:So5", "kernel_rule_next_chord")
    # Without a next chord a fifth below, two fifths above the tonic still takes So, by another rule.
    assert _named("[C] I | II | IV |", 1) == ("Named", "Re:So5", "kernel_rule_fifths_above_tonic")


def test_a_chord_of_the_parallel_mode_takes_the_white_note_at_the_same_place() -> None:
    assert _named("[C] I | bVI | IV |", 1) == ("Named", "Le:Fa5", "kernel_rule_parallel_mode")
    assert _named("[C] I | iv | I |", 1) == ("Named", "Fa:Re5", "kernel_rule_parallel_mode")


def test_a_chord_no_rule_names_takes_the_note_list_name() -> None:
    # Analysts split on the major triad two fifths below the tonic and on the minor chord a fifth above it.
    assert _named("[C] I | bVII | IV |", 1) == ("DocumentedUnknown", "?@TeReFa", "shape_root_not_established")
    assert _named("[C] I | v | IV |", 1) == ("DocumentedUnknown", "?@SoTeRe", "shape_root_not_established")


def test_a_repeated_chord_reads_the_next_chord_that_differs() -> None:
    rows = interpret_expanded("[C] I | II | II | V | V |")
    bases = [source_application_base(row.interpretation) for row in rows]
    following = next_application_bases([row.interpretation for row in rows])
    assert following == [bases[1], bases[3], bases[3], None, None]
    assert [row.interpretation.normalizer_result["name"] for row in rows[1:3]] == ["Re:So5", "Re:So5"]


def test_a_chord_the_converter_cannot_read_is_passed_over() -> None:
    rows = interpret_expanded("[C] I | II | ?? | V |")
    readable = [row.interpretation for row in rows]
    assert readable[2] is None
    assert next_application_bases(readable)[1] == source_application_base(readable[3])


def test_a_jazz_minor_seventh_chord_before_a_chord_a_fifth_below_takes_re() -> None:
    rows = interpret_symbols(["C^7", "Gm7", "C7", "F^7"], "C")
    names = [row.interpretation.normalizer_result["name"] for row in rows]
    statuses = [row.interpretation.function_status for row in rows]
    assert names[1] == "So:Re7" and statuses[1] == "kernel_rule_next_chord"
