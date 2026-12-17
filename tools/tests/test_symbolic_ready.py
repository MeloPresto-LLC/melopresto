# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
from fractions import Fraction as F
from pathlib import Path

from lxml import etree
import pytest

from tools.musicxml_to_melo.symbolic_ready import analyze, build_package

FIXTURE=Path(__file__).parent/'fixtures/stock_musicxml_c_major.musicxml'


def score_file(tmp_path, *, second_key=True, mode=True):
    root=etree.parse(str(FIXTURE)).getroot()
    for h in root.findall('.//harmony'):h.getparent().remove(h)
    # Two successive source chords and a lyric, with a real mid-measure key.
    measure=root.find('part/measure')
    note=measure.findall('note')[-1]
    note.find('pitch/step').text='G'
    note.find('pitch/octave').text='4'
    if second_key:
        attrs=etree.fromstring(b'<attributes><key><fifths>1</fifths><mode>major</mode></key></attributes>')
        measure.insert(list(measure).index(note),attrs)
    if not mode:
        for m in root.findall('.//key/mode'):m.getparent().remove(m)
    lyric=etree.SubElement(note,'lyric');etree.SubElement(lyric,'text').text='Sing'
    path=tmp_path/'source.musicxml';path.write_bytes(etree.tostring(root))
    return path


def test_declared_midmeasure_keys_and_original_notation_survive(tmp_path):
    source=score_file(tmp_path)
    events,regions,decisions,proof=analyze(source,work_id='fixture')
    assert [(r['offset'],r['conventional_tonic']) for r in regions]==[(0,'C'),(2,'G')]
    assert len(decisions)==1 and decisions[0].state_change
    assert [(e['offset'],e['duration']) for e in events]==[(0,2),(2,2)]
    assert events[0]['root'].step=='C'
    assert proof['source_note_count']==4
    document=build_package(source,tmp_path/'ready',work_id='fixture',melody_part='P1',policy_version='test')
    assert len(document['tonal_candidates'])==1
    assert b'<text>Sing</text>' in (tmp_path/'ready/score.musicxml').read_bytes()
    assert len([n for n in document['anchors']['score_map']['notes'] if n['kind']=='pitch'])==4


def test_undeclared_mode_has_an_operational_choice_and_retained_profile_disagreement(tmp_path):
    source=score_file(tmp_path,second_key=False,mode=False)
    _,regions,_,proof=analyze(source,work_id='fixture')
    assert regions[0]['mode'] in ('major','minor')
    assert len(proof['windows'][0]['profiles']['algorithms'])==4
    assert proof['windows'][0]['selection']['reason']


def test_missing_signature_does_not_require_a_student_to_choose(tmp_path):
    source=score_file(tmp_path,second_key=False)
    root=etree.parse(str(source))
    for k in root.findall('.//key'):k.getparent().remove(k)
    source.write_bytes(etree.tostring(root))
    _,regions,_,proof=analyze(source,work_id='fixture')
    assert regions[0]['mode'] in ('major','minor')
    assert proof['windows'][0]['selection']['selected_tonic']==regions[0]['conventional_tonic']


def test_conflicting_simultaneous_keys_are_a_specific_polytonal_contract_error(tmp_path):
    source=score_file(tmp_path)
    root=etree.parse(str(source));attributes=root.find('.//attributes')
    attributes.append(etree.fromstring(b'<key><fifths>2</fifths><mode>major</mode></key>'))
    source.write_bytes(etree.tostring(root))
    with pytest.raises(ValueError,match='simultaneous key'):
        analyze(source,work_id='fixture')


def test_duration_weighting_uses_exact_sounding_overlap(tmp_path):
    source=score_file(tmp_path)
    events,_,_,_=analyze(source,work_id='fixture')
    assert sum(e['duration'] for e in events)==F(4)
    assert events[1]['kind']=='no-chord'
    assert events[1]['source_row']['observed_written_pitches'][0]['step']=='G'
    assert events[1]['source_row']['observed_note_ids']==['P1:m1:n4']


def test_later_confirmation_does_not_erase_or_retime_rejected_candidate(tmp_path,monkeypatch):
    source=score_file(tmp_path,second_key=False)
    root=etree.parse(str(source));part=root.find('part');base=part.find('measure')
    for number in (2,3):
        added=etree.fromstring(etree.tostring(base));added.set('number',str(number))
        for k in added.findall('.//key'):k.getparent().remove(k)
        if number==3:
            attrs=added.find('attributes');attrs.append(etree.fromstring(b'<key><fifths>1</fifths><mode>major</mode></key>'))
        part.append(added)
    source.write_bytes(etree.tostring(root))
    def weak_profile(_):
        return dict(algorithms=[dict(algorithm=n,tonic='G',mode='major') for n in ('a','b','c','d')],
            winner=dict(tonic='G',mode='major'),agreement=0.5,median_margin=0.01)
    monkeypatch.setattr('tools.musicxml_to_melo.symbolic_ready._profiles',weak_profile)
    events,regions,choices,_=analyze(source,work_id='fixture')
    assert [r['offset'] for r in regions]==[0,4,8]
    assert [d.state_change for d in choices]==[False,True]
    document=build_package(source,tmp_path/'ready',work_id='fixture',melody_part='P1',policy_version='test')
    assert len(document['tonal_candidates'])==2
    assert [d['adopt'] for d in document['decisions'] if d['dimension']=='tonal']==[False,True]
    assert [r['offset'] for r in document['provenance']['parameters']['selected_regions']]==['0','8']


def test_one_part_may_supply_mode_omitted_by_other_parts(tmp_path):
    source=score_file(tmp_path,second_key=False)
    root=etree.parse(str(source));other=etree.fromstring(etree.tostring(root.find('part')));other.set('id','P2')
    for mode in other.findall('.//key/mode'):mode.getparent().remove(mode)
    root.getroot().append(other)
    entry=etree.SubElement(root.find('part-list'),'score-part',id='P2');etree.SubElement(entry,'part-name').text='Second part'
    source.write_bytes(etree.tostring(root))
    _,regions,_,_=analyze(source,work_id='fixture')
    assert regions[0]['mode']=='major'


def test_historical_signature_without_mode_does_not_override_pitched_evidence():
    from tools.musicxml_to_melo.symbolic_ready import _choose
    profiles=dict(algorithms=[dict(tonic='G',mode='minor') for _ in range(4)])
    selected,reason=_choose(profiles,(-1,None))
    assert selected.tonic.name=='G' and selected.mode=='minor'
    assert reason


def test_pitch_class_profile_does_not_respell_a_written_d_flat_triad(tmp_path,monkeypatch):
    source=score_file(tmp_path,second_key=False)
    root=etree.parse(str(source))
    for signature in root.findall('.//key'):
        signature.getparent().remove(signature)
    spellings=[('D',-1),('F',0),('A',-1),('D',-1)]
    for value,(step,alter) in zip(root.findall('.//note/pitch'),spellings,strict=True):
        value.find('step').text=step
        old=value.find('alter')
        if old is not None:value.remove(old)
        if alter:
            accidental=etree.Element('alter');accidental.text=str(alter);value.insert(1,accidental)
    source.write_bytes(etree.tostring(root))
    def pitch_class_profile(_):
        return dict(algorithms=[dict(algorithm=n,tonic='C#',mode='major') for n in ('a','b','c','d')],
            winner=dict(tonic='C#',mode='major'),agreement=1.,median_margin=1.)
    monkeypatch.setattr('tools.musicxml_to_melo.symbolic_ready._profiles',pitch_class_profile)
    events,regions,_,proof=analyze(source,work_id='spelled-key')
    assert regions[0]['conventional_tonic']=='D-'
    assert events[0]['root'].step=='D' and events[0]['root'].alter==-1
    assert proof['windows'][0]['profiles']['algorithms'][0]['tonic']=='C#'
    document=build_package(source,tmp_path/'ready',work_id='spelled-key',
                           melody_part='P1',policy_version='spelled-profile-test')
    assert document['candidate_stack']['opening']['id'].startswith('D:-1:')


def test_different_historical_part_signatures_remain_separate_evidence(tmp_path):
    source=score_file(tmp_path,second_key=False,mode=False)
    root=etree.parse(str(source));other=etree.fromstring(etree.tostring(root.find('part')));other.set('id','P2')
    other.find('.//key/fifths').text='-1'
    root.getroot().append(other)
    entry=etree.SubElement(root.find('part-list'),'score-part',id='P2');etree.SubElement(entry,'part-name').text='Historical bass'
    source.write_bytes(etree.tostring(root))
    _,regions,_,proof=analyze(source,work_id='fixture')
    assert regions[0]['mode'] in ('major','minor')
    assert [(c['part'],c['fifths']) for c in proof['windows'][0]['declaration'][2]]==[('P1',0),('P2',-1)]


def test_silent_symbolic_span_uses_the_declared_range_in_shared_kernel(tmp_path):
    source=tmp_path/'silent.musicxml'
    source.write_text('''<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Voice</part-name></score-part></part-list><part id="P1">
    <measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths><mode>major</mode></key><time><beats>4</beats><beat-type>4</beat-type></time></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><type>whole</type></note></measure>
    <measure number="2"><attributes><key><fifths>1</fifths><mode>major</mode></key></attributes><note><rest/><duration>4</duration><type>whole</type></note></measure>
    <measure number="3"><attributes><key><fifths>0</fifths><mode>major</mode></key></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><type>whole</type></note></measure>
    </part></score-partwise>''')
    ranges={('P1',1):dict(low_key=41,high_key=79,vocal_role=None)}
    document=build_package(source,tmp_path/'ready',work_id='silent',melody_part='P1',policy_version='test',empty_span_ranges=ranges)
    assert document['configurations'][0]['empty_span_range']==ranges['P1',1]
    from tools.musicxml_to_melo.ready_validate import validate_package
    derived=validate_package(tmp_path/'ready').derived
    silent=derived['staves'][0]['configurations'][1]['configuration']['extent']
    assert silent['lower']==silent['upper']
