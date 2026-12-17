# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the Jazz Harmony Treebank adapter."""

from __future__ import annotations

from tools.tims_to_melo.jht import interpret_symbol, tree_leaves


def test_tree_leaves_preserve_published_left_to_right_order() -> None:
    tree = {
        "label": "C",
        "children": [
            {"label": "Dm7", "children": []},
            {
                "label": "C",
                "children": [
                    {"label": "G7", "children": []},
                    {"label": "C", "children": []},
                ],
            },
        ],
    }
    assert tree_leaves(tree) == ["Dm7", "G7", "C"]


def test_minor_tonic_symbol_uses_declared_la_mode() -> None:
    result = interpret_symbol("Cm7", "c")
    assert result.failure is None
    assert result.interpretation is not None
    assert result.interpretation.normalizer_result["name"] == "La7"


def test_dominant_symbol_is_inferred_but_not_published_function_truth() -> None:
    result = interpret_symbol("D7", "C")
    assert result.interpretation is not None
    assert result.interpretation.normalizer_result["name"] == "Re:So7"
    assert result.interpretation.function_status == "inferred_applied_dominant_from_symbol_and_tonic"


def test_half_diminished_and_full_diminished_are_supported() -> None:
    assert interpret_symbol("B%7", "C").failure is None
    assert interpret_symbol("Bo7", "C").failure is None


def test_unknown_suffix_is_preserved_as_a_refusal() -> None:
    result = interpret_symbol("Cadd9", "C")
    assert result.interpretation is None
    assert result.failure is not None


def test_a_diminished_seventh_symbol_states_no_shape_root() -> None:
    """A diminished seventh chord is a stack of three m3s. The symbol states
    no shape root, so the Kernel writes the stack on the symbol's root."""
    result = interpret_symbol("F#o7", "C")
    assert result.failure is None
    assert result.interpretation.shape_root is None
    assert result.interpretation.function_status == "symmetric_no_shape_root"
    assert result.interpretation.normalizer_result["name"] == "Fi:m3³"
