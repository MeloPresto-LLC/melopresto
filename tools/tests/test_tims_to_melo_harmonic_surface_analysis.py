# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for separating harmonic identity from sounding replacements."""

from tools.tims_to_melo.harmonic_surface_analysis import (
    analyze_replacement_row,
    change_kind,
    reconstruct_underlying_row,
    score_spelling_evidence,
)


def row(**overrides):
    base = {
        "label": "iv6(2)",
        "numeral": "iv",
        "form": "",
        "figbass": "6",
        "changes": "2",
        "relativeroot": "",
        "chord_tones": "2, -3, 1",
        "root": "0",
        "bass_note": "-3",
        "globalkey": "C",
        "localkey": "I",
    }
    return base | overrides


def test_change_kinds_are_not_conflated():
    assert change_kind("2") == "replacement"
    assert change_kind("64") == "replacement"
    assert change_kind("+4") == "addition"
    assert change_kind("-3") == "omission"
    assert change_kind("+42") == "mixed"
    assert change_kind("2+7") == "mixed"
    assert change_kind("+4-3") == "mixed"


def test_reconstruction_restores_the_underlying_minor_triad():
    reconstructed = reconstruct_underlying_row(row())
    assert reconstructed["chord_tones"] == "0,-3,1"
    assert reconstructed["root"] == "0"
    assert reconstructed["bass_note"] == "-3"


def test_reconstruction_supports_diminished_and_seventh_forms():
    diminished = reconstruct_underlying_row(
        row(numeral="vii", form="o", figbass="7", root="3")
    )
    assert diminished["chord_tones"] == "3,0,-3,-6"
    half_diminished = reconstruct_underlying_row(
        row(numeral="ii", form="%", figbass="65", root="2")
    )
    assert half_diminished["chord_tones"] == "2,-1,-4,0"


def test_augmented_sixth_expansion_is_the_identity_not_a_surface_replacement():
    augmented_sixth = row(
        label="It6",
        numeral="vii",
        form="o",
        figbass="6",
        changes="b3",
        relativeroot="I",
        special="It",
        chord_tones="-4,0,6",
        root="6",
        bass_note="-4",
    )
    reconstructed = reconstruct_underlying_row(augmented_sixth)
    assert reconstructed["chord_tones"] == "-4,0,6"
    result = analyze_replacement_row(augmented_sixth)
    assert result["identity_name"] == "Le:Fa3+A6"
    assert result["surface_name"] == "Le:Fa3+A6"


def test_augmented_sixth_expansion_base_remains_available_for_score_conflicts():
    german = row(
        label="Ger6",
        numeral="vii",
        form="o",
        figbass="65",
        changes="b3",
        relativeroot="V",
        special="Ger",
        chord_tones="-4,0,-3,6",
        root="6",
        bass_note="-4",
        globalkey="A",
        localkey="iii",
        quarterbeats="224",
        duration_qb="2",
    )
    score_notes = [
        {"quarterbeats": "224", "duration_qb": "2", "tpc": str(tpc)}
        for tpc in (4, 7, 10, 13)
    ]
    evidence = score_spelling_evidence(german, score_notes)
    assert evidence["status"] == "source_score_tone_conflict_candidate"
    assert evidence["unambiguous_substitutions"][0]["published_tpc"] == 3
    assert evidence["unambiguous_substitutions"][0]["score_tpc"] == 10


def test_root_replacement_can_pass_identity_while_failing_exact_surface():
    result = analyze_replacement_row(row())
    assert result["root_present_in_surface"] is False
    assert result["identity_result"] == "Named"
    assert result["surface_result"] == "Named"
    assert result["surface_name"].startswith("!")
    assert result["surface_classification"] == "surface_named_with_omitted_analytical_root"
    assert result["transposition_equivalent"] is True


def test_score_spelling_conflict_preserves_published_and_score_evidence():
    rachmaninoff = row(
        label="bVI(^#2)/III",
        numeral="bVI",
        changes="^#2",
        relativeroot="III",
        chord_tones="-7, 9, -6",
        root="-7",
        bass_note="-7",
        globalkey="d",
        localkey="i",
        quarterbeats="51",
        duration_qb="3/2",
    )
    score_notes = [
        {"quarterbeats": "51", "duration_qb": "3/4", "tpc": "-5"},
        {"quarterbeats": "207/4", "duration_qb": "1/4", "tpc": "-4"},
        {"quarterbeats": "52", "duration_qb": "1/2", "tpc": "4"},
    ]

    evidence = score_spelling_evidence(rachmaninoff, score_notes)

    assert evidence["status"] == "source_score_tone_conflict_candidate"
    assert evidence["published_absolute_tpcs"] == [-5, -4, 11]
    assert evidence["observed_absolute_tpcs"] == [-5, -4, 4]
    assert evidence["unambiguous_substitutions"] == [
        {
            "published_tpc": 11,
            "score_tpc": 4,
            "score_tone_sounding_at_start": False,
            "score_tone_first_attack_offset_qb": "1",
        }
    ]
    assert evidence["score_derived_relative_members"] == [-7, -6, 2]


def test_score_derived_surface_is_measured_separately_from_published_expansion():
    rachmaninoff = row(
        label="bVI(^#2)/III",
        numeral="bVI",
        changes="^#2",
        relativeroot="III",
        chord_tones="-7, 9, -6",
        root="-7",
        bass_note="-7",
        globalkey="d",
        localkey="i",
        quarterbeats="51",
        duration_qb="3/2",
    )
    score_notes = [
        {"quarterbeats": "51", "duration_qb": "3/4", "tpc": "-5"},
        {"quarterbeats": "207/4", "duration_qb": "1/4", "tpc": "-4"},
        {"quarterbeats": "52", "duration_qb": "1/2", "tpc": "4"},
    ]

    result = analyze_replacement_row(rachmaninoff, score_notes=score_notes)

    assert result["source_spelling_status"] == "source_score_tone_conflict_candidate"
    # Without a stated shape root, the Kernel keeps the distinct source
    # spellings in note-list names rather than supplying the converter's
    # former parallel-mode shape choice.
    assert result["published_surface_result"] == "DocumentedUnknown"
    assert result["published_surface_name"] == "?@LeTyMe"
    assert result["score_surface_result"] == "DocumentedUnknown"
    assert result["score_surface_name"] == "?@LeTiMe"
