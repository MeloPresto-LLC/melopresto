# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Dezrann profile checks preserve labels and select exact score coordinates."""
from dataclasses import replace
from fractions import Fraction as F
import copy

import pytest
from tools.musicxml_to_melo.dez_ready import read_events
from tools.musicxml_to_melo.ready_time import NoteAnchor, MeasureAnchor, ScoreMap

PROFILE = 'when-in-rome-quarter-offsets-v1'


def score(times=(F(0), F(1), F(2)), names=('C', 'E')):
    notes = tuple(NoteAnchor(f'n{i}', 'P1', '1', 1, 1, '1', i, a/4, (b-a)/4,
        'pitch', False, False, (), dict(step=names[i], alter=0, octave=4))
        for i, (a,b) in enumerate(zip(times,times[1:])))
    return ScoreMap(notes, (MeasureAnchor('P1',1,'1',F(0),times[-1]/4),), times[-1]/4)


def data(figure='I'):
    return dict(labels=[dict(type='Harmony',start=0,duration=2,tag=figure),
        dict(type='Tonality',start=0,duration=2,tag='C major')])


def read(payload, exact=None, **kwargs):
    return read_events(payload, score() if exact is None else exact, profile=PROFILE, **kwargs)


def test_full_extensions_and_original_nonharmonic_labels_survive():
    source=data('V[add6]')
    source['labels'].append(dict(type='Phrase',start=0,duration=2,tag='a'))
    before=copy.deepcopy(source)
    events, states, proof=read(source)
    assert events[0]['figure']=='V[add6]'
    assert {p.step for p in events[0]['declared_pitches']} == {'G','B','D','E'}
    assert events[0]['source_row']['tag']=='V[add6]'
    assert proof['retained_nonharmonic_labels']==1
    assert source==before and states[0]['mode']=='major'


def test_independently_rounded_start_and_duration_recover_exact_tuplets():
    exact=score((F(0),F(1,3),F(2,3),F(1)), ('C','E','G'))
    source=data()
    source['labels']=[dict(type='Harmony',start=s,duration=d,tag='I')
        for s,d in [(0,.333),(.333,.333),(.667,.333)]] + [dict(type='Tonality',start=0,duration=1,tag='C major')]
    events,_,proof=read(source,exact)
    assert [(e['offset'],e['duration']) for e in events]==[(F(0),F(1,3)),(F(1,3),F(1,3)),(F(2,3),F(1,3))]
    assert proof['rounding_alignment'][1]['raw_end_quarters']=='333/500'


def test_profile_and_time_alignment_never_infer_seconds_or_rescale():
    with pytest.raises(ValueError,match='profile'):
        read_events(data(),score(),profile='seconds')
    source=data()
    source['labels'][0]['start']=.02
    with pytest.raises(ValueError,match='exact score anchor'):
        read(source)


def test_ambiguous_nearby_score_anchors_require_an_explicit_choice():
    exact=score((F(0),F(1),F(10001,10000),F(2)), ('C','E','G'))
    source=data()
    source['labels'][0]['duration']=1
    with pytest.raises(ValueError,match='ambiguous'):
        read(source,exact)


def test_layer_selection_preserves_alternatives_without_averaging():
    source=data()
    source['labels'][0]['layers']=['A']
    source['labels'].append(dict(type='Harmony',start=0,duration=2,tag='V',layers=['B']))
    with pytest.raises(ValueError,match='layer'):
        read(source)
    events,_,proof=read(source,layer='A')
    assert events[0]['figure']=='I' and proof['unselected_analytical_labels']==1


def test_tonal_boundary_reinterprets_the_original_label_in_each_selected_region():
    source=data()
    source['labels'][1]['duration']=1
    source['labels'].append(dict(type='Tonality',start=1,duration=1,tag='G major'))
    events,states,_=read(source)
    assert [e['root'].step for e in events]==['C','G']
    assert [s['offset'] for s in states]==[F(0),F(1)]


def test_missing_or_overlapping_tonality_is_not_silently_filled():
    source=data()
    source['labels'][1]['duration']=1
    with pytest.raises(ValueError,match='tonal coverage'):
        read(source)
    source['labels'].append(dict(type='Tonality',start=0,duration=2,tag='G major'))
    with pytest.raises(ValueError,match='overlap'):
        read(source)


def test_terminal_continuation_requires_opt_in_and_matching_written_spelling():
    source=data()
    for row in source['labels']: row['duration']=1
    with pytest.raises(ValueError,match='before the score'):
        read(source)
    events,_,proof=read(source,allow_terminal_continuation=True)
    assert events[-1]['duration']==2
    assert proof['terminal_continuation']['observed_tail_segments']==1
    with pytest.raises(ValueError,match='terminal notes'):
        read(source,score(names=('C','F')),allow_terminal_continuation=True)


def test_secondary_function_stays_a_chord_claim_without_automatic_modulation():
    events,states,_=read(data('V7/V'))
    assert len(states)==1 and states[0]['conventional_tonic']=='C'
    assert events[0]['function_claim']['relativeroot']=='V'
