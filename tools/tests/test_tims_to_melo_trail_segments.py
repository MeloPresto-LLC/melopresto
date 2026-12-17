# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for tonal-bookend segmentation (owner refinement of 2026-08-06).

The owner's requirement: pieces highly explained by the neo-Riemannian
journey reading usually START — and sometimes END — with fully tonal
sections. Such pieces must NOT be notated entirely in trail notation. The
tonal bookends get ordinary functional notation measured from one home
center, trail notation is confined to the interior, and explicit seam
markers record each switch. This matches the literature's double-syntax
finding (narrate the frame functionally and the interior
transformationally, switching at reported seams).

Pre-registered synthetic oracles (from the task order):

- a synthetic piece built as tonal-intro + planing-interior + tonal-outro
  must emit THREE segments with TWO seams and functional bookends;
- the synthetic all-diatonic loop must emit ONE functional segment and no
  trail;
- the synthetic pure planing chain must emit one trail segment and no
  bookends.
"""

from tools.tims_to_melo.trail_probe import Observation, major_triad, minor_triad
from tools.tims_to_melo.trail_cusp import center_state
from tools.tims_to_melo.trail_tokens import station_name
from tools.tims_to_melo.trail_segments import (
    SEAM_THRESHOLD_DEFAULT,
    segment_passage,
    windowed_cusp_profile,
)


def _cell_obs(root: int, quality: str) -> Observation:
    tones = major_triad(root) if quality == "maj" else minor_triad(root)
    return Observation(
        members=tuple(sorted(tones)), bass=root, label=f"{quality}{root}"
    )


def _diatonic_loop(repeats: int = 3) -> list:
    """I-IV-V ... I in fifths (0, -1, +1): tonic-orbiting by design."""
    chords = []
    for _ in range(repeats):
        chords.extend(
            [_cell_obs(0, "maj"), _cell_obs(-1, "maj"), _cell_obs(1, "maj")]
        )
    chords.append(_cell_obs(0, "maj"))
    return chords


def _planing_chain(length: int = 12, step: int = 2, start: int = -11) -> list:
    """Major triads marching by a constant fifths step: a journey by design.

    The chain starts at -11 so every station tone stays inside the 35-class
    note field Fu..Tw (nGen -17..+17) and the canonical token grammar can
    serialize it; a chain from 0 would march off the field by row nine and
    the renderer would refuse (honestly, but that is not this oracle)."""
    return [_cell_obs(start + step * i, "maj") for i in range(length)]


def _bookend_piece() -> list:
    """Tonal intro, planing interior, tonal outro — the owner's pattern."""
    return _diatonic_loop() + _planing_chain() + _diatonic_loop()


HOME_LABEL = station_name(center_state((0, "maj")))


# --------------------------------------------------------------------------
# The three pre-registered synthetic oracles
# --------------------------------------------------------------------------


def test_bookend_piece_emits_three_segments_with_two_seams() -> None:
    result = segment_passage(_bookend_piece())
    kinds = [segment["kind"] for segment in result["segments"]]
    assert kinds == ["tonal_bookend", "trail_interior", "tonal_bookend"], (
        f"tonal intro + planing interior + tonal outro must give exactly "
        f"bookend/trail/bookend, got {kinds}"
    )
    assert len(result["seams"]) == 2
    roles = [segment["role"] for segment in result["segments"]]
    assert roles == ["opening", "interior", "closing"]


def test_all_diatonic_loop_is_one_functional_segment_and_no_trail() -> None:
    result = segment_passage(_diatonic_loop())
    assert len(result["segments"]) == 1
    only = result["segments"][0]
    assert only["kind"] == "tonal_bookend"
    assert only["role"] == "whole"
    assert result["seams"] == []
    assert "[trail]" not in result["segmented_token_string"]


def test_pure_planing_chain_is_one_trail_segment_and_no_bookends() -> None:
    result = segment_passage(_planing_chain())
    assert len(result["segments"]) == 1
    only = result["segments"][0]
    assert only["kind"] == "trail_interior"
    assert only["role"] == "whole"
    assert result["seams"] == []
    assert only["trail_tokens"], "the interior must carry canonical trail tokens"


# --------------------------------------------------------------------------
# Bookend content: functional names from one home center, no journey claims
# --------------------------------------------------------------------------


def test_bookends_are_functional_names_from_the_home_center() -> None:
    result = segment_passage(_bookend_piece())
    opening, interior, closing = result["segments"]
    for bookend in (opening, closing):
        assert bookend["home_center"] == [0, "maj"], (
            "both tonal bookends of the synthetic piece orbit the same "
            f"tonic, got {bookend['home_center']}"
        )
        assert bookend["home_center_label"] == HOME_LABEL
        # Ordinary chord names only: no flip operators, no journey claims.
        assert all("@" not in name for name in bookend["chord_names"])
        assert bookend["trail_tokens"] is None
    assert interior["trail_tokens"]


def test_seams_record_crossing_location_and_frame_handoff() -> None:
    result = segment_passage(_bookend_piece())
    departure, homecoming = result["seams"]
    assert departure["direction"] == "departure"
    assert homecoming["direction"] == "return"
    # The synthetic intro is rows 0-9 and the outro rows 22-31; the seams
    # must fall inside the transition zones, not inside the pure sections.
    assert 1 <= departure["row_index"] <= 10
    assert 22 <= homecoming["row_index"] <= 31
    assert departure["home_center_label"] == HOME_LABEL
    assert homecoming["home_center_label"] == HOME_LABEL
    # The seam marker text appears in the segmented token string.
    assert result["segmented_token_string"].count("[seam") == 2


def test_bookend_candidates_follow_the_fleet_naming_policy() -> None:
    """A residue chord inside a tonal bookend takes a functional name only
    when its static-frame station is a cell, pair, or seventh; a corridor
    stack or point-set station keeps the rule-17 documented-unknown ?@ name
    exactly as in the fleet — segmentation must not silently promote a
    station the fleet deliberately refused to claim a map role for."""
    from tools.tims_to_melo.trail_segments import segmented_naming_candidates

    observations = _diatonic_loop()
    # Replace one interior chord with a non-tertian vertical (a point-set).
    observations[4] = Observation(members=(0, 5, 6), bass=0, label="ps")
    result = segment_passage(observations)
    assert result["pattern"] == "all_functional"
    candidates = segmented_naming_candidates(
        observations, result, [3, 4], ["loc-cell", "loc-pointset"]
    )
    cell_candidate, pointset_candidate = candidates
    assert cell_candidate["form"] == "functional_frame"
    assert "@" not in cell_candidate["name"]
    assert cell_candidate["home_center_label"] == HOME_LABEL
    assert pointset_candidate["form"] == "documented_unknown"
    assert pointset_candidate["name"].startswith("?@")
    assert pointset_candidate["segment_kind"] == "tonal_bookend"


# --------------------------------------------------------------------------
# The windowed profile
# --------------------------------------------------------------------------


def test_windowed_profile_covers_every_row_with_half_overlap() -> None:
    observations = _bookend_piece()  # 32 chords
    profile = windowed_cusp_profile(observations)
    assert profile[0]["row_interval"] == [0, 9]
    assert profile[1]["row_interval"] == [5, 14]
    # The tail window is clamped so the last row is always covered.
    assert profile[-1]["row_interval"][1] == len(observations) - 1
    covered = set()
    for window in profile:
        start, end = window["row_interval"]
        assert end - start + 1 == 10
        covered.update(range(start, end + 1))
        assert "cusp_per_chord" in window
    assert covered == set(range(len(observations)))


def test_short_passage_yields_a_single_full_window() -> None:
    observations = _diatonic_loop()  # 10 chords
    profile = windowed_cusp_profile(observations)
    assert len(profile) == 1
    assert profile[0]["row_interval"] == [0, len(observations) - 1]


# --------------------------------------------------------------------------
# The threshold: calibrated default, overridable
# --------------------------------------------------------------------------


def test_default_threshold_is_the_calibrated_cutoff() -> None:
    assert SEAM_THRESHOLD_DEFAULT == 0.0083


def test_threshold_override_reaches_the_segmentation_decision() -> None:
    # With an absurdly high threshold every window is frame-side, so even
    # the planing chain collapses to one functional segment.
    high = segment_passage(_planing_chain(), threshold=10.0)
    assert [segment["kind"] for segment in high["segments"]] == ["tonal_bookend"]
    # With an absurdly low threshold every window is journey-side, so even
    # the diatonic loop becomes one trail segment.
    low = segment_passage(_diatonic_loop(), threshold=-10.0)
    assert [segment["kind"] for segment in low["segments"]] == ["trail_interior"]


# --------------------------------------------------------------------------
# Ruling 21a with rider: chord-exact seams (owner refinement of 2026-08-06)
# --------------------------------------------------------------------------
#
# The owner's rider, in substance: measure-exact seams are about to be
# published by naming all chords near them, so seams must be exact to the
# chord. A per-chord refinement pass walks the bracket between the last
# frame-side window and the first journey-side window and places the seam at
# the split minimizing [bookend up to the split] plus [trail from the
# split]; ties resolve toward the bookend so no chord is claimed for the
# journey without positive evidence.


def _timed_bookend_piece() -> list:
    """The bookend piece with measure numbers and onsets on every chord,
    two chords per measure, so seam markers can be checked for exact row,
    measure, AND onset. True transition chords: row 10 (first planing
    chord) and row 22 (first chord of the returning diatonic loop)."""
    chords = _bookend_piece()
    timed = []
    for index, obs in enumerate(chords):
        timed.append(
            type(obs)(
                members=obs.members,
                bass=obs.bass,
                label=obs.label,
                mn=str(1 + index // 2),
                onset="0" if index % 2 == 0 else "1/2",
            )
        )
    return timed


def test_chord_exact_seams_land_on_the_true_transition_chords() -> None:
    """The stride-resolved run put the synthetic seams at rows 5 and 25
    (anomaly A2 of the tonal-bookends report); the true boundaries are rows
    10 and 22. The refinement pass must land on them exactly — not one
    chord early, not one chord late."""
    result = segment_passage(_bookend_piece())
    departure, homecoming = result["seams"]
    assert departure["row_index"] == 10, (
        f"the first planing chord is row 10; the departure seam landed at "
        f"row {departure['row_index']}"
    )
    assert homecoming["row_index"] == 22, (
        f"the first returning diatonic chord is row 22; the return seam "
        f"landed at row {homecoming['row_index']}"
    )
    opening, interior, closing = result["segments"]
    assert opening["row_interval"] == [0, 9]
    assert interior["row_interval"] == [10, 21]
    assert closing["row_interval"] == [22, 31]


def test_seam_markers_record_exact_row_measure_and_onset() -> None:
    result = segment_passage(_timed_bookend_piece())
    departure, homecoming = result["seams"]
    # Row 10 is the first chord of measure 6 (two chords per measure).
    assert departure["row_index"] == 10
    assert departure["mn"] == "6"
    assert departure["onset"] == "0"
    # Row 22 is the first chord of measure 12.
    assert homecoming["row_index"] == 22
    assert homecoming["mn"] == "12"
    assert homecoming["onset"] == "0"
    # The seam text carries the onset alongside row and measure.
    assert "onset 0" in result["segmented_token_string"]


def test_seam_refinement_evidence_is_recorded() -> None:
    """Each refined seam must record where the stride-resolved rule had put
    it, whether refinement moved it, the bracket walked, and the
    per-candidate costs — the artifact is the evidence."""
    result = segment_passage(_bookend_piece())
    for seam in result["seams"]:
        assert "stride_resolved_row_index" in seam
        assert "moved" in seam
        refinement = seam["refinement"]
        lo, hi = refinement["bracket"]
        assert lo <= seam["row_index"] <= hi
        costs = refinement["candidates"]
        assert len(costs) == hi - lo + 1
        chosen = [c for c in costs if c["row_index"] == seam["row_index"]]
        assert chosen and chosen[0]["total_cost"] == min(
            c["total_cost"] for c in costs
        )
    departure, homecoming = result["seams"]
    assert departure["stride_resolved_row_index"] == 5
    assert departure["moved"] is True
    assert homecoming["stride_resolved_row_index"] == 25
    assert homecoming["moved"] is True


def test_split_ties_resolve_toward_the_bookend() -> None:
    """No chord is claimed for the journey without positive evidence: on a
    cost tie the departure seam moves later (the bookend keeps the chord)
    and the return seam moves earlier (the bookend claims the chord)."""
    from tools.tims_to_melo.trail_segments import choose_split

    tied = [
        {"row_index": 7, "total_cost": 5.0},
        {"row_index": 8, "total_cost": 5.0},
        {"row_index": 9, "total_cost": 6.0},
    ]
    assert choose_split(tied, "departure") == 8
    assert choose_split(tied, "return") == 7
    # A strictly cheaper split always wins regardless of direction.
    cheap = tied + [{"row_index": 6, "total_cost": 4.0}]
    assert choose_split(cheap, "departure") == 6
    assert choose_split(cheap, "return") == 6


# --------------------------------------------------------------------------
# Ruling 20a: anchor glosses (notated key beside the data-driven anchor)
# --------------------------------------------------------------------------


def test_spell_key_claim_reads_corpus_key_labels() -> None:
    from tools.tims_to_melo.trail_segments import spell_key_claim

    assert spell_key_claim("e") == "E minor"
    assert spell_key_claim("E") == "E major"
    assert spell_key_claim("Eb") == "E-flat major"
    assert spell_key_claim("f#") == "F-sharp minor"


def test_home_center_gloss_names_the_notated_key() -> None:
    """Wherever a bookend's home center is emitted, the notated key from
    the corpus labels is glossed beside it; the data-driven anchor itself
    is unchanged."""
    result = segment_passage(_diatonic_loop(), globalkey="e")
    only = result["segments"][0]
    assert only["home_center_label"] == HOME_LABEL  # the anchor: unchanged
    assert only["notated_key"] == "E minor"
    header = f"[home {HOME_LABEL} — notated key: E minor]"
    assert header in result["segmented_token_string"]


def test_seam_markers_carry_the_notated_key_gloss() -> None:
    result = segment_passage(_bookend_piece(), globalkey="e")
    for seam in result["seams"]:
        assert seam["notated_key"] == "E minor"
    assert "— notated key: E minor]" in result["segmented_token_string"]


def test_without_key_labels_no_gloss_is_invented() -> None:
    """Synthetic passages carry no corpus key labels; the gloss must not
    fabricate one."""
    result = segment_passage(_diatonic_loop())
    only = result["segments"][0]
    assert only["notated_key"] is None
    assert "notated key" not in result["segmented_token_string"]
