# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
from fractions import Fraction as F
from types import SimpleNamespace
import pytest
from tools.musicxml_to_melo.ready_time import SoundingNotes


def test_overlap_matches_source_order_with_sustains_gaps_chords_and_sliding_windows():
    notes = [SimpleNamespace(at=F(a, 3), duration=F(d, 3), kind=k)
             for a, d, k in [(4, 1, 'pitch'), (0, 8, 'pitch'), (1, 2, 'rest'),
                             (4, 1, 'pitch'), (2, 0, 'pitch'), (1, 2, 'pitch')]]
    query = SoundingNotes(notes)
    for a, b in [(0, 4), (1, 7), (1, 2), (3, 4), (4, 5), (5, 8), (9, 10)]:
        left, right = F(a, 3), F(b, 3)
        expected = [n for n in notes if n.kind == 'pitch' and n.duration > 0
                    and n.at < right and n.at + n.duration > left]
        assert query(left, right) == expected
    with pytest.raises(ValueError):
        query(F(0), F(1))


def test_closing_graces_use_owning_voice_frame_without_moving_score_anchors():
    from tools.musicxml_to_melo.ready_validate import projection_times
    def note(name, voice, measure, at, duration):
        return SimpleNamespace(id=name, part='P', voice=voice, measure=measure,
                               at=F(at), duration=F(duration), grace=not duration, kind='pitch')
    notes = [note('owner', 1, 1, 1, 2), note('other', 2, 1, 2, 1),
             note('a', 1, 1, 3, 0), note('b', 1, 1, 3, 0), note('lead', 1, 2, 3, 0)]
    measures = [SimpleNamespace(part='P', ordinal=i+1, at=F(3*i), duration=F(3)) for i in range(2)]
    assert projection_times(SimpleNamespace(notes=notes, measures=measures)) == {
        'owner': 1, 'other': 2, 'a': 1, 'b': 1, 'lead': 3}
    assert notes[2].at == 3 and notes[2].duration == 0
