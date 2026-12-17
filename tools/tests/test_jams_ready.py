# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""ChoCo coordinates and namespace normalization preserve source claims."""
from fractions import Fraction as F
import copy,json

from music21 import instrument,meter,note,stream
import pytest

from tools.musicxml_to_melo.jams_ready import load_source, normalize_score_annotations


def score(path,signature='4/4'):
    s=stream.Score();p=stream.Part(id='P1');i=instrument.Instrument();i.partId='P1';p.insert(0,i)
    for number in range(1,3):
        m=stream.Measure(number=number)
        if number==1:m.insert(0,meter.TimeSignature(signature))
        ts=meter.TimeSignature(signature)
        for _ in range(int(ts.barDuration.quarterLength*2)):m.append(note.Note('C4',quarterLength=.5))
        p.append(m)
    s.insert(0,p);s.write('musicxml',fp=path)
    return s


def payload():
    return dict(annotations=[dict(namespace='chord_roman',data=[dict(time=1.1,duration=4,value='C major:I',confidence=.75)],annotation_metadata={}),
        dict(namespace='key_mode',data=[dict(time=1.1,duration=4,value='C major',confidence=.8)],annotation_metadata={})],
        file_metadata=dict(title='Fixture',duration=4,jams_version='0.3.4'),sandbox=dict(type='score'))


def test_original_labels_confidence_and_namespace_survive_validated_profile(tmp_path):
    p=tmp_path/'legacy.jams';d=payload();p.write_text(json.dumps(d));original=p.read_bytes()
    selected,proof=load_source(p)
    assert selected==d and p.read_bytes()==original
    assert proof['validation']=='JAMS 0.3.5 with explicit ChoCo namespace aliases'
    assert proof['namespace_aliases'][0]['original']=='chord_roman'
    assert selected['annotations'][0]['data'][0]['confidence']==.75


def test_library_validation_rejects_negative_duration(tmp_path):
    d=payload();d['annotations'][0]['data'][0]['duration']=-1
    p=tmp_path/'invalid.jams';p.write_text(json.dumps(d))
    with pytest.raises(ValueError,match='JAMS validation'):load_source(p)


def test_score_time_is_measure_plus_beat_not_a_decimal_quarter_offset(tmp_path):
    s=score(tmp_path/'score.musicxml');d=payload()
    d['annotations'][0]['data'][0].update(time=2.3,duration=1)
    out,proof=normalize_score_annotations(d,s,chord_annotation=0,key_annotation=1)
    assert out['labels'][0]['start']=='6'
    assert out['labels'][0]['tag']=='I'
    assert proof['coordinate']=='ChoCo measure + music21 beat / 10; durations in quarter notes'


def test_compound_meter_uses_the_sources_music21_beat_definition(tmp_path):
    s=score(tmp_path/'score.musicxml','6/8');d=payload()
    d['annotations'][0]['data'][0].update(time=1.2,duration=1.5)
    out,_=normalize_score_annotations(d,s,chord_annotation=0,key_annotation=1)
    assert out['labels'][0]['start']=='3/2'


def test_audio_clock_never_silently_becomes_a_score_coordinate(tmp_path):
    s=score(tmp_path/'score.musicxml');d=payload();d['sandbox']['type']='audio'
    with pytest.raises(ValueError,match='audio.*alignment'):normalize_score_annotations(d,s,chord_annotation=0,key_annotation=1)


def test_explicit_analyst_choice_and_conflicting_chord_key_are_not_averaged(tmp_path):
    s=score(tmp_path/'score.musicxml');d=payload()
    alternative=copy.deepcopy(d['annotations'][0]);alternative['data'][0]['value']='G major:V7/V';d['annotations'].append(alternative)
    out,proof=normalize_score_annotations(d,s,chord_annotation=2,key_annotation=1)
    assert out['labels'][0]['tag']=='V7/V'
    assert out['labels'][0]['source_key']=='G major'
    assert proof['chord_annotation']==2
    assert proof['unselected_annotations']==[0]


def test_last_beat_subdivision_is_valid(tmp_path):
    s=score(tmp_path/'score.musicxml');d=payload()
    d['annotations'][0]['data'][0].update(time=1.45,duration=.5)
    out,_=normalize_score_annotations(d,s,chord_annotation=0,key_annotation=1)
    assert out['labels'][0]['start']=='7/2'


def test_audio_evidence_preserves_every_analyst_and_original_bytes(tmp_path):
    from tools.musicxml_to_melo.jams_ready import write_evidence
    d=payload();d['sandbox']['type']='audio'
    d['annotations'][0]['namespace']='chord'
    d['annotations'][0]['data'][0]['value']='F:maj/3'
    d['annotations'][1]['data'][0]['value']='F:major'
    path=tmp_path/'audio.jams';path.write_text(json.dumps(d))
    report=write_evidence(path,tmp_path/'evidence')
    assert report['coordinate']=='seconds'
    assert not report['full_score_available'] and report['chosen_student_analysis'] is None
    assert len(report['annotations'])==2
    assert (tmp_path/'evidence/audio.jams').read_bytes()==path.read_bytes()
    assert report['validation']['namespace_aliases']==[]


def test_conflicting_selected_key_stops_before_final_notation(tmp_path):
    from tools.musicxml_to_melo.jams_ready import build_package
    source=tmp_path/'score.musicxml';score(source)
    d=payload();d['file_metadata']['duration']=8
    for a in d['annotations']:a['data'][0]['duration']=8
    d['annotations'][0]['data'][0]['value']='G major:V7/V'
    analysis=tmp_path/'analysis.jams';analysis.write_text(json.dumps(d))
    with pytest.raises(ValueError,match='adjudication'):
        build_package(source,analysis,tmp_path/'result',work_id='test',melody_part='P1',policy_version='test',chord_annotation=0,key_annotation=1)
    assert not (tmp_path/'result').exists()
