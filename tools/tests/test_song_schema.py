# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Independent JSON Schema implementation checks the generated exchange shape."""
import copy
import json
from pathlib import Path
import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / 'Specs/schemas/melosong-v4.schema.json').read_text())
READER = jsonschema.Draft202012Validator(SCHEMA)
SONGS = ROOT / 'sdk/apps/jammer-shujaa/desktop/src/desktopMain/resources/songs'


def test_schema_is_valid_and_accepts_all_bundled_canonical_songs():
    READER.check_schema(SCHEMA)
    songs = list(SONGS.glob('*.melosong'))
    assert len(songs) >= 3
    for path in songs:
        READER.validate(json.loads(path.read_text()))


@pytest.mark.parametrize('mutation', [
    lambda song: song.update(format_version=2),
    lambda song: song.update(undeclared_field=True),
    lambda song: song['notes'][0].pop('part_id'),
    lambda song: song['notes'][0]['note'].update(n_gen='Re'),
    lambda song: song['state_map'][0]['performance']['definition'].update(period_monzo=[1, 0]),
    lambda song: song['configuration_history'][0]['configuration'].update(tonic_ambit='undetermined'),
])
def test_rejects_format_drift_and_incomplete_structural_state(mutation):
    song = copy.deepcopy(json.loads((SONGS / 'CMajor_Scale_Drill.melosong').read_text()))
    mutation(song)
    with pytest.raises(jsonschema.ValidationError):
        READER.validate(song)


def test_shared_catalog_sources_and_packaged_starters_are_identical():
    shared = ROOT / 'Songs'
    sources = list(shared.rglob('*.melosong'))
    assert len({p.name for p in sources}) == len(sources)
    assert {p.name for p in sources} == {p.name for p in SONGS.glob('*.melosong')}
    catalog = json.loads((SONGS / 'catalog.json').read_text())
    assert catalog['version'] == 1
    assert len(catalog['songs']) == len(set(catalog['songs']))
    assert set(catalog['songs']) == {p.stem for p in sources}
    for path in sources:
        assert path.read_bytes() == (SONGS / path.name).read_bytes()
        READER.validate(json.loads(path.read_text()))
