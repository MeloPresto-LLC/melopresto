<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Hosted external synthesizer conformance

This directory contains the cross-platform conformance harnesses used by `.github/workflows/synth-conformance-hosted.yml` to verify MeloPresto's production MIDI 1.0, MPE, and MIDI Tuning Standard (MTS) encoders — and headless CLAP plug-in pitch handling — against multiple independent, unmodified free and open-source software synthesizers on public GitHub-hosted runners (`ubuntu-24.04` and `windows-2025`).

## Synthesizers verified

### Standalone MIDI / SoundFont synthesizers (`run_hosted_synth_conformance.py`)

| Synthesizer | `--renderer` | Hosted runners | Offline render configuration |
| --- | --- | --- | --- |
| **FluidSynth 2.x** | `fluidsynth` (default) | `ubuntu-24.04`, `windows-2025` | `-ni -R 0 -C 0 -T wav -O s16 -r 44100` with `FluidR3_GM.sf2` |
| **TiMidity++** | `timidity` | `ubuntu-24.04`, `windows-2025` | `-id -Ow1sS -s 44100 --reverb=0 --chorus=0 --temper-control=yes --preserve-silence` with generated `soundfont "<sf2>" order=0` config (or `--timidity-config`) |
| **OpenJDK Gervill** (`javax.sound.midi` `SoftSynthesizer`) | `gervill` | `ubuntu-24.04`, `windows-2025` | Headless `SoftSynthesizer.openStream` (`reverb=false`, `chorus=false`, `auto gain control=false`, `large mode=true`, `jitter correction=false`, `load default soundbank=false`) with `FluidR3_GM.sf2` |

All three synthesizers natively parse Universal Real-Time MTS Single Note Tuning Change (`F0 7F <dev> 08 02 <program> <count> <key> <semitone> <frac_msb> <frac_lsb> F7`) and standard MTS RPN tuning bank/program selection (RPN `00 04` / `00 03`), and all three render the exact same generated Standard MIDI Files offline to 16-bit PCM WAV.

### Headless CLAP synthesizer plug-ins (`run_hosted_clap_conformance.py`)

| CLAP plug-in | Authors / upstream release | Hosted runners | Routes verified | Input driver |
| --- | --- | --- | --- | --- |
| **Surge XT 1.3.4** (`Surge XT.clap`) | Surge Synth Team (`surge-synthesizer/releases-xt` tag `1.3.4`) | `ubuntu-24.04`, `windows-2025` | CLAP tuning note expression (`+0.5` semitone on key 69) and MPE per-note pitch bend (`LegacyMidi1Mpe`) | Built-in `clap_pitch_probe` (`clap` mode) for CLAP tuning note expression; production `melo-realtime-session` `midi_port_bytes` (`mpe_synthesizer`) via `clap_pitch_probe` `bytes` mode for MPE |
| **Dexed v1.1.1** (`Dexed.clap`) | Digital Suburban / Pascal Gauthier (`asb2m10/dexed` tag `v1.1.1`) | `ubuntu-24.04`, `windows-2025` | MPE per-note pitch bend as loaded (±2,400 cents, bend after Note On, `dexed-1-midi-port` / `LegacyMidi1Mpe`) | Production `melo-realtime-session` `midi_port_bytes` (`dexed-1-midi-port`) via `clap_pitch_probe` `bytes` mode |

The headless CLAP jobs compile `sdk/conformance/realtime-export/probe/clap_pitch_probe.cpp` directly on the runner against pinned CLAP headers (`https://github.com/free-audio/clap`, commit `a47f6badb49d948fd009998f28309cdab78979c9`, MIT) with `-DMELO_BUILD_VST3_PROBE=OFF` (no VST3 SDK required). Each route verifies untuned A4 (key 69) within +/- 10 cents of 440 Hz, a requested +50-cent shift within +/- 5 cents, and note lifecycle attenuation (active RMS > -60 dBFS, release tail <= -80 dBFS or >= 40 dB below active). Note lifecycle uses `window_levels_dbfs` and `evaluate_lifecycle` imported from `run_hosted_synth_conformance.py`. Pitch is measured with a Python standard-library Hann-windowed spectral partial estimator (`estimate_pitch_spectral_partial`, using a real FFT with log-magnitude parabolic and Goertzel DTFT peak refinement): it prefers the direct `1/1` partial near 440 Hz whenever present (handling default patches whose strongest partial is a sub-octave, such as Dexed's 220 Hz partial alongside 440 Hz), falls back to an exact harmonic or subharmonic ratio (`1/2`, `2/1`, `1/4`, `3/1`, `4/1`) only if no direct `1/1` partial is present and the implied fundamental still falls within +/- 10 cents of 440 Hz, tracks the same partial in the tuned render to compute the shift from the partial frequency ratio, and records the method, partial ratio, and raw peak frequencies in `conformance.json`. CLAP plug-ins are measured on their documented pitch routes rather than MTS Single Note Tuning Change.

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

### Headless CLAP plug-ins

Requires CMake (3.25+), a C++17 compiler, pinned CLAP headers (`free-audio/clap` commit `a47f6badb49d948fd009998f28309cdab78979c9`), Rust (`cargo`), Python 3 (standard library only), and one or more `.clap` synthesizer plug-ins.

1. Build `clap_pitch_probe` without the VST3 SDK:

```bash
cmake -S sdk/conformance/realtime-export/probe -B /path/to/clap-probe-build \
  -DCMAKE_BUILD_TYPE=Release \
  -DMELO_BUILD_VST3_PROBE=OFF \
  -DMELO_CLAP_SDK=/path/to/clap
cmake --build /path/to/clap-probe-build --config Release --target clap_pitch_probe
```

2. Write a plug-in manifest JSON (or pass repeatable `--plugin-spec` JSON objects) and run `run_hosted_clap_conformance.py`:

```bash
python3 sdk/conformance/realtime-export/hosted-synth/run_hosted_clap_conformance.py \
  --probe /path/to/clap-probe-build/bin/Release/clap_pitch_probe \
  --plugins-manifest /path/to/manifest.json \
  --out /path/to/output-dir
```

Each plug-in gets its own `<out>/<plugin-id>/conformance.json` (plus logs, `.bytes` schedules, `probe.json`, and 48 kHz mono float32 `.f32` renders), and `<out>/conformance.json` summarizes all plug-ins measured in the run.

## Hosted CI artifacts and pinned downloads

`.github/workflows/synth-conformance-hosted.yml` runs eight jobs and uploads evidence artifacts for each:

- `synth-conformance-ubuntu-24.04` (FluidSynth via `apt`: `fluidsynth` + `fluid-soundfont-gm`)
- `synth-conformance-windows-2025` (FluidSynth `v2.6.4` official Windows x64 zip + Debian/Ubuntu `fluid-soundfont-gm` `.deb`, both SHA-256 verified)
- `synth-conformance-timidity-ubuntu-24.04` (TiMidity++ via `apt`: `timidity` + `fluid-soundfont-gm`)
- `synth-conformance-timidity-windows-2025` (TiMidity++ `2.15.0` official SourceForge Win32 zip with mirror fallbacks + `fetch_fluid_soundfont.ps1`, both SHA-256 verified)
- `synth-conformance-gervill-ubuntu-24.04` (OpenJDK `SoftSynthesizer` + `fluid-soundfont-gm` via `apt`)
- `synth-conformance-gervill-windows-2025` (OpenJDK `SoftSynthesizer` + `fetch_fluid_soundfont.ps1`, SHA-256 verified)
- `synth-conformance-clap-ubuntu-24.04` (headless `clap_pitch_probe` built against pinned `free-audio/clap` commit `a47f6badb49d948fd009998f28309cdab78979c9`; Surge XT `1.3.4` `surge-xt-linux-1.3.4-pluginsonly.tar.gz` verified by SHA-256 pinned from the official archive (whose MD5 matches the release's `md5sum.txt`) and by exact byte length; Dexed `v1.1.1` `Dexed-1.1.1-lnx.zip` SHA-256 verified against official `artifact_sha256sum.txt`)
- `synth-conformance-clap-windows-2025` (headless `clap_pitch_probe` built with MSVC against the same pinned CLAP headers; Surge XT `1.3.4` `surge-xt-win64-1.3.4-pluginsonly.zip` verified by SHA-256 pinned from the official archive (whose MD5 matches the release's `md5sum.txt`) and by exact byte length; Dexed `v1.1.1` `Dexed-1.1.1-win.zip` SHA-256 verified against official `artifact_sha256sum.txt`)

## What this proves — and what it does not prove

- **Proves:**
  - MeloPresto's production session route selection (`melo-realtime-session`), MIDI 1.0 packet emission, and Kernel MTS Single Note Tuning Change encoding (`melo-midi`) are accepted and accurately rendered offline by three independent, unmodified open-source software synthesizers (FluidSynth, TiMidity++, and OpenJDK Gervill) across Linux and Windows hosted CI runners.
  - Unmodified third-party CLAP synthesizer plug-ins (Surge XT 1.3.4 and Dexed v1.1.1) load and render offline in a headless CLAP host (`clap_pitch_probe`) on Linux and Windows runners, accurately reproducing untuned A4 and +50-cent microtonal offsets via their documented pitch routes — CLAP tuning note expression on Surge XT, and MeloPresto's production `midi_port_bytes` MPE output on both Surge XT (`mpe_synthesizer`) and Dexed (`dexed-1-midi-port`).
- **Does not prove:** live OS MIDI transport timing, live USB/Bluetooth/network MIDI phone-to-desktop connections, plug-in GUI or DAW host integration, or real-time audio driver behavior. All hosted jobs render offline in headless processes; live device-to-desktop and GUI-host checks require dedicated hardware and desktop environments outside hosted CI runners.
