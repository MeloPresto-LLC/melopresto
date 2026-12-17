# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
from tools.tests.test_melo_ready_complete import complete_package, continuous_tuning_package
from tools.musicxml_to_melo.notation_oracle import build_oracle


def test_source_occurrences_and_kernel_geometry_define_the_render_expectations(tmp_path):
    complete_package(tmp_path)
    oracle = build_oracle(tmp_path)
    assert [(n['id'], n['at'], n['duration'], n['cents_above_extent_lower']) for n in oracle['notes']] == [
        ('c', '0', '1/4', 0.), ('e', '1/4', '1/4', 400.)]
    assert oracle['source_lyric_texts'] == ['Keep', 'words']
    assert oracle['harmonies'] == [dict(staff=0, at='0', name='Do5')]
    continuous_tuning_package(tmp_path)
    changed = build_oracle(tmp_path)
    assert changed['source_sha256'] == oracle['source_sha256']
    assert changed['package_sha256'] != oracle['package_sha256']
    assert changed['notes'][1]['cents_above_extent_lower'] == 392.
    assert changed['notes'][1]['frequency_hz'] < oracle['notes'][1]['frequency_hz']


def test_voice_identity_survives_staff_crossings_and_splits_only_for_overlap():
    from dataclasses import replace
    from fractions import Fraction
    from tools.musicxml_to_melo.ready_time import NoteAnchor, ScoreMap
    from tools.musicxml_to_melo.notation_oracle import voice_groups
    a = NoteAnchor('a', 'P1', 'upper', 1, 1, '1', 1, Fraction(0), Fraction(1, 4),
                   'pitch', False, False, (), None)
    crossing = replace(a, id='crossing', staff=2, at=Fraction(1, 4))
    lower = replace(a, id='lower', voice='lower', staff=2)
    groups = voice_groups(ScoreMap((a, crossing, lower), (), Fraction(1, 2)))
    assert groups['a'] == groups['crossing']
    assert groups['a'] != groups['lower']
    # One MusicXML voice identifier can instead denote simultaneous staff voices.
    simultaneous = replace(crossing, at=Fraction(0))
    groups = voice_groups(ScoreMap((a, simultaneous, lower), (), Fraction(1, 2)))
    assert len(set(groups.values())) == 3
    # A cross-staff chord remains one voice, not two simultaneous voices.
    chord_member = replace(simultaneous, chord=True)
    groups = voice_groups(ScoreMap((a, chord_member, lower), (), Fraction(1, 2)))
    assert groups['a'] == groups['crossing']
