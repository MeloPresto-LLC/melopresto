# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: the arpeggiation admission.

An arpeggio states a harmony across time rather than at an instant, so
requiring every member of a labelled chord to sound inside the annotator's
span mistakes the notation for the music: the annotator marks where the
harmony begins, while the composer spells it out one note at a time.

Where a chord's labelled span lies inside a single continuous arpeggiation
figure -- one unbroken run of single notes in the same voice, with no
intervening rest and no chordal attack -- a member sounding anywhere within
that figure counts as sounding, with its own staff spelling. Results are
marked admitted by arpeggiation at medium confidence, exactly as the alignment
admission of owner decision 2a of 2026-08-05 marks its results.

The figure boundary is the fence that stops this becoming a general licence to
reach arbitrarily far. A rest ends the run; a chordal attack ends the run; a
member on the far side of either is not admitted, and the tests below hold that
fence explicitly.

Fixture: Medtner, Skazka Op. 26 No. 3, m. 48, first onset, with the engraved
score surface of 2026-08-07 applied -- the label's three-member core, the root
C-flat with its major third E-flat and minor seventh B-double-flat. The left
hand plays one unbroken descending run of six eighth notes, G, D-sharp, A,
D-sharp, A, B. Its final B is the root, sounding a quarterbeat and a half after
the chord's own span ends: outside the one-quarterbeat alignment window, inside
the arpeggiation figure.
"""

from __future__ import annotations

from fractions import Fraction

from tools.tims_to_melo.arpeggiation_admission import (
    ADMITTED_BY_ARPEGGIATION,
    EVERY_MEMBER_IN_SPAN,
    NOT_ESTABLISHED,
    SURVIVES_UNDER_ALIGNMENT_ADMISSION,
    arpeggiation_admitted_row,
    arpeggiation_figures,
    surface_warrant,
)


def row(**overrides: str) -> dict[str, str]:
    """The Op. 26 No. 3 m. 48 first-onset row, engraved surface applied."""
    base = {
        "globalkey": "f",
        "localkey": "III",
        "label": "V7(b96b5)/bVI",
        "numeral": "V",
        "form": "",
        "figbass": "7",
        "changes": "b96b5",
        "relativeroot": "bVI",
        "chord_tones": "-3, 1, -5",
        "root": "-3",
        "bass_note": "-3",
        "quarterbeats": "141",
        "duration_qb": "1.0",
    }
    return base | overrides


def note(
    tpc: str, quarterbeats: str, duration_qb: str, midi: str, staff: str, voice: str
) -> dict[str, str]:
    return {
        "tpc": tpc,
        "quarterbeats": quarterbeats,
        "duration_qb": duration_qb,
        "midi": midi,
        "staff": staff,
        "voice": voice,
    }


#: The left hand's unbroken descending arpeggiation figure, one note per eighth.
LEFT_HAND = [
    note("1", "141", "0.5", "67", "2", "1"),
    note("9", "283/2", "0.5", "63", "2", "1"),
    note("3", "142", "0.5", "57", "2", "1"),
    note("9", "285/2", "0.5", "51", "2", "1"),
    note("3", "143", "0.5", "45", "2", "1"),
    note("5", "287/2", "0.5", "35", "2", "1"),
]

#: The right hand, likewise single notes, in its own voice.
RIGHT_HAND = [
    note("0", "141", "0.5", "84", "1", "1"),
    note("3", "283/2", "0.5", "81", "1", "1"),
    note("7", "142", "0.5", "85", "1", "1"),
    note("3", "285/2", "0.5", "81", "1", "1"),
    note("0", "143", "0.5", "84", "1", "1"),
    note("3", "287/2", "0.5", "81", "1", "1"),
]

MEASURE = LEFT_HAND + RIGHT_HAND

#: The root C-flat in the row's own native frame; the staff writes it as B.
ROOT_NATIVE = -3
ROOT_AS_ENGRAVED = 9


# --------------------------------------------------------------------------
# The figure detector
# --------------------------------------------------------------------------


def test_an_unbroken_run_of_single_notes_is_one_figure() -> None:
    figures = arpeggiation_figures(LEFT_HAND)
    assert len(figures) == 1
    start, end, notes = figures[0]
    assert (start, end) == (141, 144)
    assert len(notes) == 6


def test_a_rest_splits_the_run_into_two_figures() -> None:
    broken = [n for n in LEFT_HAND if n["quarterbeats"] != "143"]
    spans = [(start, end) for start, end, _ in arpeggiation_figures(broken)]
    assert sorted(spans) == [(141, 143), (Fraction(287, 2), 144)]


def test_a_chordal_attack_splits_the_run_and_belongs_to_neither_side() -> None:
    with_chord = LEFT_HAND + [note("4", "143", "0.5", "40", "2", "1")]
    spans = sorted((start, end) for start, end, _ in arpeggiation_figures(with_chord))
    # The doubled onset at quarterbeat 143 is in no figure at all.
    assert spans == [(141, 143), (Fraction(287, 2), 144)]


# --------------------------------------------------------------------------
# The admission
# --------------------------------------------------------------------------


def test_the_root_lies_outside_the_one_quarterbeat_alignment_window() -> None:
    """The premise: this is why the alignment admission cannot reach the root."""
    from tools.tims_to_melo.alignment_repair import alignment_admitted_row

    corrected, reason = alignment_admitted_row(row(), MEASURE)
    assert corrected is None
    assert reason == "member_pitch_class_absent"


def test_a_member_inside_the_figure_is_admitted_with_its_staff_spelling() -> None:
    corrected, marker = arpeggiation_admitted_row(row(), MEASURE)
    assert corrected is not None
    assert marker["admitted"] == 1
    assert corrected["_melo_published_chord_tones"] == "-3, 1, -5"
    # The root is admitted as the B the left hand actually engraves, and the
    # third and seventh, which sound inside the span, are respelled to the
    # D-sharp and A the staff writes for them.
    assert corrected["chord_tones"] == "9,13,7"
    assert corrected["root"] == str(ROOT_AS_ENGRAVED)


def test_a_member_beyond_an_intervening_rest_is_refused() -> None:
    """A rest ends the figure, so the root on its far side is out of reach."""
    broken = [n for n in MEASURE if n["quarterbeats"] != "143"]
    corrected, reason = arpeggiation_admitted_row(row(), broken)
    assert corrected is None
    assert reason == "member_pitch_class_absent"


def test_a_member_beyond_a_chordal_attack_is_refused() -> None:
    """A chordal attack ends the figure: an arpeggio is single notes.

    The right hand is left out so the left hand's broken run is the only figure
    on trial; a second note attacking with its A at quarterbeat 143 ends the
    run before the root arrives.
    """
    with_chord = LEFT_HAND + [note("4", "143", "0.5", "40", "2", "1")]
    corrected, reason = arpeggiation_admitted_row(row(), with_chord)
    assert corrected is None
    assert reason == "member_pitch_class_absent"


def test_the_rule_abstains_when_every_member_already_sounds() -> None:
    """Nothing to admit means the ordinary path owns the chord."""
    with_root_in_span = MEASURE + [note("5", "141", "0.5", "36", "2", "2")]
    corrected, reason = arpeggiation_admitted_row(row(), with_root_in_span)
    assert corrected is None
    assert reason == "no_member_admitted_by_arpeggiation"


def test_two_spellings_inside_the_figure_establish_neither() -> None:
    ambiguous = [n for n in MEASURE if not (n["staff"] == "2" and n["quarterbeats"] == "143")]
    ambiguous = ambiguous + [note("-7", "143", "0.5", "45", "2", "1")]
    corrected, reason = arpeggiation_admitted_row(row(), ambiguous)
    assert corrected is None
    assert reason == "ambiguous_staff_spelling"


def test_a_span_inside_no_figure_at_all_is_refused() -> None:
    corrected, reason = arpeggiation_admitted_row(row(), [])
    assert corrected is None
    assert reason == "no_arpeggiation_figure"


def test_the_figure_must_contain_the_whole_span() -> None:
    """A run that stops inside the labelled span does not state its harmony."""
    truncated = [
        note("1", "141", "0.25", "67", "2", "1"),
        note("5", "287/2", "0.5", "35", "2", "1"),
    ]
    corrected, reason = arpeggiation_admitted_row(row(), truncated)
    assert corrected is None
    assert reason == "no_arpeggiation_figure"


# --------------------------------------------------------------------------
# The warrant an adopted score surface rests on
# --------------------------------------------------------------------------


def test_the_first_onset_surface_is_warranted_only_by_arpeggiation() -> None:
    assert surface_warrant(row(), MEASURE) == ADMITTED_BY_ARPEGGIATION


def test_the_second_onset_surface_is_warranted_by_the_alignment_window() -> None:
    """The sibling chord a quarterbeat later needs no new rule; it already names."""
    later = row(quarterbeats="142")
    assert surface_warrant(later, MEASURE) == SURVIVES_UNDER_ALIGNMENT_ADMISSION


def test_a_surface_whose_members_all_sound_in_span_needs_no_admission() -> None:
    with_root_in_span = MEASURE + [note("5", "141", "0.5", "36", "2", "2")]
    assert surface_warrant(row(), with_root_in_span) == EVERY_MEMBER_IN_SPAN


def test_a_member_the_figure_never_reaches_is_not_established() -> None:
    broken = [n for n in MEASURE if n["quarterbeats"] != "143"]
    assert surface_warrant(row(), broken) == NOT_ESTABLISHED
