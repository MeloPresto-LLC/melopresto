# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
import pytest

from tools.musicxml_to_melo.audio_evaluation import compare_notes


def event(pitch,start,end,drum=False):
    return dict(pitch=pitch,start=start,end=end,is_drum=drum)


def test_matching_is_one_to_one_and_keeps_octave_and_percussion_distinctions():
    expected=[event(60,0,.5),event(60,0,.5),event(36,1,1.1,True)]
    predicted=[event(60,.01,.51),event(72,.01,.51),event(36,1,1.1)]
    result=compare_notes(expected,predicted,onset_tolerance=.08,release_tolerance=.15)
    assert result['pitch_onset_matches']==1
    assert result['missing_reference_indices']==[1,2]
    assert result['extra_prediction_indices']==[1,2]
    assert result['complete_note_coverage'] is False


def test_note_ending_errors_remain_visible_after_pitch_onset_success():
    result=compare_notes([event(60,0,.5)],[event(60,.01,.8)],onset_tolerance=.08,release_tolerance=.15)
    assert result['precision']==result['recall']==1
    assert result['pitch_onset_release_matches']==0
    assert result['complete_note_coverage'] is False
    with pytest.raises(ValueError,match='finite'):
        compare_notes([event(60,0,float('nan'))],[],onset_tolerance=.08,release_tolerance=.15)


def test_sparse_polyphony_matches_independently_of_prediction_order():
    expected=[event(60,0,.5),event(64,0,1),event(60,.6,1)]
    actual=[event(60,.61,1.01),event(64,.01,1.01),event(60,.01,.51)]
    result=compare_notes(expected,actual,onset_tolerance=.08,release_tolerance=.15)
    assert result['complete_note_coverage'] is True
    assert [(p['reference'],p['prediction']) for p in result['matches']]==[(0,2),(1,1),(2,0)]


def test_simultaneous_unisons_match_release_lengths_independent_of_list_order():
    reference=[dict(pitch=60,start=0.,end=.2,is_drum=False),dict(pitch=60,start=0.,end=.8,is_drum=False)]
    result=compare_notes(reference,list(reversed(reference)),onset_tolerance=.08,release_tolerance=.1)
    assert result['pitch_onset_matches']==2
    assert result['pitch_onset_release_matches']==2
    assert result['complete_note_coverage'] is True
