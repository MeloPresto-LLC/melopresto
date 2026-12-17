# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
from fractions import Fraction as F

from lxml import etree
from music21 import chord, meter, note, stream
import pytest

from tools.musicxml_to_melo.symbolic_source import normalize, verify_score


ABC = '''X:1
T:Unselected tune
M:4/4
L:1/4
K:C
C D E F |

X:2
T:Pickup and internal pickup
M:2/4
L:1/16
K:D
f-f | a3-a g3-g | f4 d2 :| f-f | a4 g2 |]
'''


def test_abc_requires_explicit_tune_and_preserves_internal_pickup(tmp_path):
    source=tmp_path/'tunes.abc';source.write_text(ABC)
    with pytest.raises(ValueError,match='tune number'):
        normalize(source,tmp_path/'absent.musicxml',format='abc')
    proof=normalize(source,tmp_path/'score.musicxml',format='abc',number=2)
    assert proof['selection']=={'number':2}
    assert proof['duration_quarters']=='6'
    root=etree.parse(str(tmp_path/'score.musicxml'))
    assert root.findtext('.//work-title')=='Pickup and internal pickup'
    assert len(root.findall('.//barline/repeat'))==1
    assert proof['matched_pitched_segments']==12
    assert source.read_text()==ABC


def test_source_comparison_detects_changed_note_before_publication(tmp_path,monkeypatch):
    source=tmp_path/'tunes.abc';source.write_text(ABC)
    from tools.musicxml_to_melo import symbolic_source
    original=symbolic_source._write
    def corrupt(score,path):
        original(score,path)
        root=etree.parse(str(path));root.find('.//note/pitch/step').text='C'
        path.write_bytes(etree.tostring(root))
    monkeypatch.setattr(symbolic_source,'_write',corrupt)
    with pytest.raises(ValueError,match='source note'):
        normalize(source,tmp_path/'score.musicxml',format='abc',number=2)
    assert not (tmp_path/'score.musicxml').exists()


def polyphonic_score():
    score=stream.Score();part=stream.Part(id='original-part');score.append(part)
    measure=stream.Measure(number=1);part.append(measure);measure.append(meter.TimeSignature('4/4'))
    for identity,values in [('upper',['C5','D5']),('lower',['C4','D4'])]:
        voice=stream.Voice(id=identity);measure.insert(0,voice)
        for value in values:
            n=note.Note(value,quarterLength=2);n.addLyric('Sing');voice.append(n)
    return score


def test_voice_and_lyric_identity_survives_export(tmp_path,monkeypatch):
    from tools.musicxml_to_melo import symbolic_source
    source=tmp_path/'source.krn';source.write_text('source retained')
    monkeypatch.setattr(symbolic_source.converter,'parse',lambda *a,**k:polyphonic_score())
    proof=normalize(source,tmp_path/'score.musicxml',format='humdrum')
    assert proof['matched_pitched_segments']==4
    assert proof['matched_lyrics']==4
    assert proof['voice_count']==2
    contents=(tmp_path/'score.musicxml').read_bytes()
    root=etree.fromstring(contents)
    root.findall('.//note/voice')[-1].text=root.findall('.//note/voice')[0].text
    with pytest.raises(ValueError,match='voice'):
        verify_score(etree.tostring(root),proof)
    root=etree.fromstring(contents);root.find('.//lyric/text').text='Changed'
    with pytest.raises(ValueError,match='lyric'):
        verify_score(etree.tostring(root),proof)


def test_chord_members_keep_independent_ids_and_graces(tmp_path,monkeypatch):
    from tools.musicxml_to_melo import symbolic_source
    source=tmp_path/'source.krn';source.write_text('source retained')
    score=stream.Score();part=stream.Part();score.append(part)
    measure=stream.Measure(number=1);part.append(measure);measure.append(meter.TimeSignature('4/4'))
    measure.append(note.Note('D4').getGrace())
    measure.append(chord.Chord(['C4','E4','G4'],quarterLength=4))
    monkeypatch.setattr(symbolic_source.converter,'parse',lambda *a,**k:score)
    proof=normalize(source,tmp_path/'score.musicxml',format='humdrum')
    assert proof['matched_pitched_segments']==4
    assert sum(n['grace'] for n in proof['notes'])==1
    assert len({n['id'] for n in proof['notes']})==4
    assert F(proof['duration_quarters'])==4


def test_existing_output_and_unsupported_format_are_unchanged(tmp_path):
    source=tmp_path/'tunes.abc';source.write_text(ABC)
    target=tmp_path/'score.musicxml';target.write_text('previous valid output')
    with pytest.raises(ValueError,match='new'):
        normalize(source,target,format='abc',number=2)
    assert target.read_text()=='previous valid output'
    with pytest.raises(ValueError,match='format'):
        normalize(source,tmp_path/'absent.musicxml',format='midi')


def test_legacy_abc_different_pitch_ties_become_recorded_slurs(tmp_path):
    source=tmp_path/'legacy.abc';source.write_text(ABC.replace('f-f','f-g'))
    with pytest.raises(ValueError,match='different pitches'):
        normalize(source,tmp_path/'strict.musicxml',format='abc',number=2)
    proof=normalize(source,tmp_path/'legacy.musicxml',format='abc',number=2,
        tie_policy='abc-legacy-slurs')
    assert len(proof['tie_corrections'])==2
    root=etree.parse(str(tmp_path/'legacy.musicxml'))
    assert len(root.findall('.//slur[@type="start"]'))==2
    assert len(root.findall('.//tie[@type="start"]'))==2
    assert proof['tie_corrections'][0]['reason']


def test_jrp_dotted_ternary_note_keeps_dot_and_exact_duration(tmp_path):
    source=tmp_path/'ternary.krn'
    source.write_text('**kern\n*M3/1\n=1\n3.c\n6d\n3e\n3f\n3d\n3%2g\n3e\n3f#\n==\n*-\n')
    proof=normalize(source,tmp_path/'score.musicxml',format='humdrum')
    root=etree.parse(str(tmp_path/'score.musicxml'))
    first=root.find('.//note')
    assert first.findtext('type')=='half'
    assert len(first.findall('dot'))==1
    assert first.findtext('time-modification/actual-notes')=='3'
    assert first.findtext('time-modification/normal-notes')=='2'
    assert proof['duration_quarters']=='12'
    assert proof['tuplet_corrections'][0]['duration_quarters']=='2'
    assert root.findall('.//note')[2].find('notations/tuplet[@type="stop"]') is not None


def test_mei_retains_source_note_ids_accidentals_and_syllables(tmp_path):
    source=tmp_path/'source.mei'
    source.write_text('''<mei xmlns="http://www.music-encoding.org/ns/mei" meiversion="4.0.1">
    <music><body><mdiv><score><scoreDef meter.count="4" meter.unit="4">
    <staffGrp><staffDef n="1" label="Cantus" clef.shape="G" clef.line="2" key.sig="0"/></staffGrp>
    </scoreDef><section><measure n="1"><staff n="1"><layer n="1">
    <note xml:id="source-c" pname="c" oct="4" dur="2" accid="s"><verse n="1"><syl wordpos="i">Mu</syl></verse></note>
    <note xml:id="source-d" pname="d" oct="4" dur="4"><verse n="1"><syl wordpos="t">sic</syl></verse></note>
    <rest xml:id="source-rest" dur="4"/>
    </layer></staff></measure></section></score></mdiv></body></music></mei>''')
    proof=normalize(source,tmp_path/'source.musicxml',format='mei')
    assert [n['source_id'] for n in proof['notes']]==['source-c','source-d','source-rest']
    assert proof['notes'][0]['pitch']==['C','1',4]
    assert proof['matched_pitched_segments']==2 and proof['matched_rest_segments']==1
    assert proof['matched_lyrics']==2
    assert proof['notes'][0]['lyrics']==[dict(number='1',text='Mu',syllabic='begin')]


def test_explicit_mei_transposition_has_a_recorded_concert_pitch_mapping(tmp_path):
    source=tmp_path/'tenor.mei'
    source.write_text('''<mei xmlns="http://www.music-encoding.org/ns/mei" meiversion="4.0.1">
    <music><body><mdiv><score><scoreDef meter.count="4" meter.unit="4">
    <staffGrp><staffDef n="1" label="Tenor" clef.shape="G" clef.line="2" trans.diat="-7" trans.semi="-12"/></staffGrp>
    </scoreDef><section><measure n="1"><staff n="1"><layer n="1">
    <note xml:id="written-c" pname="c" oct="4" dur="1"/>
    </layer></staff></measure></section></score></mdiv></body></music></mei>''')
    proof=normalize(source,tmp_path/'concert.musicxml',format='mei',pitch_policy='concert')
    assert proof['notes'][0]['pitch']==['C','0',3]
    assert proof['pitch_mappings']==[dict(source_id='written-c',written=['C','0',4],concert=['C','0',3])]
    assert not etree.parse(str(tmp_path/'concert.musicxml')).findall('.//transpose')
