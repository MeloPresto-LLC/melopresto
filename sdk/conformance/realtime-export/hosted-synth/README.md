<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Hosted external synthesizer conformance

This directory contains the cross-platform conformance harnesses used by `.github/workflows/synth-conformance-hosted.yml` to verify MeloPresto's production MIDI 1.0, MPE, and MIDI Tuning Standard (MTS) encoders — and headless CLAP and VST3 plug-in pitch handling — against multiple independent, unmodified free and open-source software synthesizers on public GitHub-hosted runners (`ubuntu-24.04` and `windows-2025`).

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
| **Six Sines v1.2.1** (`Six Sines.clap`) | BaconPaul (`baconpaul/six-sines` tag `v1.2.1`, build `18ecb36`) | `ubuntu-24.04`, `windows-2025` | CLAP tuning note expression (`+0.5` semitone on key 69, profile `six-sines-1-clap`); does not follow MPE | Built-in `clap_pitch_probe` (`clap` mode) |
| **OB-Xf Nightly 1.1** (`OB-Xf.clap`) | Surge Synth Team (`surge-synthesizer/OB-Xf` tag `Nightly`, build `2026-12-15-3d8505d`) | `ubuntu-24.04`, `windows-2025` | MPE per-note pitch bend after MPE Configuration Message (±1,200 cents via RPN 0/0, bend one sample after Note On, profile `ob-xf-nightly-clap` / `LegacyMidi1Mpe`); does not follow CLAP tuning note expression | Production `melo-realtime-session` `hosted_clap_bytes` (`select_hosted_plugin` -> `ob-xf-nightly-clap` -> `MidiPortOutput`) via `clap_pitch_probe` `bytes` mode |
| **Odin 2 v2.4.2** (`Odin2.clap`) | TheWaveWarden (`TheWaveWarden/odin2` tag `v2.4.2`) | `ubuntu-24.04`, `windows-2025` | Whole-plug-in MIDI 1.0 channel pitch bend (±12 semitones, profile `odin2-2-clap` / `LegacyMidi1Basic`): untuned A4, +50 cents, -50 cents, +M2 (+200 cents), +600 cents, and full-scale ±1,200 cents bend-range verification; informational telemetry records that neither CLAP tuning note expression nor two-voice MPE is followed | Production `melo-midi` `BasicMidi1Encoder` (`MonophonicResidualBend`, ±12 semitones) via `clap_pitch_probe` `bytes` mode, plus `hosted_clap_bytes` route-selection check and built-in `clap`/`mpe` informational probes |

> **Why Odin 2 uses `channel_pitch_bend`:** Odin 2 (`odin2-2-clap.json`) follows neither CLAP tuning note expression nor per-channel MPE; `select_hosted_plugin` selects `LegacyMidi1Basic` / `MidiBytes`. Its meaningful microtuning surface is whole-plug-in MIDI 1.0 channel pitch bend with a ±12-semitone range (`channel_pitch_bend_range_semitones == 12`). The harness verifies `hosted_clap_bytes` selects `odin2-2-clap` / `LegacyMidi1Basic`, encodes channel-0 pitch bend + Note On/Off schedules with MeloPresto's production `melo_midi::BasicMidi1Encoder` (`BasicMidi1Policy::MonophonicResidualBend`), verifies untuned A4 (±10 cents), +50 cents, -50 cents, +M2 (+200 cents), half-scale (+600 cents), and full-scale (±1,200 cents) shifts within ±5 cents alongside note lifecycle and bend-range checks (guarding +1,200 cents against unbent octave-harmonic aliasing), and runs `clap_tuning_expression` and `clap_mpe_probe` with `required: false` to record profile-matching non-support telemetry.

> **Why OB-Xf uses Nightly 1.1 and `hosted_clap_bytes`:** OB-Xf stable `v1.0.3` was measured not to follow MPE (enforced by `sdk/realtime-export/session/tests/hosted_selection.rs` and `ob-xf-nightly-clap.json`'s `firmware_prefix: "1.1."`), so hosted conformance pins the SHA-256-verified Nightly 1.1 build (`2026-12-15-3d8505d`) until a stable `1.1.x` tag is released upstream. On MPE, OB-Xf requires both an MPE Configuration Message (`RPN 0/6`) and per-note pitch bends sent after Note On (`mpe_pitch_bend_follows_note_on == true`); `ReceiverStatement::MpeSynthesizer` in `midi_port_bytes` sends bends before Note On (`mpe_pitch_bend_follows_note_on == false`), and `select_midi_port_for_receiver` rejects hosted CLAP profiles. The `melo-realtime-session` example `hosted_clap_bytes` invokes `select_hosted_plugin` with `HostedPluginReport::clap(false, true)` so OB-Xf's shipped `ob-xf-nightly-clap` profile drives `MidiPortOutput` directly (emitting the MPE Configuration Message, RPN 0/0 = 12 semitones, and `after_note_on: true` bends), and `clap_pitch_probe` services the main thread for 100 ms between setup CCs and the first Note On so OB-Xf applies the MPE setup before the note starts.

The headless CLAP jobs compile `sdk/conformance/realtime-export/probe/clap_pitch_probe.cpp` directly on the runner against pinned CLAP headers (`https://github.com/free-audio/clap`, commit `a47f6badb49d948fd009998f28309cdab78979c9`, MIT) with `-DMELO_BUILD_VST3_PROBE=OFF` (no VST3 SDK required). Each route verifies untuned A4 (key 69) within +/- 10 cents of 440 Hz, a requested +50-cent shift within +/- 5 cents, and note lifecycle attenuation (active RMS > -60 dBFS, release tail <= -80 dBFS or >= 40 dB below active). Note lifecycle uses `window_levels_dbfs` and `evaluate_lifecycle` imported from `run_hosted_synth_conformance.py`. Pitch is measured with a Python standard-library Hann-windowed spectral partial estimator (`estimate_pitch_spectral_partial`, using a real FFT with log-magnitude parabolic and Goertzel DTFT peak refinement): it prefers the direct `1/1` partial near 440 Hz whenever present (handling default patches whose strongest partial is a sub-octave, such as Dexed's 220 Hz partial alongside 440 Hz), falls back to an exact harmonic or subharmonic ratio (`1/2`, `2/1`, `1/4`, `3/1`, `4/1`) only if no direct `1/1` partial is present and the implied fundamental still falls within +/- 10 cents of 440 Hz, tracks the same partial in the tuned render to compute the shift from the partial frequency ratio, and records the method, partial ratio, and raw peak frequencies in `conformance.json`. CLAP plug-ins are measured on their documented pitch routes rather than MTS Single Note Tuning Change.

### Headless VST3 synthesizer plug-ins (`run_hosted_vst3_conformance.py`)

| VST3 plug-in | Authors / upstream release | Hosted runners | Routes verified | Input driver |
| --- | --- | --- | --- | --- |
| **RipplerX v1.5.20** (`RipplerX.vst3` bundle) | Tilr (`tiagolr/ripplerx` tag `v1.5.20`, GPL-3.0) | `ubuntu-24.04`, `windows-2025` | Whole-plug-in MIDI 1.0 channel pitch bend (±2 semitones, profile `ripplerx-1` / `LegacyMidi1Basic`): untuned A4, +50 cents, -50 cents, +100 cents, full-scale -200 cents and +M2 (+200 cents) bend-range verification, plus production `NoteOutOfRange` refusal check for unreachable +600 cents on fixed key 69; informational telemetry records that VST3 note-on tuning, VST3 tuning note expression, and two-voice MPE are not followed | Production `melo-midi` `BasicMidi1Encoder` (`MonophonicResidualBend`, ±2 semitones) via `vst3_pitch_probe` `bytes` mode, plus `hosted_vst3_selection` route-selection check and built-in `vst3`/`mpe` informational probes |
| **JS80P 4.1.1** (`js80p.vst3` single-file SSE2) | Attila M. Magyar (`attilammagyar/js80p` tag `v4.1.1`, GPL-3.0) | `ubuntu-24.04`, `windows-2025` | Single-note MPE pitch-bend delivery with `js80p-melo-mpe.js80p` (direct ±12 semitones, `js80p-4` / `LegacyMidi1Mpe`) and channel pitch bend (±12 semitones nominal, ±11.88 semitones effective via `sdk/realtime-export/presets/js80p-melo-vibrato.js80p` restored through VST3 `IComponent::setState`): untuned A4, +50 cents, -50 cents, +M2 (+200 cents), +600 cents (preset-scaled +594 cents), and full-scale ±1,200 cents (preset-scaled ±1,188 cents); informational telemetry records default Blank patch behavior and that two-voice MPE requires MPE zone `Lo 15` | Production `melo-realtime-session` `midi_port_bytes` (`js80p-4`) and `melo-midi` `BasicMidi1Encoder` (`MonophonicResidualBend`, ±12 semitones) via `vst3_pitch_probe --state js80p-melo-vibrato.js80p ... bytes`, plus built-in `vst3`/`mpe` informational probes |
| **Resonarium 0.1.1 Instrument** (`Resonarium.vst3` bundle) | Soule DSP (`gabrielsoule/resonarium` tag `v0.1.1`, GPL-3.0) | `ubuntu-24.04`, `windows-2025` | MPE per-note pitch bend (fixed ±48-semitone MPE range, range messages not followed, profile `resonarium-0` / `LegacyMidi1Mpe`): untuned A4, +50 cents, -50 cents, +M2 (+200 cents), and +600 cents plus note lifecycle checks; informational telemetry records that native VST3 tuning is not followed (`expected_followed: false`) and that two-voice MPE is followed (`expected_followed: true`) | Production `melo-realtime-session` `midi_port_bytes` (`mpe_synthesizer`, 48-semitone range) via `vst3_pitch_probe --param-title "Enabled wb0r0=1.0" --param-title "impExciter0  Enabled=1.0" ... bytes`, plus `hosted_vst3_selection` (`resonarium-0` / `LegacyMidi1Mpe` / `NoteEvents`) and built-in `vst3`/`mpe` informational probes |
| **Uhhyou EnvelopedSine 0.1.29** (`EnvelopedSine.vst3` bundle) | ryukau (`ryukau/VSTPlugins` tag `UhhyouPlugins0.71.0`, GPL-3.0) | `ubuntu-24.04`, `windows-2025` | VST3 note-on tuning field (`Event::kNoteOnEvent.noteOn.tuning`, profile `uhhyou-envelopedsine-0` / `Vst3NoteOnTuning`): untuned A4, +50 cents, -50 cents, and -31.2 cents plus note lifecycle checks; informational telemetry confirms VST3 tuning note expression and MPE are not followed | Production `hosted_vst3_selection` (`uhhyou-envelopedsine-0` / `Vst3NoteOnTuning` / `NoteEvents`) + headless `vst3_pitch_probe` (`noteon` and built-in `vst3` modes) |
| **Uhhyou IterativeSinCluster 0.1.31** (`IterativeSinCluster.vst3` bundle) | ryukau (`ryukau/VSTPlugins` tag `UhhyouPlugins0.71.0`, GPL-3.0) | `ubuntu-24.04`, `windows-2025` | VST3 note-on tuning field (`Event::kNoteOnEvent.noteOn.tuning`, profile `uhhyou-iterativesincluster-0` / `Vst3NoteOnTuning`): untuned key-60-vs-key-69 scaling (-900 cents), +50 cents, -50 cents, and -31.2 cents measured via log-frequency spectral cross-correlation (`spectrum_shift`) plus note lifecycle checks; informational telemetry confirms MPE is not followed | Production `hosted_vst3_selection` (`uhhyou-iterativesincluster-0` / `Vst3NoteOnTuning` / `NoteEvents`) + headless `vst3_pitch_probe` (`noteon` and built-in `vst3` modes) |
| **Uhhyou SyncSawSynth 0.1.33** (`SyncSawSynth.vst3` bundle) | ryukau (`ryukau/VSTPlugins` tag `UhhyouPlugins0.71.0`, GPL-3.0) | `ubuntu-24.04`, `windows-2025` | VST3 note-on tuning field (`Event::kNoteOnEvent.noteOn.tuning`, profile `uhhyou-syncsawsynth-0` / `Vst3NoteOnTuning`): untuned A4, +50 cents, -50 cents, and -31.2 cents plus note lifecycle checks; informational telemetry confirms VST3 tuning note expression and MPE are not followed | Production `hosted_vst3_selection` (`uhhyou-syncsawsynth-0` / `Vst3NoteOnTuning` / `NoteEvents`) + headless `vst3_pitch_probe` (`noteon` and built-in `vst3` modes) |
| **Helm 0.9.0** (`helm64.vst3` single-file) | Matt Tytel (`tytel.org/helm`, `mtytel/helm` archived, GPL-3.0) | `windows-2025` | Whole-plug-in MIDI 1.0 channel pitch bend (±2 semitones default as loaded): untuned A4, +50 cents, -50 cents, +100 cents, full-scale -200 cents and +M2 (+200 cents) bend-range verification, plus production `NoteOutOfRange` refusal check for unreachable +600 cents on fixed key 69; informational telemetry records VST3 note-on tuning, VST3 tuning note expression, and as-loaded MPE behavior | Production `melo-midi` `BasicMidi1Encoder` (`MonophonicResidualBend`, ±2 semitones) via `vst3_pitch_probe` `bytes` mode, plus built-in `vst3`/`mpe` informational probes |

> **Why Resonarium uses `--param-title` overrides and `midi_port_bytes` (`mpe_synthesizer`):** Resonarium 0.1.1 loads silently because all of its waveguide resonators and exciters start switched off. Rather than committing an opaque binary state file, `vst3_pitch_probe` accepts repeatable `--param-title <exact-title>=<normalized-value>` flags that resolve exact UTF-8 parameter titles through `IEditController::getParameterInfo`, apply them via `IEditController::setParamNormalized` before activation, inject them into `inputParameterChanges` at sample offset 0 of block 0, and record the resolved parameter IDs and controller readbacks in `probe.json`. Passing `"Enabled wb0r0=1.0"` and `"impExciter0  Enabled=1.0"` (note two spaces) reproduces the macOS measurement setup portably across Linux and Windows, and audible untuned output confirms the setup took effect. Because `resonarium-0.json` declares `route_prefix: "vst3"`, `select_midi_port_for_receiver` treats it as a hosted plug-in rather than a generic MIDI-port receiver; the harness verifies `resonarium-0` -> `LegacyMidi1Mpe` / `NoteEvents` through `hosted_vst3_selection` using the binary's reported identity (`Resonarium` `0.1.0`) and drives audio rendering through production `midi_port_bytes` with `ReceiverStatement::MpeSynthesizer` (which uses the MPE specification's 48-semitone range, matching Resonarium's fixed 48-semitone range, and sends bends before Note On).

> **Why Uhhyou synths verify via `hosted_vst3_selection` + `vst3_pitch_probe` (`noteon` + `vst3`), why EnvelopedSine sets `active_level_window_s`, and why IterativeSinCluster uses `spectrum_shift`:** VST3 note-on tuning (`Event::kNoteOnEvent.noteOn.tuning`) is a VST3 note-event route, not a MIDI-port byte stream. The production offline renderer (`sdk/audio/output` + `sdk/audio/vst3-host`) carries macOS/Linux host assumptions, external MTS-ESP sources, and audio-codec dependencies outside lightweight Windows/Linux hosted CI. Mirroring how the CLAP suite verifies CLAP tuning note expression on Surge XT and Six Sines, the `vst3_note_on_tuning` route verifies production route selection (`Vst3NoteOnTuning` / `NoteEvents`) via `melo-realtime-session`'s `hosted_vst3_selection` and verifies offline VST3 note-on tuning audio via `vst3_pitch_probe` (`noteon` mode for 1.50 s hold + 1.95 s post-release tail across untuned A4, `+50 c`, `-50 c`, and `-31.2 c`, cross-checked against built-in `vst3` mode `t0..t9`). EnvelopedSine (percussive AD-envelope sine bank that decays cleanly before release) and SyncSawSynth (sustained sync-saw) both measure cleanly at their 440 Hz `1/1` fundamental over `[0.30, 0.90]` s with `estimate_pitch_spectral_partial`; IterativeSinCluster synthesizes a 512-sine tone cluster whose partials follow `f0 * (1 + mod(...))`, so it uses a pure-Python stdlib log-frequency spectral cross-correlation (`hann_fft_log_spectrum_xcorr`, matching `sdk/conformance/realtime-export/probe/spectrum_shift.py` and `stage1-e2e.json`) verifying non-trivial key-60-vs-key-69 `-900 c` scaling (±10 cents) and all note-on tuning shifts (±5 cents) alongside strict lifecycle checks. Because EnvelopedSine's default note starts at `0.05` s and decays out before `0.73` s, its RMS over the default `[0.30, 0.90]` s window has already fallen to about `-95.8 dBFS`, below the `-60 dBFS` active-level floor (`MIN_ACTIVE_RMS_DBFS`), even though its `1/1` spectral partial still resolves exact pitch. `vst3_note_on_tuning` therefore supports an optional per-route manifest field `active_level_window_s: [start_s, end_s]` (validated as two finite numbers with `0 <= start < end`) that overrides only the active-level RMS measurement window for the lifecycle check across every render in that route while leaving the `[0.30, 0.90]` s pitch-estimation window, the `[2.75, 3.45]` s release-tail window, and all level/pitch tolerances unchanged. EnvelopedSine sets `"active_level_window_s": [0.02, 0.20]` (measuring ~`-41.2 dBFS` active RMS against exact digital silence in the release tail); routes that omit `active_level_window_s` continue to measure active level over `[0.30, 0.90]` s.

> **Why RipplerX checks ±200 cents (+M2) and records +600 cents as unreachable:** RipplerX (`ripplerx-1.json`) follows neither VST3 note-on tuning, VST3 tuning note expression, nor MPE; its measured channel pitch-bend range is ±2 semitones (`channel_pitch_bend_range_semitones == 2`). `+50 c`, `-50 c`, `+100 c`, and full-scale `±200 c` (`±M2`) are all reachable and verified within ±5 cents alongside bend-range confirmation (`2.00 ± 0.10` semitones) and note lifecycle checks. A `+600 c` request on fixed MIDI key 69 exceeds a 2-semitone bend ceiling, so the harness verifies that MeloPresto's production `BasicMidi1Encoder` explicitly refuses it with `MidiError::NoteOutOfRange` rather than silently emitting a clamped wrong pitch (in production, playing a note 600 cents above A4 projects to a different MIDI key whose residual fits inside the bend range).

> **Why JS80P loads `js80p-melo-vibrato.js80p` via VST3 `setState` and checks 11.88-semitone effective span:** JS80P 4.1.1's default `Blank` patch assigns no controller to oscillator fine detune, and JS80P ignores MIDI MPE Configuration Messages (the receiver must use zone `Lo 15`, documented in `sdk/realtime-export/presets/README.md`). Restoring MeloPresto's product-maintained preset `sdk/realtime-export/presets/js80p-melo-vibrato.js80p` via standard VST3 `IComponent::setState` wires Pitch Wheel through macros `F1` (`[0.00, 0.99]`) and `F2` (`[0.01, 1.00]`) into centered `LFO 7` (`L7`) and both oscillators' `±1,200`-cent fine detune, reserving 1% (`±12` cents) for CC 1 vibrato headroom (`0.99 × ±1,200 = ±1,188` cents). The harness verifies `midi_port_bytes` (`js80p-4` / `LegacyMidi1Mpe`) and `BasicMidi1Encoder` (`±12` semitones) against strict ±5-cent tolerances on untuned A4, `+50 c`, `-50 c`, and `+M2 (+200 c)`, verifies `+600 c` and full-scale `±1,200 c` against the preset's exact `0.99×` macro-scaled targets (`+594 c` and `±1,188 c`, effective range `11.88 ± 0.10` semitones, with octave-alias guard on `+1,200 c`), and records informational telemetry for the default Blank patch and headless MPE Configuration Message non-response. The SSE2 x86_64 single-file VST3 builds are pinned for universal runner CPU portability (JS80P's upstream documentation confirms SSE2 and AVX share the identical synthesis engine).

> **Why Helm runs on `windows-2025` only:** Matt Tytel's `mtytel/helm` repository is archived upstream (latest release `v0.9.0`), and the official Linux package (`helm_0.9.0_amd64_r.deb`) ships only LV2, VST2, and standalone binaries — no VST3 or CLAP (its vendored JUCE 5.3.2 predates JUCE 6 Linux VST3 support). The official free Windows 64-bit MSI (`Helm_64bit_v0_9_0_r.msi`) ships a 64-bit single-file VST3 (`helm64.vst3`) that unpacks headlessly via `msiexec /a ... /qn` with no account wall. As loaded, Helm exposes a ±2-semitone default `pitch_bend_range` and maps MIDI pitch bend through JUCE's `IMidiMapping`, so `vst3-windows` verifies it via `vst3_channel_pitch_bend` (±2 semitones, with `NoteOutOfRange` refusal on +600 cents) alongside informational `vst3`/`mpe` probes.

The headless VST3 jobs compile `sdk/conformance/realtime-export/probe/vst3_pitch_probe.cpp` directly on the runner against Steinberg Media Technologies GmbH's pinned VST 3 SDK (`https://github.com/steinbergmedia/vst3sdk`, tag `v3.8.1_build_84`, commit `3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96`, MIT, with verified shallow submodules `base`, `cmake`, `pluginterfaces`, and `public.sdk`) with `-DMELO_BUILD_VST3_PROBE=ON`. `run_hosted_vst3_conformance.py` imports the exact same Hann-windowed spectral partial pitch estimator, note-lifecycle checks, and tolerances (±10 cents untuned A4, ±5 cents requested shifts, active RMS > -60 dBFS, release tail <= -80 dBFS or >= 40 dB below active) from `run_hosted_clap_conformance.py` and `run_hosted_synth_conformance.py`.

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

### Headless VST3 plug-ins

Requires CMake (3.25+), a C++17 compiler, Steinberg's pinned VST 3 SDK (`steinbergmedia/vst3sdk` tag `v3.8.1_build_84`, commit `3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96`, with submodules `base`, `cmake`, `pluginterfaces`, and `public.sdk`), Rust (`cargo`), Python 3 (standard library only), and one or more `.vst3` plug-in bundles or single-file `.vst3` binaries.

1. Build `vst3_pitch_probe`:

```bash
cmake -S sdk/conformance/realtime-export/probe -B /path/to/vst3-probe-build \
  -DCMAKE_BUILD_TYPE=Release \
  -DMELO_BUILD_VST3_PROBE=ON \
  -DMELO_VST3_SDK=/path/to/vst3sdk
cmake --build /path/to/vst3-probe-build --config Release --target vst3_pitch_probe
```

2. Write a plug-in manifest JSON (or pass repeatable `--plugin-spec` JSON objects) and run `run_hosted_vst3_conformance.py`:

```bash
python3 sdk/conformance/realtime-export/hosted-synth/run_hosted_vst3_conformance.py \
  --probe /path/to/vst3-probe-build/bin/Release/vst3_pitch_probe \
  --plugins-manifest /path/to/manifest.json \
  --out /path/to/output-dir
```

## Hosted CI artifacts and pinned downloads

`.github/workflows/synth-conformance-hosted.yml` runs ten jobs and uploads evidence artifacts for each:

- `synth-conformance-ubuntu-24.04` (FluidSynth via `apt`: `fluidsynth` + `fluid-soundfont-gm`)
- `synth-conformance-windows-2025` (FluidSynth `v2.6.4` official Windows x64 zip + Debian/Ubuntu `fluid-soundfont-gm` `.deb`, both SHA-256 verified)
- `synth-conformance-timidity-ubuntu-24.04` (TiMidity++ via `apt`: `timidity` + `fluid-soundfont-gm`)
- `synth-conformance-timidity-windows-2025` (TiMidity++ `2.15.0` official SourceForge Win32 zip with mirror fallbacks + `fetch_fluid_soundfont.ps1`, both SHA-256 verified)
- `synth-conformance-gervill-ubuntu-24.04` (OpenJDK `SoftSynthesizer` + `fluid-soundfont-gm` via `apt`)
- `synth-conformance-gervill-windows-2025` (OpenJDK `SoftSynthesizer` + `fetch_fluid_soundfont.ps1`, SHA-256 verified)
- `synth-conformance-clap-ubuntu-24.04` (headless `clap_pitch_probe` built against pinned `free-audio/clap` commit `a47f6badb49d948fd009998f28309cdab78979c9`):
  - Surge XT `1.3.4`: `https://github.com/surge-synthesizer/releases-xt/releases/download/1.3.4/surge-xt-linux-1.3.4-pluginsonly.tar.gz` (SHA-256 `dd431b75f5fa197c4bffa6ca27ca46970f0a94c834119bb1db7decdeec4c28db`, MD5 `0180f06ec7a8445b1c749471e29c702b` matching `md5sum.txt`, 97,294,804 bytes)
  - Dexed `v1.1.1`: `https://github.com/asb2m10/dexed/releases/download/v1.1.1/Dexed-1.1.1-lnx.zip` (SHA-256 `54127bb66a88e5dff23001d2c4141b47da233f71290b02be070e3f7326cb7ba6` matching `artifact_sha256sum.txt`)
  - Six Sines `v1.2.1` (build `18ecb36`): `https://github.com/baconpaul/six-sines/releases/download/v1.2.1/six-sines-Linux-2026-07-20-18ecb36.zip` (SHA-256 `9b5353eebfec3e462c80ed8c0f53c965e6262bb38537518159cce71de7eace41`, 28,862,299 bytes)
  - OB-Xf `Nightly` 1.1 (build `2026-12-15-3d8505d`): `https://github.com/surge-synthesizer/OB-Xf/releases/download/Nightly/ob-xf-Linux-2026-12-15-3d8505d.zip` (SHA-256 `8f70b81870b73e0caf58d2681c099280b8f1fcee6bc8f69e27f0d41226d10430`)
  - Odin 2 `v2.4.2`: `https://github.com/TheWaveWarden/odin2/releases/download/v2.4.2/Odin2.4.2Linux.zip` (SHA-256 `003839477e43ccaf84fe49df6e7f76c83c7978f99a612ec2d6d97c5bea62cd4e`, 66,599,206 bytes)
- `synth-conformance-clap-windows-2025` (headless `clap_pitch_probe` built with MSVC against the same pinned CLAP headers):
  - Surge XT `1.3.4`: `https://github.com/surge-synthesizer/releases-xt/releases/download/1.3.4/surge-xt-win64-1.3.4-pluginsonly.zip` (SHA-256 `564e162c560af07ad4ed47fe1bfcd827cf97a575de30d06c48249aad2e7c35e6`, MD5 `d318e95ca79a5ee70ddafec04313a00c` matching `md5sum.txt`, 49,093,875 bytes)
  - Dexed `v1.1.1`: `https://github.com/asb2m10/dexed/releases/download/v1.1.1/Dexed-1.1.1-win.zip` (SHA-256 `567eabcfd15674aaae51ca8cbe30b003c6562aeb18ee5bef1f86249cbb3e319c` matching `artifact_sha256sum.txt`)
  - Six Sines `v1.2.1` (build `18ecb36`): `https://github.com/baconpaul/six-sines/releases/download/v1.2.1/six-sines-Windows-2026-07-20-18ecb36.zip` (SHA-256 `9f7c7fa5cb1c5e11b53c0a9306ee443149cc7bc0a109380dbbe1578f3a7b6e5d`, 22,398,434 bytes)
  - OB-Xf `Nightly` 1.1 (build `2026-12-15-3d8505d`): `https://github.com/surge-synthesizer/OB-Xf/releases/download/Nightly/ob-xf-Windows-2026-12-15-3d8505d.zip` (SHA-256 `9f31e56b8c680e24b5b8649b03be8246ca81a6658dc6a9cf659480f763a8985d`)
  - Odin 2 `v2.4.2`: `https://github.com/TheWaveWarden/odin2/releases/download/v2.4.2/Odin2.4.2WinInstaller.exe` (SHA-256 `492178a13e9f4c88704b7d68fc23c946f9fb295d6b3499beae7acf4a35e994d1`, 41,117,713 bytes; Inno Setup 6.7.0 installer verified by byte length and SHA-256 before running unattended with `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-`)
- `synth-conformance-vst3-ubuntu-24.04` (headless `vst3_pitch_probe` built against pinned Steinberg `vst3sdk` `v3.8.1_build_84` commit `3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96`):
  - RipplerX `v1.5.20`: `https://github.com/tiagolr/ripplerx/releases/download/v1.5.20/ripplerx-linux-v1.5.20.zip` (SHA-256 `e39e0296d120c3eb4a844dfa3a72b8ed8f6091c3bacdde03d1172d985e69570f`, 6,361,099 bytes)
  - JS80P `4.1.1` (SSE2 single-file): `https://github.com/attilammagyar/js80p/releases/download/v4.1.1/js80p-4_1_1-linux-x86_64-sse2-vst3_single.zip` (SHA-256 `c7466a8d8e69404652b09183feb192623625ff73e7db1991e8513f7149771af7` matching `js80p-4_1_1.sha256`, 4,572,286 bytes)
  - Resonarium `0.1.1` Instrument: `https://github.com/gabrielsoule/resonarium/releases/download/v0.1.1/Resonarium-Instrument-0.1.1-Linux.zip` (SHA-256 `49be679262c7421ef8ddd611fdacc3590e5a7ac381b3cf20d7d3a7a17125d464`, 25,429,779 bytes)
  - Uhhyou EnvelopedSine `0.1.29` (`UhhyouPlugins0.71.0`): `https://github.com/ryukau/VSTPlugins/releases/download/UhhyouPlugins0.71.0/EnvelopedSine_0.1.29.zip` (SHA-256 `42a0a8b62ecbe6b52ce307cc9d8c6d7b62fe280e467baeaa84f56e7a08f253a3`, 2,954,319 bytes)
  - Uhhyou IterativeSinCluster `0.1.31` (`UhhyouPlugins0.71.0`): `https://github.com/ryukau/VSTPlugins/releases/download/UhhyouPlugins0.71.0/IterativeSinCluster_0.1.31.zip` (SHA-256 `4fcd1479c1d1b0215432ac4c9164bf609411cde580febe1910cb9a9d67266b43`, 2,842,848 bytes)
  - Uhhyou SyncSawSynth `0.1.33` (`UhhyouPlugins0.71.0`): `https://github.com/ryukau/VSTPlugins/releases/download/UhhyouPlugins0.71.0/SyncSawSynth_0.1.33.zip` (SHA-256 `1455ff5ac5371aa15b453d672a8a57b1be6f5417d86b2e3766bdda4cd983bbc1`, 2,701,436 bytes)
- `synth-conformance-vst3-windows-2025` (headless `vst3_pitch_probe` built with MSVC against the same pinned Steinberg VST 3 SDK):
  - RipplerX `v1.5.20`: `https://github.com/tiagolr/ripplerx/releases/download/v1.5.20/ripplerx-win-v1.5.20.zip` (SHA-256 `92c77095c8f0881a1763307cea3aae7a1ffad23a1aae800e6f51aa056998bda3`, 6,953,124 bytes)
  - JS80P `4.1.1` (SSE2 single-file): `https://github.com/attilammagyar/js80p/releases/download/v4.1.1/js80p-4_1_1-windows-x86_64-sse2-vst3_single.zip` (SHA-256 `f09cecb0fe4473883c29fc07591dac9e492ec12f889135b71ec30305f711ae12` matching `js80p-4_1_1.sha256`, 5,214,683 bytes)
  - Resonarium `0.1.1` Instrument: `https://github.com/gabrielsoule/resonarium/releases/download/v0.1.1/Resonarium-Instrument-0.1.1-Windows.zip` (SHA-256 `c11df2d5fa87be29589e094e301b13ba13968ce66b0ccb87c9f7d884821ebf55`, 19,402,095 bytes)
  - Uhhyou EnvelopedSine `0.1.29`, IterativeSinCluster `0.1.31`, and SyncSawSynth `0.1.33` (`UhhyouPlugins0.71.0`): same multi-platform bundles and SHA-256 checksums as Linux above (each archive contains both `Contents/x86_64-linux/*.so` and `Contents/x86_64-win/*.vst3`).
  - Helm `0.9.0`: `https://tytel.org/static/dist/Helm_64bit_v0_9_0_r.msi` (SHA-256 `18ca2364b8d52e6f9693a195e769279472a6ea6c3704480ced88ad327a5d8e29`, 19,533,824 bytes; official free Windows MSI verified by byte length and SHA-256 before unattended `msiexec /a ... /qn` extraction of the 64-bit `helm64.vst3` single-file binary, 8,884,736 bytes).

## Synthesizers assessed but not added to hosted conformance

Several widely respected free and open-source software synthesizers were assessed for unattended headless conformance on GitHub-hosted `ubuntu-24.04` and `windows-2025` runners and were not added (or, for Helm, were added on Windows only) for packaging, platform, or headless-invocation reasons unrelated to their musical or synthesis quality:

- **Helm on Linux (`ubuntu-24.04`)** (Matt Tytel, GPL-3.0; `mtytel/helm` archived upstream): the official Linux package (`helm_0.9.0_amd64_r.deb`, SHA-256 `aedf8b676657f72782513e5ad5f9c61a6bc21fe9357b23052928adafa8215eca`) ships standalone, LV2, and VST2 binaries only, with no VST3 or CLAP binary (its vendored JUCE 5.3.2 predates JUCE 6 Linux VST3 support), and Helm is not packaged in Ubuntu 24.04 `noble`. Helm is verified on `windows-2025` via its official 64-bit Windows VST3 (`helm64.vst3`).
- **ZynAddSubFX** (Nasca Octavian Paul, Mark McCurry, and contributors, GPL-2.0+; `zynaddsubfx/zynaddsubfx`): Ubuntu 24.04 `noble` packages (`3.0.6-6build3`) and upstream CMake builds ship standalone, LV2, VST2, and DSSI plug-ins, with no VST3 or CLAP target on Linux or Windows. Official prebuilt Zyn-Fusion binaries are paid releases (free builds are time-limited demos), and the standalone CLI (`-U`/`--no-gui`, `-I`, `-O`) only registers real-time I/O engines (`NULL`, `OSS`, `ALSA`, `JACK`, `PA`, `SNDIO`) with no offline Standard MIDI File input or `-O wav` offline renderer (`WavEngine` is a real-time output tap started via GUI or OSC). Its MIDI path supports channel pitch bend (±200 cents default), static Scala tables, and a ZynAddSubFX-specific SysEx extension rather than standard MPE or MTS.
- **Yoshimi** (Alan Calvert, Will Godfrey, and contributors, GPL-2.0+; `Yoshimi/yoshimi`, forked from ZynAddSubFX): Yoshimi is Linux-only (ALSA and JACK required; no Windows or macOS builds) and ships standalone and LV2 (`yoshimi` `2.3.2-1build3` in Ubuntu 24.04 `noble`; upstream source releases through `2.3.6.6`), with no VST3 or CLAP format. Although Yoshimi provides a capable headless CLI (`-i`/`--no-gui`, `-C`/`--cmdline`, `--null`), its audio/MIDI backends are real-time ALSA and JACK (plus `--null`) without offline Standard MIDI File-to-WAV rendering (`TestInvoker` executes a fixed internal note sequence for regression tests rather than arbitrary MIDI files, pitch bend, MPE, or MTS).
- **Vital** (Matt Tytel / Vital Audio; GPL-3.0 source at `mtytel/vital`, official binaries at `vital.audio`): official free Vital Basic installers require creating a Vital account and signing in (an interactive login wall incompatible with unattended public CI; `mtytel/vital` publishes no GitHub binary releases). The GPL-3.0 source repository (last updated in 2022 at v1.0.6, targeting standalone, VST2, VST3, LV2, and a fixed-note preset-preview `headless` binary without CLAP or MIDI-file rendering) cannot be built unmodified on `ubuntu-24.04` or `windows-2025`: its Linux Makefile hardcodes `-DREQUIRE_AUTH=1`, `-D_GLIBCXX_USE_CXX11_ABI=0`, prebuilt 2019 static Firebase archives, and vendored JUCE 6.0.5 incompatible with GCC 13/glibc 2.39, while its Windows Visual Studio project hardcodes toolset `v141` (VS 2017), proprietary Intel IPP (`INTEL_IPP=1`), and Firebase/curl libraries. In addition, the upstream repository's README restricts distributing self-built binaries under the Vital name (producing `Vial.vst3` from v1.0.6 source rather than current official Vital releases).

## What this proves — and what it does not prove

- **Proves:**
  - MeloPresto's production session route selection (`melo-realtime-session`), MIDI 1.0 packet emission, and Kernel MTS Single Note Tuning Change encoding (`melo-midi`) are accepted and accurately rendered offline by three independent, unmodified open-source software synthesizers (FluidSynth, TiMidity++, and OpenJDK Gervill) across Linux and Windows hosted CI runners.
  - Unmodified third-party CLAP synthesizer plug-ins (Surge XT 1.3.4, Dexed v1.1.1, Six Sines v1.2.1, OB-Xf Nightly 1.1, and Odin 2 v2.4.2) load and render offline in a headless CLAP host (`clap_pitch_probe`) on Linux and Windows runners, accurately reproducing untuned A4 and microtonal offsets via their documented pitch routes — CLAP tuning note expression on Surge XT and Six Sines, MeloPresto's production `midi_port_bytes` MPE output on Surge XT (`mpe_synthesizer`) and Dexed (`dexed-1-midi-port`), MeloPresto's production `hosted_clap_bytes` MPE output on OB-Xf (`ob-xf-nightly-clap`), and MeloPresto's production `melo-midi` `BasicMidi1Encoder` (`MonophonicResidualBend`, ±12 semitones) whole-plug-in channel pitch bend on Odin 2 (`odin2-2-clap`).
  - Unmodified third-party VST3 synthesizer plug-ins (RipplerX v1.5.20, JS80P 4.1.1, Resonarium 0.1.1, Uhhyou EnvelopedSine 0.1.29, Uhhyou IterativeSinCluster 0.1.31, Uhhyou SyncSawSynth 0.1.33, and Helm 0.9.0 on `windows-2025`) load and render offline in a headless VST3 host (`vst3_pitch_probe`) on hosted runners (supporting both `.vst3` bundle directories and single-file `.vst3` binaries), accurately reproducing untuned pitches and microtonal offsets via their documented routes — MeloPresto's production `BasicMidi1Encoder` (`±2` semitones, with explicit `NoteOutOfRange` refusal beyond ±200 cents) and `hosted_vst3_selection` (`ripplerx-1`) on RipplerX; MeloPresto's production `BasicMidi1Encoder` (`±2` semitones, with explicit `NoteOutOfRange` refusal beyond ±200 cents) on Helm (`windows-2025`); MeloPresto's production `midi_port_bytes` (`js80p-4`) and `BasicMidi1Encoder` (`±12` semitones nominal / `±11.88` semitones effective via `js80p-melo-vibrato.js80p` restored through VST3 `IComponent::setState`) on JS80P; MeloPresto's production `midi_port_bytes` (`mpe_synthesizer`, ±48 semitones) and `hosted_vst3_selection` (`resonarium-0` / `LegacyMidi1Mpe`) with portable `--param-title` resonator/exciter setup on Resonarium; and production `hosted_vst3_selection` (`uhhyou-*-0` / `Vst3NoteOnTuning`) plus headless VST3 note-on tuning renders (`noteon` + `vst3` modes) on EnvelopedSine, IterativeSinCluster, and SyncSawSynth.
- **Does not prove:** live OS MIDI transport timing, live USB/Bluetooth/network MIDI phone-to-desktop connections, plug-in GUI or DAW host integration, or real-time audio driver behavior. All hosted jobs render offline in headless processes; live device-to-desktop and GUI-host checks require dedicated hardware and desktop environments outside hosted CI runners.
