# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""DCML tables must join exact written measures before full-score conversion."""
import csv
from fractions import Fraction

import pytest

from tools.musicxml_to_melo.dcml_ready import read_events, verify_notes, build_package, _spelling, native_empty_ranges
from tools.musicxml_to_melo.ready_time import index_musicxml
from tools.tests.test_melo_ready_complete import SCORE


def table(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)


def inputs(tmp_path):
    harmonies = tmp_path / 'harmonies.tsv'
    measures = tmp_path / 'measures.tsv'
    table(harmonies, [dict(mc='1', mc_onset='0', duration_qb='2', globalkey='C',
        localkey='I', label='I', numeral='I', chord_tones='0, 4, 1', added_tones='',
        root='0', bass_note='0', quarterbeats_all_endings='0', quarterbeats='0')])
    table(measures, [dict(mc='1', mn='1', act_dur='1/2', quarterbeats='0')])
    return harmonies, measures


def test_dcml_spelling_membership_and_exact_written_time(tmp_path):
    h, m = inputs(tmp_path)
    events, proof = read_events(h, m, index_musicxml(SCORE))
    assert events[0]['offset'] == Fraction(0)
    assert events[0]['duration'] == Fraction(2)
    assert [(p.step, p.alter) for p in events[0]['declared_pitches']] == [('C', 0), ('E', 0), ('G', 0)]
    assert proof['measure_count'] == 1
    assert events[0]['source_row']['label'] == 'I'


def test_dcml_preserves_zero_duration_phrase_markers_as_nonharmonic_evidence(tmp_path):
    h, m = inputs(tmp_path)
    rows = list(csv.DictReader(h.open(), delimiter='\t'))
    marker = rows[0] | dict(duration_qb='0', label='{', numeral='', chord_tones='', root='', bass_note='', phraseend='{')
    table(h, [marker, rows[0] | dict(phraseend='')])
    events, proof = read_events(h, m, index_musicxml(SCORE))
    assert len(events) == 1
    assert proof['non_harmonic_rows'][0]['row']['label'] == '{'


@pytest.mark.parametrize('damage', ['duration', 'onset', 'measure', 'ambiguous-time'])
def test_dcml_refuses_inexact_edition_and_time_joins(tmp_path, damage):
    h, m = inputs(tmp_path)
    rows = list(csv.DictReader(h.open(), delimiter='\t'))
    if damage == 'duration':
        table(m, [dict(mc='1', mn='1', act_dur='1', quarterbeats='0')])
    if damage == 'onset': rows[0]['mc_onset'] = '1'
    if damage == 'measure': rows[0]['mc'] = '2'
    if damage == 'ambiguous-time': rows[0]['quarterbeats_all_endings'] = '1'
    table(h, rows)
    with pytest.raises(ValueError):
        read_events(h, m, index_musicxml(SCORE))


@pytest.mark.parametrize(('fifths', 'step', 'alter'), [(-8, 'F', -1), (12, 'B', 1), (19, 'B', 2)])
def test_source_fifth_coordinates_retain_spelling(fifths, step, alter):
    value = _spelling(fifths)
    assert (value.step, value.alter, value.octave) == (step, alter, 4)


def test_complete_dcml_package_preserves_source_and_refuses_wrong_note_edition(tmp_path):
    from lxml import etree
    from tools.musicxml_to_melo.ready_validate import validate_package
    h, m = inputs(tmp_path)
    source, notes = tmp_path / 'source.musicxml', tmp_path / 'notes.tsv'
    tree = etree.fromstring(SCORE)
    first = tree.find('.//note')
    harmony = etree.fromstring(b'<harmony><root><root-step>C</root-step></root><kind>major</kind></harmony>')
    first.getparent().insert(first.getparent().index(first), harmony)
    source.write_bytes(etree.tostring(tree))
    rows = [dict(mc='1', mc_onset='0', duration_qb='1', tpc='0', midi='60', staff='1'),
            dict(mc='1', mc_onset='1/4', duration_qb='1', tpc='4', midi='64', staff='1')]
    table(notes, rows)
    document = build_package(source, h, m, tmp_path / 'ready', work_id='dcml-test',
        melody_part='P1', melody_staff=1, melody_voice='1', policy_version='test-v1', notes=notes)
    package = validate_package(tmp_path / 'ready')
    assert package.score.to_json() == index_musicxml(SCORE).to_json()
    assert etree.fromstring(package.source).find('.//harmony').get('print-object') == 'no'
    original = next(r for r in document['resources'] if r['id'] == 'unmodified-normalized-score')
    assert (tmp_path / 'ready' / original['uri']).read_bytes() == source.read_bytes()
    assert document['roles']['melody_note_ids'] == ['c', 'e']
    assert document['harmonies'][0]['source']['original_row']['label'] == 'I'
    assert document['anchors']['source_maps'][0]['alignment']['notes']['pitched_notes'] == 2
    rows[1]['midi'] = '76'
    table(notes, rows)
    with pytest.raises(ValueError, match='note table differs'):
        verify_notes(notes, m, index_musicxml(SCORE))


def test_native_range_metadata_uses_exact_catalog_identity_and_explicit_overrides(tmp_path):
    native, catalog = tmp_path / 'score.mscx', tmp_path / 'instruments.xml'
    native.write_text('<museScore><Score><Part><Instrument id="tenor"><instrumentId>voice.tenor</instrumentId><minPitchA>50</minPitchA><maxPitchA>69</maxPitchA></Instrument></Part></Score></museScore>')
    catalog.write_text('<museScore><Instrument id="tenor"><musicXMLid>voice.tenor</musicXMLid><aPitchRange>48-69</aPitchRange></Instrument><Instrument id="tenor-clef"><musicXMLid>voice.tenor</musicXMLid><aPitchRange>48-69</aPitchRange></Instrument></museScore>')
    assert native_empty_ranges(native, catalog, index_musicxml(SCORE)) == {
        ('P1',1):dict(low_key=50,high_key=69,vocal_role='tenor')}
    native.write_text(native.read_text().replace('>50<','>90<'))
    with pytest.raises(ValueError, match='invalid source instrument range'):
        native_empty_ranges(native, catalog, index_musicxml(SCORE))


def test_score_range_preparation_binds_source_binary_and_catalog(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from pathlib import Path
    from tools.musicxml_to_melo.native_source import source_ranges
    source=tmp_path/'source.musicxml';source.write_bytes(SCORE)
    binary=tmp_path/'Score';binary.write_text('executable identity')
    catalog=tmp_path/'catalog.xml';catalog.write_text('<museScore><Instrument id="voice"><musicXMLid>voice.vocals</musicXMLid><aPitchRange>41-79</aPitchRange></Instrument></museScore>')
    def export(args,**kwargs):
        Path(args[args.index('-o')+1]).write_text('<museScore><Score><Part><Instrument id="voice"><instrumentId>voice.vocals</instrumentId></Instrument></Part></Score></museScore>')
        return SimpleNamespace(returncode=0,stdout='',stderr='')
    monkeypatch.setattr('tools.musicxml_to_melo.native_source.subprocess.run',export)
    ranges,proof=source_ranges(source,tmp_path/'range',binary,catalog)
    assert ranges=={('P1',1):dict(low_key=0,high_key=127,vocal_role=None)}
    assert set(proof['input_hashes'])=={'source','executable','catalog'}
    def corrupt(args,**kwargs):
        result=export(args,**kwargs);source.write_bytes(SCORE+b' ');return result
    monkeypatch.setattr('tools.musicxml_to_melo.native_source.subprocess.run',corrupt)
    with pytest.raises(ValueError,match='input changed'):
        source_ranges(source,tmp_path/'stale-range',binary,catalog)


def test_native_omitted_ranges_use_serialized_defaults_not_catalog(tmp_path):
    native, catalog = tmp_path / 'score.mscx', tmp_path / 'catalog.xml'
    native.write_text('<museScore><Score><Part><Instrument id="grand-piano"><instrumentId>keyboard.piano.grand</instrumentId></Instrument></Part></Score></museScore>')
    catalog.write_text('<museScore><Instrument id="grand-piano"><musicXMLid>keyboard.piano.grand</musicXMLid><aPitchRange>21-108</aPitchRange></Instrument></museScore>')
    assert native_empty_ranges(native, catalog, index_musicxml(SCORE)) == {
        ('P1', 1): dict(low_key=0, high_key=127, vocal_role=None)}
