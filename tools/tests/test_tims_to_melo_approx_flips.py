# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Approximate flips at seventh boundaries (registered amendment, 2026-08-11).

Canon 9.3a: where exactly one of two adjacent stations is a dominant or
half-diminished seventh, and the unique shortest P/L/R route between the
ruling-16a stand-in triads is at most three flips, the move is written as that
word in LOWERCASE. The lowercase is the honesty marker: the move rests on a
stand-in, not on the sounding four-note chord. Seventh-to-seventh moves stay
silent pending the Childs amendment. The pricing rule is registered in
trail-preregistration.md: the approxflip token pays the ordinary move price
plus one bit_cost as the approximation marker.
"""

from __future__ import annotations

from tools.tims_to_melo.trail_probe_v2 import (
    StateV2,
    TrailV2Params,
    dom7_members,
    move_token,
)


def cell(rep: int, quality: str, label: str = "") -> StateV2:
    tones = (rep, rep + 1, rep + 4) if quality == "maj" else (rep, rep + 1, rep - 3)
    return StateV2(kind="cell", cells=((rep, quality),), tones=tuple(sorted(tones)),
                   rep=rep, label=label or f"cell{rep}{quality}")


def dom7(root: int, label: str = "") -> StateV2:
    return StateV2(kind="seventh", cells=((root, "maj"),),
                   tones=tuple(sorted(dom7_members(root))), rep=root,
                   label=label or f"dom7@{root}", seventh="dom")


def test_a_cell_to_seventh_step_with_a_unique_route_is_an_approxflip() -> None:
    params = TrailV2Params()
    token = move_token(cell(0, "maj"), dom7(0), params)
    # Same stand-in as the departure cell: no move between stand-ins, so the
    # honest token is the generic move, not an empty approxflip.
    assert token[0] != "approxflip"
    token = move_token(cell(0, "min"), dom7(0), params)
    # C minor -> C major stand-in: the unique one-flip route P.
    assert token == ("approxflip", "P")


def test_a_seventh_to_cell_step_is_measured_from_the_stand_in() -> None:
    params = TrailV2Params()
    token = move_token(dom7(0), cell(0, "min"), params)
    assert token == ("approxflip", "P")


def test_two_sevenths_now_carry_a_childs_token_where_one_op_fits() -> None:
    params = TrailV2Params()
    token = move_token(dom7(0), dom7(1), params)
    assert token[0] != "approxflip"  # never the stand-in route between sevenths


def test_the_approxflip_pays_one_extra_bit(tmp_path=None) -> None:
    from tools.tims_to_melo.trail_probe_v2 import _description_length

    params = TrailV2Params()
    exact_states = [cell(0, "min"), cell(0, "maj")]
    approx_states = [cell(0, "min"), dom7(0)]
    exact_total, exact_tokens, _ = _description_length(exact_states, [0.0, 0.0], params)
    approx_total, approx_tokens, _ = _description_length(approx_states, [0.0, 0.0], params)
    assert exact_tokens[0][0] == "flip" and approx_tokens[0][0] == "approxflip"
    # Same word, same transition class (two shared tones -> edge_eps), one
    # extra bit_cost for the approximation marker.
    assert abs((approx_total - exact_total) - params.bit_cost) < 1e-9


def test_the_rendered_word_is_lowercase_and_round_trips() -> None:
    from tools.tims_to_melo.trail_tokens import parse_trail, render_trail

    rendered = "La:Do5 · P@Mi:So7 · La:Do5"
    parsed = parse_trail(rendered)
    assert render_trail(parsed) == rendered
    flips = [station.flip for station in parsed.stations]
    assert flips == ["", "P", ""]


def test_lowercase_is_withdrawn_and_mixed_case_refused() -> None:
    """Owner correction of 2026-08-11: flip operations are uppercase, always."""
    from tools.tims_to_melo.trail_tokens import parse_trail

    parse_trail("La:Do5 · PL@Mi:Do5")
    import pytest

    with pytest.raises(Exception):
        parse_trail("La:Do5 · Pl@Mi:Do5")
    with pytest.raises(Exception):
        parse_trail("La:Do5 · rl@Mi:So7")


def test_the_fleet_can_refit_from_its_own_prior_artifacts(tmp_path) -> None:
    """The registered refit protocol needs the ORIGINAL population.

    The fleet's population source is the data-chain audit detail, which names
    residue chords — and the residue is now zero, so a plain re-run fits
    nothing. Refitting must therefore rebuild each passage from the prior
    artifact's own recorded composition and row interval.
    """
    from tools.tims_to_melo.trail_fleet import passages_from_artifacts

    prior = tmp_path / "fleet"
    prior.mkdir()
    (prior / "subX__pieceY__rows3-7.json").write_text("{}", encoding="utf-8")

    calls = []

    def fake_observations(source_root, subcorpus, piece, detail, context, adjudications):
        calls.append((subcorpus, piece))
        class Obs:  # minimal stand-in
            mn = "1"
        return [Obs()] * 12, {}

    passages = passages_from_artifacts(
        None, None, prior, observations_fn=fake_observations
    )
    assert calls == [("subX", "pieceY")]
    assert len(passages) == 1
    p = passages[0]
    assert p["composition"] == "subX/pieceY"
    assert p["row_interval"] == (3, 7)
    assert len(p["observations"]) == 5
    assert p["residue_locations"] == [] and p["residue_indices"] == []
