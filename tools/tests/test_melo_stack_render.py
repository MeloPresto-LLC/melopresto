# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Finite complete-writer controls for unbounded paths and actual returns."""
import json
import pytest
from tools.musicxml_to_melo.stack_fixtures import author_case


@pytest.mark.parametrize('case', ['deep-return', 'open-excursion', 'excerpt-open'])
def test_explicit_excursions_survive_the_complete_writer(tmp_path, case):
    from tools.musicxml_to_melo.preanalyzed_satb import discover_musicxml_melo_root
    try:
        discover_musicxml_melo_root()
    except FileNotFoundError:
        pytest.skip('Separate MusicXML schema repository is absent on this host')
    document, receipt = author_case(tmp_path / case, case)
    history = document['candidate_stack']['history']
    assert receipt['ready'] and all(v['passed'] for v in receipt['validation'].values())
    assert history['home_context_id'] is None
    if case == 'excerpt-open':
        assert document['work']['coverage'] == 'excerpt'
        assert len(history['open_frames']) == 3
    else:
        assert max(e['depth'] for e in history['events']) == 13
        events = document['reference_timeline']['relative_key_changes']
        # Twelve fifths preserve (-7, 12), even at coincident 12-TET sound.
        assert (sum(e['n_per'] for e in events[:12]), sum(e['n_gen'] for e in events[:12])) == (-7, 12)
        if case == 'deep-return':
            assert [e['depth'] for e in history['events'][-3:]] == [8, 2, 1]
            assert history['open_frames'] == []
            assert (sum(e['n_per'] for e in events), sum(e['n_gen'] for e in events)) == (0, 0)
        else:
            assert len(history['open_frames']) == 12
            assert history['events'][-1]['operation'] != 'return'
    oracle = json.loads((tmp_path / case / 'notation-oracle.json').read_text())
    assert len(oracle['notes']) == 4 * len(document['harmonies'])
