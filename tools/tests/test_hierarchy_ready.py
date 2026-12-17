# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Exact source clocks, trailing silence, independent attacks and analysis evidence."""
from dataclasses import replace
from fractions import Fraction as F

import pytest

from tools.musicxml_to_melo.hierarchy_ready import read_source, normalize_melody, verify_melody, build_package
from tools.musicxml_to_melo.ready_time import index_musicxml
from tools.musicxml_to_melo.ready_validate import validate_package


def source(tmp_path):
    folder = tmp_path / 'source'
    folder.mkdir()
    files = {'melody.txt': '0 4\n60 14\n62 6\n',
             'finalized_chord.txt': 'C:maj [0, 4, 7] 0 4\nG:7 [2, 5, 7, 11] 7 4\n',
             'analyzed_key.txt': 'C:maj\n', 'tempo.txt': '90\n',
             'human_label1.txt': 'A2\n', 'human_label2.txt': 'A1a1\n'}
    for name, contents in files.items():
        (folder / name).write_text(contents)
    return folder


def test_two_source_clocks_and_distinct_analyst_phrases_remain_exact(tmp_path):
    data = read_source(source(tmp_path))
    assert data['duration'] == 8
    assert [(r['at'], r['end']) for r in data['melody']] == [(0, 1), (1, F(9, 2)), (F(9, 2), 6)]
    assert [(r['at'], r['end']) for r in data['chords']] == [(0, 4), (4, 8)]
    assert [len(r['segments']) for r in data['phrases']] == [1, 2]
    assert data['phrases'][1]['segments'][1] == dict(label='a', at=F(4), end=F(8))


def test_normalization_preserves_attacks_ties_and_explicit_trailing_silence(tmp_path):
    data = read_source(source(tmp_path))
    path = tmp_path / 'score.musicxml'
    receipt = normalize_melody(data, path)
    score = index_musicxml(path.read_bytes())
    assert score.duration == 2
    assert receipt['verification']['matched_attacks'] == 2
    assert receipt['trailing_rest_quarters'] == '2'
    notes = [n for n in score.notes if n.kind == 'pitch']
    assert len(notes) == 3
    damaged = replace(score, notes=tuple(replace(n, ties=()) if n.ties else n for n in score.notes))
    with pytest.raises(ValueError, match='attack|tie'):
        verify_melody(data, damaged)


def test_complete_lead_sheet_retains_all_source_evidence(tmp_path):
    folder = source(tmp_path)
    document = build_package(folder, tmp_path / 'ready', work_id='hierarchy-fixture', policy_version='test-v1')
    package = validate_package(tmp_path / 'ready')
    assert document['work']['coverage'] == 'complete-work'
    assert document['work']['profile'] == 'lead-sheet'
    assert package.score.duration == 2
    assert len(document['harmonies']) == 2
    assert document['candidate_stack']['history']['complete_work'] is True
    resources = document['resources']
    assert {'source-melody', 'source-keys', 'source-tempo', 'source-human-label-1', 'source-human-label-2'} <= {r['id'] for r in resources}
    assert (tmp_path / 'ready' / 'analysis.txt').read_bytes() == (folder / 'finalized_chord.txt').read_bytes()


@pytest.mark.parametrize('name,contents,match', [
    ('melody.txt', '60 0\n', 'positive'),
    ('finalized_chord.txt', 'C:maj [0, 3, 7] 0 8\n', 'members'),
    ('finalized_chord.txt', 'C:maj [0, 4, 7] 7 8\n', 'bass'),
    ('analyzed_key.txt', 'C:maj\nG:maj\n', 'unlocated'),
    ('human_label1.txt', 'A3\n', 'outside'),
])
def test_inconsistent_source_requires_an_explicit_correction(tmp_path, name, contents, match):
    folder = source(tmp_path)
    (folder / name).write_text(contents)
    with pytest.raises(ValueError, match=match):
        read_source(folder)


def test_unknown_chord_keeps_explicit_no_label_and_all_melody(tmp_path):
    folder = source(tmp_path)
    (folder / 'finalized_chord.txt').write_text('N [] -1 4\nG:7 [2, 5, 7, 11] 7 4\n')
    document = build_package(folder, tmp_path / 'ready', work_id='no-chord', policy_version='test-v1')
    assert document['harmonies'][0]['kind'] == 'no-chord'
    assert document['harmonies'][0]['observed_note_ids']


def test_documented_source_parser_error_preserves_claims_and_selects_standard_label(tmp_path):
    folder = source(tmp_path)
    (folder / 'finalized_chord.txt').write_text('C:maj7 [0, 4, 7, 10] 0 4\nC:maj9 [0, 2, 4, 7, 10] 0 4\n')
    data = read_source(folder)
    assert data['chords'][0]['members'] == (0, 4, 7, 10)
    assert data['chords'][0]['member_decision']['selected'] == [0, 4, 7, 11]
    assert data['chords'][1]['member_decision']['selected'] == [0, 2, 4, 7, 11]
    document = build_package(folder, tmp_path / 'ready', work_id='source-parser-error', policy_version='test-v1')
    assert len(document['harmonies']) == 2


def test_source_bass_column_preserves_published_inversion(tmp_path):
    folder = source(tmp_path)
    (folder / 'finalized_chord.txt').write_text('C:maj/3 [0, 4, 7] 4 8\n')
    data = read_source(folder)
    assert data['chords'][0]['bass'] == 4


def test_original_empty_bass_no_chord_row_is_accepted(tmp_path):
    folder = source(tmp_path)
    (folder / 'finalized_chord.txt').write_text('N []  4\nG:7 [2, 5, 7, 11] 7 4\n')
    data = read_source(folder)
    assert data['chords'][0]['bass'] is None
