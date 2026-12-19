# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Finite full-score checks against independently recorded Bach evidence."""

import json
import os
from pathlib import Path

from lxml import etree
import pytest

from tools.musicxml_to_melo.ready_writer import convert_package

_MANIFEST_ENV = os.environ.get('MELO_SOURCE_TOOLCHAIN_MANIFEST_DIR')
MANIFEST_DIR = Path(_MANIFEST_ENV) if _MANIFEST_ENV else None


def _require_manifest_dir() -> Path:
    if MANIFEST_DIR is None or not MANIFEST_DIR.is_dir():
        pytest.skip('External source-toolchain manifest directory is absent; set MELO_SOURCE_TOOLCHAIN_MANIFEST_DIR')
    return MANIFEST_DIR


@pytest.mark.parametrize('work_id', ['bach-chorale-037', 'bach-chorale-207'])
def test_frozen_bach_sources_reach_the_shared_final_writer(tmp_path, work_id):
    from tools.musicxml_to_melo.romantext_ready import build_package
    manifest_dir = _require_manifest_dir()
    policy = json.loads((manifest_dir / 'policy-evidence.json').read_text())
    pilot = next(p for p in policy['pilots'] if p['work_id'] == work_id)
    score = Path(pilot['artifacts']['score']['path'])
    analysis = Path(pilot['artifacts']['analysis']['path'])
    if not score.exists() or not analysis.exists():
        pytest.skip('Finite external corpus specimen is absent on this host')
    directory = tmp_path / work_id
    document = build_package(score, analysis, directory, work_id=work_id,
        melody_part='P1', policy_version=policy['policy_version'], frozen=pilot)
    output = tmp_path / (work_id + '.musicxml')
    receipt = convert_package(directory, output)
    root = etree.parse(str(output))
    ns = {'m': 'urn:melopresto:musicxml:5'}
    assert root.xpath('count(//note/m:pitch)', namespaces=ns) == pilot['source_preservation_expectations']['note_count']
    assert root.xpath('count(//m:chord-name)', namespaces=ns) == pilot['source_preservation_expectations']['roman_event_count']
    # In 037 only G4 and G-sharp4 fall below A4. The line rises to F5.
    # In 207 the whole line lies from D4 through B-flat4 above its lower tonic.
    # Keep the independent musical expectation separate from frozen source evidence.
    manifest = json.loads((manifest_dir / 'pilot-manifest.json').read_text())
    current = next(p for p in manifest['pilots'] if p['id'] == work_id.replace('-chorale', ''))
    assert current['notation_oracle']['tonic_ambit'] == 'tonic-bounded'
    assert set(root.xpath('//m:tonic-ambit/text()', namespaces=ns)) == {'tonic-bounded'}
    assert receipt['source_preserved'] is True
    if work_id.endswith('207'):
        assert document['reference_timeline']['relative_key_changes'] == []
        revised = [d for d in document['decisions'] if d['dimension'] == 'tonal' and d['revision'] == 2]
        assert len(revised) == 2  # Corrected departure and revalidated downstream return.
        assert root.xpath('count(//m:relative-key-change)', namespaces=ns) == 0


def test_voice_and_multistaff_piano_use_the_same_complete_converter(tmp_path):
    from tools.musicxml_to_melo.romantext_ready import build_package
    manifest_dir = _require_manifest_dir()
    manifest = json.loads((manifest_dir / 'pilot-manifest.json').read_text())
    pilot = next(p for p in manifest['pilots'] if p['id'] == 'chausson-le-colibri')
    score, analysis = (Path(pilot['artifacts'][i]['path']) for i in (0, 1))
    if not score.exists() or not analysis.exists():
        pytest.skip('Finite non-SATB corpus specimen is absent on this host')
    directory = tmp_path / 'package'
    document = build_package(score, analysis, directory, work_id=pilot['id'],
        melody_part='P1', policy_version=manifest['policy_version'])
    output = tmp_path / 'colibri.musicxml'
    receipt = convert_package(directory, output)
    root = etree.parse(str(output))
    ns = {'m': 'urn:melopresto:musicxml:5'}
    assert root.xpath('count(//note/m:pitch)', namespaces=ns) == 946
    assert root.xpath('count(//note)', namespaces=ns) == 1002
    assert len(document['configurations']) == 3
    assert {n['part'] for n in document['anchors']['score_map']['notes'] if n['id'] in document['roles']['melody_note_ids']} == {'P1'}
    assert receipt['source_preserved'] is True
