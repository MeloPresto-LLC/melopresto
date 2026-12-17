# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
from fractions import Fraction as F
import json
import mido
import pytest

from tools.musicxml_to_melo.pop909_ready import read_events, build_package, source_track_parts, normalize_performance
from tools.musicxml_to_melo.midi_source import read_performance
from tools.musicxml_to_melo.ready_time import index_musicxml


def fixture(tmp):
    midi = mido.MidiFile(ticks_per_beat=480)
    midi.tracks.append(mido.MidiTrack([mido.MetaMessage('set_tempo', tempo=500000)]))
    midi.tracks.append(mido.MidiTrack([mido.MetaMessage('track_name', name='MELODY'),
        mido.Message('note_on', note=60, velocity=90), mido.Message('note_off', note=60, time=1920)]))
    mid = tmp / 'source.mid'
    midi.save(mid)
    score = tmp / 'source.musicxml'
    score.write_text('<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Piano, MELODY</part-name><score-instrument id="I1"><instrument-name>Piano</instrument-name></score-instrument></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><type>whole</type></note></measure></part></score-partwise>')
    chords, keys = tmp / 'chord_midi.txt', tmp / 'key_audio.txt'
    chords.write_text('0 1 C:maj\n1 2 G:7/5\n')
    keys.write_text('0.1 1 C:maj\n1 2 G:maj\n')
    return mid, score, chords, keys


def test_harte_spelling_inversion_and_selected_key_alignment(tmp_path):
    mid, source, chords, keys = fixture(tmp_path)
    events, regions, evidence = read_events(read_performance(mid), chords, keys, index_musicxml(source.read_bytes()))
    assert regions[1]['offset'] == 2
    assert events[1]['declared_bass'].step == 'D'
    assert [(p.step, p.alter) for p in events[1]['declared_pitches']] == [('G', 0), ('B', 0), ('D', 0), ('F', 0)]
    assert evidence['key_alignment'][1]['selected_quarters'] == '2'
    assert events[1]['source_row']['label'] == 'G:7/5'


def test_package_keeps_performance_and_operational_modulation_choice(tmp_path):
    mid, source, chords, keys = fixture(tmp_path)
    d = build_package(source, mid, chords, keys, tmp_path / 'ready', work_id='pop-fixture', policy_version='test')
    assert d['work']['profile'] == 'complete-score'
    assert len(d['tonal_candidates']) == 1
    assert any(r['id'] == 'source-performance' for r in d['resources'])
    proof = json.loads((tmp_path / 'ready' / 'midi-verification.json').read_text())
    assert proof['matched_attacks'] == 1


def test_audio_key_change_requires_a_nearby_midi_harmony_anchor(tmp_path):
    mid, source, chords, keys = fixture(tmp_path)
    keys.write_text('0 9 C:maj\n9 10 G:maj\n')
    with pytest.raises(ValueError, match='key.*align'):
        read_events(read_performance(mid), chords, keys, index_musicxml(source.read_bytes()))


def test_no_chord_and_unannotated_gaps_do_not_invent_accompaniment(tmp_path):
    mid, source, chords, keys = fixture(tmp_path)
    chords.write_text('0.5 1 N\n1 1.5 C:maj\n')
    keys.write_text('0 2 C:maj\n')
    events, _, _ = read_events(read_performance(mid), chords, keys, index_musicxml(source.read_bytes()))
    assert [e['kind'] for e in events] == ['no-chord', 'no-chord', 'chord', 'no-chord']
    assert sum(e['duration'] for e in events) == 4


def test_track_identity_cannot_silently_swap_melody_and_accompaniment(tmp_path):
    mid, source, _, _ = fixture(tmp_path)
    assert source_track_parts(read_performance(mid), source.read_bytes()) == {1:'P1'}
    with pytest.raises(ValueError, match='track'):
        source_track_parts(read_performance(mid), source.read_bytes().replace(b'Piano, MELODY', b'Piano, PIANO'))


def test_final_annotation_can_cover_beyond_last_notated_release_with_receipt(tmp_path):
    mid, source, chords, keys = fixture(tmp_path)
    chords.write_text('0 1 C:maj\n1 2.5 G:7\n')
    events, _, evidence = read_events(read_performance(mid), chords, keys, index_musicxml(source.read_bytes()))
    assert sum(e['duration'] for e in events) == 4
    assert evidence['final_annotation_clip'] == {'source_end_quarters': '5', 'score_end_quarters': '4'}


def test_failed_note_verification_does_not_publish_normalized_score(tmp_path, monkeypatch):
    mid, source, _, _ = fixture(tmp_path)
    def bad_normalization(_source, output, _executable, **_kwargs):
        output.write_bytes(source.read_bytes().replace(b'<step>C</step>', b'<step>D</step>'))
        return {}
    monkeypatch.setattr('tools.musicxml_to_melo.pop909_ready.normalize', bad_normalization)
    target = tmp_path / 'rejected.musicxml'
    with pytest.raises(ValueError, match='pitch'):
        normalize_performance(mid, target, tmp_path / 'unused')
    assert not target.exists()
