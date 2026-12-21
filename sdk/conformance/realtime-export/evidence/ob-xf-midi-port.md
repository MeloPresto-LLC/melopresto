<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# OB-Xf Nightly 1.1 over a MIDI port

Select the MIDI destination in Jammer, choose **OB-Xf nightly on a MIDI port** as the receiving synthesizer, and select **MPE** as the route. A USB MIDI port may identify only the phone rather than the synthesizer behind it.

The profile enables MPE via the MPE Configuration Message (RPN 0/6 on manager channel 1 for 15 member channels), sets the member-channel pitch-bend range to ±12 semitones (±1,200 cents) via RPN 0/0 on channels 2 through 16, and emits each voice's 14-bit pitch bend **after** its Note On (`mpe_pitch_bend_follows_note_on = true`, `after_note_on = true`). Under generic MPE (which sends pitch bend before Note On), OB-Xf ignores the pre-note bend and plays unbent 12-TET.

## Mac-side control measurements

On 21 December 2026, the production `melo-realtime-session` `midi_port_bytes` output for `ob-xf-nightly-midi-port` (with 3 ms spacing between setup messages, 300 ms main-loop settle time, and +3 ms / +144-frame after-Note-On pitch-bend spacing) was sent over JACK at 48 kHz / 128-frame blocks to `OB-Xf-nightly.clap` (version 1.1.0.692, default Init patch) and compared against a negative control using generic MPE (`MpeSynthesizer`, ±48 semitones, pitch bend 5 ms before Note On).

The phrase played Syntonic quarter-comma meantone (period 1,200 cents, generator 696.578428 cents, Reference Pitch Re₀ = D4 = 293.664768 Hz): single notes Re₀ (key 62, 293.665 Hz), Ri₀ (key 63, −23.951¢, 306.852 Hz), and Me₀ (key 63, +17.108¢, 314.217 Hz, 41.059¢ apart on shared key 63), followed by Re₀ + Ri₀ + Me₀ as a simultaneous 3-note chord.

| Stream / Profile | Bend Order | Solo Re₀ err | Solo Ri₀ err | Solo Me₀ err | Chord max err | Ri₀–Me₀ sep (solo / chord; target 41.06¢) | Release tail | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Generic MPE (±48 ST, negative control) | Before Note On (−240 frames) | −1.63¢ | +26.93¢ | −17.06¢ | +19.95¢ | −2.94¢ / 6.18¢ | −240.0 dBFS | Unbent 12-TET |
| `ob-xf-nightly-midi-port` (±12 ST) | After Note On (+144 frames / +3.0 ms) | −1.63¢ | +2.91¢ | +0.08¢ | +2.10¢ | 38.22¢ / 41.40¢ | −240.0 dBFS | PASS |

The ±1.6¢ to ±2.9¢ per-voice deviation reflects OB-Xf's intrinsic analog voice detune on its default Init patch, consistent with the offline CLAP probe record (`clap-ob-xf-nightly-mpe.measured.json`).

Note on VST3 hosting: replaying the same `ob-xf-nightly-midi-port` byte stream through MeloPresto's direct VST3 pitch probe (`vst3_pitch_probe`, `bytes` mode, which delivers MIDI controllers through the plug-in's VST3 `IMidiMapping`) into `OB-Xf-nightly.vst3` gives the same result as CLAP: solos −1.63¢ / +2.91¢ / +0.08¢, chord within +2.10¢, Ri₀–Me₀ separation 38.22¢ solo / 41.40¢ chord, release tail −240.0 dBFS (PASS). The generic-MPE stream stays unbent 12-TET (solo Ri₀–Me₀ separation −2.94¢). When the same streams were instead routed through Carla 2.5.10 as a VST3 host over JACK, the MPE setup messages did not reach the plug-in, so it stayed at its non-MPE ±2-semitone default; that is a limitation of the Carla 2.5.10 test route, not of OB-Xf VST3 or of this profile.
