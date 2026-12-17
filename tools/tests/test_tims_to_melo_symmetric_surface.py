# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: score-established symmetric surfaces feed `Rr@Xx:gᴺ`.

The corpus conversion previously conflated the published analytical root with
the interval-pattern application base: symmetric names were generated from the
root, silently rotating the stack and respelling score-established members.
These tests pin the corrected behavior. The exact surface and stack base come
from the digital score where a complete unique spelling exists; the published
analytical root is preserved, never overwritten; a uniform twelve-position
displacement between the published expansion and the score is an upstream
disagreement that is abstained from, not silently resolved.

The fixtures stand in La-mode with global key `a`, so the source local tonic
is TPC 3 and the native frame sits two generator steps below the source frame.
"""

from __future__ import annotations

from tools.tims_to_melo.dcml import interpret_harmony_row
from tools.tims_to_melo.score_spelling_repair import (
    score_established_symmetric_row,
)
from tools.tims_to_melo.symmetric_evidence import (
    contiguous_stack_base,
    symmetric_family,
)


def base_row() -> dict[str, str]:
    return {
        "globalkey": "a",
        "localkey": "i",
        "label": "",
        "numeral": "",
        "form": "",
        "figbass": "",
        "changes": "",
        "relativeroot": "",
        "chord_tones": "",
        "root": "",
        "bass_note": "",
        "quarterbeats": "4",
        "duration_qb": "1",
    }


def score_note(tpc: int, midi: int) -> dict[str, str]:
    return {
        "quarterbeats": "4",
        "duration_qb": "1",
        "tpc": str(tpc),
        "midi": str(midi),
    }


def grieg_row() -> dict[str, str]:
    """The Illusion archetype: published expansion rooted on Fi, score on Te."""
    return base_row() | {
        "label": "#VI+6",
        "numeral": "#VI",
        "form": "+",
        "figbass": "6",
        "chord_tones": "7,11,3",
        "root": "3",
        "bass_note": "7",
    }


GRIEG_SCORE = [score_note(-2, 58), score_note(2, 62), score_note(6, 66)]


# --------------------------------------------------------------------------
# The shared symmetric-evidence helpers
# --------------------------------------------------------------------------


def test_symmetric_family_recognizes_both_families() -> None:
    assert symmetric_family([-4, 0, 4]) == "M3²"
    assert symmetric_family([8, 5, 2, -1]) == "m3³"
    assert symmetric_family([-2, 0, 2]) is None


def test_m3_stack_is_based_at_its_right_endpoint() -> None:
    # The signed m3 step moves three positions left; the base is the right end.
    assert contiguous_stack_base([8, 5, 2, -1], "m3³") == 8
    assert contiguous_stack_base([-4, 0, 4], "M3²") == -4


# --------------------------------------------------------------------------
# The Grieg archetype: base from the score, root from the analysis
# --------------------------------------------------------------------------


def test_grieg_surface_comes_from_score_and_root_is_preserved() -> None:
    repaired, status = score_established_symmetric_row(grieg_row(), GRIEG_SCORE)

    assert status == "score_established_symmetric_surface"
    assert repaired["chord_tones"] == "-5,-1,3"
    assert repaired["root"] == "3"  # the published analytical root, untouched
    assert repaired["_melo_application_base"] == "-5"
    assert repaired["bass_note"] == "-5"
    assert repaired["_melo_membership_evidence"] == "score_span_spelling"
    assert repaired["_melo_application_base_evidence"] == (
        "score_span_contiguous_stack"
    )
    assert repaired["_melo_published_chord_tones"] == "7,11,3"


def test_grieg_names_with_the_general_at_operator() -> None:
    repaired, status = score_established_symmetric_row(grieg_row(), GRIEG_SCORE)
    assert status == "score_established_symmetric_surface"

    interpretation = interpret_harmony_row(repaired)
    assert interpretation.native_input["application_base_ngen"] == -4
    assert interpretation.native_input["analytical_root_ngen"] == 4
    assert interpretation.native_input["analytical_root_sounded"] is True
    assert interpretation.normalizer_result["name"] == "Fi@Te:M3²"


# --------------------------------------------------------------------------
# Diminished sevenths: a nonbase published root survives unrotated
# --------------------------------------------------------------------------


def diminished_row() -> dict[str, str]:
    return base_row() | {
        "label": "viio7",
        "numeral": "vii",
        "form": "o",
        "figbass": "7",
        "chord_tones": "4,1,-2,-5",
        "root": "4",
        "bass_note": "-2",
    }


DIMINISHED_SCORE = [
    score_note(10, 68),
    score_note(7, 65),
    score_note(4, 62),
    score_note(1, 47),
]


def test_diminished_seventh_surface_and_base_follow_the_score() -> None:
    repaired, status = score_established_symmetric_row(
        diminished_row(), DIMINISHED_SCORE
    )

    assert status == "score_established_symmetric_surface"
    assert repaired["chord_tones"] == "-2,1,4,7"
    assert repaired["root"] == "4"
    assert repaired["_melo_application_base"] == "7"
    assert repaired["bass_note"] == "-2"

    interpretation = interpret_harmony_row(repaired)
    assert interpretation.normalizer_result["name"] == "Di@Li:m3³/d7"


# --------------------------------------------------------------------------
# Uniform twelve-displacement: abstain, never silently choose a side
# --------------------------------------------------------------------------


def test_uniform_displacement_is_an_upstream_conflict_not_a_repair() -> None:
    row = grieg_row()
    displaced_score = [score_note(-6, 58), score_note(-2, 62), score_note(2, 66)]
    repaired, status = score_established_symmetric_row(row, displaced_score)

    assert status == "uniform_displacement_conflict"
    assert repaired["chord_tones"] == row["chord_tones"]
    assert repaired["root"] == row["root"]
    assert "_melo_application_base" not in repaired
    assert repaired["_melo_uniform_displacement_conflict"] == "12"


# --------------------------------------------------------------------------
# Rows the score cannot establish stay untouched
# --------------------------------------------------------------------------


def test_missing_score_members_leave_the_row_unrepaired() -> None:
    row = grieg_row()
    repaired, status = score_established_symmetric_row(
        row, [score_note(-2, 58), score_note(2, 62)]
    )
    assert status == "one_or_more_members_absent_from_score_span"
    assert repaired == row


def test_nonsymmetric_rows_are_not_this_functions_business() -> None:
    row = base_row() | {
        "label": "I",
        "numeral": "I",
        "chord_tones": "1,5,2",
        "root": "1",
    }
    repaired, status = score_established_symmetric_row(row, GRIEG_SCORE)
    assert status == "not_a_symmetric_family"
    assert repaired == row


def test_a_stated_tertian_function_keeps_its_register1_anchor() -> None:
    """A pc-symmetric set labeled with an ordinary numeral (e.g. VI with
    alterations) names in register 1 anchored at its published root; the
    symmetric stack base must not be imposed on it as an application base."""
    row = base_row() | {
        "label": "VI(64#2)",
        "numeral": "VI",
        "chord_tones": "-4,5,2,-1",
        "root": "-4",
        "bass_note": "-4",
    }
    interpretation = interpret_harmony_row(row)
    assert interpretation.shape_root is not None  # the function is stated
    assert interpretation.normalizer_result["kind"] == "Named"
    name = interpretation.normalizer_result["name"]
    assert "@" not in name and "m3" not in name


def test_score_bass_disagreement_is_evidence_not_a_veto() -> None:
    """Member spellings and stack base are established by the score span even
    when the lowest-sounding score note disagrees with the published bass; the
    disagreement is recorded, the analyst's bass is kept."""
    score = [score_note(-2, 62), score_note(2, 58), score_note(6, 66)]
    repaired, status = score_established_symmetric_row(grieg_row(), score)

    assert status == "score_established_symmetric_surface"
    assert repaired["chord_tones"] == "-5,-1,3"
    assert repaired["root"] == "3"
    assert repaired["_melo_application_base"] == "-5"
    assert repaired["bass_note"] == "-5"  # the respelled published bass stands
    assert repaired["_melo_score_bass_disagreement"] == "-1"
