# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Offline human-cycle vowel preparation. Runtime playback remains Rust."""
import argparse
import hashlib
import json
import math
import pathlib
import warnings

import numpy as np
import parselmouth
from parselmouth.praat import call
from scipy import signal
from scipy.io import wavfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', required=True, type=pathlib.Path, help='New candidate directory; never overwrites accepted assets')
OUT = parser.parse_args().output.resolve()
OUT.mkdir(parents=True, exist_ok=False)
SOURCES = HERE / 'assets/sources'
SR = 48000
DURATION = 1.40
spec = {'Do': ('note060-do', .045, .56), 'Re': ('note062-re', .145, .63),
        'Mi': ('note064-mi', .140, .71), 'Fa': ('note065-fa', .263, .81),
        'So': ('note067-so', .325, .89), 'La': ('note069-la', .180, .79),
        'Ti': ('note071-ti', .100, .74), 'DoHigh': ('note072-do', .062, .68)}
rows = [line.split('\t') for line in (HERE / 'assets/catalogue.tsv').read_text().splitlines()]
pitches = {int(r[1]): float(r[2]) for r in rows if r[0] == 'pitch'}
classes = {int(r[1]): r[2] for r in rows if r[0] == 'class'}
profile = json.loads((ROOT / 'sdk/notation/note-labels/pronunciations/melo-canonical-solfa.json').read_text())
old_data = np.fromfile(HERE / 'assets/attacks.f32', dtype='<f4')
old_units = json.loads((HERE / 'assets/attacks.json').read_text())
cons = ['d','ɹ','m','f','s','l','t']
vowels = ['əʊ','eɪ','ɑː','iː','uː','aɪ','juː']
mapping = []
for g in sorted(classes):
    ipa = profile['entries'][classes[g]]['phoneme_sequence'].replace('ˈ','')
    mapping.append((cons.index(ipa[0]), vowels.index(ipa[1:])))
source = {}
provenance = []
for name, (stem, start, end) in spec.items():
    path = SOURCES / (stem + '.wav')
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        sr, x = wavfile.read(path)
    x = signal.resample_poly(x.astype(float).mean(axis=1) / 32768, 160, 147)
    # Thirty milliseconds of context allows pulse detection at the vowel start.
    body = x[round((start - .030) * SR):round(end * SR)]
    sound = parselmouth.Sound(body, SR)
    manipulation = call(sound, 'To Manipulation', .005, 140, 1000)
    source[name] = (body, manipulation, .030)
    provenance.append(dict(name=name, path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                           start=start, end=end))

# The absent oo remains explicitly experimental: lower the resonances of the
# recorded upper Do by slowing its waveform, then restore target pitch below.
body, _, pad = source['DoHigh']
ratio = 2 ** (5 / 12)
u = signal.resample(body, round(len(body) * ratio))
source['U'] = (u, call(parselmouth.Sound(u, SR), 'To Manipulation', .005, 100, 1000), pad * ratio)

def vowel(name, hz):
    body, original, pad = source[name]
    # Praat's copy is an independent object; no mutation of shared templates.
    m = call(original, 'Copy', 'candidate')
    sound_end = len(body) / SR
    tier = call('Create PitchTier', 'target', 0, sound_end)
    call(tier, 'Add point', 0, hz)
    call(tier, 'Add point', sound_end, hz)
    call([tier, m], 'Replace pitch tier')
    dt = call('Create DurationTier', 'duration', 0, sound_end)
    # Leave the initial vowel transition at natural speed; lengthen its body.
    a = pad + .060
    b = pad + .120
    factor = (DURATION + pad - (a + b) / 2) / (sound_end - (a + b) / 2)
    for t, value in [(0, 1), (a, 1), (b, factor), (sound_end, factor)]:
        call(dt, 'Add point', t, value)
    call([dt, m], 'Replace duration tier')
    result = call(m, 'Get resynthesis (overlap-add)')
    x = result.values[0][round(pad * SR):round((pad + DURATION) * SR)].copy()
    assert len(x) == round(DURATION * SR), (name, len(x))
    # One scalar preserves the singer's envelope, unlike local RMS flattening.
    x *= .125 / np.sqrt(np.mean(x[round(.08 * SR):round(1.20 * SR)] ** 2))
    # Align end and start by actual waveform correlation. Matching periods
    # avoids cancellation and beating during a long-held note's crossfade.
    cross = round(.08 * SR)
    end0 = round(1.32 * SR)
    period = SR / hz
    radius = math.ceil(period)
    search = x[end0 - radius - cross:end0 + radius]
    energy = np.r_[0, np.cumsum(search * search)]
    norms = energy[cross:] - energy[:-cross]
    candidates = []
    for seconds in np.arange(.40, .91, .025):
        start = round(seconds * SR)
        a_wave = x[start:start + cross]
        scores = signal.correlate(search, a_wave, mode='valid') / np.sqrt(norms * np.dot(a_wave, a_wave))
        best = int(np.argmax(scores))
        candidates.append((float(scores[best]), start, end0 - radius + best))
    correlation, start, end = max(candidates)
    assert correlation > .80, (name, hz, correlation)
    return x.astype('<f4'), (start, end, cross), correlation

donors = ['Do', 'Re', 'Fa', 'Mi', 'U', 'So', 'La', 'Ti']
nuclei = [({'So': 5, 'La': 6, 'Ti': 7}.get(classes[g], mapping[g + 17][1])
           if mapping[g + 17][1] < 5 else mapping[g + 17][1]) for g in range(-17, 18)]
units = []
loops = []
measurements = []
for key, hz in pitches.items():
    for c in range(7):
        start, length = old_units[(key - 60) * 7 + c]
        units.append(old_data[start:start + length].copy())
    for i, donor in enumerate(donors):
        if donor == 'Do' and key >= 67:
            donor = 'DoHigh'
        x, loop, correlation = vowel(donor, hz)
        units.append(x)
        loops.append(loop)
        measurements.append(dict(key=key, nucleus=i, donor=donor, loop_correlation=correlation))
    print('Prepared', key, flush=True)

offset = 0
table = []
with (OUT / 'voice.f32').open('wb') as f:
    for x in units:
        table.append((offset, len(x)))
        offset += len(x)
        f.write(x.tobytes())
rust = '// SPDX-FileCopyrightText: 2026 Jim Plamondon\n// SPDX-License-Identifier: Apache-2.0\n// Generated candidate: prepare_voice.py --output <new-directory>\n'
rust += 'pub const STRIDE: usize = 15;\n'
rust += f'pub const UNITS: [(usize,usize);{len(table)}] = {table};\n'
rust += f'pub const LOOPS: [(usize,usize,usize);{len(loops)}] = {loops};\n'
rust += f'pub const NUCLEUS: [usize;35] = {nuclei};\n'
rust += 'pub const PHONES: [(usize,usize);35] = ' + str([tuple(p) for p in mapping]) + ';\n'
rust += 'pub const PRE: [f64;7] = [0.028,0.030,0.036,0.038,0.044,0.032,0.028];\n'
(OUT / 'bank.rs').write_text(rust)
(OUT / 'generated-bank.json').write_text(json.dumps(dict(source=provenance, classes=classes, mapping=mapping,
    preparation='Praat pitch-synchronous overlap-add; target pitch constant; natural source envelope retained with one scalar',
    parselmouth_version=parselmouth.__version__, duration=DURATION,
    bank_sha256=hashlib.sha256((OUT / 'voice.f32').read_bytes()).hexdigest(),
    measurements=measurements, consonants='byte-identical old units',
    experimental_u='Slowed human o with pitch restored; not a newly recorded oo.'), indent=2) + '\n')
print('Prepared', len(units), 'units;', offset * 4, 'bytes; minimum loop correlation', min(m['loop_correlation'] for m in measurements))
