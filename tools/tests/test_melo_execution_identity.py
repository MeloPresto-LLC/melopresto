# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Conversion identities must change with source, tools and validation rules."""
from tools.musicxml_to_melo.execution_identity import source_digest, cache_key


def test_content_identity_tracks_uncommitted_edits_additions_and_deletions(tmp_path):
    folder = tmp_path / 'engine'
    folder.mkdir()
    a = folder / 'analysis.py'
    a.write_text('first')
    initial = source_digest(tmp_path, ['engine'])
    a.write_text('second')
    edited = source_digest(tmp_path, ['engine'])
    assert initial != edited
    b = folder / 'new.rs'
    b.write_text('another source')
    added = source_digest(tmp_path, ['engine'])
    assert added != edited
    b.unlink()
    assert source_digest(tmp_path, ['engine']) == edited
    assert source_digest(tmp_path, ['engine']) == source_digest(tmp_path, ['engine'])


def test_cache_binds_selected_package_kernel_adapters_schema_and_runtime():
    identity = {'kernel': 'k1', 'adapters': 'a1', 'schemas': 's1', 'runtime': {'python': 'p1'}}
    baseline = cache_key('package-one', identity)
    assert cache_key('package-two', identity) != baseline
    for component in ('kernel', 'adapters', 'schemas', 'runtime'):
        changed = identity | {component: 'changed'}
        assert cache_key('package-one', changed) != baseline
    assert cache_key('package-one', dict(reversed(list(identity.items())))) == baseline
