<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Independent pitch over a MIDI port

In Jammer, choose the receiving synth on the external MIDI (Musical Instrument Digital Interface) destination. Choose MPE (MIDI Polyphonic Expression) for independent pitch. These settings apply to the synth behind a port. A plug-in loaded directly by a host may also offer native per-note tuning.

| Receiver | Receiver setup | Port behavior |
|---|---|---|
| Six Sines 1.2 | Enable MPE in the instance and set its bend range to ±24 semitones. | Send the member bend after the note starts. Leave the zone and range to the instance. |
| JS80P 4 | Load [the pitch-mapped preset](../../../realtime-export/presets/js80p-melo-mpe.js80p) and select Lo 15. The Blank sound ignores bends. | Use the preset’s ±12-semitone mapping. Leave zone selection to the receiver. |
| OB-Xf nightly 1.1 | Enable MPE at ±12 in the instance and set Unison Detune to zero. | Configure the lower zone and ±12 semitones. Send bends after notes start. |
| Dexed 1 | Enable MPE and set ±24 semitones. Use a host that keeps the bend after the note starts. | Leave range and zone to the receiver. Send bends after notes start. |
| Surge XT 1 | Use a host that preserves the order of setup messages and bends. | Configure the lower zone and ±2 semitones. Send bends after notes start. |

## Verification

On 24 December 2026, a wired Android Release test sent key 63 on two channels with targets of −23.954 and +17.110 cents. A cent is one hundredth of a semitone. The test measured three solos, a chord and both orders of release. Each stable pitch had to fall within one cent and the last release had to leave silence.

Six Sines 1.2.0.18ecb36 with MPE enabled at ±24 separated the voices by 41.016 cents in VST3 and 41.017 cents in CLAP. Its default state had MPE off. Changing the bend scale alone moved the whole chord. OB-Xf 1.1.0.692 held both pitches within tolerance with Unison Detune at zero. The Init sound varied by several cents across voices. With Carla 2.5.10 and VST3, zero detune alone still stopped both voices at the first release. Saving the instance with MPE on at ±12 restored a 41.235-cent separation and both independent releases.

Surge XT 1.3.4 and Dexed 1.1.0 passed in a host that preserved the order of messages in separate processing slices. Grouping them at the start of a single audio buffer lost the split. JS80P 4.1.1 with Lo 15 and shared pitch macros played solo bends correctly but moved both held voices together. Mapping the pitch wheel directly to both Fine Detune controls kept the two voices 41.31 cents apart in VST3 and through Carla.
