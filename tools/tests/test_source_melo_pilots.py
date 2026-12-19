# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Finite handoff validation; these tests do not convert corpus populations."""

import hashlib
import json
import os
from pathlib import Path
import shutil

import pytest

from tools.musicxml_to_melo.source_manifest import ManifestError, validate_handoff

_MANIFEST_ENV = os.environ.get('MELO_SOURCE_TOOLCHAIN_MANIFEST_DIR')
if not _MANIFEST_ENV or not Path(_MANIFEST_ENV).is_dir():
    pytest.skip(
        'External source-toolchain manifest directory is absent; set MELO_SOURCE_TOOLCHAIN_MANIFEST_DIR',
        allow_module_level=True,
    )
MANIFEST = Path(_MANIFEST_ENV)


def test_canonical_handoff_is_sourced_and_does_not_claim_unbuilt_converters():
    report = validate_handoff(MANIFEST)
    assert report['corpora'] > 0 and report['formats'] > 0
    assert report['runnable_pilots'] == 20
    pilots = json.loads((MANIFEST / 'pilot-manifest.json').read_text())['pilots']
    assert {p['id'] for p in pilots if p['allow_conversion']} == {
        'bach-037', 'bach-207', 'chausson-le-colibri', 'dcml-2-12',
        'hooktheory-qveoYyGGodn', 'hooktheory-YAg-PkwPmle', 'pop909-001', 'hierarchy-pop909-001', 'keymod-ex18-2', 'goudimel-tiny', 'dez-chausson-le-colibri', 'jams-chausson-le-colibri', 'pop909-cl-001', 'symbolic-bach-037-baseline', 'augmentednet-bach-037', 'abc-format', 'midi-twinkle', 'kern-format', 'crim-CRIM_Model_0001', 'crim-CRIM_Mass_0001_1'}


@pytest.mark.parametrize(('mutation', 'fault'), [
    ('bulk', 'schema validation'),
    ('duplicate', 'duplicate pilot'),
    ('unsourced', 'schema validation'),
    ('wildcard', 'finite path'),
    ('unfrozen', 'frozen decisions'),
    ('stale', 'stale source digest'),
])
def test_refuse_unbounded_unsourced_or_unfrozen_pilot_inputs(tmp_path, mutation, fault):
    directory = tmp_path / 'handoff'
    shutil.copytree(MANIFEST, directory)
    path = directory / 'pilot-manifest.json'
    data = json.loads(path.read_text())
    if mutation == 'bulk':
        data['bulk_conversion'] = True
    elif mutation == 'duplicate':
        data['pilots'].append(data['pilots'][0])
    elif mutation == 'unsourced':
        data['evidence'] = []
    elif mutation == 'wildcard':
        data['pilots'][0]['artifacts'][0]['path'] = 'scores/*.musicxml'
    elif mutation == 'unfrozen':
        data['pilots'][0]['allow_conversion'] = True
        data['pilots'][0]['selected_decisions'] = None
    elif mutation == 'stale':
        local = tmp_path / 'source'
        local.write_bytes(b'changed')
        # Replace every dependency with a concrete local artifact, then corrupt
        # only the selected pilot hash. The test needs no workspace corpus.
        record = {'path': str(local), 'sha256': hashlib.sha256(local.read_bytes()).hexdigest()}
        for filename in ('source-capabilities.json', 'policy-evidence.json'):
            document = json.loads((directory / filename).read_text())
            document['evidence'] = [record]
            (directory / filename).write_text(json.dumps(document))
        data['evidence'] = [record]
        data['pilots'][0]['artifacts'][0] = {**record, 'sha256': '0' * 64}
    path.write_text(json.dumps(data))
    with pytest.raises(ManifestError, match=fault):
        validate_handoff(directory, check_local=mutation == 'stale')
