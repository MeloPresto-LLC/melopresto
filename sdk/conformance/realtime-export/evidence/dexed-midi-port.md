<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# Dexed 1.1.0 standalone over a MIDI port

In Dexed **PARM**, turn **MPE Enabled** on and set **MPE Pitch Bend Range** to **24** (±2,400 cents). In Jammer, select the USB MIDI destination, **Dexed 1 on a MIDI port** as the receiving synth and **MPE** as the route. A USB port may identify only the phone.

The profile leaves MPE and its range under receiver control. Jammer sends each Note On before its 14-bit bend. At M5 = 696.578¢, Ri₀ and Me₀ share key 63 on different member channels. The USB trace showed bends 8110 and 8250 respectively. Each Note Off addressed only its own channel and key.

## Live measurements

On 17 December 2026 a wired iPhone 13 Pro Max running Jammer Debug sent MIDI 1.0 through IDAM MIDI Host to Dexed 1.1.0 standalone on macOS. Dexed used its single active operator, master tune 0, polyphonic mode and the MacBook Pro Speakers output at 44,100 Hz, 512 frames. The phone used Tone Diamond (0,0), Re₀ = 293.664767917 Hz and a 1,200¢ period.

The Debug probe selected the profile and played the solos and chord. A separate XCTest runner pressed both field buttons for two seconds and held the remaining button for two more. A passive Core MIDI trace identified release order. The measurements use steady windows of Mac system output captured in stereo at 24 kHz. Interpolated Hann-window FFT peaks and a separate phase estimate agreed within 0.01¢.

All entries below are cents relative to 311.126983722 Hz (key 63). Pairs list Ri₀ then Me₀. At unison only a common peak is resolvable. The two solo and survivor measurements check each voice separately.

| M5 | Ri, Me solos | Chord Re, Ri, Me | Pair before Ri lifts | Me held | Pair before Me lifts | Ri held |
| --- | --- | --- | --- | --- | --- | --- |
| 700¢ | −0.0077, −0.0077 | −100.0048, −0.0076 common | −0.0076 common | −0.0076 | −0.0076 common | −0.0077 |
| 696.578¢ | −24.0295, +16.9923 | −100.0046, −24.0336, +16.9967 | −24.0294, +16.9923 | +16.9922 | −24.0296, +16.9924 | −24.0293 |

The split targets were −23.954¢ and +17.110¢ (41.064¢ apart). The two pairs measured 41.0217¢ and 41.0220¢ apart. Worst individual error was 0.118¢ across both tunings. All four release tails were quiet from 0.45 to 0.90 seconds after the last lift (below −72 dBFS).

## Range comparison

At matched ±48, generic MPE previously sent the bends before Note On and both solos stayed near −0.008¢. A comparison build of the Dexed profile with ±48 and bends after Note On measured −24.0310¢ and +16.9908¢ in the solos and −24.0350¢ and +16.9954¢ in the chord. This comparison also changed setup messages. An earlier diagnostic using the Surge XT profile at matched ±2 measured −23.956¢ and +17.107¢ in the solos.

All three matched ranges with bends after Note On met the 1¢ pitch target on these notes. The profile uses ±24 because it matches the receiver's saved setting and gives twice the bend resolution of ±48. The complete test of both note release orders covers ±24. These measurements cover this standalone build and static pitches only.
