# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Finite conversion reuse must never hide a changed input or damaged artifact."""
import json
from pathlib import Path

import pytest

from tools.musicxml_to_melo.finite_cache import cached_result, dependency_key


def test_reuse_checks_every_file_and_keeps_relative_package_links(tmp_path):
    calls = []
    def build(destination):
        calls.append(destination)
        (destination / 'melo-ready').mkdir()
        (destination / 'melo-ready/score.musicxml').write_text('source')
        (destination / 'result.musicxml').write_text('melo-ready/score.musicxml')
        (destination / 'conversion-receipt.json').write_text('{}')
    cache = tmp_path / 'cache'
    key = dependency_key({'source': 'first'}, {'kernel': 'one'})
    first, second = tmp_path / 'first', tmp_path / 'second'
    assert cached_result(cache, key, first, build)['status'] == 'built'
    assert cached_result(cache, key, second, build)['status'] == 'reused'
    assert len(calls) == 1
    assert (second / (second / 'result.musicxml').read_text()).read_text() == 'source'
    for changed in [dependency_key({'source': 'second'}, {'kernel': 'one'}),
                    dependency_key({'source': 'first'}, {'kernel': 'two'})]:
        assert cached_result(cache, changed, tmp_path / changed, build)['status'] == 'built'
    assert len(calls) == 3


@pytest.mark.parametrize('damage', ['edit', 'missing', 'extra', 'symlink', 'manifest'])
def test_corrupt_cache_rebuilds_without_reusing_or_destroying_evidence(tmp_path, damage):
    calls = []
    def build(destination):
        calls.append(destination)
        (destination / 'score.musicxml').write_text('verified score')
    cache, key = tmp_path / 'cache', 'a' * 64
    cached_result(cache, key, tmp_path / 'first', build)
    entry = cache / key
    score = entry / 'artifacts/score.musicxml'
    if damage == 'edit': score.write_text('corruption')
    if damage == 'missing': score.unlink()
    if damage == 'extra': (entry / 'artifacts/extra').write_text('unexpected')
    if damage == 'symlink':
        score.unlink()
        score.symlink_to(tmp_path / 'first/score.musicxml')
    if damage == 'manifest': (entry / 'manifest.json').write_text('{bad JSON')
    result = cached_result(cache, key, tmp_path / 'second', build)
    assert result['status'] == 'rebuilt-invalid-cache'
    assert len(calls) == 2
    assert (tmp_path / 'second/score.musicxml').read_text() == 'verified score'
    assert entry.exists()  # Retain damaged evidence, never overwrite an entry.


def test_failed_conversion_never_publishes_a_cache_entry(tmp_path):
    def fail(destination):
        (destination / 'partial').write_text('not accepted')
        raise ValueError('source failed')
    with pytest.raises(ValueError, match='source failed'):
        cached_result(tmp_path / 'cache', 'b' * 64, tmp_path / 'output', fail)
    assert not (tmp_path / 'cache' / ('b' * 64)).exists()
