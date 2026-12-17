# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Complete excerpt transport: exact melody, declared harmony and coverage."""
import json
from copy import deepcopy
from fractions import Fraction as F

import pytest

from tools.musicxml_to_melo.hooktheory_ready import build_package, normalize_excerpt, verify_melody, select_excerpt
from tools.musicxml_to_melo.ready_time import index_musicxml
from tools.musicxml_to_melo.ready_validate import validate_package
from tools.musicxml_to_melo.ready_writer import convert_package


def excerpt():
    return dict(hooktheory=dict(id='example', artist='fixture', song='explicit-excerpt'),
        annotations=dict(num_beats=8, meters=[dict(beat=0, beats_per_bar=4, beat_unit=4)],
            keys=[dict(beat=0, tonic_pitch_class=2, scale_degree_intervals=[2, 2, 1, 2, 2, 2]),
                  dict(beat=6, tonic_pitch_class=7, scale_degree_intervals=[2, 2, 1, 2, 2, 2])],
            melody=[dict(onset=1, offset=2.5, octave=0, pitch_class=6),
                    dict(onset=3.5, offset=5, octave=0, pitch_class=9),
                    dict(onset=6, offset=8, octave=0, pitch_class=7)],
            harmony=[dict(onset=0, offset=4, root_pitch_class=2, root_position_intervals=[4, 3], inversion=0),
                     dict(onset=4, offset=8, root_pitch_class=7, root_position_intervals=[4, 3], inversion=1)]))


def test_exact_excerpt_selection_keeps_release_identity_and_never_selects_population(tmp_path):
    import gzip
    import hashlib
    release = tmp_path / 'release.json.gz'
    release.write_bytes(gzip.compress(json.dumps({'example': excerpt(), 'other': {'unused': True}}).encode()))
    selected = tmp_path / 'selected.json'
    proof = select_excerpt(release, 'example', selected)
    assert json.loads(selected.read_text()) == excerpt()
    assert proof['release_sha256'] == hashlib.sha256(release.read_bytes()).hexdigest()
    assert proof['object_key'] == 'example'
    with pytest.raises(ValueError, match='absent'):
        select_excerpt(release, '*', tmp_path / 'all.json')


def test_normalizer_preserves_tied_melody_spelling_register_and_exact_times(tmp_path):
    path = tmp_path / 'source.musicxml'
    receipt = normalize_excerpt(excerpt(), path)
    score = index_musicxml(path.read_bytes())
    pitched = [n for n in score.notes if n.kind == 'pitch']
    assert score.duration == 2
    assert [(n.at, n.duration, n.pitch['step'], F(n.pitch['alter']), int(n.pitch['octave'])) for n in pitched] == [
        (F(1, 4), F(3, 8), 'F', 1, 4), (F(7, 8), F(1, 8), 'A', 0, 4),
        (F(1), F(1, 4), 'A', 0, 4), (F(3, 2), F(1, 2), 'G', 0, 4)]
    assert receipt['source_melody_events'] == 3
    assert receipt['register']['base_octave'] == 4
    assert receipt['accompaniment_notes_generated'] == 0
    assert verify_melody(excerpt(), score)['matched_melody_events'] == 3
    from dataclasses import replace
    damaged = replace(score, notes=tuple(replace(n, ties=()) if n.ties else n for n in score.notes))
    with pytest.raises(ValueError, match='tie'):
        verify_melody(excerpt(), damaged)


def test_source_chord_without_function_does_not_invent_a_shape_root(tmp_path):
    item = excerpt()
    item['annotations']['harmony'][0]['root_position_intervals'] = [7, 7, 7]
    source = tmp_path / 'excerpt.json'
    source.write_text(json.dumps(item))
    document = build_package(source, tmp_path / 'ready', work_id='stacked-fifths', policy_version='test-v1')
    assert document['harmonies'][0]['function'] is None


def test_package_declares_excerpt_and_keeps_key_change_inside_chord(tmp_path):
    source = tmp_path / 'excerpt.json'
    source.write_text(json.dumps(excerpt()))
    document = build_package(source, tmp_path / 'ready', work_id='hook-fixture', policy_version='test-v1')
    package = validate_package(tmp_path / 'ready')
    assert document['work']['coverage'] == 'excerpt'
    assert document['work']['profile'] == 'lead-sheet'
    assert document['candidate_stack']['home'] is None
    assert document['candidate_stack']['history']['complete_work'] is False
    assert len(document['harmonies']) == 3
    assert len(document['tonal_candidates']) == 1
    assert package.score.duration == 2
    assert json.loads((tmp_path / 'ready' / 'analysis.json').read_text()) == excerpt()


def test_excerpt_reaches_final_writer_with_separate_schema_checkout(tmp_path):
    from tools.musicxml_to_melo.preanalyzed_satb import discover_musicxml_melo_root
    try:
        schema = discover_musicxml_melo_root()
    except FileNotFoundError:
        pytest.skip('Separate MusicXML schema repository is absent on this host')
    source = tmp_path / 'excerpt.json'
    source.write_text(json.dumps(excerpt()))
    build_package(source, tmp_path / 'ready', work_id='hook-fixture', policy_version='test-v1')
    receipt = convert_package(tmp_path / 'ready', tmp_path / 'final.musicxml', musicxml_melo_root=schema)
    assert len(receipt['harmonies']) == 3


def test_melodic_pickup_without_a_chord_remains_explicit_no_chord(tmp_path):
    item = excerpt()
    item['annotations']['harmony'][0]['onset'] = 2
    source = tmp_path / 'excerpt.json'
    source.write_text(json.dumps(item))
    d = build_package(source, tmp_path / 'ready', work_id='pickup', policy_version='test-v1')
    assert d['harmonies'][0]['kind'] == 'no-chord'
    assert d['harmonies'][0]['observed_note_ids']
    assert 'unspecified' in d['harmonies'][0]['source']['label']


@pytest.mark.parametrize('change,match', [
    (lambda a: a['melody'][1].update(onset=2), 'overlap'),
    (lambda a: a['melody'][0].update(offset=9), 'outside'),
    (lambda a: a['meters'][0].update(beat=1), 'opening meter'),
    (lambda a: a['keys'][0].update(scale_degree_intervals=[2,2,2,2,2,1]), 'diatonic'),
])
def test_normalizer_refuses_inconsistent_source_instead_of_repairing_silently(tmp_path, change, match):
    item = deepcopy(excerpt())
    change(item['annotations'])
    with pytest.raises(ValueError, match=match):
        normalize_excerpt(item, tmp_path / 'score.musicxml')
