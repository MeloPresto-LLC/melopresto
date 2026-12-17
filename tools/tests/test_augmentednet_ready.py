# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
import hashlib
from pathlib import Path

import pytest

from tools.musicxml_to_melo.augmentednet_ready import read_events
from tools.musicxml_to_melo.ready_time import index_musicxml

FIXTURE=Path(__file__).parent/'fixtures/stock_musicxml_c_major.musicxml'


def prediction():
    return dict(schema='melopresto.augmentednet-inference.v1',source_sha256=hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
        selected=[dict(offset_quarters='0',governing_key='C',tonicized_key='C',roman_figure='I',chord_label='C',confidence={}),
            dict(offset_quarters='2',governing_key='C',tonicized_key='G',roman_figure='V/V',chord_label='D',confidence={}),
            dict(offset_quarters='3',governing_key='C',tonicized_key='C',roman_figure='I',chord_label='C',confidence={})])


def test_network_applied_key_is_a_retained_candidate_not_automatic_modulation():
    events,regions,decisions,proof=read_events(prediction(),index_musicxml(FIXTURE.read_bytes()),work_id='fixture')
    assert [r['conventional_tonic'] for r in regions]==['C','G','C']
    assert [d.state_change for d in decisions]==[False,False]
    assert events[1]['root'].step=='D'
    assert events[1]['conventional_tonic']=='C'
    assert proof['clock']=='Exact model frame quarter-note offsets; no transposition or time rescaling'


def test_governing_key_change_becomes_a_distinct_selected_state():
    data=prediction();data['selected'][1]['governing_key']='G';data['selected'][1]['roman_figure']='V'
    _,regions,decisions,_=read_events(data,index_musicxml(FIXTURE.read_bytes()),work_id='fixture')
    assert [d.state_change for d in decisions]==[True,True]
    assert [r['offset'] for r in regions]==[0,2,3]


def test_network_time_must_cover_the_actual_source_without_rescaling():
    data=prediction();data['selected'][0]['offset_quarters']='1'
    with pytest.raises(ValueError,match='opening'):
        read_events(data,index_musicxml(FIXTURE.read_bytes()),work_id='fixture')
    data=prediction();data['selected'][-1]['offset_quarters']='5'
    with pytest.raises(ValueError,match='outside'):
        read_events(data,index_musicxml(FIXTURE.read_bytes()),work_id='fixture')


def test_minor_flat_seventh_uses_the_producers_cautionary_accidental_profile():
    data=prediction()
    data['selected']=[dict(offset_quarters='0',governing_key='a',tonicized_key='G',
        roman_figure='V7/bVII',chord_label='D7',confidence={})]
    events,_,_,_=read_events(data,index_musicxml(FIXTURE.read_bytes()),work_id='fixture')
    assert events[0]['root'].step=='D' and events[0]['root'].alter==0
    assert {p.step for p in events[0]['declared_pitches']}=={'D','F','A','C'}
