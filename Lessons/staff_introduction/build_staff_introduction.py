#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build the staff introduction animatic, with Kernel facts and measured MeloSinger audio.

Run with the project Python environment. --prepare builds music and geometry while narration records.
Every output is generated from this file, the template and captions.txt. No remote media is loaded.
"""
import argparse
import base64
import html
import json
import math
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / 'crescent_clef_satb'))
from narration import narration, loudness, seconds_of
sys.path.insert(0, str(HERE.parent / 'staff_cross_field'))
from build_staff_across_field import measured_cents_off
from make_script import make
from presentation import presentation
sys.path.insert(0, str(HERE.parent / 'introduction_narration'))
import series_controls

BEAT = 0.75
PLAYBACK = {'staff.scale': ('C4', '12-edo', list(range(8))),
            'staff.higher': ('C5', '12-edo', list(range(8))),
            'staff.new-key': ('A3', '12-edo', list(range(8))),
            'staff.seven': ('A3', '7-edo', list(range(8))),
            'staff.pentatonic': ('A3', '5-edo', [0, 1, 2, 4, 5, 7])}

def run(cmd, **kw):
    try:
        return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, **kw)
    except subprocess.CalledProcessError as exc:
        sys.stderr.write(exc.stderr.decode() if isinstance(exc.stderr, bytes) else exc.stderr or '')
        raise

def uri(path):
    return 'data:audio/mpeg;base64,' + base64.b64encode(path.read_bytes()).decode()

def prepare(work):
    kernel = json.loads(run(['cargo', 'run', '-q', '-p', 'jammer-lessons-export', '--', '--cross', '--staff-introduction'], cwd=ROOT / 'Libraries/melo').stdout)
    data = kernel['staff']['introduction']
    data['glyphs'] = kernel['staff']['glyphs']
    notes = data['settings'][0]['notes']
    phone = run(['cargo', 'run', '-q', '-p', 'jammer-lessons-export', '--', '--pane-for-notes'], cwd=ROOT / 'Libraries/melo',
                input=json.dumps([{'nPer': n['nPer'], 'nGen': n['nGen']} for n in notes]).encode())
    data['phone'] = json.loads(phone.stdout)['pane']
    data['tunings'] = [{k: t[k] for k in ('name', 'generator_cents')} for t in kernel['staff']['tunings']]
    # Cultural wording and attribution remain sourced from the accepted Other tunings page.
    cultures, culture_labels, key = {}, {}, None
    for line in (HERE.parent / 'other_tunings/captions.txt').read_text().splitlines():
        if line.startswith('['):
            key = line[len('[tuning.'):-1] if line.startswith('[tuning.') else None
        elif key and line.startswith('cite: '):
            cultures.setdefault(key, []).append([x.strip() for x in line[6:].split('|')])
        elif key and line.startswith('label: '):
            culture_labels[key] = line[7:]
    data['cultures'] = cultures
    data['culture_labels'] = culture_labels
    wanted, settings = [], {(s['pitch'], s['tuning']): s for s in data['settings']}
    for key, (pitch, tuning, indices) in PLAYBACK.items():
        for i in indices:
            note = settings[pitch, tuning]['notes'][i]
            wanted.append(dict(file=f'{key}-{i}', hz=note['hz'], nGen=note['nGen'], seconds=BEAT - 0.1))
    run(['cargo', 'run', '-q', '--release', '--manifest-path', ROOT / 'tools/jammer_lessons_voice/Cargo.toml', '--', work], input=json.dumps(wanted).encode())
    import numpy as np
    import soundfile as sf
    tracks, pitch_receipts = {}, []
    for key, (pitch, tuning, indices) in PLAYBACK.items():
        samples = np.zeros(round((BEAT * len(indices) + 0.3) * 48000))
        for order, i in enumerate(indices):
            wav = work / f'{key}-{i}.wav'
            y, rate = sf.read(wav)
            assert rate == 48000
            start = round(order * BEAT * rate)
            samples[start:start + len(y)] += y
        track = work / f'{key}.wav'
        sf.write(track, samples, 48000, subtype='FLOAT')
        gain = -20.8 - loudness(track)
        mp3 = work / f'{key}.mp3'
        run(['ffmpeg', '-y', '-v', 'error', '-i', track, '-af', f'volume={gain}dB', '-c:a', 'libmp3lame', '-b:a', '128k', mp3])
        # Verify the encoded track, at the same times the page highlights its notes.
        for order, i in enumerate(indices):
            segment = work / 'pitch-check.mp3'
            run(['ffmpeg', '-y', '-v', 'error', '-ss', order * BEAT + 0.08, '-i', mp3, '-t', 0.52, '-c:a', 'libmp3lame', segment])
            expected = settings[pitch, tuning]['notes'][i]['hz']
            off = measured_cents_off(segment, expected)
            if abs(off) > 5:
                raise ValueError(f'{key} note {i}: {off:.2f} cents from {expected:.2f} Hz')
            pitch_receipts.append(dict(key=key, index=i, hz=expected, error_cents=round(off, 3)))
        tracks[key] = dict(src=uri(mp3), seconds=seconds_of(mp3), indices=indices, beat=BEAT,
                           pitch=pitch, tuning=tuning, lufs=round(loudness(mp3), 2))
    data['tracks'] = tracks
    data['pitch_receipts'] = pitch_receipts
    (work / 'facts.json').write_text(json.dumps(data, ensure_ascii=False))
    print(f'Prepared geometry and {len(pitch_receipts)} sung notes; worst pitch error {max(abs(p["error_cents"]) for p in pitch_receipts):.3f} cents', flush=True)
    return data

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=pathlib.Path, required=True)
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--refresh-music', action='store_true')
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    script = make()
    path = args.work / 'facts.json'
    facts = prepare(args.work) if args.refresh_music or not path.exists() else json.loads(path.read_text())
    if args.prepare:
        return
    facts['presentation'] = presentation()
    keys = [b['key'] for b in script['beats']]
    voice = narration(HERE, 'narration-script.json', keys, args.work / 'voice')
    report = json.loads((HERE / 'narration/report.json').read_text())
    for beat in script['beats']:
        r = report[beat['recording']]
        if r.get('voice_score', 0) < 0.75 or not r.get('ending_heard') or r.get('end_share', 1) >= 0.15:
            raise ValueError(f'{beat["key"]}: voice/ending audit not passed')
    facts['steps'] = [dict(key=b['key'], caption=b['text'], voice=voice[b['key']]['src'], seconds=voice[b['key']]['seconds']) for b in script['beats']]
    for step, beat in zip(facts['steps'], script['beats']):
        if beat.get('cue_words'):
            cues = report[beat['recording']].get('cues', {})
            if not cues.get('ok'):
                raise ValueError(f'{beat["key"]}: measure its spoken cue before building')
            step['cue'] = cues['starts_s'][0]
    from verify_staff_introduction import validate
    validate(facts)
    notices = (ROOT / 'sdk/audio/melosinger/ATTRIBUTION.md').read_text()
    licence = (ROOT / 'sdk/audio/melosinger/licenses/CC-BY-4.0.txt').read_text()
    output = (HERE / 'Staff_Introduction.template.html').read_text().replace('__FACTS__', json.dumps(facts, ensure_ascii=False, separators=(',', ':')))
    font = base64.b64encode((HERE / 'assets/Edwin-Roman.otf').read_bytes()).decode()
    output = output.replace('__EDWIN__', font)
    font_license = '\n'.join(line.rstrip() for line in (HERE / 'assets/Edwin-LICENSE.txt').read_text().splitlines())
    output = output.replace('__NOTICES__', html.escape(notices + '\n\n' + licence + '\n\nEdwin font: Copyright 2021 MuseScore Limited, SIL Open Font License 1.1.\n' + font_license))
    output = series_controls.apply(output, 'Staff_Introduction.html')
    (HERE / 'Staff_Introduction.html').write_text(output)
    total = sum(s['seconds'] + facts['tracks'].get(s['key'], {}).get('seconds', 0) + 0.6 for s in facts['steps'])
    (args.work / 'build-receipt.json').write_text(json.dumps(dict(seconds=total, beats=len(keys), sung_notes=len(facts['pitch_receipts']), worst_pitch_cents=max(abs(r['error_cents']) for r in facts['pitch_receipts']), narrator='Jim Plamondon, cloned'), indent=2))
    print(f'Built {HERE / "Staff_Introduction.html"}: {total:.1f} seconds, {len(keys)} steps')

if __name__ == '__main__':
    main()
