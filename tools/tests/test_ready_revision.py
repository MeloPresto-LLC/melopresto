# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""A real note edit must replace selected analysis without erasing prior evidence."""

import hashlib
import json
from zipfile import ZipFile

import pytest
from lxml import etree

from tools.musicxml_to_melo.ready_revision import bind_revision
from tools.musicxml_to_melo.ready_validate import validate_package
from tools.musicxml_to_melo.ready_writer import render_package
from tools.musicxml_to_melo.symbolic_ready import build_package
from tools.tests.test_symbolic_ready import score_file


@pytest.fixture
def revisions(tmp_path):
    source = score_file(tmp_path)
    previous, revised = tmp_path / 'previous', tmp_path / 'revised'
    build_package(source, previous, work_id='fixture', melody_part='P1', policy_version='test')
    tree = etree.parse(str(source))
    tree.findall('.//note')[-1].find('pitch/step').text = 'A'
    source.write_bytes(etree.tostring(tree))
    build_package(source, revised, work_id='fixture', melody_part='P1', policy_version='test')
    return previous, revised


def test_note_edit_keeps_original_archive_and_uses_only_new_selected_analysis(tmp_path, revisions):
    previous, revised = revisions
    original = (previous / 'melo-ready.json').read_bytes()
    new = json.loads((revised / 'melo-ready.json').read_bytes())
    output = tmp_path / 'revision'
    receipt = bind_revision(previous, revised, output, reason='Correct the final melody note from G to A')
    package = validate_package(output)
    for field in ('anchors', 'decisions', 'candidate_stack', 'tonal_candidates', 'configurations',
                  'tuning_trajectories', 'reference_timeline', 'harmonies'):
        assert package.document[field] == new[field]
    assert receipt['previous']['score_sha256'] != receipt['revised']['score_sha256']
    archive = next(r for r in package.document['resources'] if r['role'] == 'previous-analysis')
    with ZipFile(output / archive['uri']) as saved:
        assert saved.read('melo-ready.json') == original
        assert saved.read('score.musicxml') == (previous / 'score.musicxml').read_bytes()
    assert (previous / 'melo-ready.json').read_bytes() == original
    xml, _ = render_package(package)
    root = etree.fromstring(xml)
    assert root.findall('.//note')[-1].find('pitch/step').text == 'A'
    assert root.find('.//lyric/text').text == 'Sing'
    assert archive['sha256'] == hashlib.sha256((output / archive['uri']).read_bytes()).hexdigest()


def test_noop_wrong_work_and_stale_resource_never_publish(tmp_path, revisions):
    previous, revised = revisions
    with pytest.raises(ValueError, match='unchanged'):
        bind_revision(previous, previous, tmp_path / 'noop', reason='No change')
    path = revised / 'melo-ready.json'
    document = json.loads(path.read_bytes())
    document['work']['id'] = 'unrelated'
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError, match='same work'):
        bind_revision(previous, revised, tmp_path / 'wrong', reason='Wrong work')
    document['work']['id'] = 'fixture'
    path.write_text(json.dumps(document))
    with (revised / 'score.musicxml').open('ab') as stream:
        stream.write(b' ')
    with pytest.raises(ValueError, match='stale resource'):
        bind_revision(previous, revised, tmp_path / 'stale', reason='Changed after analysis')
    assert not any((tmp_path / name).exists() for name in ('noop', 'wrong', 'stale'))


def test_existing_output_and_changed_input_cannot_destroy_a_valid_revision(tmp_path, revisions, monkeypatch):
    previous, revised = revisions
    output = tmp_path / 'revision'
    bind_revision(previous, revised, output, reason='Correct melody')
    saved = (output / 'melo-ready.json').read_bytes()
    with pytest.raises(ValueError, match='already exists'):
        bind_revision(previous, revised, output, reason='Repeat')
    assert (output / 'melo-ready.json').read_bytes() == saved
    from tools.musicxml_to_melo import ready_revision
    real_snapshot = ready_revision._snapshot
    def mutate_after_snapshot(directory, package):
        result = real_snapshot(directory, package)
        if directory == revised.resolve():
            (directory / 'score.musicxml').write_bytes(b'changed during revision')
        return result
    monkeypatch.setattr(ready_revision, '_snapshot', mutate_after_snapshot)
    with pytest.raises(ValueError, match='stale resource|changed'):
        bind_revision(previous, revised, tmp_path / 'raced', reason='Concurrent edit')
    assert not (tmp_path / 'raced').exists()


def test_tuning_only_revision_preserves_curve_and_nested_revision_history(tmp_path):
    from tools.tests.test_melo_ready_complete import complete_package, continuous_tuning_package
    previous, revised = tmp_path / 'previous', tmp_path / 'revised'
    previous.mkdir(); revised.mkdir()
    complete_package(previous)
    selected = continuous_tuning_package(revised)
    output = tmp_path / 'first'
    receipt = bind_revision(previous, revised, output, reason='Adopt the selected continuous retuning')
    assert receipt['previous']['score_sha256'] == receipt['revised']['score_sha256']
    assert validate_package(output).document['tuning_trajectories'] == selected['tuning_trajectories']
    second = tmp_path / 'second'
    bind_revision(output, previous, second, reason='Restore the selected constant tuning')
    document = validate_package(second).document
    assert document['tuning_trajectories'] == []
    archive = next(r for r in document['resources'] if r['role'] == 'previous-analysis')
    with ZipFile(second / archive['uri']) as history:
        first_document = json.loads(history.read('melo-ready.json'))
        ancestor = next(r for r in first_document['resources'] if r['role'] == 'previous-analysis')
        assert history.read(ancestor['uri']) == (output / ancestor['uri']).read_bytes()
