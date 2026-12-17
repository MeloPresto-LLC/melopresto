# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path

import mido
import pytest

from tools.musicxml_to_melo.symbolic_midi import normalize


def test_midi_normalization_publishes_only_after_exact_attack_comparison(tmp_path,monkeypatch):
    source=tmp_path/'source.mid';midi=mido.MidiFile(ticks_per_beat=480)
    track=mido.MidiTrack();midi.tracks.append(track)
    track.extend([mido.Message('note_on',note=60,velocity=80),mido.Message('note_off',note=60,time=1920)])
    midi.save(source)
    xml=b'''<score-partwise><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><type>whole</type></note></measure></part></score-partwise>'''
    def write(_source,output,_executable,**kwargs):
        Path(output).write_bytes(xml);return {'engine':'test replacement'}
    monkeypatch.setattr('tools.musicxml_to_melo.symbolic_midi.normalize_native',write)
    proof=normalize(source,tmp_path/'valid.musicxml',tmp_path/'Score',track_parts={0:'P1'},onset_tolerance=0,end_tolerance=0)
    assert proof['source_attacks']==1
    assert (tmp_path/'valid.musicxml').read_bytes()==xml
    def wrong(_source,output,_executable,**kwargs):
        Path(output).write_bytes(xml.replace(b'<step>C',b'<step>D'));return {}
    monkeypatch.setattr('tools.musicxml_to_melo.symbolic_midi.normalize_native',wrong)
    with pytest.raises(ValueError,match='inventory'):
        normalize(source,tmp_path/'invalid.musicxml',tmp_path/'Score',track_parts={0:'P1'},onset_tolerance=0,end_tolerance=0)
    assert not (tmp_path/'invalid.musicxml').exists()
