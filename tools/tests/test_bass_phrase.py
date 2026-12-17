# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Behavioral contracts for reviewed bass phrases, independent of model inference."""
from copy import deepcopy
import json
import pytest
from tools.musicxml_to_melo import bass_phrase as bp


def draft():
    return dict(anchors=[dict(seconds=0.,quarter=-1.),dict(seconds=1.,quarter=1.),dict(seconds=3.,quarter=3.),dict(seconds=7.,quarter=7.)],
        meter=[4,4], downbeat=0., phrase=[-1.,3.], grid=None, key=None,
        notes=[dict(id='b',start=.1,end=.4,pitch=23,pitch_curve=[[.1,23],[.4,24]],source_ids=['b']),
               dict(id='c',start=.5,end=.8,pitch=23,pitch_curve=[],source_ids=['c'])])


def test_piecewise_tempo_pickup_repeats_and_curve():
    d=draft(); r=bp.derive(d)
    assert len(r['notes'])==2
    assert r['notes'][0]['start_quarter']==pytest.approx(-.8)
    assert r['notes'][0]['bar']==0
    assert r['notes'][0]['pitch_curve']==d['notes'][0]['pitch_curve']
    assert r['notes'][1]['start_quarter']==0
    assert r['loop_seconds']==[0.,3.]
    assert not r['conflicts']


@pytest.mark.parametrize('change',[
    lambda d:d['anchors'][1].update(seconds=0),
    lambda d:d['anchors'][1].update(quarter=-1),
    lambda d:d.update(phrase=[-2,3]),
    lambda d:d.update(meter=[0,4]),
    lambda d:d.update(meter=[4,3]),
    lambda d:d['notes'][0].update(end=.05),
    lambda d:d['notes'][0].update(pitch=128),
    lambda d:d['notes'][1].update(id='b'),
])
def test_invalid_drafts_refused(change):
    d=draft();change(d)
    with pytest.raises(ValueError):bp.derive(d)


def test_quantization_cannot_hide_repeated_attacks():
    d=draft();d['notes'][1].update(start=.2,end=.3);d['grid']=1.
    r=bp.derive(d)
    assert len(r['notes'])==2 and r['conflicts']
    assert d['notes'][0]['start']==.1


def test_draft_history_persists_and_invalidates_review(tmp_path):
    d=draft();s=bp.Session.create(tmp_path/'session.json',{'notes':deepcopy(d['notes'])},d)
    raw=deepcopy(s.document['source']);s.change('pitch',lambda x:x['notes'][0].update(pitch=35))
    assert s.document['source']==raw
    assert s.undo()['notes'][0]['pitch']==23
    assert s.redo()['notes'][0]['pitch']==35
    assert bp.Session.load(s.path).current==s.current
    with pytest.raises(ValueError):s.replace_source({'notes':[]})


def test_split_merge_preserves_lineage_and_raw_curve(tmp_path):
    d=draft();s=bp.Session.create(tmp_path/'session.json',{'notes':deepcopy(d['notes'])},d)
    s.split('b',.25)
    assert len(s.current['notes'])==3
    s.merge([n['id'] for n in s.current['notes'][:2]])
    assert len(s.current['notes'])==2
    assert s.current['notes'][0]['pitch_curve']==d['notes'][0]['pitch_curve']
    assert s.current['notes'][0]['source_ids']==['b']


def test_stale_edit_and_timing_receipt(tmp_path):
    s=bp.Session.create(tmp_path/'session.json',{'notes':[]},draft())
    with pytest.raises(ValueError):s.update(draft(),expected_revision=-1)
    s.timer('start',condition='assisted',participant='test-human')
    s.timer('pause');s.timer('resume');s.timer('finish')
    assert s.document['timing'][-1]['action']=='finish'
    assert s.document['timing'][-1]['active_seconds']>=0
    assert not s.document['timing'][-1]['quality_accepted']


def test_export_requires_explicit_key_review_and_noncollapsing_grid(tmp_path):
    s=bp.Session.create(tmp_path/'session.json',{'notes':[]},draft())
    with pytest.raises(ValueError):bp.export(s,tmp_path/'export')


def test_reviewed_import_retains_low_b_repeats_and_endings(tmp_path):
    d=draft();d.update(phrase=[-1.,3.],grid=.25,key='C major')
    d['notes'][0].update(start=.125,end=.375)
    d['notes'][1].update(start=.5,end=.75)
    s=bp.Session.create(tmp_path/'session.json',{'notes':deepcopy(d['notes'])},d)
    s.review();result=bp.export(s,tmp_path/'export')
    assert (tmp_path/'export/phrase.melo.musicxml').is_file()
    assert 'Reviewed bass phrase' in (tmp_path/'export/reviewed.musicxml').read_text()
    assert json.loads((tmp_path/'export/session.json').read_text())['source']==s.document['source']
    assert result['human_quality_accepted'] is False
    s.change('ending',lambda x:x['notes'][1].update(end=.875))
    with pytest.raises(ValueError):bp.export(s,tmp_path/'stale')


def test_pickup_import_keeps_first_bar_short_and_ties_long_notes(tmp_path):
    from xml.etree import ElementTree as ET
    d=draft();d.update(grid=.25,key='C major')
    d['notes']=[dict(id='long',source_ids=['long'],start=.125,end=2.,pitch=23,pitch_curve=[])]
    s=bp.Session.create(tmp_path/'session.json',{'notes':[]},d);s.review();bp.export(s,tmp_path/'export')
    root=ET.parse(tmp_path/'export/reviewed.musicxml').getroot();measures=root.findall('part/measure')
    assert len(measures)==2
    assert measures[0].get('implicit')=='yes'
    assert measures[0].find('note/notations/tied') is not None or measures[0].findall('note/notations/tied')


def test_unknown_key_and_out_of_range_map_cannot_be_approved(tmp_path):
    d=draft();d.update(grid=.25,key=None)
    s=bp.Session.create(tmp_path/'session.json',{'notes':[]},d)
    with pytest.raises(ValueError):s.review()
    d['phrase']=[-1.,5000.]
    with pytest.raises(ValueError):bp.derive(d)


def test_beat_change_recomputes_positions_without_mutating_notes(tmp_path):
    d=draft();s=bp.Session.create(tmp_path/'session.json',{'notes':deepcopy(d['notes'])},d)
    before=bp.derive(s.current);raw=deepcopy(s.current['notes'])
    s.change('local-tempo',lambda x:x['anchors'][1].update(seconds=.8))
    after=bp.derive(s.current)
    assert after['notes'][1]['start_quarter']!=before['notes'][1]['start_quarter']
    assert s.current['notes']==raw
    assert bp.Session.load(s.path).current['notes']==raw


def test_failed_import_keeps_diagnostic_artifacts(tmp_path,monkeypatch):
    from tools.musicxml_to_melo import analysis
    d=draft();d.update(grid=.25,key='C major');d['notes'][0].update(start=.125,end=.375);d['notes'][1].update(start=.5,end=.75)
    s=bp.Session.create(tmp_path/'session.json',{'notes':[]},d);s.review()
    monkeypatch.setattr(analysis,'convert_document',lambda *args:dict(status='needs-review',refusal='bounded import refused'))
    with pytest.raises(ValueError,match='diagnostic artifacts retained'):bp.export(s,tmp_path/'refused')
    assert (tmp_path/'refused/reviewed.musicxml').exists()
    assert json.loads((tmp_path/'refused/receipt.json').read_text())['status']=='refused'
    assert not (tmp_path/'refused/phrase.melo.musicxml').exists()


def test_modified_decoder_refused_before_model_loading(tmp_path):
    from tools.musicxml_to_melo.bass_phrase_worker import run
    decoder=tmp_path/'changed.py';decoder.write_text('changed')
    with pytest.raises(ValueError,match='owner-frozen'):run('absent','absent',decoder,'absent',tmp_path/'out.json')


def test_triplet_groups_have_one_ratio_and_exact_attack_durations(tmp_path):
    from xml.etree import ElementTree as ET
    d=draft();d.update(phrase=[-1.,3.],grid=1/24,key='C major')
    d['notes']=[dict(id='long',source_ids=['long'],start=.1458333333333333,end=2.4583333333333333,pitch=23,pitch_curve=[])]
    s=bp.Session.create(tmp_path/'session.json',{'notes':[]},d);s.review();bp.export(s,tmp_path/'export')
    root=ET.parse(tmp_path/'export/reviewed.musicxml').getroot()
    ratios={(x.findtext('actual-notes'),x.findtext('normal-notes')) for x in root.findall('.//time-modification')}
    assert ratios=={('3','2')}
