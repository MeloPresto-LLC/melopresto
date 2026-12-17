<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Phase 8 local FOSS interoperability evidence

## Result

Gate 8, `each_protocol_claim_has_the_right_independent_decode_and_each_legacy_family_has_applied_receiver_or_audio_evidence`, passes locally. FOSS means free and open-source software. MIDI means Musical Instrument Digital Interface. OSC means Open Sound Control. Every credited standard has an independent decoder, every legacy output family has receiver-state or audio evidence, and JiMS-native meaning remains explicitly limited to reference-receiver self-consistency.

All live receiver and audio claims in this record are `local-only`. The deterministic Rust tests and committed fixtures can run in continuous integration (CI), but the project does not claim that a CI machine reproduced the locally installed synthesizers.

## MIDI 1.0 basic

- JiMS emitted a three-note chord using note numbers 62, 66, and 69, playing-strength values mapped to velocities 64, 95, and 127, and matching Note Off messages. The raw schedule, Standard MIDI File, and receiver audio are preserved under `Junk/realtime-export-phase8` with SHA-256 hashes `c1b0946d9453fb04300a408592bcf811fdeb5b4d14d4e0f583ca5e10b88fe6b5`, `5b3d566fbc46223227330714ad6e0165dcbc6b642aad7e7436c911e4f79bf8bf`, and the audio hashes below. SHA-256 is a cryptographic digest used here to identify the exact evidence file.
- FluidSynth 2.6.0 rendered audible chord and release evidence with audio hash `a6171cc793c3466430c25d3bcb3d8211aa62d2ef92962ac6d7afb91210102765`; the active mean level was -34.8 decibels relative to full scale and the maximum was -12.1 decibels relative to full scale.
- The only MuseScore used was the JiMS-modified executable at `~/Developer/JiMS/GitHub/musescore-jims/build.install610/mscore.app/Contents/MacOS/mscore`, commit `c80253e`, version `MuseScore4Development 4.7.4`. It rendered audio hash `fb8a37430761b7eeac01bdadf494dbcf16cdb6f1a1a1d1ed670eeec04fbdb05e`; the active mean level was -32.5 decibels relative to full scale and the maximum was -10.2 decibels relative to full scale. The standard `/Applications/MuseScore 4.app` was not opened or used.

## MIDI 1.0 MPE

MPE means MIDI Polyphonic Expression, a MIDI 1.0 convention that gives each sounding note its own channel so pitch and expressive controls can vary per note. JiMS sends setup before notes, sends Note On before note-specific pitch and expression, protects Note Off from continuous-update congestion, and reports every omitted semantic.

- JS80P 4.1.1 at source commit `ff33389ea991736f83a6505322780eeef453b6b7` applied per-note pitch, arousal through channel pressure, Blue Axis through control change 74, motion vibrato through control change 1, tremolo through control change 11, and clean release. The product-maintained preset hash is `ca90a9e9ab758e746ca0ea7ae836c6ee79179cb7c6dd8751c94c8d94daed58b5`; rendered audio hash `a69097000de23647a83ae3f71da2da5c25c3283083dd29b8701329211ba4360b` measured 452.8425 hertz against the target, -0.1929 cents of pitch error, a 4.548-hertz vibrato span, tremolo amplitude-variation growth from 0.003617 to 0.085745, and zero-valued samples after release.
- Surge XT 1.3.4 rendered the same lifecycle through its MPE path with audio hash `9512361708f9026571c297efcd429a23ed207c36d8c1808399e3a097f3367e8`. Its host path ignored incoming Registered Parameter Number pitch-range setup, so the validated Surge profile honestly declares a fixed two-semitone pitch range. Registered Parameter Number is the standard MIDI 1.0 message sequence used to configure parameters such as pitch-bend range.

## MIDI Tuning Standard and MTS-ESP

MIDI Tuning Standard (MTS) is the MIDI 1.0 System Exclusive message family for assigning pitches to MIDI note numbers. System Exclusive is MIDI's manufacturer- or specification-defined variable-length message form. MTS-ESP is a separate inter-process tuning interface and is not a MIDI-wire claim.

- FluidSynth source commit `db85a59cf8c3feff390957d6d354d01b735a5dac` independently accepted the JiMS MTS stream and rendered its result. The schedule and MIDI file hashes are `1d43d818f3f42afaca07e01d38a2ad41ce7be50f6a80530acc1cc0d735690e96` and `a5f1256aceca80f13ab935eb8f815e49c8ae0f9c862ba41c8f58ca27f065c239`. The tuned and untuned control audio hashes are `f9324a2e17cce10565d310001053caf35b9890efc51fd9596a960ff85107a777` and `2c62cd370887fafbb1843f2c13ceb3018fb2d9187457d7280c74b233d66cc81a`; corresponding partials moved from approximately 435/443.75 hertz to 448.75/456.25 hertz, consistent with the requested 50-cent retuning. A cent is one hundredth of an equal-tempered semitone.
- Separate MTS-ESP processes at source commit `f214739b8832e7f297cb9970d0c0efbf783f1462` reported a client transition from 440 to 452.892984 hertz after connection. Surge changed a held note from 440 to 452.857 hertz and released it to -181.85 decibels relative to full scale. The master log, client log, and audio hashes are `d6ddcf4b71454fa4439d6818554e2b70f99e7fb0bf955d85fe2f077e072d902a`, `797cdbcb4deceaa6304ef951bbcee507b513274f4457dd84cb78e226ae1b5358`, and `d6f5b6f410fbb47cd4e3e8f395f6687b61c57c68f3665b003d27fa013634fa10`.

## MIDI 2.0

Universal MIDI Packet (UMP) is MIDI 2.0's fixed-word packet container. All four current JiMS MIDI 2 vectors passed MIDI 2.0 Workbench at commit `35132a8d8a3d05a20a207ed56cc61c6adeeaec48`, AM_MIDI2.0Lib at commit `ce304eb2eaf5379a929d23fa64cd76956293c5f1`, and UAPMD's independently sourced `umppi` parser at UAPMD commit `93c25a7093967efb9d10787239248e74204ac927`. Each decoder also rejected a deliberately truncated 128-bit packet. Their result hashes are `2454a5d7dbb74b5bd145a57c3f41f73809f242a1ed93cace3d82fdc0aa232e38`, `9b60d08eb725d5095f829fe265ff14d3b7eaf12d1c93a6f0fe605fff246de3c4`, and `99243c5e1e415fbc985257baffd7e0dea480ed6186362fc688e63ee889c1b342`; the exported word stream hash is `b208a66d72bbc0e38db01d2edb2c4b041644f9f47efc1fc19bf2c57a06a60a1f`.

- A pristine UAPMD 0.5.6 host did not apply the JiMS per-note pitch packet correctly. JiMS therefore does not claim that pristine upstream passed. A local FOSS repair activated the engine, registered the audio thread, translated MIDI 2 per-note pitch to the CLAP note-expression form, and translated polyphonic pressure and per-note control 74 to CLAP pressure and brightness. CLAP is an open plug-in interface for audio software. The exact repair patch is preserved with hash `ed208195b289f48e3f4d92c7ce8f94c26a7a22b6bda8a4ba51ec3f8908c1d1ae`.
- The repaired UAPMD host drove Surge XT from source commit `2644c613fb729cf2ce924c39dc75cf6a61ee9324`. A plain sine sound measured 293.661286792 hertz at baseline and 300.529151426 hertz after a requested 40-cent per-note change: 40.022221 cents measured, with 0.001699 cents final pitch error and silence below -575 decibels relative to full scale after release. The two audio hashes are `49e265f91a2712cb3c67fd2443b638d1fbea03753e299f1fb0fede09c9950d2a` and `77dd99c9a595d919ae878c14410b452e3d4369472595469237016ba809504d08`; their metric hashes are `411da045927f2078665e1a654fb195fa6da4ad28d8974786b92676e387522100` and `aba83f25a27be918e97dddb15673e0414ecd28fa68f1a2a7a3670c7a7a38b902`.
- Surge's source-defined “The Elephant Told You” MPE sound maps polyphonic pressure and timbre to synthesis parameters. With pitch held constant, changing JiMS arousal and Blue Axis from neutral to maximum raised root-mean-square level by 2.0124 decibels, raised the spectral centroid from 870.319 to 6246.377 hertz, and raised peak amplitude from 0.24613 to 0.35263. Spectral centroid is the frequency-weighted center of the audio spectrum and is used here as a repeatable brightness measure. The audio, neutral metrics, maximum metrics, and host-project hashes are `96f4041fd1ad7da83ec68f071bf409c45894a572493304a1b5da96fa412b76e8`, `6fdb943ab683fff02f6a188b4e16ee0e87a403da3ce3a6d1a3e468695b7bfc61`, `a2e9185a787017dde1fbaec1a257a3cb216ce846e8498a484a3d8a6564f30359`, and `a77751637f89f73b34ac379ff8e37287194ae114d34b7d230aca6ff912bfd1c1`. This sound has a designed long release tail, so clean lifecycle release is credited to the plain sine test rather than misstating this tail as immediate silence.

## OSC legacy and OSCQuery

- SuperCollider 3.14.1 received direct `/s_new`, `/n_set`, and `/n_free` messages with final frequency, arousal, Blue Axis, motion vibrato, and tremolo. There was no adapter process. Audio hash `626cda984181a2f36045c5810bf0ea58ae64436a9f056d9bfbacb5b85eb47696` measured a 293.33-hertz fundamental against a 293.66-hertz request, audible vibrato sidebands, expression changes, and exact silence after node release.
- OSCQuery is an HTTP-readable description of an OSC server's addresses, argument types, ranges, and access permissions. The JiMS OSCQuery tree passed the independent libossia validator at source commit `cd4f31a1549ed64664fcb27a27cb344e6cbccb0d`; tree and validator-output hashes are `931c1c38352ba862c22cb7a0704fb0dce0003c29c171154df9898b770aef380a` and `218b5ebc3393a5e25584b82581c187b04c87659d015f2d7126fdf55df7e756b3`.
- JiMS-native OSC meaning is proven only by the JiMS reference receiver and complete-state negative tests. No third-party synthesizer is claimed to understand JiMS temperament, tuning, lattice-note, or expression meaning natively.

## Stress, lifecycle, and recovery evidence

The affected Rust test run passed 149 tests across `jims-api`, `jims-midi`, `jims-osc`, `jims-realtime-export`, and `jims-uniffi`. The suite covers neutral values, chords, rapid tuning and expression, queue congestion, protected release, packet loss, duplication, reordering, exhaustion, stale state, reconnect, panic/all-off reset, active-note-safe destination and mode changes, and stale-motion rejection. No test failed or was ignored.

The canonical golden corpus hash is `9c8277e9f2ed22ce9a934a7960c88565921e7f0c8fdec86dd83df56ee47663d5`. Raw audio and third-party build artifacts remain outside version control under `~/Developer/JiMS/Junk/realtime-export-phase8`; committed source, fixtures, profiles, and machine-readable results are sufficient to identify and reproduce the exercised streams.

## Claim boundaries

- JiMS-native MIDI 2 and OSC receiver semantics are reference self-consistency, not independent adoption by a third party.
- The UAPMD applied-synth result uses the preserved local FOSS repair and is not attributed to pristine upstream UAPMD.
- The installed MTS-ESP dynamic library is redistributable and its wrapper/API source is open, but the runtime library source is not present in the checked-out repository; this limits the source-provenance claim without invalidating the separately observed process and audio behavior.
- ReSYP and Play-a-Synth were not required for the repeatable local gate and were not used. A later remote run may add end-to-end MIDI 1 audio evidence only under the strict limits in the plan.
- No result is a MIDI Association certification, JiMS certification, proof of network packet ordering, or proof that an operating-system write was applied merely because it succeeded.
