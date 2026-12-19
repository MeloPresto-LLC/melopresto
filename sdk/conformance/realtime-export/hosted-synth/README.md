<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Hosted external synthesizer conformance

This directory contains the cross-platform conformance harness used by `.github/workflows/synth-conformance-hosted.yml` to test MeloPresto's production MIDI 1.0 and MIDI Tuning Standard (MTS) encoders against a real external software synthesizer (FluidSynth) on public GitHub-hosted runners (`ubuntu-24.04` and `windows-2025`).

## What the check does

1. **FluidSynth check:** runs `fluidsynth --version` and verifies the binary executes and reports its version, and validates the SoundFont RIFF/sfbk header and SHA-256 digest.
2. **Production profile and MIDI 1.0 route:** checks that `sdk/realtime-export/profiles/fluidsynth-2.json` declares `microtuning.mts == true`, and invokes `cargo run -q -p melo-realtime-session --example midi_port_bytes` (from `Libraries/melo`) to confirm it selects profile `fluidsynth-2` and mode `LegacyMidi1Basic` and to obtain the exact production MIDI 1.0 packet bytes.
3. **Production MTS Single Note Tuning Change encoding:** builds a temporary helper binary outside the repository that links `melo-midi` and `melo-realtime-export` by path and calls `melo_midi::MtsSingleNote::encode` with `SoundingPitch::from_frequency_hz` to encode a +50-cent retuning of MIDI key 69 (A4).
4. **Offline synthesis and audio verification:** packages those production-encoded bytes into Format 0 Standard MIDI Files (480 ticks/quarter, 120 BPM, GM program 0), renders them offline with FluidSynth to 16-bit PCM WAV (`-ni -R 0 -C 0 -T wav -O s16 -r 44100`), and verifies:
   - **Chord lifecycle:** a three-note chord (293.66 Hz, 369.99 Hz, 440 Hz) is non-silent while held (RMS > -60 dBFS) and decays cleanly after release (tail RMS <= -80 dBFS or >= 40 dB below the active chord level).
   - **Single-note release:** a single A4 note is non-silent while held and decays cleanly after release.
   - **MTS microtuning:** untuned A4 measures within +/- 10 cents of 440 Hz, and the MTS-retuned A4 shifts by +50 cents +/- 5 cents (estimated over the sustained window via Hann-windowed normalized autocorrelation).
5. **Evidence output:** writes `<out>/conformance.json`, command logs, generated MIDI files, and rendered WAV files. Exits non-zero if any check fails.

## Running locally

Prerequisites: Rust (`cargo`), Python 3 (standard library only), FluidSynth 2.x, and a General MIDI `.sf2` SoundFont.

```bash
python3 sdk/conformance/realtime-export/hosted-synth/run_hosted_synth_conformance.py \
  --fluidsynth fluidsynth \
  --soundfont /path/to/GeneralMIDI.sf2 \
  --out /path/to/output-dir
```

## What this proves — and what it does not prove

- **Proves:** MeloPresto's production session route selection (`melo-realtime-session`), MIDI 1.0 packet emission, and Kernel MTS Single Note Tuning Change encoding (`melo-midi`) are accepted and accurately rendered by an unmodified external software synthesizer (FluidSynth) on both Linux and Windows hosted CI runners.
- **Does not prove:** live OS MIDI transport timing, USB/Bluetooth/network MIDI delivery, phone-to-desktop connection reliability, or real-time audio driver behavior. Those require dedicated device-to-desktop integration tests outside offline hosted runners.
