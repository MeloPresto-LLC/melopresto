# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for the chord disposition pipeline.

Owner instruction of 2026-08-07: build the disposition tool so that the
naming rules fire in the correct and proper order, each gathering the
evidence it needs and storing what it learns for later rules to use. The
order is the deliverable, so the order itself is under test here, alongside
the note-class comparison, each stage's own behaviour, and the round trip of
a judgement request through an answer file.
"""

from __future__ import annotations

import json

import pytest

from tools.tims_to_melo import dispose


# --------------------------------------------------------------------------
# Test helpers
# --------------------------------------------------------------------------


def make_evidence(**overrides) -> dict:
    """A blank evidence record with the fields a test wants overridden."""
    evidence = dispose.new_evidence(
        chord_id="test:chord:1",
        source_location="test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0",
        label="V7",
    )
    for key, value in overrides.items():
        evidence[key] = value
    return evidence


def naming_context(**overrides) -> dispose.DispositionContext:
    """A context whose seams are stubs unless the test replaces them."""
    defaults = {
        "adjudications_by_location": {},
        "artefact_mentions_by_location": {},
        "judgement_answers": {},
        "namer": lambda evidence, route: None,
        "nonfunctional_namer": lambda evidence: "?@" + "".join(
            dispose.note_class_name(value)
            for value in evidence["surface"]["members_ngen"]
        ),
    }
    defaults.update(overrides)
    return dispose.DispositionContext(**defaults)


def literature_record(location: str, kind: str = "published_literature") -> dict:
    return {
        "adjudication_id": "adj:test:literature",
        "source_kind": kind,
        "status": "recorded",
        "claim": "The analyst declines to assign a function here.",
        "identifier": {"isbn": "9780000000000"},
        "attach": {"source_location": location},
    }


# --------------------------------------------------------------------------
# The stage order is the deliverable
# --------------------------------------------------------------------------


def test_pipeline_stage_order_is_explicit_and_fixed() -> None:
    assert [stage.name for stage in dispose.PIPELINE] == [
        "gather_staff_facts",
        "compare_expansion_to_staff",
        "detect_unencoded_evidence",
        "apply_surface_repairs",
        "attempt_functional_naming",
        "attempt_documented_unknown_name",
        "emit_honest_disposition",
    ]


def test_every_stage_cites_the_ruling_that_justifies_it() -> None:
    for stage in dispose.PIPELINE:
        assert stage.ruling.strip(), f"{stage.name} cites no ruling"
        assert stage.run is not None


# --------------------------------------------------------------------------
# The note-class comparison, implemented once and used by every later stage
# --------------------------------------------------------------------------


def test_chromatic_semitone_neighbours_are_exactly_seven_fifths_away() -> None:
    # A note class is a position on the stack of fifths and has exactly two
    # chromatic-semitone neighbours, seven positions away on each side.
    assert dispose.chromatic_semitone_neighbours(0) == (-7, 7)
    assert dispose.chromatic_semitone_neighbours(6) == (-1, 13)


def test_same_pitch_class_is_a_multiple_of_twelve_fifths() -> None:
    assert dispose.same_pitch_class(-5, -17) is True   # D-flat and E-triple-flat
    assert dispose.same_pitch_class(-5, 7) is True     # D-flat and C-sharp
    assert dispose.same_pitch_class(-5, -4) is False


def test_note_class_comparison_is_not_a_pitch_class_comparison() -> None:
    """The regression lock on the wrong refusals of 2026-08-06.

    The member at nGen 6 has chromatic-semitone neighbours at -1 and 13. The
    class at nGen 1 is a pitch-class semitone from the member as well, but it
    is a diatonic-semitone neighbour, five fifths away, not a chromatic one.
    Measured over pitch classes the span looks ambiguous, because two of its
    classes sound a semitone from the member; measured over note classes the
    substitution is unique.
    """
    resolved, status = dispose.note_class_counterpart(
        6, in_span={-1, 1}, beside_span={-1, 1}
    )
    assert status == dispose.NEIGHBOUR_SUBSTITUTION
    assert resolved == -1


def test_note_class_comparison_reports_a_genuine_neighbour_ambiguity() -> None:
    resolved, status = dispose.note_class_counterpart(
        6, in_span={-1, 13}, beside_span={-1, 13}
    )
    assert status == dispose.NEIGHBOUR_AMBIGUOUS
    assert resolved is None


def test_the_neighbour_substitution_reads_the_annotated_span_only() -> None:
    """The two staff-derived repairs may not be combined on one member.

    The alignment admission admits a member's OWN class, or the unique
    respelling of its own pitch class, from just beside the annotated span; the
    chromatic-semitone neighbour substitution replaces a member's class with a
    different class sounding IN the span. Applying both to one member would
    invent a note that neither rule authorises.
    """
    resolved, status = dispose.note_class_counterpart(
        4, in_span={0}, beside_span={0, -3}
    )
    assert status == dispose.NO_COUNTERPART
    assert resolved is None


def test_note_class_counterpart_follows_the_established_repair_precedence() -> None:
    # Its own class sounds in the span: keep the member's own spelling.
    assert dispose.note_class_counterpart(4, {4}, {4}) == (4, dispose.SOUNDS_EXACTLY)
    # Its pitch class sounds under exactly one other spelling: respell.
    assert dispose.note_class_counterpart(4, {-8}, {-8}) == (
        -8,
        dispose.SOUNDS_ENHARMONICALLY,
    )
    # Its own class sounds only just beside the span: admit it.
    assert dispose.note_class_counterpart(4, set(), {4}) == (
        4,
        dispose.SOUNDS_BESIDE_SPAN,
    )
    # Nothing stands for it anywhere.
    assert dispose.note_class_counterpart(4, {0}, {0}) == (None, dispose.NO_COUNTERPART)


# --------------------------------------------------------------------------
# Stage 1 — gather the staff facts
# --------------------------------------------------------------------------


def test_a_silent_span_yields_no_determinate_vertical() -> None:
    evidence = make_evidence()
    evidence["staff"].update(
        {"in_span_ngen": [], "beside_span_ngen": [], "expansion_ngen": [0, 4, 1]}
    )
    outcome = dispose.stage_gather_staff_facts(evidence, naming_context())
    assert outcome.evidence["staff"]["determinate_vertical"] is False
    assert any(
        blocked["condition"] == dispose.SURFACE_UNDETERMINED
        for blocked in outcome.evidence["blocking_conditions"]
    )


def test_a_sounding_span_yields_a_determinate_vertical() -> None:
    evidence = make_evidence()
    evidence["staff"].update(
        {"in_span_ngen": [0, 4, 1], "beside_span_ngen": [0, 4, 1], "expansion_ngen": [0, 4, 1]}
    )
    outcome = dispose.stage_gather_staff_facts(evidence, naming_context())
    assert outcome.evidence["staff"]["determinate_vertical"] is True
    assert outcome.evidence["blocking_conditions"] == []


# --------------------------------------------------------------------------
# Stage 2 — compare the label's expansion against the staff facts
# --------------------------------------------------------------------------


def test_a_uniformly_displaced_expansion_is_reported_as_corrupt() -> None:
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [0, 2, 4],
            "beside_span_ngen": [0, 2, 4],
            "expansion_ngen": [-7, -5, -3],
            "determinate_vertical": True,
        }
    )
    outcome = dispose.stage_compare_expansion_to_staff(evidence, naming_context())
    comparison = outcome.evidence["expansion_comparison"]
    assert comparison["expansion_is_corrupt"] is True
    assert comparison["uniform_displacement_fifths"] == -7
    assert [member["status"] for member in comparison["members"]] == [
        dispose.NEIGHBOUR_SUBSTITUTION
    ] * 3


def test_an_agreeing_expansion_is_not_reported_as_corrupt() -> None:
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-3, 1, 4],
            "determinate_vertical": True,
        }
    )
    outcome = dispose.stage_compare_expansion_to_staff(evidence, naming_context())
    assert outcome.evidence["expansion_comparison"]["expansion_is_corrupt"] is False
    assert outcome.evidence["expansion_comparison"]["uniform_displacement_fifths"] == 0


# --------------------------------------------------------------------------
# Stage 3 — evidence gathered but never encoded
# --------------------------------------------------------------------------


def test_unencoded_evidence_is_raised_as_a_finding_not_a_silence() -> None:
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    context = naming_context(
        artefact_mentions_by_location={
            location: (
                {
                    "artefact": "~/Developer/MeloPresto/Temp/engraving/notes.md",
                    "line": 12,
                    "excerpt": "m. 1 read by eye at 1200 dots per inch.",
                },
            )
        }
    )
    evidence = make_evidence()
    outcome = dispose.stage_detect_unencoded_evidence(evidence, context)
    assert outcome.evidence["unencoded_evidence"]["finding"] == (
        dispose.EVIDENCE_GATHERED_BUT_UNENCODED
    )
    assert any(
        blocked["condition"] == dispose.EVIDENCE_GATHERED_BUT_UNENCODED
        for blocked in outcome.evidence["blocking_conditions"]
    )
    assert outcome.requests, "an unencoded artefact must raise a judgement request"


def test_encoded_evidence_raises_no_unencoded_finding() -> None:
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    context = naming_context(
        adjudications_by_location={location: (literature_record(location),)},
        artefact_mentions_by_location={
            location: ({"artefact": "notes.md", "line": 1, "excerpt": "m. 1"},)
        },
    )
    outcome = dispose.stage_detect_unencoded_evidence(make_evidence(), context)
    assert outcome.evidence["unencoded_evidence"]["finding"] is None
    assert outcome.requests == ()


def test_no_artefact_at_all_is_evidence_never_gathered() -> None:
    outcome = dispose.stage_detect_unencoded_evidence(make_evidence(), naming_context())
    assert outcome.evidence["unencoded_evidence"]["finding"] == (
        dispose.EVIDENCE_NEVER_GATHERED
    )


# --------------------------------------------------------------------------
# Stage 4 — the surface repairs, in their established precedence
# --------------------------------------------------------------------------


def test_an_adopted_score_surface_outranks_every_staff_derived_repair() -> None:
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    adopted = {
        "adjudication_id": "adj:test:surface",
        "source_kind": "corpus_note_table",
        "status": "adopted",
        "claim": "The note table sounds these classes.",
        "identifier": {"urn": "urn:melopresto:test"},
        "adopts": {"kind": "score_surface", "members_relative": [0, 2, 4], "bass_relative": 0},
        "attach": {"source_location": location},
    }
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-10, -6, -3],
            "mode_tonic_ngen": 0,
            "determinate_vertical": True,
        }
    )
    context = naming_context(adjudications_by_location={location: (adopted,)})
    evidence = dispose.stage_compare_expansion_to_staff(evidence, context).evidence
    outcome = dispose.stage_apply_surface_repairs(evidence, context)
    surface = outcome.evidence["surface"]
    assert surface["established"] is True
    assert surface["authority"] == dispose.ADOPTED_SCORE_SURFACE
    assert surface["members_ngen"] == [0, 2, 4]


def test_a_staff_rebuild_records_which_authority_supplied_each_member() -> None:
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-10, 1, 4],
            "published_bass_ngen": -10,
            "mode_tonic_ngen": 0,
            "determinate_vertical": True,
        }
    )
    context = naming_context()
    evidence = dispose.stage_compare_expansion_to_staff(evidence, context).evidence
    outcome = dispose.stage_apply_surface_repairs(evidence, context)
    surface = outcome.evidence["surface"]
    assert surface["established"] is True
    assert surface["members_ngen"] == [-3, 1, 4]
    assert [member["authority"] for member in surface["member_authorities"]] == [
        dispose.STAFF_NEIGHBOUR_SUBSTITUTION,
        dispose.STAFF_EXACT,
        dispose.ALIGNMENT_ADMISSION,
    ]
    # The bass travels with its member, so the note list can be headed by it.
    assert surface["bass_ngen"] == -3


def test_an_unestablished_surface_blocks_with_a_named_condition() -> None:
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [0],
            "beside_span_ngen": [0],
            "expansion_ngen": [-10, 1, 4],
            "mode_tonic_ngen": 0,
            "determinate_vertical": True,
        }
    )
    context = naming_context()
    evidence = dispose.stage_compare_expansion_to_staff(evidence, context).evidence
    outcome = dispose.stage_apply_surface_repairs(evidence, context)
    assert outcome.evidence["surface"]["established"] is False
    assert any(
        blocked["condition"] == dispose.SURFACE_UNDETERMINED
        for blocked in outcome.evidence["blocking_conditions"]
    )


def test_two_spellings_of_one_sounding_note_collapse_to_one_member() -> None:
    """The pitch-preserving duplicate collapse.

    A label can expand to two members that are the same pitch spelled two
    ways — here the classes at nGen 3 and nGen -9, which lie twelve fifths
    apart and are therefore one pitch class respelled. The staff writes that
    pitch once and spells it once, so both members resolve to the one class
    the staff writes. A surface is a set of note classes and cannot hold that
    class twice; because both members arrived by a pitch-preserving repair,
    nothing is dropped and the surface is the set of distinct classes.
    """
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-10, -9, -5],
            "beside_span_ngen": [-10, -9, -5],
            "expansion_ngen": [-10, -9, 3],
            "published_bass_ngen": -10,
            "mode_tonic_ngen": 0,
            "determinate_vertical": True,
        }
    )
    context = naming_context()
    evidence = dispose.stage_compare_expansion_to_staff(evidence, context).evidence
    outcome = dispose.stage_apply_surface_repairs(evidence, context)
    surface = outcome.evidence["surface"]
    assert surface["established"] is True
    assert surface["members_ngen"] == [-10, -9]
    assert surface["bass_ngen"] == -10
    # Both labelled members stay on the record, each with the authority that
    # resolved it, so the surface says plainly that two of them are one note.
    assert [entry["published_ngen"] for entry in surface["member_authorities"]] == [
        -10,
        -9,
        3,
    ]
    assert [entry["adopted_ngen"] for entry in surface["member_authorities"]] == [
        -10,
        -9,
        -9,
    ]
    assert any(
        finding["finding"] == "pitch_preserving_duplicate_collapsed"
        for finding in outcome.evidence["findings"]
    )


def test_a_duplicate_made_by_a_neighbour_substitution_is_refused() -> None:
    """The lock that keeps the collapse from merging two different pitches.

    Here the member at nGen -12 has no counterpart of its own in the span and
    is repaired to its chromatic-semitone neighbour at nGen -5, which the
    member at nGen -5 already occupies exactly. That repair changes pitch, so
    collapsing the two would assert that the score sounds a note it does not.
    The surface stays unestablished and the condition is named.
    """
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-10, -5],
            "beside_span_ngen": [-10, -5],
            "expansion_ngen": [-12, -10, -5],
            "mode_tonic_ngen": 0,
            "determinate_vertical": True,
        }
    )
    context = naming_context()
    evidence = dispose.stage_compare_expansion_to_staff(evidence, context).evidence
    outcome = dispose.stage_apply_surface_repairs(evidence, context)
    assert outcome.evidence["surface"]["established"] is False
    assert outcome.evidence["surface"]["reason"] == "duplicate_after_repair"
    assert any(
        blocked["condition"] == dispose.SURFACE_UNDETERMINED
        for blocked in outcome.evidence["blocking_conditions"]
    )


# --------------------------------------------------------------------------
# Stages 5 and 6 — a functional name always outranks the documented unknown
# --------------------------------------------------------------------------


def named_functionally(name: str = "Di:m3³"):
    def namer(evidence, route):
        if route == dispose.ROUTE_AS_WRITTEN:
            return {"name": name, "route": route}
        return None

    return namer


def test_the_functional_routes_are_tried_in_their_ruling_order() -> None:
    tried: list[str] = []

    def namer(evidence, route):
        tried.append(route)
        return None

    evidence = make_evidence()
    evidence["surface"] = {
        "established": True,
        "members_ngen": [-3, 1, 4],
        "bass_ngen": -3,
        "authority": dispose.STAFF_EXACT,
        "member_authorities": [],
        "reason": None,
    }
    dispose.stage_attempt_functional_naming(evidence, naming_context(namer=namer))
    assert tried == [
        dispose.ROUTE_AS_WRITTEN,
        dispose.ROUTE_ADJUDICATED_FRAME_SHIFT,
        dispose.ROUTE_RECENTRED_TONICIZATION,
        dispose.ROUTE_RENOTATED_READING,
        dispose.ROUTE_EXTENDED_FIELD,
    ]


def test_a_chord_that_names_functionally_never_receives_a_documented_unknown_name() -> None:
    """Rule 17 is a last resort and never competes with an available name."""
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-3, 1, 4],
            "published_bass_ngen": -3,
            "mode_tonic_ngen": 0,
        }
    )
    context = naming_context(
        namer=named_functionally(),
        # Both rule-17 gates are wide open: recorded testimony at the location.
        adjudications_by_location={location: (literature_record(location),)},
    )
    disposed = dispose.dispose_chord(evidence, context)
    assert disposed["disposition"]["outcome"] == "named"
    assert disposed["disposition"]["kind"] == dispose.FUNCTIONAL_NAME
    assert disposed["disposition"]["name"] == "Di:m3³"
    assert "attempt_documented_unknown_name" not in disposed["stages_run"]


def test_the_documented_unknown_name_needs_recorded_evidence_of_the_looking() -> None:
    evidence = make_evidence()
    evidence["surface"] = {
        "established": True,
        "members_ngen": [-3, 1, 4],
        "bass_ngen": -3,
        "authority": dispose.STAFF_EXACT,
        "member_authorities": [],
        "reason": None,
    }
    outcome = dispose.stage_attempt_documented_unknown_name(evidence, naming_context())
    assert outcome.disposition is None
    assert any(
        blocked["condition"] == dispose.NO_FUNCTIONAL_NAME_AND_NO_RECORDED_SEARCH
        for blocked in outcome.evidence["blocking_conditions"]
    )


def test_recorded_silence_gates_the_documented_unknown_name_as_testimony_does() -> None:
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    evidence = make_evidence()
    evidence["surface"] = {
        "established": True,
        "members_ngen": [-3, 1, 4],
        "bass_ngen": -3,
        "authority": dispose.STAFF_EXACT,
        "member_authorities": [],
        "reason": None,
    }
    context = naming_context(
        adjudications_by_location={
            location: (literature_record(location, "literature_silence"),)
        }
    )
    outcome = dispose.stage_attempt_documented_unknown_name(evidence, context)
    assert outcome.disposition is not None
    assert outcome.disposition["kind"] == dispose.DOCUMENTED_UNKNOWN_NAME
    assert outcome.disposition["name"].startswith("?@")


def test_an_off_field_member_blocks_the_documented_unknown_name() -> None:
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    evidence = make_evidence()
    evidence["surface"] = {
        "established": True,
        "members_ngen": [-3, 1, 19],
        "bass_ngen": -3,
        "authority": dispose.STAFF_EXACT,
        "member_authorities": [],
        "reason": None,
    }
    context = naming_context(
        adjudications_by_location={location: (literature_record(location),)}
    )
    outcome = dispose.stage_attempt_documented_unknown_name(evidence, context)
    assert outcome.disposition is None
    assert any(
        blocked["condition"] == dispose.OFF_FIELD_MEMBER
        for blocked in outcome.evidence["blocking_conditions"]
    )


def test_an_unknown_bass_blocks_the_documented_unknown_name() -> None:
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    evidence = make_evidence()
    evidence["surface"] = {
        "established": True,
        "members_ngen": [-3, 1, 4],
        "bass_ngen": None,
        "authority": dispose.STAFF_EXACT,
        "member_authorities": [],
        "reason": None,
    }
    context = naming_context(
        adjudications_by_location={location: (literature_record(location),)}
    )
    outcome = dispose.stage_attempt_documented_unknown_name(evidence, context)
    assert outcome.disposition is None
    assert any(
        blocked["condition"] == dispose.UNKNOWN_BASS
        for blocked in outcome.evidence["blocking_conditions"]
    )


# --------------------------------------------------------------------------
# The order itself, end to end
# --------------------------------------------------------------------------


def test_the_staff_comparison_still_runs_before_any_naming() -> None:
    """The order holds even though an unestablished surface no longer blocks.

    Stage 2 exists so a corrupt expansion is caught before it can poison what
    follows. That ordering is unchanged. What changed on 2026-08-08 is what an
    unestablished surface means: see the test below.
    """
    order: list[str] = []

    def namer(evidence, route):
        order.append("naming")
        return {"name": "Do5", "route": route}

    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [0],
            "beside_span_ngen": [0],
            "expansion_ngen": [-10, 1, 4],
            "mode_tonic_ngen": 0,
        }
    )
    disposed = dispose.dispose_chord(evidence, naming_context(namer=namer))
    stages = disposed["stages_run"]
    assert stages.index("compare_expansion_to_staff") < stages.index(
        "attempt_functional_naming"
    )


def test_an_unestablished_surface_is_recorded_but_does_not_block_naming() -> None:
    """The label is itself a statement about notes; the staff corroborates it.

    The tool used to refuse to name anything whose members the staff could not
    corroborate. The converter has never required that: it names 234,172 chords
    — 82.3% of all tokens — straight from the published expansion. Measurement
    settled which is right. Over a 3,000-chord sample, treating the staff as the
    establishing witness rather than the corroborating one would have changed
    1.67% of those surfaces, four in five of which would have stopped naming,
    and the changes were wrong where they were checked: Monteverdi 5-04a m. 74
    turns a major triad minor, Wagner's Meistersinger m. 97 destroys a dominant
    seventh.

    So an unestablished surface is still recorded, and it still governs the
    staff-derived repairs, but it does not stop the chord being named from what
    the label states.
    """
    evidence = make_evidence()
    evidence["staff"].update(
        {"in_span_ngen": [], "beside_span_ngen": [], "expansion_ngen": [0, 4]}
    )
    disposed = dispose.dispose_chord(evidence, naming_context(namer=named_functionally()))
    assert disposed["surface"]["established"] is False
    assert disposed["disposition"]["outcome"] == "named"


def test_every_stage_finding_persists_on_the_record_for_later_stages() -> None:
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-3, 1, 4],
            "published_bass_ngen": -3,
            "mode_tonic_ngen": 0,
        }
    )
    disposed = dispose.dispose_chord(evidence, naming_context())
    assert disposed["staff"]["determinate_vertical"] is True
    assert disposed["expansion_comparison"]["members"]
    assert disposed["unencoded_evidence"]["finding"] is not None
    assert disposed["surface"]["established"] is True
    assert disposed["naming"]["attempts"]
    # The whole record round-trips as JSON, so a run is auditable.
    assert json.loads(json.dumps(disposed))["chord_id"] == "test:chord:1"


def test_the_final_disposition_always_names_a_failing_condition() -> None:
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-3, 1, 4],
            "published_bass_ngen": -3,
            "mode_tonic_ngen": 0,
        }
    )
    disposed = dispose.dispose_chord(evidence, naming_context())
    assert disposed["disposition"]["outcome"] == "refused"
    assert disposed["disposition"]["failing_condition"] in dispose.FAILING_CONDITIONS
    assert disposed["disposition"]["detail"], "a refusal must never be bare"


def test_a_recorded_park_at_a_location_changes_nothing() -> None:
    """Owner ruling of 2026-08-08: the tool applies the rule-set, nothing more.

    A chord was parked when the rule-set did not yet reach it. That is a fact
    about when the rules grew, not a property of the chord, so a park record
    sitting at a location must make no difference to what the tool decides or
    to what it reports. The history is kept beside the tool, in the reports and
    the progress ledger, not inside it.
    """
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    park = {
        "adjudication_id": "adj:test:park",
        "source_kind": "owner_decision",
        "status": "recorded",
        "claim": "This chord is parked, not refused: a design decision is pending.",
        "identifier": {"ledger_event_id": "test"},
        "attach": {"source_location": location},
    }
    staff = {
        "in_span_ngen": [-3, 1, 4],
        "beside_span_ngen": [-3, 1, 4],
        "expansion_ngen": [-3, 1, 4],
        "published_bass_ngen": -3,
        "mode_tonic_ngen": 0,
    }

    def disposed_with(records):
        evidence = make_evidence()
        evidence["staff"].update(staff)
        context = naming_context(
            adjudications_by_location=records, namer=named_functionally("Do5")
        )
        return dispose.dispose_chord(evidence, context)["disposition"]

    parked = disposed_with({location: (park,)})
    unparked = disposed_with({})
    assert parked["outcome"] == "named"
    assert parked["name"] == "Do5"
    assert parked == unparked, "a park must not change the disposition"
    assert "park" not in json.dumps(parked).lower()


def test_a_parked_chord_that_cannot_be_named_still_names_its_failing_condition() -> None:
    """The park is not the reason. The rules that could not reach it are."""
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    park = {
        "adjudication_id": "adj:test:park",
        "source_kind": "owner_decision",
        "status": "recorded",
        "claim": "This chord is parked, not refused: a design decision is pending.",
        "identifier": {"ledger_event_id": "test"},
        "attach": {"source_location": location},
    }
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-3, 1, 4],
            "published_bass_ngen": -3,
            "mode_tonic_ngen": 0,
        }
    )
    context = naming_context(adjudications_by_location={location: (park,)})
    disposition = dispose.dispose_chord(evidence, context)["disposition"]
    assert disposition["outcome"] != "named"
    assert disposition["failing_condition"] in dispose.FAILING_CONDITIONS
    assert "park" not in json.dumps(disposition).lower()


# --------------------------------------------------------------------------
# The artificial-intelligence seam: judgement requests
# --------------------------------------------------------------------------


def test_a_judgement_request_names_question_evidence_artefact_and_implications() -> None:
    request = dispose.judgement_request(
        evidence=make_evidence(),
        stage="detect_unencoded_evidence",
        question_kind=dispose.QUESTION_PASSAGE_SPEAKS_TO_CHORD,
        question="Does the engraving note at line 12 speak to this chord?",
        artefact={"path": "/tmp/notes.md", "line": 12},
        implications={
            "yes": "the reading gates rule 17 as recorded testimony",
            "no": "the chord falls to no functional name and no recorded search",
        },
    )
    assert request["request_id"].startswith("jr:")
    assert request["question"]
    assert request["artefact"]["path"] == "/tmp/notes.md"
    assert set(request["implications"]) == {"yes", "no"}
    assert request["evidence_so_far"]["source_location"]


def test_a_judgement_request_identifier_is_stable_across_runs() -> None:
    kwargs = dict(
        evidence=make_evidence(),
        stage="detect_unencoded_evidence",
        question_kind=dispose.QUESTION_PASSAGE_SPEAKS_TO_CHORD,
        question="Does the engraving note at line 12 speak to this chord?",
        artefact={"path": "/tmp/notes.md", "line": 12},
        implications={"yes": "gates rule 17", "no": "does not gate"},
    )
    assert dispose.judgement_request(**kwargs)["request_id"] == (
        dispose.judgement_request(**kwargs)["request_id"]
    )


def test_an_unanswered_request_halts_the_chord_with_the_request_attached() -> None:
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    context = naming_context(
        artefact_mentions_by_location={
            location: ({"artefact": "notes.md", "line": 3, "excerpt": "m. 1 engraved"},)
        }
    )
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-3, 1, 4],
            "published_bass_ngen": -3,
            "mode_tonic_ngen": 0,
        }
    )
    disposed = dispose.dispose_chord(evidence, context, on_judgement=dispose.HALT)
    assert disposed["disposition"]["outcome"] == "halted"
    assert disposed["judgement_requests"], "the request must travel with the chord"
    assert "apply_surface_repairs" not in disposed["stages_run"]


def test_a_supplied_answer_is_reused_and_stays_visible_to_later_stages() -> None:
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    mentions = ({"artefact": "notes.md", "line": 3, "excerpt": "m. 1 engraved"},)
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-3, 1, 4],
            "published_bass_ngen": -3,
            "mode_tonic_ngen": 0,
        }
    )
    halted = dispose.dispose_chord(
        evidence,
        naming_context(artefact_mentions_by_location={location: mentions}),
        on_judgement=dispose.HALT,
    )
    request_id = halted["judgement_requests"][0]["request_id"]
    answered = dispose.dispose_chord(
        evidence,
        naming_context(
            artefact_mentions_by_location={location: mentions},
            judgement_answers={
                request_id: {"answer": "no", "answered_by": "owner", "note": "unrelated"}
            },
            namer=named_functionally("Do5"),
        ),
        on_judgement=dispose.HALT,
    )
    assert answered["disposition"]["outcome"] == "named"
    assert answered["judgement_answers"][0]["request_id"] == request_id
    assert answered["judgement_answers"][0]["answer"] == "no"


def test_judgement_answers_round_trip_through_a_file(tmp_path) -> None:
    path = tmp_path / "answers.json"
    requests = [
        dispose.judgement_request(
            evidence=make_evidence(),
            stage="detect_unencoded_evidence",
            question_kind=dispose.QUESTION_PASSAGE_SPEAKS_TO_CHORD,
            question="Does it speak to this chord?",
            artefact={"path": "notes.md"},
            implications={"yes": "gates", "no": "does not gate"},
        )
    ]
    dispose.write_judgement_requests(path, requests)
    reloaded = dispose.load_judgement_answers(path)
    assert reloaded == {}, "an unanswered request file supplies no answers"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["answers"][requests[0]["request_id"]] = {"answer": "yes"}
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert dispose.load_judgement_answers(path)[requests[0]["request_id"]]["answer"] == (
        "yes"
    )


# --------------------------------------------------------------------------
# The records a disposition warrants
# --------------------------------------------------------------------------


def test_a_documented_unknown_name_warrants_two_adjudication_records() -> None:
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-10, 1, 4],
            "published_bass_ngen": -10,
            "mode_tonic_ngen": 0,
        }
    )
    context = naming_context(
        adjudications_by_location={location: (literature_record(location),)}
    )
    disposed = dispose.dispose_chord(evidence, context)
    warranted = disposed["disposition"]["warranted_records"]
    kinds = [record["adopts"]["kind"] for record in warranted]
    assert kinds == ["score_surface", "documented_nonfunctional"]


def test_warranted_records_validate_against_the_committed_schema() -> None:
    from tools.check_tims_to_melo_data import validate_adjudication_entry

    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": [-3, 1, 4],
            "beside_span_ngen": [-3, 1, 4],
            "expansion_ngen": [-10, 1, 4],
            "published_bass_ngen": -10,
            "mode_tonic_ngen": 0,
        }
    )
    context = naming_context(
        adjudications_by_location={location: (literature_record(location),)}
    )
    disposed = dispose.dispose_chord(evidence, context)
    errors: list[str] = []
    for index, record in enumerate(disposed["disposition"]["warranted_records"]):
        validate_adjudication_entry(record, f"warranted[{index}]", errors)
    assert errors == []


def test_a_dry_run_writes_no_records(tmp_path) -> None:
    adjudications = tmp_path / "adjudications.json"
    adjudications.write_text(json.dumps({"entries": []}), encoding="utf-8")
    before = adjudications.read_text(encoding="utf-8")
    dispose.emit_warranted_records(adjudications, [], dry_run=True)
    assert adjudications.read_text(encoding="utf-8") == before


def test_emit_mode_appends_the_records_a_disposition_warrants(tmp_path) -> None:
    adjudications = tmp_path / "adjudications.json"
    adjudications.write_text(json.dumps({"entries": []}), encoding="utf-8")
    record = {
        "adjudication_id": "adj:test:emitted",
        "source_kind": "corpus_note_table",
        "status": "adopted",
        "claim": "The note table sounds these classes.",
        "identifier": {"urn": "urn:melopresto:test"},
        "adopts": {"kind": "score_surface", "members_relative": [0, 2, 4]},
        "attach": {"source_location": "x:mc=1;mn=1;onset=0"},
    }
    dispose.emit_warranted_records(adjudications, [record], dry_run=False)
    entries = json.loads(adjudications.read_text(encoding="utf-8"))["entries"]
    assert [entry["adjudication_id"] for entry in entries] == ["adj:test:emitted"]


def test_emitting_leaves_the_records_already_in_the_file_untouched(tmp_path) -> None:
    """Appending eight records must not rewrite six thousand lines.

    The emitter used to write the whole file back with its keys sorted, which
    reordered the keys of every record already in it. Nothing about those
    records changed, but the difference a reader has to review did: adding
    eight records produced a thirteen-thousand-line difference in which the
    eight were invisible. Records already in the file must come out of the
    emitter exactly as they went in, character for character.
    """
    adjudications = tmp_path / "adjudications.json"
    standing = {
        "adjudication_id": "adj:test:standing",
        "source_kind": "published_literature",
        "status": "recorded",
        "claim": "An analyst declines to assign a function here.",
        "identifier": {"isbn": "9780000000000"},
        "attach": {"source_location": "x:mc=1;mn=1;onset=0"},
    }
    adjudications.write_text(
        json.dumps(
            {"schema_version": "melo-adjudications/v1", "entries": [standing]},
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    dispose.emit_warranted_records(
        adjudications,
        [
            {
                "adjudication_id": "adj:test:appended",
                "source_kind": "corpus_note_table",
                "status": "adopted",
                "claim": "The note table sounds these classes.",
                "identifier": {"urn": "urn:melopresto:test"},
                "adopts": {"kind": "score_surface", "members_relative": [0, 2, 4]},
                "attach": {"source_location": "x:mc=2;mn=2;onset=0"},
            }
        ],
        dry_run=False,
    )
    payload = json.loads(adjudications.read_text(encoding="utf-8"))
    assert list(payload) == ["schema_version", "entries"]
    assert list(payload["entries"][0]) == list(standing), "the record's keys were reordered"
    assert payload["entries"][0] == standing
    assert payload["entries"][1]["adjudication_id"] == "adj:test:appended"


# --------------------------------------------------------------------------
# The command-line interface
# --------------------------------------------------------------------------


def test_the_command_line_interface_reports_the_stage_order() -> None:
    assert dispose.main(["--explain-order"]) == 0


def test_the_command_line_interface_refuses_to_emit_without_an_output(tmp_path) -> None:
    with pytest.raises(SystemExit):
        dispose.main(["--emit"])


HARMONY_COLUMNS = (
    "mc mn quarterbeats quarterbeats_all_endings duration_qb mc_onset mn_onset "
    "timesig staff voice label alt_label globalkey localkey pedal chord special "
    "numeral form figbass changes relativeroot cadence phraseend chord_type "
    "globalkey_is_minor localkey_is_minor chord_tones added_tones root bass_note"
).split()

NOTE_COLUMNS = (
    "mc mn quarterbeats quarterbeats_all_endings duration_qb mc_onset mn_onset "
    "timesig staff voice duration gracenote nominal_duration scalar tied tpc "
    "midi name octave chord_id"
).split()


def write_tiny_corpus(root) -> None:
    """One work, one annotated chord, and the four notes that sound under it."""
    harmony = {
        "mc": "1", "mn": "1", "quarterbeats": "0", "quarterbeats_all_endings": "0",
        "duration_qb": "1.0", "mc_onset": "0", "mn_onset": "0", "timesig": "4/4",
        "staff": "1", "voice": "1", "label": "V7", "alt_label": "", "globalkey": "C",
        "localkey": "I", "pedal": "", "chord": "V7", "special": "", "numeral": "V",
        "form": "", "figbass": "7", "changes": "", "relativeroot": "", "cadence": "",
        "phraseend": "", "chord_type": "Mm7", "globalkey_is_minor": "False",
        "localkey_is_minor": "False", "chord_tones": "1,3,5,-1", "added_tones": "",
        "root": "1", "bass_note": "1",
    }
    harmonies = root / "TinySub" / "harmonies"
    notes = root / "TinySub" / "notes"
    harmonies.mkdir(parents=True)
    notes.mkdir(parents=True)
    (harmonies / "tiny.harmonies.tsv").write_text(
        "\t".join(HARMONY_COLUMNS)
        + "\n"
        + "\t".join(harmony[column] for column in HARMONY_COLUMNS)
        + "\n",
        encoding="utf-8",
    )
    rows = ["\t".join(NOTE_COLUMNS)]
    # The staff sounds exactly the four classes the label expands to.
    for tpc in (-1, 1, 3, 5):
        note = {column: "" for column in NOTE_COLUMNS}
        note.update(
            {
                "mc": "1", "mn": "1", "quarterbeats": "0",
                "quarterbeats_all_endings": "0", "duration_qb": "1.0",
                "mc_onset": "0", "mn_onset": "0", "timesig": "4/4", "staff": "1",
                "voice": "1", "duration": "1", "nominal_duration": "1", "scalar": "1",
                "tpc": str(tpc), "midi": "60", "octave": "4", "chord_id": "1",
            }
        )
        rows.append("\t".join(note[column] for column in NOTE_COLUMNS))
    (notes / "tiny.notes.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")


def write_chain_detail(path) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": "melo-data-chain-audit-detail/v1",
                "rows": [
                    {
                        "token_id": "dcml:TinySub:tiny:published:row:0",
                        "source_location": (
                            "TinySub/harmonies/tiny.harmonies.tsv:mc=1;mn=1;onset=0"
                        ),
                        "label": "V7",
                        "chain_verdict": "verified_exact",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def test_a_dry_run_over_a_corpus_disposes_every_chord_in_stage_order(tmp_path) -> None:
    source_root = tmp_path / "corpus"
    source_root.mkdir()
    write_tiny_corpus(source_root)
    chain_detail = tmp_path / "detail.json"
    write_chain_detail(chain_detail)
    records_out = tmp_path / "records.json"
    summary_out = tmp_path / "summary.json"

    assert (
        dispose.main(
            [
                "--source-root", str(source_root),
                "--chain-detail", str(chain_detail),
                "--records-out", str(records_out),
                "--summary", str(summary_out),
            ]
        )
        == 0
    )
    rows = json.loads(records_out.read_text(encoding="utf-8"))["rows"]
    assert len(rows) == 1
    record = rows[0]
    assert record["stages_run"][:4] == [
        "gather_staff_facts",
        "compare_expansion_to_staff",
        "detect_unencoded_evidence",
        "apply_surface_repairs",
    ]
    assert record["staff"]["in_span_ngen"] == [-3, -1, 1, 3]
    assert record["expansion_comparison"]["expansion_is_corrupt"] is False
    assert record["disposition"]["outcome"] == "named"
    assert record["disposition"]["kind"] == dispose.FUNCTIONAL_NAME
    summary = json.loads(summary_out.read_text(encoding="utf-8"))
    assert summary["chord_count"] == 1
    assert summary["outcomes"]["named"] == 1


def test_a_dry_run_leaves_the_adjudications_file_untouched(tmp_path) -> None:
    source_root = tmp_path / "corpus"
    source_root.mkdir()
    write_tiny_corpus(source_root)
    chain_detail = tmp_path / "detail.json"
    write_chain_detail(chain_detail)
    adjudications = tmp_path / "adjudications.json"
    adjudications.write_text(json.dumps({"entries": []}), encoding="utf-8")
    before = adjudications.read_text(encoding="utf-8")

    dispose.main(
        [
            "--source-root", str(source_root),
            "--chain-detail", str(chain_detail),
            "--adjudications", str(adjudications),
        ]
    )
    assert adjudications.read_text(encoding="utf-8") == before


def test_emit_mode_writes_the_records_the_dispositions_warrant(tmp_path) -> None:
    source_root = tmp_path / "corpus"
    source_root.mkdir()
    write_tiny_corpus(source_root)
    chain_detail = tmp_path / "detail.json"
    write_chain_detail(chain_detail)
    adjudications = tmp_path / "adjudications.json"
    adjudications.write_text(json.dumps({"entries": []}), encoding="utf-8")

    dispose.main(
        [
            "--source-root", str(source_root),
            "--chain-detail", str(chain_detail),
            "--adjudications", str(adjudications),
            "--emit",
        ]
    )
    entries = json.loads(adjudications.read_text(encoding="utf-8"))["entries"]
    assert [entry["adopts"]["kind"] for entry in entries] == ["score_surface"]


def test_the_artefact_scan_finds_a_report_that_names_piece_and_measure(tmp_path) -> None:
    report = tmp_path / "engraving.md"
    report.write_text(
        "The plate for tiny was read by eye.\n"
        "At tiny m. 1 the engraving shows a printed double flat.\n"
        "Nothing was found for another piece at m. 9.\n",
        encoding="utf-8",
    )
    location = "TinySub/harmonies/tiny.harmonies.tsv:mc=1;mn=1;onset=0"
    found = dispose.scan_artefacts_for_mentions(
        [tmp_path], {location: dispose._location_keys(location)}
    )
    assert location in found
    assert "double flat" in found[location][0]["excerpt"]


def test_the_artefact_scan_skips_machine_transcript_payloads(tmp_path) -> None:
    """A judgement request should send a reader to prose, not to a JSON blob."""
    report = tmp_path / "transcript.md"
    report.write_text(
        '{"role":"user","content":"tiny m. 1 was searched"}\n'
        "tiny m. 1 is discussed here in prose.\n",
        encoding="utf-8",
    )
    location = "TinySub/harmonies/tiny.harmonies.tsv:mc=1;mn=1;onset=0"
    found = dispose.scan_artefacts_for_mentions(
        [tmp_path], {location: dispose._location_keys(location)}
    )
    assert [mention["line"] for mention in found[location]] == [2]


def test_location_keys_read_the_piece_stem_and_printed_measure() -> None:
    keys = dispose._location_keys(
        "ABC/harmonies/n06op18-6_04.harmonies.tsv:mc=24;mn=24;onset=1/4"
    )
    assert keys == {"piece": "n06op18-6_04", "measure": "24"}


# --------------------------------------------------------------------------
# The pipeline must carry every naming rule the converter carries.
#
# The disposition tool and `convert_dcml.convert` are two front ends over one
# body of rules. Where the tool lacks a rule the converter applies, it reports
# a chord as unnameable that the corpus has in fact named, which is worse than
# no tool at all: it is a confident wrong answer. These tests pin the three
# rules that had drifted out of it by 2026-08-08.
# --------------------------------------------------------------------------


def test_the_functional_routes_are_the_converters_routes_in_its_order():
    """Stage 5 must try every route the converter tries, in the same order."""
    assert dispose.FUNCTIONAL_ROUTES == (
        dispose.ROUTE_AS_WRITTEN,
        dispose.ROUTE_ADJUDICATED_FRAME_SHIFT,
        dispose.ROUTE_RECENTRED_TONICIZATION,
        dispose.ROUTE_RENOTATED_READING,
        dispose.ROUTE_EXTENDED_FIELD,
    )


def test_the_extended_field_route_is_tried_before_the_documented_unknown_name():
    """Owner ruling of 2026-08-08, and canonical rule 17's own precedence.

    Schulhoff's Fox-trot m. 50 is an ordinary dominant seventh whose seventh
    sits one position past the 21-class edge. Before the widening it took the
    documented-unknown name `?@DeMeSeTu`; the corpus now names it `De:So7`. A
    tool that still answers `?@DeMeSeTu` is reporting a stale rule set.
    """
    evidence = make_evidence()
    evidence["surface"] = {
        "established": True,
        "members_ngen": [-11, -9, -8, -5],
        "bass_ngen": -9,
        "authority": dispose.STAFF_EXACT,
        "member_authorities": [],
        "reason": None,
    }

    def namer(_evidence, route):
        # Every inner-field route fails, exactly as it does for this chord.
        if route == dispose.ROUTE_EXTENDED_FIELD:
            return {"name": "De:So7", "route": route}
        return {"reason": "legacy-source-field-crossing-changes-lattice-intervals"}

    record = dispose.dispose_chord(evidence, naming_context(namer=namer))
    assert record["disposition"]["outcome"] == "named"
    assert record["disposition"]["kind"] == dispose.FUNCTIONAL_NAME
    assert record["disposition"]["name"] == "De:So7"
    assert record["disposition"]["route"] == dispose.ROUTE_EXTENDED_FIELD
    assert "attempt_documented_unknown_name" not in record["stages_run"]


def test_a_member_sounding_only_inside_an_arpeggio_figure_is_admitted():
    """The arpeggiation admission, in the stage that applies surface repairs.

    An arpeggio states a harmony across time. A member sounding anywhere in one
    unbroken arpeggiation figure counts as sounding, with its own spelling,
    exactly as the alignment admission treats one just beside the span.
    """
    resolved, status = dispose.note_class_counterpart(
        5, in_span=[0, 2], beside_span=[], in_arpeggiation=[5]
    )
    assert resolved == 5
    assert status == dispose.SOUNDS_IN_ARPEGGIATION


def test_the_arpeggiation_admission_is_weaker_than_the_span_and_its_margin():
    """It is a last resort among the staff repairs, not a first one."""
    # Sounding in the span wins outright.
    assert dispose.note_class_counterpart(
        5, in_span=[5], beside_span=[], in_arpeggiation=[5]
    ) == (5, dispose.SOUNDS_EXACTLY)
    # Sounding just beside the span still beats the arpeggio figure.
    assert dispose.note_class_counterpart(
        5, in_span=[0], beside_span=[5], in_arpeggiation=[5]
    ) == (5, dispose.SOUNDS_BESIDE_SPAN)


def test_the_arpeggiation_admission_never_substitutes_a_different_pitch():
    """Like the alignment admission whose shape it follows, it respells only."""
    resolved, status = dispose.note_class_counterpart(
        5, in_span=[0], beside_span=[], in_arpeggiation=[12]
    )
    assert resolved is None
    assert status == dispose.NO_COUNTERPART


def test_arpeggiation_is_a_pitch_preserving_authority():
    """So two members collapsing onto one class through it is a duplicate.

    The admission respells; it never substitutes a different pitch, which is
    what puts its authority in this set and keeps the neighbour substitution
    out of it.
    """
    assert dispose.ARPEGGIATION_ADMISSION in dispose.PITCH_PRESERVING_AUTHORITIES
    assert dispose.STAFF_NEIGHBOUR_SUBSTITUTION not in dispose.PITCH_PRESERVING_AUTHORITIES





# --------------------------------------------------------------------------
# The published surface is tried before the repaired one
# --------------------------------------------------------------------------


def test_a_chord_that_names_as_published_keeps_the_published_name() -> None:
    """Monteverdi, Madrigal 5-04a m. 74, label `I6(+4)`, a real corpus case.

    The label states Do, So and Mi. Do and So sound in the annotated span; Mi
    does not, but Me does, so the chromatic-semitone neighbour substitution
    would swap them and turn the major triad minor. The corpus names the
    published expansion `Do5/3` and never reaches for a repair.

    The staff repairs are last-resort rules. Their correctness depends on being
    reached only after ordinary naming has failed, so the published surface is
    tried first and the repaired surface is a fallback. Measured over a
    3,000-chord sample, applying the repairs unconditionally would have changed
    about 1.67% of the 234,172 chords named from their published expansion,
    four in five of which would have stopped naming at all.
    """
    published = [-2, -1, 2]          # Do, So, Mi
    in_span = [-5, -3, -2, -1]       # Me, Fa, Do, So — Mi absent, Me present

    def namer(evidence, route):
        # Only the published expansion names; the repaired surface does not.
        if route != dispose.ROUTE_AS_WRITTEN:
            return None
        if sorted(evidence["surface"]["members_ngen"]) == published:
            return {"name": "Do5/3", "route": route}
        return {"reason": "no-legal-name"}

    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": in_span,
            "beside_span_ngen": in_span,
            "expansion_ngen": published,
            "published_bass_ngen": 2,
            "mode_tonic_ngen": 0,
        }
    )
    disposed = dispose.dispose_chord(evidence, naming_context(namer=namer))
    # The repair still runs and is still recorded: Mi was replaced by Me.
    assert disposed["surface"]["members_ngen"] != published
    # But the name is the one the published expansion carries.
    assert disposed["disposition"]["outcome"] == "named"
    assert disposed["disposition"]["name"] == "Do5/3"
    assert disposed["disposition"]["surface_used"] == "published_expansion"


def test_the_repaired_surface_is_used_when_the_published_one_cannot_name() -> None:
    """The fallback still works: repairs exist to rescue chords that fail."""
    published = [-2, -1, 2]
    in_span = [-5, -3, -2, -1]

    def namer(evidence, route):
        if route != dispose.ROUTE_AS_WRITTEN:
            return None
        if sorted(evidence["surface"]["members_ngen"]) == published:
            return {"reason": "no-legal-name"}
        return {"name": "Do:Mi5", "route": route}

    evidence = make_evidence()
    evidence["staff"].update(
        {
            "in_span_ngen": in_span,
            "beside_span_ngen": in_span,
            "expansion_ngen": published,
            "published_bass_ngen": 2,
            "mode_tonic_ngen": 0,
        }
    )
    disposed = dispose.dispose_chord(evidence, naming_context(namer=namer))
    assert disposed["disposition"]["name"] == "Do:Mi5"
    assert disposed["disposition"]["surface_used"] == "repaired_surface"


def test_an_adopted_surface_states_its_own_analytical_root() -> None:
    """Defect A of the parity audit: the tool must read root_relative.

    An adopted score surface is one owner-adopted record. It may state
    members_relative, bass_relative and root_relative together, and the
    converter reads all three (`adjudicated_surface_row`). The tool read the
    members and the bass but not the root, so it re-derived a root from the
    label and named the chord differently. Reading a stated field of an
    owner-adopted record is not optional.
    """
    location = "test/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0"
    adopted = {
        "adjudication_id": "adj:test:surface",
        "source_kind": "owner_decision",
        "status": "adopted",
        "identifier": {"ledger_event_id": "test"},
        "attach": {"source_location": location},
        "adopts": {
            "kind": "score_surface",
            "members_relative": [-8, 0, 3],
            "bass_relative": 0,
            "root_relative": 3,
        },
    }
    evidence = make_evidence()
    evidence["staff"].update(
        {
            "determinate_vertical": True,
            "in_span_ngen": [-8, 0, 3],
            "beside_span_ngen": [-8, 0, 3],
            "expansion_ngen": [-8, 0, 3],
            "published_bass_ngen": 0,
            "mode_tonic_ngen": 0,
        }
    )
    context = naming_context(adjudications_by_location={location: (adopted,)})
    outcome = dispose.stage_apply_surface_repairs(evidence, context)
    surface = outcome.evidence["surface"]
    assert surface["established"] is True
    assert surface["members_ngen"] == [-8, 0, 3]
    assert surface["bass_ngen"] == 0
    # The stated analytical root travels with the surface.
    assert surface["root_ngen"] == 3


def test_selected_construction_is_carried_into_disposition():
    from tools.tims_to_melo.dcml import interpret_harmony_row
    row = dict(globalkey='C', localkey='I', numeral='bVII', chord_tones='-2,2,-1',
               root='-2', bass_note='-2', chord_type='M', form='', figbass='', label='bVII')
    interpretation = interpret_harmony_row(row)
    assert interpretation.normalizer_result['kind'] == 'DocumentedUnknown'
    choice = {'shape_root': 'So', 'basis': 'owner_selected_construction'}
    result = dispose.selected_naming_result(interpretation, choice)
    assert result['kind'] == 'Named'
    assert result['name'] == 'Te:So5'
    assert dispose.selected_naming_result(interpretation, None)['name'] == '?@TeReFa'


def test_disposition_reports_the_route_returned_by_the_shared_namer():
    context = naming_context(namer=lambda evidence, route: {
        'kind': 'Named', 'name': 'Te:So5', 'route': 'explicit_construction'})
    result = dispose.stage_attempt_functional_naming(make_evidence(), context)
    assert result.disposition['route'] == 'explicit_construction'
