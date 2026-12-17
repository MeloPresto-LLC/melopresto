#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Check Kernel facts, fixed transposition, tuning endpoints and the actual playback selection."""
import copy
import json
import math
import pathlib
import sys

LABELS = ['Do₀', 'Re₀', 'Mi₀', 'Fa₀', 'So₀', 'La₀', 'Ti₀', 'Do₁']

def validate(f):
    s = {(x['pitch'], x['tuning']): x for x in f['settings']}
    home = s['C4', '12-edo']['notes']
    assert [n['label'] for n in home] == LABELS
    assert [n['class_name'] for n in home] == ['Do', 'Re', 'Mi', 'Fa', 'So', 'La', 'Ti', 'Do']
    for k, setting in s.items():
        notes = setting['notes']
        assert [(n['label'], n['nPer'], n['nGen']) for n in notes] == [(n['label'], n['nPer'], n['nGen']) for n in home]
        assert abs(notes[0]['cents']) < 1e-6 and abs(notes[-1]['cents'] - 1200) < 1e-6
        assert abs(notes[0]['hz'] / s[k[0], '12-edo']['notes'][0]['hz'] - 1) < 1e-6
        low, high = s[k[0], '7-edo'], s[k[0], '5-edo']
        u = (setting['generator_cents'] - low['generator_cents']) / (high['generator_cents'] - low['generator_cents'])
        for n, a, b in zip(notes, low['notes'], high['notes']):
            assert abs(n['cents'] - (a['cents'] + (b['cents'] - a['cents']) * u)) < 1e-6
        if k[1] == '12-edo':
            assert [round(n['cents']) for n in notes] == [0, 200, 400, 500, 700, 900, 1100, 1200]
    assert all(abs(b['hz'] / a['hz'] - 2) < 1e-6 for a, b in zip(home, s['C5', '12-edo']['notes']))
    for pitch, expected in [('C4', 261.625565), ('C5', 523.251131), ('A3', 220)]:
        assert abs(1200 * math.log2(s[pitch, '12-edo']['notes'][0]['hz'] / expected)) < 0.1
    for a, b in zip(s['A3', '7-edo']['notes'], s['A3', '7-edo']['notes'][1:]):
        assert abs((b['cents'] - a['cents']) - 1200 / 7) < 1e-6
    five = s['A3', '5-edo']['notes']
    assert abs(five[2]['cents'] - five[3]['cents']) < 1e-6
    assert abs(five[6]['cents'] - five[7]['cents']) < 1e-6
    pent = f['tracks']['staff.pentatonic']['indices']
    assert pent == [0, 1, 2, 4, 5, 7]
    assert all(abs(five[b]['cents'] - five[a]['cents'] - 240) < 1e-6 for a, b in zip(pent, pent[1:]))
    for key, pitch, tuning in [('staff.scale', 'C4', '12-edo'), ('staff.higher', 'C5', '12-edo'), ('staff.new-key', 'A3', '12-edo'), ('staff.seven', 'A3', '7-edo')]:
        track = f['tracks'][key]
        assert track['indices'] == list(range(8)) and track['pitch'] == pitch and track['tuning'] == tuning
        assert track['beat'] == 0.75
    assert set(LABELS) <= {n['label'] for n in f['phone']['cells']}
    assert len(f['pitch_receipts']) == 38
    assert all(abs(r['error_cents']) <= 5 for r in f['pitch_receipts'])
    if 'steps' in f:
        assert len(f['steps']) == 31
        keys = [x['key'] for x in f['steps']]
        assert keys[11:14] == ['staff.ratios', 'staff.near', 'staff.scale']
        assert keys.count('staff.ratios') == keys.count('staff.near') == 1
        assert keys[keys.index('staff.invariant') + 1] == 'staff.apprentice'
        assert all('[' not in x['caption'] and ']' not in x['caption'] for x in f['steps'])
        text = ' '.join(x['caption'] for x in f['steps'])
        assert 'C3' not in text and 'A5' not in text and 'octave lower' not in text
        assert 'from C4 to C5' in text and 'from C5 to A3' in text
        assert 'Its tips always point to this solid red line.' in text
        assert 'They indicate the width of the 2:1 ratio: the Perfect Octave.' in text
        assert 'Do is always on the red line. In this case, Do0 is on the lower red line, and Do1 is on the upper red line, one octave higher.' in text

def main():
    f = json.loads(pathlib.Path(sys.argv[1]).read_text())
    validate(f)
    changes = [lambda x: x['tracks']['staff.pentatonic']['indices'].insert(3, 3),
               lambda x: x['tracks']['staff.higher'].update(pitch='C4'),
               lambda x: x['settings'][0]['notes'][0].update(cents=100),
               lambda x: x['phone'].update(cells=[])]
    for change in changes:
        broken = copy.deepcopy(f); change(broken)
        try:
            validate(broken)
        except AssertionError:
            continue
        raise AssertionError('invalid music/geometry was accepted')
    print('PASS: transposition, pitches, tuning endpoints, phone coverage, playback selection; four invalid cases refused')

if __name__ == '__main__':
    main()
