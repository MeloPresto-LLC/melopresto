# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Audio predictions retain their inputs and cannot declare recovered notation."""
from pathlib import Path
from types import SimpleNamespace
import json

import pytest

from tools.musicxml_to_melo.audio_source import transcribe_basic_pitch


def test_model_outputs_are_evidence_and_never_self_certify(tmp_path,monkeypatch):
    source=tmp_path/'source.wav';source.write_bytes(b'frozen audio')
    runtime=tmp_path/'runtime';runtime.mkdir()
    monkeypatch.setattr('tools.musicxml_to_melo.audio_source.runtime_identity',lambda _:dict(model='frozen',runtime_sha256='same'))
    def run(args,**kwargs):
        request=json.loads(Path(args[-1]).read_text());out=Path(request['output'])
        assert request['parameters']['onset_threshold']==.5
        for name in ('prediction.mid','model-output.npz'):(out/name).write_bytes(b'raw model artifact')
        (out/'note-events.json').write_text('[]')
        (out/'worker-receipt.json').write_text(json.dumps(dict(note_events=0)))
        return SimpleNamespace(returncode=0,stdout='model log')
    monkeypatch.setattr('tools.musicxml_to_melo.audio_source.subprocess.run',run)
    result=transcribe_basic_pitch(source,tmp_path/'result',runtime=runtime)
    assert result['status']=='unverified-transcription'
    assert result['ready_for_analysis'] is False
    assert result['predicted_capabilities']==['pitched notes','pitch bends']
    assert (tmp_path/'result/source.wav').read_bytes()==source.read_bytes()
    assert {a['path'] for a in result['artifacts']} >= {'prediction.mid','model-output.npz','note-events.json'}


def test_failed_or_changed_model_run_keeps_diagnostics_and_cannot_replace_output(tmp_path,monkeypatch):
    source=tmp_path/'source.wav';source.write_bytes(b'audio')
    runtime=tmp_path/'runtime';runtime.mkdir()
    monkeypatch.setattr('tools.musicxml_to_melo.audio_source.runtime_identity',lambda _:dict(runtime_sha256='same'))
    monkeypatch.setattr('tools.musicxml_to_melo.audio_source.subprocess.run',lambda *a,**k:SimpleNamespace(returncode=1,stdout='model failed'))
    result=transcribe_basic_pitch(source,tmp_path/'failed',runtime=runtime)
    assert result['status']=='transcription-failed' and result['ready_for_analysis'] is False
    assert (tmp_path/'failed/model.log').read_text()=='model failed'
    with pytest.raises(ValueError,match='must be new'):
        transcribe_basic_pitch(source,tmp_path/'failed',runtime=runtime)
    def changed(*args,**kwargs):
        source.write_bytes(b'changed audio')
        return SimpleNamespace(returncode=1,stdout='changed during run')
    monkeypatch.setattr('tools.musicxml_to_melo.audio_source.subprocess.run',changed)
    with pytest.raises(ValueError,match='changed'):
        transcribe_basic_pitch(source,tmp_path/'changed',runtime=runtime)
    receipt=json.loads((tmp_path/'changed/transcription-receipt.json').read_text())
    assert receipt['dependencies_unchanged'] is False
    assert receipt['ready_for_analysis'] is False


def test_nonfinite_parameters_fail_before_creating_output(tmp_path):
    source=tmp_path/'source.wav';source.write_bytes(b'audio')
    for key in ('minimum_note_length','midi_tempo','minimum_frequency','maximum_frequency'):
        for value in (float('inf'),float('nan')):
            output=tmp_path/(key+str(value))
            with pytest.raises(ValueError,match='finite'):
                transcribe_basic_pitch(source,output,runtime=tmp_path/'absent-runtime',parameters={key:value})
            assert not output.exists()
