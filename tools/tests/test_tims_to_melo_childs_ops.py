# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The Childs 1998 seventh-to-seventh operations (canon 9.3b, 2026-08-11).

Childs, "Moving Beyond Neo-Riemannian Triads" (JMT 42/2, 1998, DOI
10.2307/843872), p. 185: an S transform holds two pitches while the other two
move by half step in similar motion; a C transform moves them in contrary
motion; the first subscript is the interval class of the held pair, the
parenthetical the interval class of the moving pair. His Figure 5 (p. 186)
tabulates all nine from F7, and this file pins that table verbatim.

Also pinned here: the owner correction of 2026-08-11 — every flip-slot
operation renders in UPPERCASE; the seventh-shaped station name is itself the
stand-in signal, so the earlier lowercase marker is withdrawn.
"""

from __future__ import annotations

from tools.tims_to_melo.trail_probe_v2 import (
    StateV2,
    TrailV2Params,
    childs_label,
    dom7_members,
    half_dim7_members,
    move_token,
)

# Fifths positions whose pitch classes are F7 = F, A, C, E-flat.
# In fifths (Re=0 convention is irrelevant here; only relations matter):
# F=-3, A=1, C=-2, Eb=-5  ->  pcs 5, 9, 0, 3.


def seventh(root_fifths: int, quality: str) -> StateV2:
    members = dom7_members(root_fifths) if quality == "dom" else half_dim7_members(root_fifths)
    cell = (root_fifths, "maj") if quality == "dom" else (root_fifths - 3, "min")
    return StateV2(kind="seventh", cells=(cell,), tones=tuple(sorted(members)),
                   rep=root_fifths, label=f"{quality}@{root_fifths}", seventh=quality[:4] if quality=="dom" else "hdim")


def test_the_figure_5_table_verbatim() -> None:
    """Every row of Childs's Figure 5, from F7, by pitch-class arithmetic."""
    from tools.tims_to_melo.trail_probe_v2 import childs_label_pcs

    F7 = frozenset({5, 9, 0, 3})
    rows = [
        (frozenset({5, 8, 11, 3}), "S23"),   # F half-diminished
        (frozenset({6, 9, 0, 4}), "S32"),    # F-sharp half-diminished
        (frozenset({0, 3, 6, 10}), "S34"),   # C half-diminished
        (frozenset({11, 2, 5, 9}), "S43"),   # B half-diminished
        (frozenset({2, 5, 8, 0}), "S56"),    # D half-diminished
        (frozenset({3, 6, 9, 1}), "S65"),    # D-sharp half-diminished
        (frozenset({2, 6, 9, 0}), "C32"),    # D7
        (frozenset({8, 0, 3, 6}), "C34"),    # A-flat 7
        (frozenset({11, 3, 6, 9}), "C65"),   # B7
    ]
    for target, expected in rows:
        assert childs_label_pcs(F7, target) == expected, (sorted(target), expected)


def test_the_operations_are_species_symmetric_and_involutions_hold() -> None:
    from tools.tims_to_melo.trail_probe_v2 import childs_label_pcs

    F7 = frozenset({5, 9, 0, 3})
    Fhd = frozenset({5, 8, 11, 3})
    # S transforms are involutions: the same label reads back.
    assert childs_label_pcs(Fhd, F7) == "S23"
    # C3(2) and C3(4) are each other's inverses.
    D7 = frozenset({2, 6, 9, 0})
    assert childs_label_pcs(F7, D7) == "C32"
    assert childs_label_pcs(D7, F7) == "C34"


def test_no_operation_or_a_wide_move_stays_silent() -> None:
    from tools.tims_to_melo.trail_probe_v2 import childs_label_pcs

    F7 = frozenset({5, 9, 0, 3})
    G7 = frozenset({7, 11, 2, 5})   # a whole step away: not a two-semitone move
    assert childs_label_pcs(F7, G7) is None


def test_move_token_emits_childs_between_two_sevenths() -> None:
    params = TrailV2Params()
    # F7 in fifths: root F at -3 (dom7 root); D7 root at -1... use fifths that
    # map to the right pcs: dom7 root r has pcs {7r, 7r+4, 7r+1(->fifth)...}
    # Simpler: F at fifths -3 -> pc 7*-3%12=3? We only need relative pcs, so
    # choose roots whose pc difference matches: D is 9 semitones above F.
    a = seventh(-3, "dom")
    # 9 semitones = 9*7 fifths mod 12 -> fifths offset 3 (since 7*3=21%12=9).
    b = seventh(0, "dom")
    token = move_token(a, b, params)
    assert token[0] == "childs" and token[1] in {"C32", "C34"}


def test_the_d5_spelling_is_refused_and_m5_is_accepted() -> None:
    """The third-to-seventh interval of a dominant seventh is m5, not d5."""
    import pytest
    from tools.tims_to_melo.trail_tokens import TrailTokenError, parse_trail, render_trail

    for text in ("Re:So7 · F.M5m5@Ti7", "Mi:So7 · T.m5M5@Ti:So7"):
        assert render_trail(parse_trail(text)) == text
    for text in ("Re:So7 · F.M5d5@Ti7", "Re:So7 · F.d5M5@Ti7", "Mi:So7 · T.d5M5@Ti:So7"):
        with pytest.raises(TrailTokenError):
            parse_trail(text)


def test_rendering_is_uppercase_everywhere_and_round_trips() -> None:
    from tools.tims_to_melo.trail_tokens import parse_trail, render_trail

    for text in ("La:Do5 · RL@Mi:So7 · La:Do5", "Mi:So7 · T.m3m7@Ti:So7"):
        assert render_trail(parse_trail(text)) == text
    import pytest
    from tools.tims_to_melo.trail_tokens import TrailTokenError

    with pytest.raises(TrailTokenError):
        parse_trail("La:Do5 · rl@Mi:So7")   # the lowercase marker is withdrawn
    with pytest.raises(TrailTokenError):
        parse_trail("Mi:So7 · C32@Ti:So7")  # the digit spelling is withdrawn
    with pytest.raises(TrailTokenError):
        parse_trail("Mi:So7 · C.m3m7@Ti:So7")  # S/C letters withdrawn for F/T


def test_the_token_spelling_uses_kernel_interval_names(tmp_path=None) -> None:
    """Owner rulings of 2026-08-11: letter, dot, held pair, moving pair.

    The dot is load-bearing — a chord name never contains one, so a C-token
    cannot be misread as a chord. The interval names are the kernel's own:
    the traditional perfect fifth is M5 in JiMS, and there is no P5.
    """
    from tools.tims_to_melo.trail_tokens import CHILDS_TOKEN_SPELLING

    assert CHILDS_TOKEN_SPELLING == {
        "S23": "F.m7m3", "S32": "F.m3m7", "S34": "F.m3M3", "S43": "F.M3m3",
        "S56": "F.M5m5", "S65": "F.m5M5",
        "C32": "T.m3m7", "C34": "T.m3M3", "C65": "T.m5M5",
    }
