# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Complete analytical boundary controls, independent of corpus readers."""

from copy import deepcopy
from fractions import Fraction
import hashlib
import json

import pytest

from tools.musicxml_to_melo.modulation_stack import Context, ModulationHistory
from tools.musicxml_to_melo.ready_kernel import default_configuration
from tools.musicxml_to_melo.ready_time import index_musicxml, rational

SCORE = b'''<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Voice</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>2</divisions><key><fifths>0</fifths></key><time><beats>2</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>
<note id="c"><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><type>quarter</type><lyric><text>Keep</text></lyric></note>
<note id="e"><pitch><step>E</step><octave>4</octave></pitch><duration>2</duration><type>quarter</type><lyric><text>words</text></lyric></note>
</measure></part></score-partwise>'''


def time(n, d=1):
    return rational(Fraction(n, d))


def decision(identifier, dimension, at, selected_id=None):
    result = dict(id=identifier, dimension=dimension, at=at, revision=1,
                  policy_version='test-policy-1', reason='Independent fixture selection',
                  evidence_ids=['score'], confidence=1.0)
    if selected_id is not None:
        result['selected_id'] = selected_id
    return result


def complete_package(path):
    config = default_configuration()
    config['mode_rotation'] = 0
    config['tonic_ambit'] = None
    context = Context('C-major', 'reference-D4', 'white', 'Do')
    history = ModulationHistory(context, complete_work=True)
    document = {
        'schema': 'melopresto.melo-ready.v1',
        'work': dict(id='fixture', movement_id='one', edition_id='test', title='Complete boundary', coverage='complete-work', profile='complete-score'),
        'resources': [dict(id='score', role='standard-score', uri='score.musicxml', sha256=hashlib.sha256(SCORE).hexdigest(), producer=dict(name='test', version='1'))],
        'anchors': dict(score_resource_id='score', score_map=index_musicxml(SCORE).to_json(), source_maps=[], occurrence_map=[]),
        'reference_timeline': dict(initial_pitch=dict(step='D', alter=0, octave=4), relative_key_changes=[]),
        'configurations': [dict(id='voice', part='P1', staff=1, states=[dict(at=time(0), context_id=context.id, decision_id='opening', configuration=config)])],
        'roles': dict(melody_note_ids=['c', 'e'], unpitched='preserve', staves=[dict(part='P1', staff=1, target_instrument='jammer')]),
        'harmonies': [dict(id='h1', start=time(0), end=time(1, 2), decision_id='harmony-1', kind='chord',
            root=dict(step='C', alter=0, octave=4), bass=dict(step='C', alter=0, octave=4),
            members=[dict(step=s, alter=0, octave=4) for s in ('C', 'E', 'G')], additions=[], omissions=[],
            application_base=None, function=dict(shape_root='Do', borrowed_from_mode=None),
            source=dict(label='I', resource_id='score'), observed_note_ids=['c', 'e'], staff_id='voice')],
        'candidate_stack': dict(opening=context.__dict__, home=None, history=history.candidate_stack()),
        'decisions': [decision('opening', 'configuration', time(0), context.id), decision('harmony-1', 'harmony', time(0), 'h1')],
        'derivation_policy': dict(kernel_contract='melopresto.melo-ready-derivation.v1', naming_contract='melo.chord-evidence.v1', melody_scope='explicit source melody',
            ambit_reference=dict(staff_id='voice', at=time(0)), extent='kernel-fit-source-notes', spelling='preserve-source', source_pitch_treatment='written-pitch-evidence'),
        'provenance': dict(producer='independent test', policy_version='test-policy-1', tools=[dict(name='fixture', version='1')], parameters={}, evidence_ids=['score'], associated_mei_id=None),
        'tonal_candidates': [], 'tuning_trajectories': [],
    }
    (path / 'score.musicxml').write_bytes(SCORE)
    write(path, document)
    return document


def write(path, document):
    (path / 'melo-ready.json').write_text(json.dumps(document))


def held_note_package(path):
    """One unchanged half note spans a new harmony and reference at beat two."""
    from dataclasses import asdict
    from tools.musicxml_to_melo.modulation_stack import Candidate, Decision
    from lxml import etree
    document = complete_package(path)
    root = etree.fromstring(SCORE)
    notes = root.findall('.//note')
    notes[1].getparent().remove(notes[1])
    notes[0].find('duration').text = '4'
    notes[0].find('type').text = 'half'
    source = etree.tostring(root)
    (path / 'score.musicxml').write_bytes(source)
    document['resources'][0]['sha256'] = hashlib.sha256(source).hexdigest()
    document['anchors']['score_map'] = index_musicxml(source).to_json()
    document['roles']['melody_note_ids'] = ['c']
    opening = Context(**document['candidate_stack']['opening'])
    later = Context('later', 'reference-G4', opening.collection_id, opening.mode_id)
    history = ModulationHistory(opening, complete_work=True)
    history.add_candidate(Candidate('departure', Fraction(1, 4), later, ('score',)))
    chosen = decision('departure', 'tonal', time(1, 4))
    chosen.update(evaluated_source=opening.id, evaluated_destination=later.id, adopt=True, dependencies=[])
    history.select(Decision('departure', 1, opening.id, later.id, Fraction(1, 4), True,
                            chosen['policy_version'], chosen['reason']))
    document['tonal_candidates'] = [dict(id='departure', at=time(1, 4), context=asdict(later), evidence=['score'])]
    document['decisions'].append(chosen)
    document['candidate_stack']['history'] = history.candidate_stack()
    document['reference_timeline']['relative_key_changes'] = [dict(at=time(1, 4), n_per=1, n_gen=-1, decision_id='departure')]
    states = document['configurations'][0]['states']
    states.append(deepcopy(states[0]) | dict(at=time(1, 4), context_id=later.id, decision_id='departure'))
    first = document['harmonies'][0]
    first.update(end=time(1, 4), observed_note_ids=['c'])
    second = deepcopy(first)
    second.update(id='h2', start=time(1, 4), end=time(1, 2), decision_id='harmony-2')
    document['harmonies'].append(second)
    document['decisions'].append(decision('harmony-2', 'harmony', time(1, 4), 'h2'))
    write(path, document)
    return document


def test_held_note_keeps_one_source_occurrence_across_a_reference_change(tmp_path):
    from tools.musicxml_to_melo.ready_validate import validate_package
    held_note_package(tmp_path)
    package = validate_package(tmp_path)
    assert len(package.derived['notes']) == 1
    first, second = (name['evidence']['observations'][0]['observation']['notes'][0] for name in package.names)
    assert (first['n_per'], first['n_gen']) == (1, -2)
    assert (second['n_per'], second['n_gen']) == (0, -1)
    assert first['height'] == pytest.approx(second['height'])


def test_complete_package_derives_canonical_state_and_preserves_source(tmp_path):
    from tools.musicxml_to_melo.ready_validate import validate_package
    complete_package(tmp_path)
    result = validate_package(tmp_path)
    assert result.source == SCORE
    assert result.receipt['ready'] is True
    assert len(result.derived['notes']) == 2
    assert result.derived['tonic_ambit'] in ('tonic-bounded', 'tonic-centered')
    assert result.derived['staves'][0]['configurations'][0]['configuration']['tonic_ambit'] is not None


def continuous_tuning_package(path):
    document = complete_package(path)
    document['tuning_trajectories'] = [dict(id='retune', start=time(0), end=time(1, 2),
        staff_id='voice', generator_start_cents=700., generator_end_cents=696.,
        interpolation='linear', control_points=[], decision_id='select-retune')]
    document['decisions'].append(decision('select-retune', 'tuning', time(0), 'retune'))
    write(path, document)
    return document


def test_continuous_tuning_preserves_exact_source_and_emits_selected_curve(tmp_path):
    from lxml import etree
    from tools.musicxml_to_melo.ready_validate import validate_package
    from tools.musicxml_to_melo.ready_writer import render_package
    continuous_tuning_package(tmp_path)
    package = validate_package(tmp_path)
    rendered, _ = render_package(package)
    assert index_musicxml(rendered).to_json() == index_musicxml(SCORE).to_json()
    tree = etree.fromstring(rendered)
    segment = tree.find('.//{urn:melopresto:musicxml:5}segment')
    assert segment is not None
    assert segment.get('start-cents') == '700.0'
    assert segment.get('end-cents') == '696.0'
    assert segment.get('duration-divisions') == '4'
    assert package.derived['notes'][1]['sounding']['frequency_hz'] > 0


@pytest.mark.parametrize('defect', ['decision', 'staff', 'overlap', 'curve-start', 'linear-controls'])
def test_continuous_tuning_refuses_unselected_or_contradictory_curves(tmp_path, defect):
    from tools.musicxml_to_melo.ready_validate import validate_package
    document = continuous_tuning_package(tmp_path)
    curve = document['tuning_trajectories'][0]
    if defect == 'decision': curve['decision_id'] = 'absent'
    elif defect == 'staff': curve['staff_id'] = 'absent'
    elif defect == 'overlap': document['tuning_trajectories'].append(deepcopy(curve))
    elif defect == 'curve-start': curve['generator_start_cents'] = 699.
    else: curve['control_points'] = [dict(time=0.5, value_cents=698.)]
    write(tmp_path, document)
    with pytest.raises(ValueError):
        validate_package(tmp_path)


@pytest.mark.parametrize(('mutation', 'fault'), [
    ('unknown', 'schema'), ('missing_tuning', 'schema'), ('unreduced_time', 'reduced'),
    ('overlap', 'harmonic coverage'), ('gap', 'harmonic coverage'),
    ('choice', 'selected'), ('evidence', 'evidence'), ('history', 'candidate history'),
    ('late_state', 'opening'), ('duplicate_state', 'strictly'), ('observation', 'observation'),
    ('tonal_context', 'context'), ('reference_choice', 'reference'),
])
def test_incomplete_or_inconsistent_analysis_never_becomes_ready(tmp_path, mutation, fault):
    from tools.musicxml_to_melo.ready_validate import validate_package
    document = complete_package(tmp_path)
    if mutation == 'unknown': document['surprise'] = True
    elif mutation == 'missing_tuning': del document['configurations'][0]['states'][0]['configuration']['generator_cents']
    elif mutation == 'unreduced_time': document['harmonies'][0]['start'] = dict(numerator=0, denominator=2)
    elif mutation == 'overlap': document['harmonies'].append(deepcopy(document['harmonies'][0]) | dict(id='h2'))
    elif mutation == 'gap':
        document['harmonies'][0]['end'] = time(1, 4)
        document['harmonies'][0]['observed_note_ids'] = ['c']
    elif mutation == 'choice': document['decisions'][1]['selected_id'] = 'other'
    elif mutation == 'evidence': document['decisions'][1]['evidence_ids'] = ['missing']
    elif mutation == 'history': document['candidate_stack']['history']['open_frames'] = ['fabricated']
    elif mutation == 'late_state': document['configurations'][0]['states'][0]['at'] = time(1, 4)
    elif mutation == 'duplicate_state': document['configurations'][0]['states'] *= 2
    elif mutation == 'observation': document['harmonies'][0]['observed_note_ids'] = ['missing']
    elif mutation == 'tonal_context': document['configurations'][0]['states'][0]['context_id'] = 'missing'
    elif mutation == 'reference_choice': document['reference_timeline']['relative_key_changes'] = [dict(at=time(1, 4), n_per=0, n_gen=1, decision_id='harmony-1')]
    write(tmp_path, document)
    with pytest.raises(ValueError, match=fault):
        validate_package(tmp_path)


def test_default_configuration_cannot_leak_a_previous_callers_tuning():
    altered = default_configuration()
    altered['generator_cents'] = 720
    assert default_configuration()['generator_cents'] == 700


def test_shared_writer_preserves_notes_and_lyrics_and_emits_selected_notation(tmp_path):
    from lxml import etree
    from tools.musicxml_to_melo.ready_writer import render_package
    from tools.musicxml_to_melo.ready_validate import validate_package
    package = tmp_path / 'package'
    package.mkdir()
    complete_package(package)
    output = tmp_path / 'result.musicxml'
    contents, _ = render_package(validate_package(package))
    output.write_bytes(contents)
    root = etree.parse(str(output))
    ns = {'m': 'urn:melopresto:musicxml:5'}
    assert root.xpath('count(//m:reference-timeline)', namespaces=ns) == 1
    assert root.xpath('count(//note/m:pitch)', namespaces=ns) == 2
    assert root.xpath('//lyric/text/text()') == ['Keep', 'words']
    assert root.xpath('//m:chord-name/text()', namespaces=ns) == ['Do5']
    assert root.xpath('//m:tonic-ambit/text()', namespaces=ns)


def test_chord_evidence_uses_quarter_note_time_at_the_score_boundary(tmp_path):
    from tools.musicxml_to_melo.ready_validate import validate_package
    from tools.musicxml_to_melo.ready_naming import derive_names
    document = complete_package(tmp_path)
    first = document['harmonies'][0]
    first.update(end=time(1, 4), observed_note_ids=['c'])
    second = deepcopy(first)
    second.update(id='h2', start=time(1, 4), end=time(1, 2),
                  decision_id='harmony-2', observed_note_ids=['e'])
    document['harmonies'].append(second)
    document['decisions'].append(decision('harmony-2', 'harmony', time(1, 4), 'h2'))
    write(tmp_path, document)
    names = derive_names(validate_package(tmp_path))
    # Melo-Ready uses whole notes; the existing chord-evidence/Score
    # contract uses quarter notes. Check an offset as well as a duration.
    for ordinal, result in enumerate(names):
        evidence = result['evidence']
        expected = dict(offset=str(ordinal), duration='1')
        assert evidence['interval'] == expected
        assert {key: evidence['analysis'][key] for key in expected} == expected
        assert [observation['interval'] for observation in evidence['observations']] == [expected]


def test_final_publication_validates_before_replacing_previous_output(tmp_path):
    from tools.musicxml_to_melo.ready_writer import convert_package
    from tools.musicxml_to_melo.preanalyzed_satb import discover_musicxml_melo_root
    try:
        schema = discover_musicxml_melo_root()
    except FileNotFoundError:
        pytest.skip('Separate MusicXML schema repository is absent on this host')
    package = tmp_path / 'package'
    package.mkdir()
    complete_package(package)
    output = tmp_path / 'result.musicxml'
    receipt = convert_package(package, output, musicxml_melo_root=schema)
    assert receipt['source_preserved'] is True
    from tools.musicxml_to_melo.execution_identity import cache_key
    assert receipt['cache_key'] == cache_key(receipt['package_sha256'], receipt['execution'])
    assert set(receipt['execution']) == {'schema', 'kernel', 'adapters', 'schemas', 'musicxml_validation', 'runtime'}
    assert all(v['passed'] for v in receipt['validation'].values())
    document = json.loads((package / 'melo-ready.json').read_text())
    document['harmonies'][0]['decision_id'] = 'absent'
    write(package, document)
    previous = output.read_bytes()
    with pytest.raises(ValueError):
        convert_package(package, output)
    assert output.read_bytes() == previous

def test_finer_analytical_time_preserves_original_note_divisions(tmp_path):
    from lxml import etree
    from tools.musicxml_to_melo.ready_validate import validate_package
    from tools.musicxml_to_melo.ready_writer import render_package
    document = complete_package(tmp_path)
    first = document['harmonies'][0]
    first['end'] = time(1, 16)
    first['observed_note_ids'] = ['c']
    second = deepcopy(first)
    second.update(id='h2', start=time(1, 16), end=time(1, 2), decision_id='harmony-2', observed_note_ids=['c', 'e'])
    document['harmonies'].append(second)
    document['decisions'].append(decision('harmony-2', 'harmony', time(1, 16), 'h2'))
    write(tmp_path, document)
    rendered, _ = render_package(validate_package(tmp_path))
    assert index_musicxml(rendered) == index_musicxml(SCORE)
    root = etree.fromstring(rendered)
    assert root.xpath('//note/duration/text()') == ['2', '2']
    assert root.xpath('//attributes/divisions/text()') == ['2', '4', '2']
    from tools.musicxml_to_melo.native_batch import _snapshot
    output = tmp_path / 'fractional.musicxml'
    output.write_bytes(rendered)
    assert [h[2] for h in _snapshot(output)['chords']] == ['0', '1/4']
