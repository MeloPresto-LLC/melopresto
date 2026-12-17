# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for the residue-fleet runner (owner rulings 17b/18b).

The fleet enumerates the workable residue chords from the data-chain-audit
detail file (excluding the owner-excused Schulhoff suite), builds passages
as the residue chords' spans plus four context chords each side merged when
they touch, fits probe v2 trails, and emits NAMING CANDIDATES only (no
adjudication records): a station-frame name where the trail assigns a cell,
pair, or seventh station, and the rule-17 documented-unknown ?@notelist form
where it assigns a corridor (stack segment) or point-set station.
"""

import pytest

from tools.tims_to_melo.trail_probe import Observation
from tools.tims_to_melo.trail_probe_v2 import StateV2
from tools.tims_to_melo.trail_fleet import (
    merge_context_intervals,
    naming_candidate,
    residue_locations,
    trail_type_name,
)


# --------------------------------------------------------------------------
# Residue enumeration
# --------------------------------------------------------------------------


def _detail(rows: list) -> dict:
    return {"schema_version": "melo-data-chain-audit-detail/v1", "rows": rows}


def _row(subcorpus: str, piece: str, mn: int, onset: str = "0") -> dict:
    return {
        "token_id": f"dcml:{subcorpus}:{piece}:published:row:{mn}",
        "source_location": (
            f"{subcorpus}/harmonies/{piece}.harmonies.tsv:mc={mn};mn={mn};onset={onset}"
        ),
        "failure_class": "tonal_event_unresolved",
    }


def test_residue_locations_group_by_piece_and_exclude_schulhoff() -> None:
    detail = _detail(
        [
            _row("medtner_tales", "op26n03", 48),
            _row("medtner_tales", "op26n03", 52),
            _row("ravel_piano", "Ravel_-_Jeux_dEau", 68),
            _row("schulhoff_suite_dansante_en_jazz", "suite_dansante_en_jazz_3_waltz", 10),
        ]
    )
    grouped = residue_locations(detail)
    assert ("medtner_tales", "op26n03") in grouped
    assert len(grouped[("medtner_tales", "op26n03")]) == 2
    assert ("ravel_piano", "Ravel_-_Jeux_dEau") in grouped
    assert not any(sub == "schulhoff_suite_dansante_en_jazz" for sub, _ in grouped)


def test_merge_context_intervals_merges_touching_spans() -> None:
    # Residue chords at row indices 10 and 17 with 4 context rows each side:
    # [6, 14] and [13, 21] overlap, so they merge; 40 stands alone.
    merged = merge_context_intervals([10, 17, 40], context=4, count=100)
    assert merged == [(6, 21), (36, 44)]


def test_merge_context_intervals_merges_adjacent_spans_and_clips_edges() -> None:
    # [0, 6] from index 2 and [7, 15] from index 11 touch end-to-start, so
    # they merge; the low edge clips at 0 and the high edge clips at count-1.
    merged = merge_context_intervals([2, 11, 97], context=4, count=98)
    assert merged == [(0, 15), (93, 97)]


# --------------------------------------------------------------------------
# Naming candidates: station-frame names vs the documented-unknown ?@ form
# --------------------------------------------------------------------------


def _obs(members: tuple, bass: int, label: str = "x") -> Observation:
    return Observation(members=members, bass=bass, label=label)


def test_cell_station_yields_a_station_frame_name() -> None:
    state = StateV2(
        kind="cell", cells=((0, "maj"),), tones=(0, 1, 4), rep=0, label="maj:0"
    )
    candidate = naming_candidate(state, _obs((0, 1, 4), bass=0))
    assert candidate["form"] == "station_frame"
    # The 35-class naming table is Re-centered: nGen 0 renders as Re.
    assert candidate["name"] == "Re:Do5"


def test_pointset_station_yields_the_documented_unknown_form() -> None:
    # A non-tertian vertical: the candidate is the rule-17 ?@ spelling built
    # from the chord's own members, bass first.
    state = StateV2(
        kind="pointset", cells=(), tones=(0, 5, 6), rep=5, label="?@x",
        operator_silent=True,
    )
    candidate = naming_candidate(state, _obs((0, 5, 6), bass=0))
    assert candidate["form"] == "documented_unknown"
    # Bass first (nGen 0 = Re in the Re-centered 35-class table).
    assert candidate["name"].startswith("?@Re")


def test_corridor_station_yields_the_documented_unknown_form() -> None:
    # An m3-stack corridor transit: candidates stay ?@ per the ruling (the
    # trail may transit a corridor, but the chord's NAME candidate is the
    # documented-unknown form, owner rules later).
    tones = (-3, 0, 3, 6)
    state = StateV2(
        kind="segment", cells=(), tones=tones, rep=6, label="SEG",
        operator_silent=True,
    )
    candidate = naming_candidate(state, _obs(tones, bass=-3))
    assert candidate["form"] == "documented_unknown"
    assert candidate["name"].startswith("?@")


def test_off_field_members_yield_an_honest_refusal_not_a_name() -> None:
    # nGen +20 lies beyond the 35-class field Fu..Tw, so the ?@ spelling
    # cannot be written; the candidate must say so rather than invent one.
    state = StateV2(
        kind="pointset", cells=(), tones=(0, 6, 20), rep=6, label="?@x",
        operator_silent=True,
    )
    candidate = naming_candidate(state, _obs((0, 6, 20), bass=0))
    assert candidate["form"] == "refusal"
    assert "field" in candidate["reason"]


# --------------------------------------------------------------------------
# The cutoff between APPLICABLE and INAPPLICABLE anchors
# --------------------------------------------------------------------------


def _rows(applicable: list, inapplicable: list) -> list:
    return [
        {"verdict": "APPLICABLE", "cusp_per_chord": value} for value in applicable
    ] + [
        {"verdict": "INAPPLICABLE", "cusp_per_chord": value} for value in inapplicable
    ]


def test_cutoff_is_the_gap_midpoint_under_perfect_separation() -> None:
    from tools.tims_to_melo.trail_fleet import separation_cutoff

    result = separation_cutoff(_rows([0.4, 0.3], [0.1, 0.0]))
    assert result["separated"] is True
    assert abs(result["cutoff"] - 0.2) < 1e-9


def test_cutoff_does_not_degenerate_under_class_imbalance() -> None:
    """With many APPLICABLE anchors and few INAPPLICABLE ones, a raw
    error-count cutoff collapses to the bottom of the scale and calls
    everything applicable. The criterion is balanced accuracy (the mean of
    the per-class accuracies), which must reject that degenerate answer."""
    from tools.tims_to_melo.trail_fleet import separation_cutoff

    applicable = [0.5, 0.4, 0.3, -0.2, -0.3, -0.4, -0.5, -0.6, -0.7]
    inapplicable = [0.0, -0.1]
    result = separation_cutoff(_rows(applicable, inapplicable))
    assert result["separated"] is False
    # Balanced accuracy: cutoff just above 0.0 scores (3/9 + 2/2)/2 = 0.667,
    # beating the degenerate bottom cutoff's (9/9 + 0/2)/2 = 0.5.
    assert result["cutoff"] > 0.0
    # Reported values are rounded to six decimal places.
    assert abs(result["balanced_accuracy"] - (3 / 9 + 1) / 2) < 1e-6


# --------------------------------------------------------------------------
# Trail-type names (plain-English forms of the v0.1 taxonomy)
# --------------------------------------------------------------------------


def test_trail_type_names_are_the_owner_facing_phrases() -> None:
    assert trail_type_name("a") == "closed circuit in window"
    assert trail_type_name("b") == "closed circuit with excursion"
    assert trail_type_name("c") == "drift"
    assert trail_type_name("open") == "open"
    with pytest.raises(KeyError):
        trail_type_name("z")
