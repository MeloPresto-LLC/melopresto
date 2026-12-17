# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Embedded analysis follows source note anchors, not a fixed lyric-bearing part."""
from fractions import Fraction as F
import json

import pytest

from tools.musicxml_to_melo.harmalysis_source import interpret
from tools.musicxml_to_melo.humdrum_ready import normalize_source, build_package
from tools.musicxml_to_melo.ready_time import index_musicxml
from tools.musicxml_to_melo.ready_validate import validate_package


def fixture(tmp_path):
    path = tmp_path / 'source.krn'
    path.write_text('''!!!OTL: Analysis moves between staves
**kern\t**kern\t**text\t**text
*staff2\t*staff1\t*staff2\t*staff1
*clefF4\t*clefG2\t*\t*
*M4/4\t*M4/4\t*\t*
=1\t=1\t=1\t=1
2C\t4e\tC=>:I\t.
.\t4d\t.\tV/V
4G\t4g\tG=>:I\t.
4C\t4e\tC=>:I\t.
==\t==\t==\t==
*-\t*-\t*-\t*-
''')
    return path


def test_harmalysis_reuses_old_parser_without_changing_main_process_lark():
    import lark
    version = lark.__version__
    rows, receipt = interpret(['C=>:I', 'V/V/V', 'G=>:I', 'C=>:I'])
    assert rows[1]['governing_key']['tonic']['step'] == 'C'
    assert [k['tonic']['step'] for k in rows[1]['tonicized_keys']] == ['D', 'G']
    assert rows[1]['root']['step'] == 'A'
    assert rows[2]['governing_key']['tonic']['step'] == 'G'
    assert rows[3]['governing_key']['tonic']['step'] == 'C'
    assert receipt['versions'] == {'harmalysis': '0.9.1', 'lark-parser': '0.8.9'}
    assert lark.__version__ == version
    with pytest.raises(ValueError, match='opening|established'):
        interpret(['V'])


def test_normalization_keeps_analysis_on_the_exact_voice_attack(tmp_path):
    source = fixture(tmp_path)
    rows, receipt = normalize_source(source, tmp_path / 'source.musicxml')
    assert [(r['at'], r['source_label']) for r in rows] == [(F(0),'C=>:I'), (F(1),'V/V'), (F(2),'G=>:I'), (F(3),'C=>:I')]
    assert rows[0]['source_part'] != rows[1]['source_part']
    assert rows[0]['source_part'] == rows[2]['source_part']
    assert receipt['matched_pitched_segments'] == 7
    score = index_musicxml((tmp_path / 'source.musicxml').read_bytes())
    assert score.duration == 1
    assert b'<lyric' not in (tmp_path / 'source.musicxml').read_bytes()


def test_complete_package_selects_explicit_modulations_and_keeps_tonicization_evidence(tmp_path):
    source = fixture(tmp_path)
    d = build_package(source, tmp_path / 'ready', work_id='humdrum-fixture', policy_version='test-v1')
    package = validate_package(tmp_path / 'ready')
    assert d['work']['coverage'] == 'excerpt'
    assert d['work']['profile'] == 'complete-score'
    assert len(d['harmonies']) == 4
    assert package.score.duration == 1
    assert len(d['reference_timeline']['relative_key_changes']) == 2
    rows = json.loads((tmp_path / 'ready' / 'analysis.json').read_text())['events']
    assert rows[1]['interpretation']['tonicized_keys']
    assert rows[1]['source_label'] == 'V/V'
    assert any(r['id'] == 'original-humdrum' for r in d['resources'])


def test_annotation_correction_requires_matching_original_and_keeps_both(tmp_path):
    path = fixture(tmp_path)
    path.write_text(path.read_text().replace('C=>:I', 'C=>:i', 1))
    corrections = [dict(at='0', expected='C=>:i', selected='C=>:I', reason='source notes C E support major third')]
    d = build_package(path, tmp_path / 'ready', work_id='corrected', policy_version='test-v1', corrections=corrections)
    rows = json.loads((tmp_path / 'ready' / 'analysis.json').read_text())['events']
    assert rows[0]['source_label'] == 'C=>:i'
    assert rows[0]['selected_label'] == 'C=>:I'
    corrections[0]['expected'] = 'G=>:I'
    with pytest.raises(ValueError, match='correction.*match'):
        build_package(path, tmp_path / 'bad', work_id='bad', policy_version='test-v1', corrections=corrections)


def test_duplicate_corrections_cannot_hide_an_unresolved_choice(tmp_path):
    path = fixture(tmp_path)
    correction = dict(at='0', expected='C=>:I', selected='C=>:I', reason='fixture')
    with pytest.raises(ValueError, match='duplicate correction'):
        build_package(path, tmp_path / 'ready', work_id='duplicate', policy_version='test-v1', corrections=[correction, correction])


def test_nested_tonicizations_enter_common_stack_at_exact_source_time(tmp_path):
    source = fixture(tmp_path)
    source.write_text(source.read_text().replace('V/V', 'V/V/V'))
    d = build_package(source, tmp_path / 'ready', work_id='nested', policy_version='test-v1')
    validate_package(tmp_path / 'ready')
    nested = [c for c in d['tonal_candidates'] if c['at'] == {'numerator': 1, 'denominator': 4}]
    assert [c['context']['id'].split(':')[0] for c in nested] == ['G', 'D']
    choices = {x['id']: x for x in d['decisions']}
    assert all(choices[c['id']]['adopt'] is False for c in nested)
    events = d['candidate_stack']['history']['events']
    assert [e['depth'] for e in events[:2]] == [2, 3]
    assert events[2]['operation'] == 'return'
    assert events[2]['context_id'].startswith('G:')
    assert len(d['reference_timeline']['relative_key_changes']) == 2


def test_opening_nested_readings_and_later_return_do_not_invent_note_times(tmp_path):
    source = fixture(tmp_path)
    source.write_text(source.read_text().replace('C=>:I', 'C=>:V/V/V', 1))
    d = build_package(source, tmp_path / 'ready', work_id='opening-nested', policy_version='test-v1')
    validate_package(tmp_path / 'ready')
    candidates = d['tonal_candidates']
    assert [c['context']['id'].split(':')[0] for c in candidates[:2]] == ['G', 'D']
    assert all(c['at'] == {'numerator': 0, 'denominator': 1} for c in candidates[:2])
    events = d['candidate_stack']['history']['events']
    assert events[2]['operation'] == 'return'
    assert events[2]['context_id'].startswith('C:')
    assert events[2]['at'] == {'numerator': 1, 'denominator': 4}
    assert len(d['reference_timeline']['relative_key_changes']) == 2
