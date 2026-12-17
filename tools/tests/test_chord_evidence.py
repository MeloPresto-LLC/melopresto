# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Independent evidence checks: source declarations and sounding time, not old labels."""

from dataclasses import asdict
from fractions import Fraction as F
import json

import pytest

from tools.chord_normalizer.normalize import ChordInput, FunctionalStatement
from tools.tims_to_melo.chord_evidence import (
    AnalysisSpan, ObservedNote, complete_members, process_evidence, validate_evidence,
)
from tools.tims_to_melo.dcml import interpret_harmony_row


def test_source_added_tones_are_not_dropped():
    row = dict(globalkey="F", localkey="I", label="I(add9)", numeral="I",
               special="", chord_tones="0,4,1", added_tones="2", root="0", bass_note="0")
    result = interpret_harmony_row(row)
    assert set(result.native_notes_ngen) == {-2, 2, -1, 0}
    assert complete_members((0, 4, 1), (2, 4)) == (0, 4, 1, 2)


def bach_evidence():
    span = AnalysisSpan("bach:163:5:2", F(18), F(19),
        ChordInput((7, 4, 1, -2), "Do-mode", 7, 7, True, 7,
                   FunctionalStatement("Ti")), {"label": "viio7/V", "source": "fixture"})
    notes = [ObservedNote("bass-before", F(18), F(37, 2), 0, 2, 48),
             ObservedNote("bass-after", F(37, 2), F(19), 7, -2, 49),
             ObservedNote("tenor", F(17), F(20), 4, 1, 64),
             ObservedNote("alto", F(18), F(19), 1, 3, 67),
             ObservedNote("soprano", F(18), F(19), -2, 5, 70)]
    return span, notes


def test_delayed_root_and_bass_change_split_one_analysis_span():
    span, notes = bach_evidence()
    result = process_evidence(span, notes)
    assert result["analysis"]["native_input"]["analytical_root_ngen"] == 7
    events = result["performed"]
    assert [(e["offset"], e["duration"], e["bass_ngen"]) for e in events] == [
        ("18", "1/2", 0), ("37/2", "1/2", 7)]
    assert events[0]["analytical_root_sounded"] is False
    assert events[1]["analytical_root_sounded"] is True
    assert events[0]["name"].startswith("!")
    assert not events[1]["name"].startswith("!")
    assert all(e["analysis_id"] == span.identifier for e in events)
    for event in events:
        validate_evidence(event["evidence"], expected_name=event["name"])


def test_note_releases_and_total_rest_are_explicit():
    span, notes = bach_evidence()
    notes = [ObservedNote("one", F(18), F(73, 4), 7, 1, 49)]
    events = process_evidence(span, notes)["performed"]
    assert [(e["offset"], e["duration"]) for e in events] == [("18", "1/4"), ("73/4", "3/4")]
    assert events[1]["observation_status"] == "silent"
    assert events[1]["bass_ngen"] is None
    assert events[1]["name"] is None


def test_no_score_is_not_claimed_as_measured_bass():
    span, _ = bach_evidence()
    result = process_evidence(span, None)
    assert result["observation_status"] == "unavailable"
    assert result["performed"] == []
    assert result["analysis"]["bass_basis"] == "source_declared"


def test_bartok_selection_roundtrips_without_old_name():
    chord = ChordInput((-2, 0, 4, 8), "Do-mode", 4, 0, True, 0)
    span = AnalysisSpan("bartok:65", F(254), F(260), chord, {"label": "II+65(#119)"},
                        construction_choice={"shape_root": "Re", "basis": "retained_prior_construction"})
    first = process_evidence(span, None)
    serialized = json.loads(json.dumps(first["analysis"]))
    again = process_evidence(AnalysisSpan(span.identifier, span.start, span.end, chord, span.source,
                             construction_choice=serialized["construction_choice"]), None)
    assert first == again
    assert first["analysis"]["name"] == "Re+M3,A5,7/M3"
    assert first["analysis"]["native_input"]["function"] is None
    assert first["analysis"]["construction_choice"]["shape_root"] == "Re"


def test_unresolved_shape_is_not_arbitrarily_selected():
    span = AnalysisSpan("tie", F(0), F(1), ChordInput((-2, 0, 4, 8), "Do-mode", 4, 0, True, 0), {})
    result = process_evidence(span, None)["analysis"]
    # No source states the shape root and no rule names this chord: the
    # `?@` note-list name, and no construction is recorded as chosen.
    assert result["result"]["kind"] == "DocumentedUnknown"
    assert result["name"] == result["identity"] == "?@FiLiDoRe"
    assert result["construction_choice"] is None


def test_evidence_rejects_wrong_bass_name_and_missing_note():
    span, notes = bach_evidence()
    evidence = process_evidence(span, notes)["performed"][0]["evidence"]
    with pytest.raises(ValueError):
        validate_evidence(evidence, expected_name="Do5")
    bad = json.loads(json.dumps(evidence))
    bad["observation"]["notes"].pop()
    with pytest.raises(ValueError):
        validate_evidence(bad)


def test_reordered_input_and_repeated_notes_do_not_change_intervals():
    span, notes = bach_evidence()
    a = process_evidence(span, notes)
    duplicate = ObservedNote("doubling", F(18), F(19), 4, 1, 64)
    assert a == process_evidence(span, [duplicate, *reversed(notes)])


def test_invalid_intervals_are_rejected():
    span, notes = bach_evidence()
    with pytest.raises(ValueError):
        process_evidence(AnalysisSpan("bad", F(19), F(18), span.chord, {}), notes)


def test_reattack_without_changed_sonority_does_not_split_name():
    span = AnalysisSpan("same", F(0), F(2),
        ChordInput((0, 1, -1), "Re-mode", 0, 0, True), {})
    notes = [ObservedNote(str((t, n)), F(t), F(t + 1), n, 0, float(n + 60))
             for t in (0, 1) for n in (0, 1, -1)]
    result = process_evidence(span, notes)
    assert len(result["performed"]) == 1
    assert result["performed"][0]["duration"] == "2"
    validate_evidence(result["performed"][0]["evidence"])


def test_note_table_keeps_first_ending_on_written_score_timeline():
    from tools.tims_to_melo.dcml_observations import DcmlObservations, written_offset
    row = dict(globalkey="C", localkey="I", label="I", numeral="I",
               special="", chord_tones="0,4,1", added_tones="", root="0", bass_note="0")
    interpretation = interpret_harmony_row(row)
    note = dict(quarterbeats="", quarterbeats_all_endings="235", duration_qb="1.0", tpc="0", midi="36")
    observations = DcmlObservations(lambda: [note])(interpretation)
    assert written_offset(note) == "235"
    assert len(observations.between(F(235), F(236))) == 1


def test_removed_or_misbound_performed_interval_is_rejected():
    from copy import deepcopy
    from tools.tims_to_melo.chord_evidence import validate_sequence
    result = process_evidence(*bach_evidence())
    validate_sequence(result)
    broken = deepcopy(result)
    broken["performed"].pop()
    with pytest.raises(ValueError, match="complete"):
        validate_sequence(broken)
    broken = deepcopy(result)
    broken["performed"][0]["analysis_id"] = "other"
    with pytest.raises(ValueError, match="different analysis"):
        validate_sequence(broken)


def test_roman_text_and_harmony_table_share_published_function_rules():
    from music21 import key, roman
    from tools.musicxml_to_melo.preanalyzed_satb import roman_function_claim, published_function
    from tools.tims_to_melo.published_harmony import published_shape
    for label in ("V65/V", "viio7/V", "bII6", "ii65", "I"):
        claim = roman_function_claim(roman.RomanNumeral(label, key.Key("C")))
        shape, borrowed, _ = published_shape(claim, "Do-mode")
        function = published_function(claim, "Do-mode")
        assert (None if function is None else function.shape_root) == shape
        assert (None if function is None else function.borrowed_from_mode) == borrowed


def test_observed_outside_namespace_spelling_is_not_silently_folded():
    from tools.tims_to_melo.chord_evidence import validate_sequence
    span = AnalysisSpan("exact-spelling", F(0), F(1),
        ChordInput((-6, -3, 0), "Do-mode", 0, 0, True, function=FunctionalStatement("Ti")), {})
    notes = [ObservedNote(str(n), F(0), F(1), n, None, float(height))
             for n, height in [(-14, 56), (-12, 58), (-15, 61), (-18, 76)]]
    evidence = process_evidence(span, notes)
    event = evidence["performed"][0]
    assert event["member_ngens"] == [-18, -15, -14, -12]
    assert event["result"]["kind"] == "OutOfScope"
    assert event["name"] is None
    validate_sequence(evidence)


def test_native_integer_offset_is_written_as_a_fraction_not_ticks():
    """A label eight quarters into a long measure must not move by two ticks."""
    from lxml import etree as E
    from tools.musicxml_to_melo.refresh_chord_evidence import patch_native_xml
    span, notes = bach_evidence()
    proof = process_evidence(span, notes)["performed"][0]["evidence"]
    raw = b'<museScore><Score><Staff id="1"><Measure><voice><Rest><durationType>measure</durationType></Rest></voice></Measure></Staff></Score></museScore>'
    events = [{"offset": "8", "melo_result": "Named", "melo_full": proof["naming"]["name"], "evidence": proof}]
    tree = E.fromstring(patch_native_xml(raw, events, [(F(0), F(12), "1")]))
    assert tree.xpath('//location/fractions/text()') == ['2/1', '-2/1']
    assert tree.find('.//Rest') is not None


def test_symmetric_source_does_not_depend_on_shortest_name_typography():
    """A /D suffix can make a non-stack spelling shorter for a symmetric set."""
    row = dict(globalkey='F', localkey='I', label='viio43', numeral='vii',
               form='o', special='', figbass='43', chord_tones='-1,-4,5,2',
               added_tones='', root='5', bass_note='-1', _melo_application_base='5')
    result = interpret_harmony_row(row)
    assert result.function_status == 'symmetric_no_shape_root'
    assert result.normalizer_result['kind'] == 'Named'
    assert result.normalizer_result['name'] == 'Ti5+d7/5'


def test_display_names_one_harmonic_span_despite_delayed_root():
    from tools.tims_to_melo.chord_evidence import harmonic_event
    span, notes = bach_evidence()
    from tools.tims_to_melo.naming_pipeline import name_evidence
    from dataclasses import replace
    span = replace(span, chord=replace(span.chord, mode="La-mode", function=None, application_base_ngen=None))
    sequence, _ = name_evidence(span, notes)
    before = json.dumps(sequence, sort_keys=True)
    event = harmonic_event(sequence)
    assert (event['offset'], event['duration'], event['name']) == ('18', '1', 'Ri:m3³')
    assert [item['observation']['bass_ngen'] for item in event['evidence']['observations']] == [0, 7]
    assert json.dumps(sequence, sort_keys=True) == before
    validate_evidence(event['evidence'], expected_name='Ri:m3³')


def test_harmonic_evidence_refuses_changed_name_and_missing_observation_interval():
    from copy import deepcopy
    from tools.tims_to_melo.chord_evidence import harmonic_event
    span, notes = bach_evidence()
    evidence = harmonic_event(process_evidence(span, notes))['evidence']
    broken = deepcopy(evidence)
    broken['observations'].pop()
    with pytest.raises(ValueError, match='cover'):
        validate_evidence(broken)
    with pytest.raises(ValueError, match='name'):
        validate_evidence(evidence, expected_name='Re5')


def test_a_chord_with_no_functional_name_keeps_its_notes_as_written() -> None:
    """Ty and Mw lie too far apart for any functional name of the notes as
    written. The Kernel does not answer with a different chord that has a note
    shifted by twelve fifths: it writes the `?@` note-list name of these notes."""
    from tools.tims_to_melo.chord_evidence import name_input

    named = name_input(ChordInput(
        notes_ngen=[10, 16], mode="La-mode", bass_ngen=16,
        analytical_root_ngen=7, analytical_root_sounded=False, application_base_ngen=7,
    ))
    assert named["result"]["kind"] == "DocumentedUnknown"
    assert named["result"]["folds"] == 0
    assert named["name"] == named["identity"] == "?@MwTy"
    assert named["construction_choice"] is None
