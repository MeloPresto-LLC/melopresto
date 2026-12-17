# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: the `?@notelist` silence gate (owner ruling, 2026-08-05).

The `?` in `?@notelist` asserts only "no function attributed, despite
looking" — a documented unknown — not "experts assert nonfunctional".
Documented expert silence after a diligent, recorded search therefore
satisfies the gate: a `literature_silence` adjudication (identifier-first,
citing the checked-and-silent source) gates `documented_nonfunctional`
adoption exactly as a `published_literature` entry does.
"""

from __future__ import annotations

from tools.check_tims_to_melo_data import validate_adjudication_entry


def entry(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "adjudication_id": "adj:test-silence",
        "source_kind": "literature_silence",
        "identifier": {"urn": "URN:NBN:no-nb_digibok_2014082208016"},
        "locus": {"pages": "whole work checked"},
        "claim": "Verified silent on the piece after a diligent search.",
        "status": "recorded",
        "attach": {"source_location": "x/harmonies/y.harmonies.tsv:mc=1;mn=1;onset=0"},
    }
    return base | overrides


def test_literature_silence_is_a_valid_source_kind() -> None:
    errors: list[str] = []
    validate_adjudication_entry(entry(), "s1", errors)
    assert errors == []


def test_silence_gate_feeds_literature_locations() -> None:
    from tools.tims_to_melo.naming_pipeline import gating_literature_source_kinds

    assert "published_literature" in gating_literature_source_kinds()
    assert "literature_silence" in gating_literature_source_kinds()
