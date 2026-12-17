<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Receiver preflight

## FluidSynth

FluidSynth 2.6.0 (GNU Lesser General Public License 2.1 or later). MIDI 1 file input reached the receiver and produced non-silent stereo audio.

## Melo-enabled MuseScore

JiMS-enabled MuseScore 4.7.4, source commit `c80253ec97f7fb59a340c002ad62a0daff01b323` (GNU General Public License 3.0 or later). The modified JiMS checkout is the required receiver; it launched successfully and rendered the MIDI proof to non-silent stereo audio.

## Surge XT

Surge XT 1.3.4 (GNU General Public License 3.0 or later). Graphical receiver launched; MIDI Polyphonic Expression (MPE) mode was enabled and visibly confirmed.

## JS80P

JS80P 4.1.1 (GNU General Public License 3.0 or later). Plug-in signature and installed version verified; applied MPE audio remains a later test.

## SuperCollider

SuperCollider 3.14.1 (GNU General Public License 3.0 or later). OSC 1.0 message reached its independent decoder on User Datagram Protocol (UDP) port 57130 with exact values.
