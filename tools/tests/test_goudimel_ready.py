# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The published modern edition must match every declared source transformation."""
from dataclasses import replace
import json

from music21 import instrument, meter, note, stream
import pytest

from tools.musicxml_to_melo.goudimel_ready import select_work, verify_modern, prepare_source
from tools.musicxml_to_melo.ready_time import index_musicxml


def item():
    return dict(psalm_number=1, title='Fixture', orig_bass='C2', orig_key=False,
        mod_trans=2, mod_sharps=2, clefs=['G2','C3','C4','F4'],
        tenor='C1 D1 E1', superius='g1 a1 b1', contra='G1 A1 B1', bassus='CC1 DD1 EE1')


def score(path):
    s = stream.Score()
    for number, pitches in enumerate([['D4','E4','F#4'], ['A4','B4','C#5'], ['A3','B3','C#4'], ['D2','E2','F#2']], 1):
        p = stream.Part(id=f'P{number}')
        inst = instrument.Instrument()
        inst.partId = p.id
        p.insert(0, inst)
        p.insert(0, meter.TimeSignature('4/4'))
        for name, duration in zip(pitches, [2,2,4], strict=True):
            p.append(note.Note(name,quarterLength=duration))
        s.insert(0,p)
    s.write('musicxml',fp=path)
    return index_musicxml(path.read_bytes())


def test_explicit_selection_rejects_missing_notes_and_duplicate_work_ids(tmp_path):
    path = tmp_path/'release.json'
    path.write_text(json.dumps([dict(psalm_number=2,title='metadata only'),item()]))
    chosen, proof = select_work(path,1)
    assert chosen == item()
    assert proof['object_index'] == 1
    with pytest.raises(ValueError,match='complete.*parts'):
        select_work(path,2)
    path.write_text(json.dumps([item(),item()]))
    with pytest.raises(ValueError,match='one unique'):
        select_work(path,1)


def test_every_voice_follows_reordering_transposition_and_final_note_recipe(tmp_path):
    exact = score(tmp_path/'score.musicxml')
    proof = verify_modern(item(),exact)
    assert proof['matched_attacks'] == 12
    assert proof['parts'][0]['source_role'] == 'tenor'
    assert proof['parts'][0]['transposition_semitones'] == 14
    assert proof['parts'][1]['source_role'] == 'superius'
    assert proof['duration_quarters'] == '8'
    broken = replace(exact,notes=tuple(replace(n,pitch=n.pitch | dict(octave='5')) if n.part=='P1' and n.kind=='pitch' else n for n in exact.notes))
    with pytest.raises(ValueError,match='attacks|pitch'):
        verify_modern(item(),broken)


def test_final_note_extension_is_checked_separately_from_uniform_scaling(tmp_path):
    exact = score(tmp_path/'score.musicxml')
    altered = replace(exact,notes=tuple(replace(n,duration=n.duration/2) if n.at==1 else n for n in exact.notes))
    with pytest.raises(ValueError,match='duration|attacks'):
        verify_modern(item(),altered)


def test_existing_published_score_avoids_running_a_converter(tmp_path):
    release = tmp_path/'release.json'
    release.write_text(json.dumps([item()]))
    published = tmp_path/'published.musicxml'
    score(published)
    result = tmp_path/'normalized.musicxml'
    receipt = prepare_source(release,1,result,published_score=published)
    assert receipt['route'] == 'reuse-published-modern-score'
    assert result.read_bytes()
    assert receipt['verification']['matched_attacks'] == 12
