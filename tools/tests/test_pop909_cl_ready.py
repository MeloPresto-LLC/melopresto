# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
from fractions import Fraction as F
import mido
import pytest

from tools.musicxml_to_melo.pop909_cl_ready import recover_roles, read_events, build_package
from tools.musicxml_to_melo.midi_source import read_performance
from tools.musicxml_to_melo.ready_time import index_musicxml
from tools.tests.test_pop909_ready import fixture


def source(tmp, *, duplicate=False, key_name='C'):
    original, xml, _, _ = fixture(tmp)
    if duplicate:
        data = mido.MidiFile(original)
        data.tracks.append(mido.MidiTrack([mido.MetaMessage('track_name', name='PIANO'),
            mido.Message('note_on', note=60, velocity=90), mido.Message('note_off', note=60, time=1920)]))
        data.save(original)
    midi=mido.MidiFile(ticks_per_beat=480)
    meta=[mido.MetaMessage('set_tempo',tempo=600000),mido.MetaMessage('time_signature',numerator=4,denominator=4)]
    if key_name is not None:meta.append(mido.MetaMessage('key_signature',key=key_name))
    midi.tracks.append(mido.MidiTrack(meta))
    midi.tracks.append(mido.MidiTrack([mido.MetaMessage('track_name',name='piano'),
        mido.Message('note_on',note=60,velocity=90),mido.Message('note_off',note=60,time=1920)]))
    midi.tracks.append(mido.MidiTrack([mido.MetaMessage('track_name',name='chords'),
        *[mido.Message('note_on',note=n,channel=1,velocity=80) for n in (55,59,62,65)],
        *[mido.Message('note_off',note=n,channel=1,time=1920 if i==0 else 0) for i,n in enumerate((55,59,62,65))]]))
    corrected=tmp/'corrected.mid';midi.save(corrected)
    return original,corrected,xml


def test_roles_preserve_corrected_clock_metadata_and_exclude_chord_notes(tmp_path):
    original,corrected,_=source(tmp_path)
    out=tmp_path/'notation.mid'
    proof=recover_roles(corrected,original,out,shift_quarters=0,onset_tolerance=0,end_tolerance=0)
    perf=read_performance(out)
    assert len(perf.notes)==1 and perf.notes[0].pitch==60
    assert perf.track_names[1]=='MELODY'
    assert perf.tempos==((F(0),600000),)
    assert proof['matched_attacks']==1 and proof['annotation_attacks_excluded']==4
    assert any(e.type=='key_signature' and e.key=='C' for t in mido.MidiFile(out).tracks for e in t)


def test_role_matching_rejects_unbounded_shift_and_never_writes_partial_output(tmp_path):
    original,corrected,_=source(tmp_path)
    out=tmp_path/'rejected.mid'
    with pytest.raises(ValueError,match='role match'):
        recover_roles(corrected,original,out,shift_quarters=1,onset_tolerance=F(1,48),end_tolerance=F(3,10))
    assert not out.exists()


def test_indistinguishable_source_roles_require_explicit_evidence(tmp_path):
    original,corrected,_=source(tmp_path,duplicate=True)
    data=mido.MidiFile(corrected)
    data.tracks[1]=mido.MidiTrack([mido.MetaMessage('track_name',name='piano'),
        mido.Message('note_on',note=60,velocity=90),mido.Message('note_on',note=60,velocity=90),
        mido.Message('note_off',note=60,time=1920),mido.Message('note_off',note=60)])
    data.save(corrected)
    with pytest.raises(ValueError,match='role match'):
        recover_roles(corrected,original,tmp_path/'ambiguous.mid',shift_quarters=0,onset_tolerance=0,end_tolerance=0)


def test_analysis_uses_chord_track_with_explicit_root_choice_and_exact_intervals(tmp_path):
    _,corrected,xml=source(tmp_path)
    events,regions,proof=read_events(corrected,index_musicxml(xml.read_bytes()))
    assert len(events)==len(regions)==1
    assert events[0]['root'].step=='G'
    assert events[0]['declared_bass'].step=='G'
    assert events[0]['duration']==4
    assert events[0]['source_row']['source_midi_pitches']==[55,59,62,65]
    assert proof['chord_spelling_and_root_policy'].startswith('music21')


def test_no_implicit_c_major_when_key_metadata_is_absent(tmp_path):
    _,corrected,xml=source(tmp_path,key_name=None)
    with pytest.raises(ValueError,match='opening key'):
        read_events(corrected,index_musicxml(xml.read_bytes()))


def test_metadata_key_change_splits_sustained_annotation(tmp_path):
    _,corrected,xml=source(tmp_path)
    midi=mido.MidiFile(corrected);midi.tracks[0].insert(3,mido.MetaMessage('key_signature',key='G',time=960));midi.save(corrected)
    events,regions,_=read_events(corrected,index_musicxml(xml.read_bytes()))
    assert [e['duration'] for e in events]==[2,2]
    assert [e['conventional_tonic'] for e in regions]==['C','G']


def test_staggered_annotation_releases_are_not_silently_lengthened(tmp_path):
    _,corrected,xml=source(tmp_path)
    midi=mido.MidiFile(corrected);midi.tracks[2][5].time=960;midi.tracks[2][6].time=960;midi.save(corrected)
    with pytest.raises(ValueError,match='same release'):
        read_events(corrected,index_musicxml(xml.read_bytes()))


def test_package_recomputes_role_evidence_before_adopting_melody(tmp_path):
    original,corrected,xml=source(tmp_path)
    recovered=tmp_path/'musical.mid'
    proof=recover_roles(corrected,original,recovered,shift_quarters=0,onset_tolerance=0,end_tolerance=0)
    operations=tmp_path/'operations.json';operations.write_text('{}')
    document=build_package(xml,corrected,original,recovered,operations,tmp_path/'ready',work_id='cl-fixture',
        policy_version='test',normalization={},role_proof=proof)
    assert document['work']['profile']=='complete-score'
    midi=mido.MidiFile(recovered);midi.tracks[1][0].name='PIANO';midi.save(recovered)
    with pytest.raises(ValueError,match='recomputed source facts'):
        build_package(xml,corrected,original,recovered,operations,tmp_path/'rejected',work_id='cl-fixture',
            policy_version='test',normalization={},role_proof=proof)
    assert not (tmp_path/'rejected').exists()
