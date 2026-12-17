# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
from fractions import Fraction as F

import pytest

from tools.musicxml_to_melo.harmonic_evidence import rock_expanded, treebank_evidence, validate_evidence, _rock


def test_rock_preserves_quality_inversion_rests_meter_and_fractional_key_boundary():
    rows = rock_expanded('[C] I I7 I65 . | [3/4] R | [C] I [G] V | |')
    assert [r['label'] for r in rows] == ['I', 'I7', 'I65', 'I65', 'R', 'I', 'V', 'V']
    assert [(F(r['at_quarters']), F(r['duration_quarters'])) for r in rows] == [
        (0,1),(1,1),(2,1),(3,1),(4,3),(7,F(3,2)),(F(17,2),F(3,2)),(10,3)]
    assert rows[5]['source_key'] == 'C' and rows[6]['source_key'] == 'G'
    assert rows[-1]['continuation'] is True
    assert rows[3]['continuation'] is True


@pytest.mark.parametrize('source,match', [
    ('[C] I [3/4] V |', 'meter'), ('[C] [0] I |', 'unmetered'),
    ('[C] . |', 'continuation'), ('I |', 'key'), ('[C] I', 'barline'),
])
def test_rock_rejects_missing_or_unsupported_exact_timing(source, match):
    with pytest.raises(ValueError, match=match):
        rock_expanded(source)


def test_treebank_preserves_all_topologies_and_source_location():
    tree = dict(label='C', children=[dict(label='C', children=[]), dict(label='G7', children=[])])
    item = dict(title='fixture', key='C', meter=[4,4], measures=[1,2], beats=[1,1],
                chords=['C','G7'], trees=[dict(complete_constituent_tree=tree),dict(complete_constituent_tree=tree)],
                comments='alternative hierarchy')
    result = treebank_evidence(item, source_index=27)
    assert result['source_index'] == 27
    assert result['original'] == item
    assert len(result['trees']) == 2
    assert result['trees'][0]['leaves'] == ['C','G7']
    assert result['full_score_available'] is False
    item['beats'].pop()
    with pytest.raises(ValueError, match='coordinate'):
        treebank_evidence(item, source_index=27)


@pytest.mark.parametrize('damage', ['source', 'subdivision'])
def test_evidence_validation_refuses_modified_source_or_derived_claim(tmp_path, damage):
    import hashlib
    import json
    data = {}
    for analyst in ('dt', 'tdc'):
        data[f'fixture_{analyst}.har'] = b'% Fixture\nS: [C] I I7 |\n'
        data[f'fixture_{analyst}.txt'] = b'[C] I I7 |\n'
        data[f'fixture_{analyst}.clt'] = b'0 0.00 I 0 1 0 0\n4 1.00 End\n'
    resources = []
    for name, content in data.items():
        (tmp_path / name).write_bytes(content)
        resources.append(dict(uri=name, sha256=hashlib.sha256(content).hexdigest()))
    packet = dict(schema='melopresto.harmonic-source-evidence.v1', family='rock', full_conversion=False,
                  resources=resources, evidence=_rock({}, data))
    path = tmp_path / 'evidence.json'
    path.write_text(json.dumps(packet))
    assert validate_evidence(path)['source_verified']
    if damage == 'source':
        (tmp_path / 'fixture_dt.har').write_bytes(b'changed')
    else:
        packet['evidence']['analyses'][0]['exact_events'][0]['duration_quarters'] = '9'
        path.write_text(json.dumps(packet))
    with pytest.raises(ValueError, match='changed|differs'):
        validate_evidence(path)
