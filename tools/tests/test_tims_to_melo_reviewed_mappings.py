# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: the three reviewed owner shape-root mappings of 2026-08-04.

Jim adjudicated the three label families that exhausted the adapter's
`adapter_function_mapping_missing` class (evidence and rationale:
`research/tims_to_melopresto/reports/adapter-label-mappings.md`):

- `vii` in La-mode, minor quality — the subtonic minor triad So-Te-Re — takes
  shape `Re` borrowed from Mi-mode (Phrygian), per naming rule 16: Mi-mode is
  the parallel mode whose one differing note (Te for Ti) makes the triad minor.
- `#vii` in La-mode, minor quality — the chromatic minor triad Si-Ti-Ri on the
  raised leading tone — takes shape `La`: the tonic-minor shape one chromatic
  step below the tonic, with no mode borrow claimed.
- `II`, major quality — the major triad on degree 2 — takes shape `So` in both
  Do-mode and La-mode: the dominant-of-the-dominant reading, on which the
  applied-dominant and Fa-mode-borrow readings converge.
"""

from __future__ import annotations

from tools.tims_to_melo.dcml import interpret_harmony_row


def row(**overrides: str) -> dict[str, str]:
    base = {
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
    return base | overrides


def test_minor_subtonic_vii_is_the_phrygian_borrow() -> None:
    interpretation = interpret_harmony_row(
        row(label="vii", numeral="vii", chord_tones="-2,-5,-1", root="-2", bass_note="-2")
    )
    assert interpretation.shape_root == "Re"
    assert interpretation.borrowed_from_mode == "Mi-mode"
    assert interpretation.function_status == "reviewed_owner_mapping"
    assert interpretation.normalizer_result["kind"] == "Named"
    assert interpretation.normalizer_result["name"] == "So:Re5"


def test_minor_subtonic_vii_seventh_keeps_the_same_shape() -> None:
    interpretation = interpret_harmony_row(
        row(
            label="vii7",
            numeral="vii",
            figbass="7",
            chord_tones="-2,-5,-1,-4",
            root="-2",
            bass_note="-2",
        )
    )
    assert interpretation.shape_root == "Re"
    assert interpretation.normalizer_result["name"] == "So:Re7"


def test_raised_leading_tone_minor_triad_is_the_tonic_neighbor_shape() -> None:
    interpretation = interpret_harmony_row(
        row(label="#vii", numeral="#vii", chord_tones="5,2,6", root="5", bass_note="5")
    )
    assert interpretation.shape_root == "La"
    assert interpretation.borrowed_from_mode is None
    assert interpretation.function_status == "reviewed_owner_mapping"
    assert interpretation.normalizer_result["name"] == "Si:La5"


def test_major_supertonic_II_is_the_dominant_shape_in_major() -> None:
    interpretation = interpret_harmony_row(
        row(
            globalkey="C",
            localkey="I",
            label="II",
            numeral="II",
            chord_tones="2,6,3",
            root="2",
            bass_note="2",
        )
    )
    assert interpretation.shape_root == "So"
    assert interpretation.borrowed_from_mode is None
    assert interpretation.function_status == "reviewed_owner_mapping"
    assert interpretation.normalizer_result["name"] == "Re:So5"


def test_major_supertonic_II_is_the_dominant_shape_in_minor() -> None:
    interpretation = interpret_harmony_row(
        row(label="II", numeral="II", chord_tones="2,6,3", root="2", bass_note="2")
    )
    assert interpretation.shape_root == "So"
    assert interpretation.function_status == "reviewed_owner_mapping"
    assert interpretation.normalizer_result["name"] == "Ti:So5"


def test_unreviewed_families_stay_contested() -> None:
    # A major triad on degree 3 in La-mode has no reviewed mapping; the adapter
    # must keep refusing rather than generalize the reviewed table.
    interpretation = interpret_harmony_row(
        row(label="III+", numeral="III", form="+", chord_tones="1,5,9", root="1")
    )
    assert interpretation.function_status != "reviewed_owner_mapping"
