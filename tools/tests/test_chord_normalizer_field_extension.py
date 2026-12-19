# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The naming pipeline's two routes on the whole field of 35 note classes.

The fields themselves, and the normalizer's two passes over them, are the
Kernel's and are tested in Rust (`Libraries/melo/crates/melo-api/tests/
chord_name_cases.rs`); these tests check the pipeline's use of them:
`functional_name_on_the_extended_field` and `documented_nonfunctional_result`.
"""

from __future__ import annotations

from tools.chord_normalizer import grammar


def test_documented_nonfunctional_emits_inside_the_widened_field() -> None:
    from tools.tims_to_melo.naming_pipeline import documented_nonfunctional_result

    class FakeInterp:
        native_input = {
            "notes_ngen": [11, 8, 5],  # Fy, Li, Di
            "bass_ngen": 5,
            "mode": "La-mode",
        }

    result = documented_nonfunctional_result(FakeInterp())
    assert result is not None
    assert result["kind"] == "Named"
    assert result["name"] == "?@DiFyLi"
    assert grammar.parse(result["name"]).text() == result["name"]


def test_the_widened_field_supersedes_a_documented_unknown_name() -> None:
    """Rule 17 says no function can be assigned; where one can, it is wrong.

    Schulhoff's Fox-trot m. 50 again, at the gate this time: the widened field
    assigns `De:So7`, so the `?@DeMeSeTu` the inner field forced is superseded.
    """
    from tools.tims_to_melo.naming_pipeline import (
        documented_nonfunctional_result,
        functional_name_on_the_extended_field,
    )

    class FoxTrotM50:
        native_input = {
            "notes_ngen": [-11, -9, -8, -5],
            "mode": "Do-mode",
            "bass_ngen": -9,
            "analytical_root_ngen": -9,
            "analytical_root_sounded": True,
            "application_base_ngen": None,
            "function": {"shape_root": "So", "borrowed_from_mode": None},
        }

    assert documented_nonfunctional_result(FoxTrotM50())["name"] == "?@DeMeSeTu"
    widened = functional_name_on_the_extended_field(FoxTrotM50())
    assert widened is not None
    assert widened["name"] == "De:So7"
    assert widened["folds"] == 0


def test_a_chord_the_inner_field_already_names_is_never_superseded() -> None:
    """Documented-nonfunctional adjudications on the inner field survive the widening.

    A chord adjudicated documented-nonfunctional while naming cleanly on the
    inner field was adjudicated on its musical merits, not blocked by the field
    limit, so the widened field must not reach for it.
    """
    from tools.tims_to_melo.naming_pipeline import functional_name_on_the_extended_field

    class OrdinarySeventh:
        # An ordinary dominant seventh, every member inside the inner field.
        native_input = {
            "notes_ngen": [-1, 0, 3, 6],
            "mode": "Do-mode",
            "bass_ngen": -1,
            "analytical_root_ngen": -1,
            "analytical_root_sounded": True,
            "application_base_ngen": None,
            "function": {"shape_root": "So", "borrowed_from_mode": None},
        }

    assert functional_name_on_the_extended_field(OrdinarySeventh()) is None


def test_documented_nonfunctional_still_refuses_beyond_the_extended_field() -> None:
    from tools.tims_to_melo.naming_pipeline import documented_nonfunctional_result

    class TooSharp:
        native_input = {"notes_ngen": [18, 0, 4], "bass_ngen": 0, "mode": "Do-mode"}

    class TooFlat:
        native_input = {"notes_ngen": [-18, 0, -3], "bass_ngen": 0, "mode": "Do-mode"}

    assert documented_nonfunctional_result(TooSharp()) is None
    assert documented_nonfunctional_result(TooFlat()) is None
