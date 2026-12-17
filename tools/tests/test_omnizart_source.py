# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The drum worker retains intermediate evidence and its limited output profile."""
import json
from pathlib import Path
import pytest
from tools.musicxml_to_melo.omnizart_source import transcribe_drums


def test_drum_output_keeps_raw_classes_and_cannot_self_certify(tmp_path,monkeypatch):
    source=tmp_path/'sample.wav';source.write_bytes(b'audio')
    monkeypatch.setattr('tools.musicxml_to_melo.omnizart_source.identity',lambda *a:dict(source='same',model='same'))
    def execute(command,env,timeout):
        request=json.loads(Path(command[-1]).read_text());out=Path(request['output'])
        assert timeout==600 and env['PYTHONNOUSERSITE']=='1'
        for name in ('prediction.mid','features.npz','predictions.npz','note-events.json','worker-receipt.json'):
            (out/name).write_text('raw unchanged evidence')
        return 0,'original model log'
    monkeypatch.setattr('tools.musicxml_to_melo.omnizart_source._execute',execute)
    result=transcribe_drums(source,tmp_path/'out',python=tmp_path/'bin/python',project=tmp_path/'project',model=tmp_path/'model')
    assert result['status']=='unverified-transcription' and result['ready_for_analysis'] is False
    assert result['midi_instruments']==[35,38,42]
    assert len(result['artifacts'])==5
    assert (tmp_path/'out/source.wav').read_bytes()==source.read_bytes()
    with pytest.raises(ValueError,match='new'):
        transcribe_drums(source,tmp_path/'out',python=tmp_path/'bin/python',project=tmp_path/'project',model=tmp_path/'model')


def test_drum_failure_and_changed_source_keep_diagnostics(tmp_path,monkeypatch):
    source=tmp_path/'sample.wav';source.write_bytes(b'audio')
    monkeypatch.setattr('tools.musicxml_to_melo.omnizart_source.identity',lambda *a:dict(source='same'))
    monkeypatch.setattr('tools.musicxml_to_melo.omnizart_source._execute',lambda *a,**k:(1,'failed'))
    args=dict(python=tmp_path/'bin/python',project=tmp_path/'project',model=tmp_path/'model')
    result=transcribe_drums(source,tmp_path/'failed',**args)
    assert result['status']=='transcription-failed'
    def changed(*a,**k):source.write_bytes(b'changed');return 0,'changed input'
    monkeypatch.setattr('tools.musicxml_to_melo.omnizart_source._execute',changed)
    with pytest.raises(ValueError,match='changed'):
        transcribe_drums(source,tmp_path/'changed',**args)
    assert json.loads((tmp_path/'changed/transcription-receipt.json').read_text())['dependencies_unchanged'] is False
