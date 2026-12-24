<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# MeloPresto legacy-synth presets

These product-maintained data files make receiver-specific MeloPresto expression mappings explicit. They are not adapter programs and do not sit between MeloPresto and the synthesizer while music is playing.

## JS80P 4

Import `js80p-melo-mpe.js80p` into JS80P 4 and verify the lower MIDI Polyphonic Expression zone with 15 member channels (Lo 15) in the JS80P interface. JS80P does not act on the MIDI Polyphonic Expression Configuration Message, so that zone selection is a required receiver setting.

Configure MeloPresto to use a 12-semitone member-channel pitch-bend range for this preset. The named port profile leaves the zone and range to JS80P. The preset maps the pitch wheel directly to Fine Detune on both oscillators. A shared macro applies the last bend to both held voices.

Both presets map channel pressure to distortion, control 74 to wave folding and control 11 to tremolo. Direct per-voice pitch uses the full Fine Detune range and bypasses the control 1 vibrato oscillator.

For single-note playing with motion vibrato, load `js80p-melo-vibrato.js80p`. This preserves the earlier control 1 mapping and reserves 12 cents at each end of the bend range for vibrato. Its shared controls cannot split two simultaneous pitches.

[Port verification](../../conformance/realtime-export/evidence/midi-port-setup.md) covers this preset. The historical Phase 8 interoperability evidence records the exact JS80P source revision, raw event schedule, measured target pitch, modulation changes, and release silence.
