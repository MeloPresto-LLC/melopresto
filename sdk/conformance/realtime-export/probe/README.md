<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# Pitch probe and end-to-end verifier for hosted synthesizer plug-ins

These tools measure what an unmodified synthesizer plug-in does with each form of per-note pitch, and then prove that the production code delivers MeloPresto pitches to it. The end-to-end verifiers work on macOS; both `vst3_pitch_probe` and `clap_pitch_probe` also build and run headlessly on Linux and Windows (configuring CMake with `-DMELO_BUILD_VST3_PROBE=ON -DMELO_VST3_SDK=<path>` for VST3 or `-DMELO_BUILD_VST3_PROBE=OFF -DMELO_CLAP_SDK=<path>` for CLAP) for the hosted VST3 and CLAP conformance jobs documented in `../hosted-synth/README.md`. On Linux, `vst3_pitch_probe` loads both standard `.vst3` bundle directories and single-file `.vst3` shared libraries, supports `bytes <messages-file>` mode (translating recorded MIDI 1.0 schedules into VST3 note events and `IMidiMapping` controller changes), `noteon <tuning-cents> [key]` mode (rendering a single note-on with the given VST3 `noteOn.tuning` offset, a 1.50 s hold, and a 1.95 s post-release tail), and `vst3` mode (`t0..t9`), accepts `--state <state-file>` to restore raw component state via `IComponent::setState` before rendering, and accepts repeatable `--param-title <exact-title>=<normalized-value>` options to set parameters matched by exact UTF-8 title via `IEditController::setParamNormalized` before activation and `inputParameterChanges` on the first audio block (recording resolved IDs and readbacks in `probe.json`). The plug-ins measured under `../results/` are third-party builds that are not in this repository, so those stored stage results remain local-only evidence, and a plug-in that is not on the machine is reported as absent by name.

## Two separate operations

Capability measurement finds out what a plug-in follows. `vst3_pitch_probe` loads the plug-in in a small host of its own and renders one note per test: the note-on's `tuning` field, the tuning note expression, a pitch bend on one channel, and MPE (MIDI Polyphonic Expression, the MIDI 1.0 practice of one note per channel so that each note has its own pitch bend) with the bend before and after the note-on. `measure_f0.py` reads the renders and reports the sounding pitch of each in cents from the key number's 12-edo (the tuning that divides the octave into 12 equal steps) pitch. `spectrum_shift.py` does the same for a sound with many unrelated partials by sliding one spectrum over another. `clap_pitch_probe` does the same for a CLAP plug-in: the CLAP tuning note expression addressed by note id, and MPE sent as CLAP MIDI events (as loaded, with the bend before and after the note-on, and with the bend range set by message).

Acceptance verification proves the selected route. `run_e2e.py` builds no events. It writes an audio plan (key numbers and offsets in cents), asks the production renderer (`melo_output_render` in `sdk/audio/output`) to render it into the plug-in, and measures what sounds. The renderer selects the mode in the session crate, projects every note with the shared projector in `melo-api`, and delivers the records through the Jammer Shujaa VST3 host. A profile therefore cannot verify itself against a second copy of the encoder logic.

## From measurements to profiles

A claims file states each fact of each hosted-plug-in profile together with the measurement that shows it: `stage1-claims.json` for the VST3 builds, `stage2-claims.json` for the CLAP builds, and `stage4-claims.json` for what the VST3 builds do with MTS-ESP (its claims are marked `adds_to_existing_profile`, and their facts are added to the profiles that `stage1-claims.json` makes). For `stage<N>-claims.json`, `probe_to_facts.py` checks every statement against the stored measurements in `../results/stage<N>-probe/` and against the end-to-end results in `../results/stage<N>-e2e.json`, refuses to write anything if one does not hold, and then writes `../results/stage<N>-facts.json` and the profiles in `sdk/realtime-export/profiles/`. Those profiles are generated files: change the claims and run the script, never the profiles. `probe_to_facts.py --check` writes nothing and fails if a generated file differs or a cited end-to-end result is missing.

The AAP (Audio Plugins For Android) builds are measured on Android by the tool in `../android-aap/`, and their claims file is `../android-aap/part1-claims.json`. `probe_to_facts.py` checks it with that folder's `aap_claims.py` against `../android-aap/results/part1-summary.json` and writes `../android-aap/results/part1-facts.json` and one profile per build, with the route `aap`.

## Running

1. Build the VST3 host and the renderer: `tools/build_shujaa_audio.sh` and, from `Libraries/melo`, `cargo build -p melo-audio-output`.
2. Build the probes: `sdk/conformance/realtime-export/probe/build_probe.sh`. It prints the paths of `vst3_pitch_probe` and `clap_pitch_probe`.
3. Build the hosts with the MTS-ESP sources at hand (`tools/build_shujaa_audio.sh` fetches them, or `MELO_MTS_ESP_SDK` names a copy).
4. Measure a plug-in: `vst3_pitch_probe <plugin.vst3> <output-folder>` and then `measure_f0.py <output-folder>`. Add `0 mpe` for the MPE tests on a just-loaded instance, or `0 delay <bend-range-cents> [mcm]` for the bend-delay tests. For a CLAP plug-in: `clap_pitch_probe <plugin.clap> <output-folder>`, with `0 mpe` for the MPE tests on a just-loaded instance.
5. Verify end to end: write a `plugins.json` (a list of `{"profile_id", "path", "tolerance_cents"}`, with `"method": "spectrum_shift"` for a many-partial sound) and run `run_e2e.py --host-library <libmelo_vst3_host.dylib> --output-library <libmelo_audio_output.dylib> --profiles sdk/realtime-export/profiles --plugins plugins.json --out results.json`.

The Python scripts need NumPy.

## What the verifier checks

For each plug-in it reports the selected mode and profile, the plug-in's stated name and version, a digest of the plug-in's binary and of the profile, and these checks: a note with no offset, a note 50 cents above its key, a note 31.2 cents below its key, a note on another key, two notes on one key at two pitches at once, and a held note moved by 40 cents (only in a mode that can move a held note). The tolerance is 1.0 cent, and 5 cents for OB-Xf, whose oscillators are not exact. A plug-in that loads and is silent is a measurement gap and a failure, never an absence.

## Findings recorded on 2026-11-23

- OB-Xf 1.1 applies the MPE configuration message and the bend-range message on the application's main message loop, not in its audio call. The renderer gives a plug-in 100 milliseconds after its preparation messages; without that, OB-Xf stays out of MPE.
- A plug-in may keep only the last write to a parameter in one audio block, so the renderer puts at most one write per controller and channel in a block while it prepares a plug-in.
- Dexed 1.1.0 emitted non-finite audio in the block after an empty zero-length process call in 9 of 24 loads, and never in 40 loads without that call. The renderer makes that call only when a saved sound has control values to flush.
- CLAP builds (stage 2): Six Sines 1.2.0 and Surge XT 1.3.4 follow the CLAP tuning note expression exactly; Dexed 1.1.0 and OB-Xf 1.1 do not, and follow MPE sent as CLAP MIDI events (Dexed as loaded at 2,400 cents, OB-Xf after the configuration message). Dexed's CLAP note port reports that it takes only MIDI bytes, so the renderer sends its notes as MIDI bytes too.
- Actuate 1.4.5 lists the tuning note expression and does not follow it. A matching profile's measured fact therefore outranks a plug-in's own listing. Actuate sounds in the probe and is silent as loaded in the Jammer Shujaa host; that gap is open.

## MeloPresto Score

`run_score_e2e.py` proves the same thing for MeloPresto Score, the notation application, which hosts plug-ins through its own modules. It writes a one-staff MeloPresto score whose generator is the quarter-comma fifth (696.578 cents), has the built `mscore` register the plug-in and export the score to audio through it, and measures what sounds. It forms no note events and no MIDI. The expected pitches are written from the definition: a note with lattice identity (nPer, nGen) sounds the Reference Pitch at Re0 raised by nPer periods and nGen generators.

Run it with an installed build of the fork, because only an installed build carries the receiver profiles: `run_score_e2e.py --mscore <mscore> --template <a one-staff MeloPresto .mscx from the fork, for example src/engraving/tests/melostaff_data/collision.mscx> --plugins plugins.json --work <folder> --out results.json`. `plugins.json` is a list of `{"profile_id", "path", "resource_id", "tolerance_cents"}`; `resource_id` is the id MeloPresto Score gives the plug-in, which for a CLAP plug-in is its descriptor id. Every `mscore` run gets a home folder under `--work`, so the application's plug-in register and logs stay apart from the user's own; its settings are still read from the user's own (the export sample rate, for one) and none is written.

The checks, each three times by default: the first note of the score (four generators above Re0, 13.69 cents below its key), Re0 itself, a note three generators below (10.26 cents above its key), two notes held together that share one key number (seven generators above and five below: 23.95 cents below and 17.11 cents above the key, 41.06 cents apart), and a note nine generators above (30.79 cents below its key). It also checks that the application logged the selection of the profile named for the plug-in. A plug-in whose strongest partial is not its fundamental is read at the partial that is strongest. The stored result for the four CLAP builds is `../results/score-clap-e2e.json`.

## MTS-ESP measurement (Stage 4)

MTS-ESP is ODDSound's shared tuning table: one program, the master, sets the frequency of each MIDI 1.0 key (and, optionally, of each key on each MIDI channel), and synthesizers that are MTS-ESP clients read it. The probe's `mts` mode makes the probe the master, so that what a plug-in does with the table can be measured before any product code is written.

It needs two things that are not in this repository. First, ODDSound's sources (https://github.com/ODDSound/MTS-ESP, commit `f214739`, a permissive licence) at `sdk/apps/jammer-shujaa/build/dependencies/mts-esp` or wherever `MELO_MTS_ESP_SDK` points; `build_probe.sh` then compiles the master code into the probe. Second, ODDSound's library, which its clients and its master ask the loader for by the one path `/Library/Application Support/MTS-ESP/libMTS.dylib`. The library is in ODDSound's repository at `libMTS/Mac/x86_64_ARM/libMTS.dylib`. Putting it at that path needs an administrator, and the measurement does not need it there: run the probe with the environment variable `DYLD_LIBRARY_PATH` set to the folder that holds the library, and the loader gives the probe, and every plug-in loaded into the probe's process, that copy. The master and the clients then share one loaded library, as they do when it is installed.

Run `DYLD_LIBRARY_PATH=<folder holding libMTS.dylib> vst3_pitch_probe <plugin.vst3> <output-folder> 0 mts` and then `measure_f0.py <output-folder>`. The probe never displaces a master that is already registered, and it deregisters when it ends. `probe.json` states whether the library was present, whether the probe became the master, and how many clients were connected.

How to read the nine tests, each playing key 69:

| Test | The table | What a result means |
|---|---|---|
| `s0_mts_equal_table` | 12-edo | The reference: 0 cents |
| `s1_mts_all_keys_plus50` | Every key 50 cents sharp, set before the note | +50: the plug-in reads the table when a note starts |
| `s2_mts_held_note_retuned` | Key 69 set 50 cents sharp at 1.0 s, under a held note | +50 in the late window: a held note follows the table |
| `s3_mts_one_key_minus31` | Key 69 alone 31.2 cents flat | −31.2: single keys are read |
| `s4_mts_two_channels_two_tunings` | Key 69 is +50 on channel 1 and −31.2 on channel 2 | Two pitches: per-channel tables are read, so two notes on one key can sound two pitches |
| `s6_mts_neighbour_key_carries_second_pitch` | Key 70 alone set to the pitch of key 69 less 31.2 cents; keys 69 and 70 held together | 0 and −31.2: a neighbouring key can carry a second pitch close to the first, so two notes need not share a key |
| `s8_mts_neighbour_key_alone` | Key 70 alone set to the pitch of key 69; one note on key 70 | 0, and its spectrum set beside `s0` shows what else the plug-in ties to the key number |
| `s7_mts_one_channel_table` | Key 69 is +50 on channel 1 only; one note on channel 1 | +50: per-channel tables are read (this separates a plug-in that ignores them from one that cannot sound one key twice) |
| `s5_mts_equal_again` | 12-edo again | 0: the plug-in follows the table back |

With the library not installed every test reads 0 cents and `mts_library_present` is false; that was the result on 23 November 2026 (Surge XT 1.3.4).

The measurements of 23 November 2026 with the library installed are stored in `../results/stage4-probe/` for the four VST3 builds that are clients: Surge XT 1.3.4, Six Sines 1.2.0, Dexed 1.1.0 and OB-Xf 1.1. A held note follows a table change on the first three and not on OB-Xf. A table per channel gives one key two pitches at once on Six Sines and Dexed; Surge XT does not read a table per channel; OB-Xf reads one (`s7`) and sounds one key once (`s4`).

## MTS-ESP route check (Stage 4)

The mode `MtsEspMaster` sends each note on the MIDI channel of its accidental class and sets that key's pitch in that channel's table first. No shipped profile selects it, because each measured client is reached by a tuning mode or by MPE first. `run_e2e.py --mts-esp-route-check` therefore hands the production renderer a copy of the profiles in which the named plug-in's tuning facts are stated false and its MPE facts are left out, and says in its output and in its result file that this is a check of the route and not of a shipped selection. (A tuning fact is stated false, not left out, because a VST3 plug-in's own listing of the tuning note expression counts when its profile says nothing.) The plan states each note's generators from Re. The checks: a note with no offset; a natural note 12.5 cents above its key; a sharp and a flat that share key 68 sounding 20.5 cents below and above it at once, on two channels; two sharps that need key 68 at two pitches, of which the first sounds and the second is left out and counted; a held note moved 40 cents by a table write; a double flat and a natural note that share key 67, and a double sharp and a natural note that share key 69, each pair sounding two pitches at once, so that all five channel tables are read; and one note sounded twice and held, which sounds one pitch before and one pitch 40 cents higher after a single table write, with no change refused. It needs ODDSound's library installed and no other MTS-ESP master registered. The stored result for Six Sines 1.2.0 and Dexed 1.1.0, three runs each, is `../results/stage4-e2e.json`.
