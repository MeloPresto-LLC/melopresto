<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!--
  GENERATED FILE - do not hand-edit.
  Regenerate: python3 tools/generate_compatible_synths.py
  Verify in CI: python3 tools/generate_compatible_synths.py --check
  Generator: tools/generate_compatible_synths.py
  Sources: sdk/realtime-export/profiles/*.json,
           sdk/conformance/realtime-export/android-aap/part1-claims.json,
           sdk/conformance/realtime-export/results/stage1-facts.json,
           sdk/conformance/realtime-export/results/stage2-facts.json,
           sdk/conformance/realtime-export/results/stage4-facts.json,
           sdk/conformance/realtime-export/results/score-clap-e2e.json
-->
# Synthesizers tested with MeloPresto's real-time microtonal pitch export

MeloPresto thanks every synthesizer project named below. Each row reports
what was actually measured for that project's build, taken directly from
this repository's conformance records (`sdk/realtime-export/profiles/`, `sdk/conformance/realtime-export/android-aap/part1-claims.json`, `sdk/conformance/realtime-export/results/stage1-facts.json`, `stage2-facts.json`, `stage4-facts.json` and `score-clap-e2e.json`); it is generated, never hand-edited, so the list can never drift from what was measured.

A row's absence is not a claim that a synthesizer fails; it means no
measurement of it is recorded yet. See "How to test and add a synth" below.

See [`COMPATIBLE_CONTROLLERS.md`](COMPATIBLE_CONTROLLERS.md) for the other
side of this coin: what real-time controllers send, rather than what
synthesizers accept.

| Synthesizer | Platform / Route | Verified Pitch Carriers | Status & Date | Caveats | Profile & Evidence |
|---|---|---|---|---|---|
| Actuate 1 | VST3 plug-in (hosted) | None confirmed by a microtuning fact in these records | Legacy protocol — measured 2026-11-23 | None recorded for this route | [actuate-1.json](sdk/realtime-export/profiles/actuate-1.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json) |
| Dexed 1 | VST3 plug-in (hosted) | MPE per-note pitch bend; MTS-ESP client | Legacy protocol — measured 2026-11-23 | MPE (MIDI Polyphonic Expression) is already enabled; a configuration message is neither needed nor honored. The MPE (MIDI Polyphonic Expression) pitch-bend range is fixed and cannot be changed by RPN (Registered Parameter Number) 0. | [dexed-1.json](sdk/realtime-export/profiles/dexed-1.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json); [stage1-e2e.json](sdk/conformance/realtime-export/results/stage1-e2e.json); [stage4-facts.json](sdk/conformance/realtime-export/results/stage4-facts.json) |
| Dexed 1 (CLAP) | CLAP plug-in (hosted) | MPE per-note pitch bend; Confirmed again via MeloPresto Score's CLAP export of Dexed.clap (3/3 runs) | Legacy protocol — measured 2026-11-23 | MPE (MIDI Polyphonic Expression) is already enabled; a configuration message is neither needed nor honored. The MPE (MIDI Polyphonic Expression) pitch-bend range is fixed and cannot be changed by RPN (Registered Parameter Number) 0. | [dexed-1-clap.json](sdk/realtime-export/profiles/dexed-1-clap.json); [stage2-facts.json](sdk/conformance/realtime-export/results/stage2-facts.json); [stage2-e2e.json](sdk/conformance/realtime-export/results/stage2-e2e.json) |
| Dexed 1 on a MIDI port | MIDI port | MPE per-note pitch bend | Legacy protocol — date not recorded | MPE (MIDI Polyphonic Expression) must be turned on by a setting in the receiver itself, not by a configuration message. The MPE (MIDI Polyphonic Expression) pitch-bend range is fixed and cannot be changed by RPN (Registered Parameter Number) 0. | [dexed-1-midi-port.json](sdk/realtime-export/profiles/dexed-1-midi-port.json); [dexed-midi-port.md](sdk/conformance/realtime-export/evidence/dexed-midi-port.md) |
| Dexed (AAP port 0.9) | AAP (Android audio plug-in) | MPE per-note pitch bend | Legacy protocol — measured 2026-11-23 | MPE (MIDI Polyphonic Expression) is already enabled; a configuration message is neither needed nor honored. The MPE (MIDI Polyphonic Expression) pitch-bend range is fixed and cannot be changed by RPN (Registered Parameter Number) 0. | [dexed-aap-0-9.json](sdk/realtime-export/profiles/dexed-aap-0-9.json); [part1-facts.json](sdk/conformance/realtime-export/android-aap/results/part1-facts.json); [part2-e2e.json](sdk/conformance/realtime-export/android-aap/results/part2-e2e.json) |
| FluidSynth 2 | MIDI port | MTS (MIDI Tuning Standard) bulk dump | Legacy protocol — date not recorded | None recorded for this route | [fluidsynth-2.json](sdk/realtime-export/profiles/fluidsynth-2.json); [phase-0-preflight.md](sdk/conformance/realtime-export/evidence/phase-0-preflight.md) |
| JS80P 4 | MIDI port | MPE per-note pitch bend | Legacy protocol — date not recorded | None recorded for this route | [js80p-4.json](sdk/realtime-export/profiles/js80p-4.json); [phase-0-preflight.md](sdk/conformance/realtime-export/evidence/phase-0-preflight.md); [phase-8-interoperability.md](sdk/conformance/realtime-export/evidence/phase-8-interoperability.md) |
| MeloPresto Score 4 | MIDI port | None confirmed by a microtuning fact in these records | Legacy protocol — date not recorded | None recorded for this route | [melo-musescore-4.json](sdk/realtime-export/profiles/melo-musescore-4.json); [https://github.com/MeloPresto-LLC/melopresto-score/tree/c80253ec97f7fb59a340c002ad62a0daff01b323](https://github.com/MeloPresto-LLC/melopresto-score/tree/c80253ec97f7fb59a340c002ad62a0daff01b323); [phase-0-preflight.md](sdk/conformance/realtime-export/evidence/phase-0-preflight.md) |
| MeloPresto Singer (AUv3 plug-in in MeloPresto Jammer 0.1) | AUv3 (iOS Audio Unit extension) | MeloPresto Support native MIDI 2.0 state | MeloPresto-native route — date not recorded | None recorded for this route | [melopresto-singer-auv3-0-1.json](sdk/realtime-export/profiles/melopresto-singer-auv3-0-1.json); [lib.rs](sdk/apps/melopresto-synth-aap/plugin/ios/src/lib.rs); [MeloPrestoInstrumentAudioUnit.mm](sdk/examples/melopresto-jammer-kotlin/iosApp/InstrumentExtension/MeloPrestoInstrumentAudioUnit.mm) |
| MeloPresto Singer (AAP plug-in in MeloPresto Jammer 0.1) | AAP (Android audio plug-in) | MeloPresto Support native MIDI 2.0 state | MeloPresto-native route — measured 2026-12-20 | None recorded for this route | [melopresto-singer-in-jammer-0-1.json](sdk/realtime-export/profiles/melopresto-singer-in-jammer-0-1.json); [part1-facts.json](sdk/conformance/realtime-export/android-aap/results/part1-facts.json); [part2-e2e.json](sdk/conformance/realtime-export/android-aap/results/part2-e2e.json) |
| MeloPresto Synth | VST3 plug-in (hosted) | VST3 Note Expression tuning (note-on); VST3 tuning note expression (continuous) | MeloPresto-native route — measured 2026-11-23 | Notes are told apart by note identifier rather than by MIDI channel and key. | [melopresto-synth.json](sdk/realtime-export/profiles/melopresto-synth.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json); [stage1-e2e.json](sdk/conformance/realtime-export/results/stage1-e2e.json) |
| MeloPresto Synth (AUv3 plug-in in MeloPresto Jammer 0.1) | AUv3 (iOS Audio Unit extension) | MeloPresto Support native MIDI 2.0 state | MeloPresto-native route — date not recorded | None recorded for this route | [melopresto-synth-auv3-0-1.json](sdk/realtime-export/profiles/melopresto-synth-auv3-0-1.json); [lib.rs](sdk/apps/melopresto-synth-aap/plugin/ios/src/lib.rs); [MeloPrestoInstrumentAudioUnit.mm](sdk/examples/melopresto-jammer-kotlin/iosApp/InstrumentExtension/MeloPrestoInstrumentAudioUnit.mm) |
| MeloPresto Synth (AAP plug-in in MeloPresto Jammer 0.1) | AAP (Android audio plug-in) | MPE per-note pitch bend; MeloPresto Support native MIDI 2.0 state; MIDI 2.0 Note On Pitch 7.9; MIDI 2.0 per-note pitch bend | MeloPresto-native route — measured 2026-12-20 | A pitch bend for a note can arrive before that note's Note On, not only after it. | [melopresto-synth-in-jammer-0-1.json](sdk/realtime-export/profiles/melopresto-synth-in-jammer-0-1.json); [part1-facts.json](sdk/conformance/realtime-export/android-aap/results/part1-facts.json); [part2-e2e.json](sdk/conformance/realtime-export/android-aap/results/part2-e2e.json) |
| OB-Xf (AAP port 0.9) | AAP (Android audio plug-in) | Whole-plug-in pitch bend (2 semitones, not per note) | Legacy protocol — measured 2026-11-23 | Two notes sounded together on the same key are not told apart; the second can overwrite the first's pitch. | [ob-xf-aap-0-9.json](sdk/realtime-export/profiles/ob-xf-aap-0-9.json); [part1-facts.json](sdk/conformance/realtime-export/android-aap/results/part1-facts.json); [part2-e2e.json](sdk/conformance/realtime-export/android-aap/results/part2-e2e.json) |
| OB-Xf nightly (1.1) | VST3 plug-in (hosted) | MPE per-note pitch bend; MTS-ESP client | Legacy protocol — measured 2026-11-23 | A note already sounding does not follow a later MTS-ESP retuning; only a new note picks up the change. As an MTS-ESP client, two notes sounded together on the same key are not told apart. | [ob-xf-nightly.json](sdk/realtime-export/profiles/ob-xf-nightly.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json); [stage1-e2e.json](sdk/conformance/realtime-export/results/stage1-e2e.json); [stage4-facts.json](sdk/conformance/realtime-export/results/stage4-facts.json) |
| OB-Xf nightly (1.1, CLAP) | CLAP plug-in (hosted) | MPE per-note pitch bend; Confirmed again via MeloPresto Score's CLAP export of OB-Xf.clap (3/3 runs) | Legacy protocol — measured 2026-11-23 | None recorded for this route | [ob-xf-nightly-clap.json](sdk/realtime-export/profiles/ob-xf-nightly-clap.json); [stage2-facts.json](sdk/conformance/realtime-export/results/stage2-facts.json); [stage2-e2e.json](sdk/conformance/realtime-export/results/stage2-e2e.json) |
| Odin 2 (2.4.1) | VST3 plug-in (hosted) | Whole-plug-in pitch bend (12 semitones, not per note) | Legacy protocol — measured 2026-12-20 | None recorded for this route | [odin2-2.json](sdk/realtime-export/profiles/odin2-2.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json) |
| Odin 2 (2.4.1, CLAP) | CLAP plug-in (hosted) | Whole-plug-in pitch bend (12 semitones, not per note) | Legacy protocol — measured 2026-12-20 | None recorded for this route | [odin2-2-clap.json](sdk/realtime-export/profiles/odin2-2-clap.json); [stage2-facts.json](sdk/conformance/realtime-export/results/stage2-facts.json) |
| Odin 2 (AAP port 0.9) | AAP (Android audio plug-in) | Whole-plug-in pitch bend (12 semitones, not per note) | Legacy protocol — measured 2026-11-23 | Two notes sounded together on the same key are not told apart; the second can overwrite the first's pitch. | [odin2-aap-0-9.json](sdk/realtime-export/profiles/odin2-aap-0-9.json); [part1-facts.json](sdk/conformance/realtime-export/android-aap/results/part1-facts.json); [part2-e2e.json](sdk/conformance/realtime-export/android-aap/results/part2-e2e.json) |
| Resonarium 0.1 | VST3 plug-in (hosted) | MPE per-note pitch bend | Legacy protocol — measured 2026-12-20 | A pitch bend for a note can arrive before that note's Note On, not only after it. The MPE (MIDI Polyphonic Expression) pitch-bend range is fixed and cannot be changed by RPN (Registered Parameter Number) 0. | [resonarium-0.json](sdk/realtime-export/profiles/resonarium-0.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json) |
| RipplerX 1 | VST3 plug-in (hosted) | Whole-plug-in pitch bend (2 semitones, not per note) | Legacy protocol — measured 2026-12-20 | None recorded for this route | [ripplerx-1.json](sdk/realtime-export/profiles/ripplerx-1.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json) |
| Six Sines 1 | VST3 plug-in (hosted) | VST3 Note Expression tuning (note-on); VST3 tuning note expression (continuous); MTS-ESP client | Legacy protocol — measured 2026-11-23 | Notes are told apart by note identifier rather than by MIDI channel and key. | [six-sines-1.json](sdk/realtime-export/profiles/six-sines-1.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json); [stage1-e2e.json](sdk/conformance/realtime-export/results/stage1-e2e.json); [stage4-facts.json](sdk/conformance/realtime-export/results/stage4-facts.json) |
| Six Sines 1 (CLAP) | CLAP plug-in (hosted) | CLAP tuning note expression; Confirmed again via MeloPresto Score's CLAP export of Six Sines.clap (3/3 runs) | Legacy protocol — measured 2026-11-23 | Notes are told apart by note identifier rather than by MIDI channel and key. | [six-sines-1-clap.json](sdk/realtime-export/profiles/six-sines-1-clap.json); [stage2-facts.json](sdk/conformance/realtime-export/results/stage2-facts.json); [stage2-e2e.json](sdk/conformance/realtime-export/results/stage2-e2e.json) |
| SuperCollider 3 direct OSC | OSC (direct) | None confirmed by a microtuning fact in these records | Legacy protocol — date not recorded | None recorded for this route | [supercollider-3.json](sdk/realtime-export/profiles/supercollider-3.json); [phase-0-preflight.md](sdk/conformance/realtime-export/evidence/phase-0-preflight.md) |
| Surge XT 1 | VST3 plug-in (hosted) | MPE per-note pitch bend; MTS-ESP client | Legacy protocol — measured 2026-11-23 | A pitch bend for a note can arrive before that note's Note On, not only after it. One MTS-ESP table is shared across every MIDI channel; the plug-in does not keep a separate table per channel. | [surge-xt-1.json](sdk/realtime-export/profiles/surge-xt-1.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json); [stage1-e2e.json](sdk/conformance/realtime-export/results/stage1-e2e.json); [stage4-facts.json](sdk/conformance/realtime-export/results/stage4-facts.json) |
| Surge XT 1 (CLAP) | CLAP plug-in (hosted) | CLAP tuning note expression; MPE per-note pitch bend; Confirmed again via MeloPresto Score's CLAP export of Surge XT.clap (3/3 runs) | Legacy protocol — measured 2026-11-23 | A pitch bend for a note can arrive before that note's Note On, not only after it. Notes are told apart by note identifier rather than by MIDI channel and key. | [surge-xt-1-clap.json](sdk/realtime-export/profiles/surge-xt-1-clap.json); [stage2-facts.json](sdk/conformance/realtime-export/results/stage2-facts.json); [stage2-e2e.json](sdk/conformance/realtime-export/results/stage2-e2e.json) |
| Surge XT 1 on a MIDI port | MIDI port | MPE per-note pitch bend | Legacy protocol — date not recorded | None recorded for this route | [surge-xt-1-midi-port.json](sdk/realtime-export/profiles/surge-xt-1-midi-port.json); [phase-0-preflight.md](sdk/conformance/realtime-export/evidence/phase-0-preflight.md); [phase-8-interoperability.md](sdk/conformance/realtime-export/evidence/phase-8-interoperability.md) |
| Surge XT (AAP port 0.9) | AAP (Android audio plug-in) | MPE per-note pitch bend | Legacy protocol — measured 2026-11-23 | A pitch bend for a note can arrive before that note's Note On, not only after it. | [surge-xt-aap-0-9.json](sdk/realtime-export/profiles/surge-xt-aap-0-9.json); [part1-facts.json](sdk/conformance/realtime-export/android-aap/results/part1-facts.json); [part2-e2e.json](sdk/conformance/realtime-export/android-aap/results/part2-e2e.json) |
| Uhhyou EnvelopedSine 0 | VST3 plug-in (hosted) | VST3 Note Expression tuning (note-on) | Legacy protocol — measured 2026-11-23 | Notes are told apart by note identifier rather than by MIDI channel and key. | [uhhyou-envelopedsine-0.json](sdk/realtime-export/profiles/uhhyou-envelopedsine-0.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json); [stage1-e2e.json](sdk/conformance/realtime-export/results/stage1-e2e.json) |
| Uhhyou IterativeSinCluster 0 | VST3 plug-in (hosted) | VST3 Note Expression tuning (note-on) | Legacy protocol — measured 2026-11-23 | None recorded for this route | [uhhyou-iterativesincluster-0.json](sdk/realtime-export/profiles/uhhyou-iterativesincluster-0.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json); [stage1-e2e.json](sdk/conformance/realtime-export/results/stage1-e2e.json) |
| Uhhyou SyncSawSynth 0 | VST3 plug-in (hosted) | VST3 Note Expression tuning (note-on) | Legacy protocol — measured 2026-11-23 | Notes are told apart by note identifier rather than by MIDI channel and key. | [uhhyou-syncsawsynth-0.json](sdk/realtime-export/profiles/uhhyou-syncsawsynth-0.json); [stage1-facts.json](sdk/conformance/realtime-export/results/stage1-facts.json); [stage1-e2e.json](sdk/conformance/realtime-export/results/stage1-e2e.json) |

## How to test and add a synth

This table lists every synthesizer currently measured against MeloPresto's
real-time microtonal pitch export. Adding a new row means measuring a real
build and recording the measurement, never editing this file by hand.

### Hosted VST3 or CLAP plug-ins (desktop)

1. Follow [`sdk/conformance/realtime-export/probe/README.md`](sdk/conformance/realtime-export/probe/README.md)
   to build `vst3_pitch_probe` / `clap_pitch_probe` and measure the plug-in
   with `measure_f0.py`.
2. Verify end to end with `run_e2e.py` (and, for MeloPresto Score, with
   `run_score_e2e.py`).
3. State each fact and its measurement in `stage1-claims.json` (VST3),
   `stage2-claims.json` (CLAP) or `stage4-claims.json` (MTS-ESP), beside the
   probe tools.
4. Run `sdk/conformance/realtime-export/probe/probe_to_facts.py`. It checks
   every claim against the stored measurements and, only when they hold,
   writes `sdk/conformance/realtime-export/results/stage<N>-facts.json` and
   the plug-in's profile in `sdk/realtime-export/profiles/`.

### Hosted AAP plug-ins (Android)

Follow [`sdk/conformance/realtime-export/android-aap/README.md`](sdk/conformance/realtime-export/android-aap/README.md):
measure the installed build with `run_measure.py`, check the claims in
`part1-claims.json` with `aap_claims.py`, then run
`sdk/conformance/realtime-export/probe/probe_to_facts.py` to write the facts
and the build's profile, and `run_part2_e2e.py` for the end-to-end result
each profile cites.

### Regenerate this table

After the profile files change, regenerate this file from the repository
root:

```sh
python3 tools/generate_compatible_synths.py
```

CI enforces that the committed file matches the records with:

```sh
python3 tools/generate_compatible_synths.py --check
```

### Open a pull request

Commit the updated claims, facts, profile and this regenerated file
together, and open a pull request following [`CONTRIBUTING.md`](CONTRIBUTING.md).
Please credit the synthesizer project by its own name and version, and
describe only what was measured — this table, like the records it comes
from, states facts, not opinions, about the third-party projects it lists.
