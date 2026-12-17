# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Independent preservation and refusal oracles for Melo-Ready transport."""

from fractions import Fraction
import hashlib
import json

import pytest

from tools.musicxml_to_melo.ready_time import ScoreMapError, index_musicxml
from tools.musicxml_to_melo.ready_package import PackageError, verify_score_package


SCORE = b'''<score-partwise version="4.0">
<part-list><score-part id="P1"><part-name>Voice</part-name></score-part>
<score-part id="P2"><part-name>Percussion</part-name></score-part></part-list>
<part id="P1"><measure number="0" implicit="yes"><attributes><divisions>3</divisions></attributes>
<note id="pickup"><pitch><step>C</step><octave>4</octave></pitch><duration>3</duration><voice>1</voice><tie type="start"/></note></measure>
<measure number="1"><attributes><divisions>6</divisions></attributes>
<note id="grace"><grace/><pitch><step>D</step><octave>4</octave></pitch><voice>1</voice></note>
<note id="upper"><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><tie type="stop"/><time-modification><actual-notes>3</actual-notes><normal-notes>2</normal-notes></time-modification></note>
<note id="chord"><chord/><pitch><step>E</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice></note>
<backup><duration>4</duration></backup>
<note id="lower"><pitch><step>G</step><octave>3</octave></pitch><duration>6</duration><voice>2</voice><staff>2</staff></note>
<forward><duration>6</duration></forward><barline location="right"><repeat direction="backward"/></barline>
</measure><measure number="2"><note><rest/><duration>6</duration><voice>1</voice></note></measure></part>
<part id="P2"><measure number="0" implicit="yes"><attributes><divisions>2</divisions></attributes>
<note><unpitched><display-step>C</display-step><display-octave>5</display-octave></unpitched><duration>2</duration></note></measure>
<measure number="1"><note><rest/><duration>4</duration></note></measure>
<measure number="2"><note><rest/><duration>2</duration></note></measure></part>
</score-partwise>'''


def test_exact_pickup_polyphony_tuplets_grace_percussion_and_written_repeat():
    score = index_musicxml(SCORE)
    notes = {n.id: n for n in score.notes}
    assert score.duration == Fraction(1)
    assert notes['pickup'].at == 0
    assert notes['pickup'].duration == Fraction(1, 4)
    assert notes['upper'].at == Fraction(1, 4)
    assert notes['upper'].duration == Fraction(1, 6)
    assert notes['chord'].at == notes['upper'].at
    assert notes['lower'].at == notes['upper'].at
    assert notes['lower'].voice == '2'
    assert notes['lower'].staff == 2
    assert notes['grace'].duration == 0
    assert notes['grace'].grace and notes['grace'].order < notes['upper'].order
    assert notes['pickup'].ties == ('start',)
    assert notes['upper'].ties == ('stop',)
    assert len(score.notes) == 9  # Written events, never silently unfold the repeat.
    assert sum(n.kind == 'unpitched' for n in score.notes) == 1
    assert score.measures[2].at == Fraction(3, 4)
    assert index_musicxml(SCORE).to_json() == score.to_json()


@pytest.mark.parametrize(('before', 'after', 'fault'), [
    (b'<divisions>3</divisions>', b'<divisions>0</divisions>', 'divisions'),
    (b'<duration>3</duration>', b'<duration>1.5</duration>', 'integer'),
    (b'<backup><duration>4</duration>', b'<backup><duration>40</duration>', 'before measure'),
    (b'id="upper"', b'id="pickup"', 'duplicate'),
    (b'<grace/>', b'<grace/><duration>1</duration>', 'grace'),
    (b'<voice>2</voice>', b'<voice>2</voice><chord/>', 'chord'),
])
def test_invalid_alignment_fails_before_any_output(before, after, fault):
    with pytest.raises(ScoreMapError, match=fault):
        index_musicxml(SCORE.replace(before, after, 1))


def test_divisions_change_preserves_fractional_cursor():
    source = b'''<score-partwise><part-list><score-part id="P"><part-name>P</part-name></score-part></part-list>
    <part id="P"><measure number="1"><attributes><divisions>3</divisions></attributes>
    <note><rest/><duration>1</duration></note><attributes><divisions>6</divisions></attributes>
    <note><rest/><duration>1</duration></note></measure></part></score-partwise>'''
    score = index_musicxml(source)
    assert score.notes[1].at == Fraction(1, 12)
    assert score.duration == Fraction(1, 8)


def test_missing_part_measure_cannot_silently_shift_later_music():
    source = SCORE.replace(b'<measure number="0" implicit="yes"><attributes><divisions>2</divisions></attributes>', b'<measure number="9"><attributes><divisions>2</divisions></attributes>')
    with pytest.raises(ScoreMapError, match='measure alignment'):
        index_musicxml(source)


def package(tmp_path):
    (tmp_path / 'score.musicxml').write_bytes(SCORE)
    data = {
        'schema': 'melopresto.melo-ready.v1',
        'resources': [{'id': 'score', 'role': 'standard-score', 'uri': 'score.musicxml',
                       'sha256': hashlib.sha256(SCORE).hexdigest(),
                       'producer': {'name': 'independent transport test', 'version': '1'}}],
        'anchors': {'score_resource_id': 'score', 'score_map': index_musicxml(SCORE).to_json()},
        'roles': {'melody_note_ids': ['pickup', 'upper'], 'unpitched': 'preserve',
                  'staves': [{'part': p, 'staff': s, 'target_instrument': 'jammer'}
                             for p, s in [('P1', 1), ('P1', 2), ('P2', 1)]]},
    }
    write_package(tmp_path, data)
    return data


def write_package(path, data):
    (path / 'melo-ready.json').write_text(json.dumps(data))


def test_package_binds_source_bytes_exact_anchors_and_selected_melody(tmp_path):
    package(tmp_path)
    result = verify_score_package(tmp_path)
    assert result['note_events'] == 9
    assert result['melody_notes'] == 2
    assert result['checks'] == ['resource-digests', 'exact-score-map', 'melody-and-staff-links']
    assert 'ready' not in result  # These checks do not establish musical completeness.


@pytest.mark.parametrize(('mutation', 'fault'), [
    ('source', 'digest'), ('anchor', 'score map'), ('melody', 'pitched note'),
    ('missing_melody', 'melody'), ('duplicate_melody', 'duplicate'),
    ('staff', 'staff assignments'), ('instrument', 'jammer'),
    ('resource', 'duplicate resource'), ('score_alias', 'score_resource_id'),
])
def test_package_refuses_stale_or_incomplete_source_links(tmp_path, mutation, fault):
    data = package(tmp_path)
    if mutation == 'source':
        (tmp_path / 'score.musicxml').write_bytes(SCORE.replace(b'<step>C</step>', b'<step>B</step>', 1))
    elif mutation == 'anchor':
        data['anchors']['score_map']['notes'][0]['at']['numerator'] = 1
    elif mutation == 'melody':
        data['roles']['melody_note_ids'] = ['P2:m1:n1']
    elif mutation == 'missing_melody':
        data['roles']['melody_note_ids'] = []
    elif mutation == 'duplicate_melody':
        data['roles']['melody_note_ids'].append('pickup')
    elif mutation == 'staff':
        data['roles']['staves'].pop()
    elif mutation == 'instrument':
        data['roles']['staves'][0]['target_instrument'] = 'piano'
    elif mutation == 'resource':
        data['resources'].append(data['resources'][0])
    elif mutation == 'score_alias':
        data['anchors']['score_resource_id'] = 'unrelated-score'
    write_package(tmp_path, data)
    with pytest.raises(PackageError, match=fault):
        verify_score_package(tmp_path)


@pytest.mark.parametrize('uri', ['../outside.musicxml', '%2e%2e/outside.musicxml', '/tmp/outside.musicxml', 'file:///tmp/outside.musicxml'])
def test_standard_score_cannot_escape_the_package(tmp_path, uri):
    data = package(tmp_path)
    data['resources'][0]['uri'] = uri
    write_package(tmp_path, data)
    with pytest.raises(PackageError, match='package'):
        verify_score_package(tmp_path)


def test_symlink_cannot_substitute_an_external_score(tmp_path):
    directory = tmp_path / 'package'
    directory.mkdir()
    package(directory)
    outside = tmp_path / 'outside.musicxml'
    outside.write_bytes(SCORE)
    (directory / 'score.musicxml').unlink()
    (directory / 'score.musicxml').symlink_to(outside)
    with pytest.raises(PackageError, match='package'):
        verify_score_package(directory)


def test_external_evidence_requires_explicit_local_binding_and_digest(tmp_path):
    data = package(tmp_path)
    evidence = tmp_path / 'downloaded-analysis.json'
    evidence.write_bytes(b'analysis evidence')
    data['resources'].append({'id': 'analysis', 'role': 'source-analysis',
        'uri': 'https://example.org/analysis.json', 'sha256': hashlib.sha256(evidence.read_bytes()).hexdigest(),
        'producer': {'name': 'corpus', 'version': 'pinned-revision'}})
    write_package(tmp_path, data)
    with pytest.raises(PackageError, match='explicit local binding'):
        verify_score_package(tmp_path)
    assert verify_score_package(tmp_path, external_resources={'analysis': evidence})['resources'] == 2
