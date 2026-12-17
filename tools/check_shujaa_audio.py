#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Check the Vst3RendererTest delayed-note capture (48 kHz stereo float32)."""
import argparse
import json
from pathlib import Path
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    audio = np.fromfile(args.capture, dtype='<f4').reshape(-1, 2)
    assert len(audio) == 48000
    assert np.isfinite(audio).all()
    assert np.all(audio[:1000] == 0)
    nonzero = np.flatnonzero(np.any(np.abs(audio) > 1e-9, axis=1))
    assert len(nonzero) and 1000 <= nonzero[0] <= 1005
    sample = audio[3000:21000, 0]
    spectrum = np.abs(np.fft.rfft(sample * np.hanning(len(sample)), n=262144))
    frequencies = np.fft.rfftfreq(262144, 1 / 48000)
    region = (frequencies > 245) & (frequencies < 278)
    peak = float(frequencies[region][np.argmax(spectrum[region])])
    assert abs(peak - 261.6255653005986) < 1.5
    result = {'passed': True, 'sample_rate': 48000, 'frames': len(audio), 'first_nonzero_frame': int(nonzero[0]), 'scheduled_onset_frame': 1000, 'strongest_peak_near_C4_hz': peak, 'nominal_C4_hz': 261.6255653005986, 'all_finite': True, 'scope': 'Digital VST3 render; this does not measure speaker or phone latency'}
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
