# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Independent performance-to-notation checks, including global tempo changes."""
from fractions import Fraction as F
import mido
import pytest

from tools.musicxml_to_melo.midi_source import read_performance, verify_notation
from tools.musicxml_to_melo.ready_time import index_musicxml


def performance(path):
    midi = mido.MidiFile(ticks_per_beat=480)
    midi.tracks.append(mido.MidiTrack([
        mido.MetaMessage('set_tempo', tempo=500000),
        mido.MetaMessage('set_tempo', tempo=1000000, time=480)]))
    midi.tracks.append(mido.MidiTrack([
        mido.MetaMessage('track_name', name='MELODY'),
        mido.Message('note_on', note=60, velocity=80),
        mido.Message('note_off', note=60, time=960)]))
    midi.save(path)
    return read_performance(path)


def score(notes):
    return index_musicxml(('<score-partwise><part-list><score-part id="P1"><part-name>MELODY</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>4</divisions></attributes>' + notes + '</measure></part></score-partwise>').encode())


def note(step='C', duration=4, tie=''):
    return f'<note><pitch><step>{step}</step><octave>4</octave></pitch><duration>{duration}</duration>{tie}</note>'


def test_global_tempo_map_applies_to_tracks_without_tempo_events(tmp_path):
    p = performance(tmp_path / 'source.mid')
    assert p.seconds_to_quarters(F(1, 2)) == 1
    assert p.seconds_to_quarters(F(3, 2)) == 2
    assert p.notes[0].end == 2
    assert p.notes[0].track == 1


def test_ties_preserve_one_source_attack_and_exact_duration(tmp_path):
    p = performance(tmp_path / 'source.mid')
    s = score(note(tie='<tie type="start"/>') + note(tie='<tie type="stop"/>'))
    r = verify_notation(p, s, {1: 'P1'}, onset_tolerance=F(0), end_tolerance=F(0))
    assert r['matched_attacks'] == 1
    assert r['maximum_onset_error_quarters'] == '0'
    assert r['note_mapping'][0]['score_note_ids'] == ['P1:m1:n1', 'P1:m1:n2']


@pytest.mark.parametrize('notes,match', [
    (note() + note(), 'attack'),
    (note('D', 8), 'pitch'),
    (note(duration=7), 'timing'),
    (note(tie='<tie type="stop"/>'), 'tie'),
    (note(tie='<tie type="start"/>'), 'tie'),
])
def test_corrupted_notation_cannot_pass_source_verification(tmp_path, notes, match):
    with pytest.raises(ValueError, match=match):
        verify_notation(performance(tmp_path / 'source.mid'), score(notes), {1: 'P1'},
                        onset_tolerance=F(0), end_tolerance=F(0))


def test_timing_tolerance_is_explicit_and_never_infers_a_global_shift(tmp_path):
    p = performance(tmp_path / 'source.mid')
    s = score('<note><rest/><duration>1</duration></note>' + note(duration=8))
    with pytest.raises(ValueError, match='timing'):
        verify_notation(p, s, {1: 'P1'}, onset_tolerance=F(1, 8), end_tolerance=F(1, 8))
    r = verify_notation(p, s, {1: 'P1'}, onset_tolerance=F(1, 4), end_tolerance=F(1, 4))
    assert r['note_mapping'][0]['onset_error_quarters'] == '1/4'


def test_unclosed_source_note_and_ambiguous_repeated_note_are_refused(tmp_path):
    for events in [
        [mido.Message('note_on', note=60)],
        [mido.Message('note_on', note=60), mido.Message('note_on', note=60, time=1)],
    ]:
        m = mido.MidiFile()
        m.tracks.append(mido.MidiTrack(events))
        path = tmp_path / 'bad.mid'
        m.save(path)
        with pytest.raises(ValueError, match='note'):
            read_performance(path)


def test_explicit_fifo_pairing_keeps_both_attacks_and_records_ambiguity(tmp_path):
    midi = mido.MidiFile(ticks_per_beat=480)
    midi.tracks.append(mido.MidiTrack([mido.Message('note_on', note=60, velocity=70),
        mido.Message('note_on', note=60, velocity=90, time=480),
        mido.Message('note_off', note=60, time=240), mido.Message('note_off', note=60, time=240)]))
    path = tmp_path / 'repeated.mid'
    midi.save(path)
    p = read_performance(path, repeated_note_policy='first-in-first-out')
    assert p.overlapping_attacks == 1
    assert [(n.at, n.end, n.velocity) for n in p.notes] == [(0, F(3,2), 70), (1, 2, 90)]
