<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Hosted external synthesizer conformance

This directory contains the cross-platform conformance harness used by `.github/workflows/synth-conformance-hosted.yml` to verify MeloPresto's production MIDI 1.0 and MIDI Tuning Standard (MTS) encoders against multiple independent, unmodified open-source software synthesizers on public GitHub-hosted runners (`ubuntu-24.04` and `windows-2025`).

## Synthesizers verified

| Synthesizer | `--renderer` | Hosted runners | Offline render configuration |
| --- | --- | --- | --- |
| **FluidSynth 2.x** | `fluidsynth` (default) | `ubuntu-24.04`, `windows-2025` | `-ni -R 0 -C 0 -T wav -O s16 -r 44100` with `FluidR3_GM.sf2` |
| **TiMidity++** | `timidity` | `ubuntu-24.04`, `windows-2025` | `-id -Ow1sS -s 44100 --reverb=0 --chorus=0 --temper-control=yes --preserve-silence` with generated `soundfont "<sf2>" order=0` config (or `--timidity-config`) |
| **OpenJDK Gervill** (`javax.sound.midi` `SoftSynthesizer`) | `gervill` | `ubuntu-24.04`, `windows-2025` | Headless `SoftSynthesizer.openStream` (`reverb=false`, `chorus=false`, `auto gain control=false`, `large mode=true`, `jitter correction=false`, `load default soundbank=false`) with `FluidR3_GM.sf2` |

All three synthesizers natively parse Universal Real-Time MTS Single Note Tuning Change (`F0 7F <dev> 08 02 <program> <count> <key> <semitone> <frac_msb> <frac_lsb> F7`) and standard MTS RPN tuning bank/program selection (RPN `00 04` / `00 03`), and all three render the exact same generated Standard MIDI Files offline to 16-bit PCM WAV.

## What the check does

1. **Synthesizer and asset check:** verifies the target synthesizer executes and reports its version, and validates the SoundFont RIFF/sfbk header and SHA-256 digest (or TiMidity++ configuration file).
2. **Production profile and MIDI 1.0 route:** checks that `sdk/realtime-export/profiles/fluidsynth-2.json` declares `microtuning.mts == true`, and invokes `cargo run -q -p melo-realtime-session --example midi_port_bytes` (from `Libraries/melo`) using that reference MIDI 1.0 + MTS profile (`LegacyMidi1Basic`) to obtain the exact production MIDI 1.0 packet bytes.
3. **Production MTS Single Note Tuning Change encoding:** builds a temporary helper binary outside the repository that links `melo-midi` and `melo-realtime-export` by path and calls `melo_midi::MtsSingleNote::encode` with `SoundingPitch::from_frequency_hz` to encode a +50-cent retuning of MIDI key 69 (A4).
4. **Offline synthesis and audio verification:** packages those production-encoded bytes into Format 0 Standard MIDI Files (480 ticks/quarter, 120 BPM, GM program 0), renders them offline with the selected synthesizer to 16-bit PCM WAV at 44100 Hz, and verifies:
   - **Chord lifecycle:** a three-note chord (293.66 Hz, 369.99 Hz, 440 Hz) is non-silent while held (RMS > -60 dBFS) and decays cleanly after release (tail RMS <= -80 dBFS or >= 40 dB below the active chord level).
   - **Single-note release:** a single A4 note is non-silent while held and decays cleanly after release.
   - **MTS microtuning:** untuned A4 measures within +/- 10 cents of 440 Hz, and the MTS-retuned A4 shifts by +50 cents +/- 5 cents (estimated over the sustained window via Hann-windowed normalized autocorrelation).
5. **Evidence output:** writes `<out>/conformance.json` (recording the synthesizer name, version, SoundFont digest, tolerances, and measured values), command logs, generated MIDI files, and rendered WAV files. Exits non-zero if any check fails.

> **Note on TiMidity++ release tail duration:** TiMidity++ terminates WAV rendering shortly after all active voices decay to zero (plus its built-in 1.0 s trailing silence), rather than padding out to the SMF End-of-Track delta tick. When a TiMidity++ render ends before the nominal tail window (`[3.50, 4.40]` s or `[3.80, 4.70]` s), the harness requires at least 0.70 s of audio after note release and applies the exact same silence and attenuation tolerances to the final 0.50 s window before EOF.

## Running locally

Prerequisites: Rust (`cargo`), Python 3 (standard library only), a General MIDI `.sf2` SoundFont, and whichever target synthesizer you want to test.

### FluidSynth (default)

```bash
python3 sdk/conformance/realtime-export/hosted-synth/run_hosted_synth_conformance.py \
  --fluidsynth fluidsynth \
  --soundfont /path/to/FluidR3_GM.sf2 \
  --out /path/to/output-dir
```

### TiMidity++

```bash
python3 sdk/conformance/realtime-export/hosted-synth/run_hosted_synth_conformance.py \
  --renderer timidity \
  --timidity timidity \
  --soundfont /path/to/FluidR3_GM.sf2 \
  --out /path/to/output-dir
```

To use an existing TiMidity++ patch configuration (such as a custom `.cfg` or GUS patch set) instead of generating a temporary SoundFont config, pass `--timidity-config /path/to/timidity.cfg`.

### OpenJDK Gervill

Requires OpenJDK 17 or newer (`java` and `javac`).

```bash
python3 sdk/conformance/realtime-export/hosted-synth/run_hosted_synth_conformance.py \
  --renderer gervill \
  --java java \
  --soundfont /path/to/FluidR3_GM.sf2 \
  --out /path/to/output-dir
```

## Hosted CI artifacts and pinned downloads

`.github/workflows/synth-conformance-hosted.yml` runs six jobs and uploads evidence artifacts for each:

- `synth-conformance-ubuntu-24.04` (FluidSynth via `apt`: `fluidsynth` + `fluid-soundfont-gm`)
- `synth-conformance-windows-2025` (FluidSynth `v2.6.4` official Windows x64 zip + Debian/Ubuntu `fluid-soundfont-gm` `.deb`, both SHA-256 verified)
- `synth-conformance-timidity-ubuntu-24.04` (TiMidity++ via `apt`: `timidity` + `fluid-soundfont-gm`)
- `synth-conformance-timidity-windows-2025` (TiMidity++ `2.15.0` official SourceForge Win32 zip with mirror fallbacks + `fetch_fluid_soundfont.ps1`, both SHA-256 verified)
- `synth-conformance-gervill-ubuntu-24.04` (OpenJDK `SoftSynthesizer` + `fluid-soundfont-gm` via `apt`)
- `synth-conformance-gervill-windows-2025` (OpenJDK `SoftSynthesizer` + `fetch_fluid_soundfont.ps1`, SHA-256 verified)

## What this proves — and what it does not prove

- **Proves:** MeloPresto's production session route selection (`melo-realtime-session`), MIDI 1.0 packet emission, and Kernel MTS Single Note Tuning Change encoding (`melo-midi`) are accepted and accurately rendered by three independent, unmodified external software synthesizers (FluidSynth, TiMidity++, and OpenJDK Gervill) across both Linux and Windows hosted CI runners.
- **Does not prove:** live OS MIDI transport timing, USB/Bluetooth/network MIDI delivery, phone-to-desktop connection reliability, or real-time audio driver behavior. Those require dedicated device-to-desktop integration tests outside offline hosted runners.
