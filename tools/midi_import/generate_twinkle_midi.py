#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""
Generate a public-domain MIDI file of "Twinkle, Twinkle, Little Star"
using mido. Single track, C major, 100 BPM, 4/4.

This stands in for "found a public-domain MIDI file" — the melody is
1806 lyrics on an 18th-century French folk tune, well out of any
copyright.
"""

import mido

# Note numbers for C major (Do = MIDI 60 = middle C in MIDI's own numbering)
DO, RE, MI, FA, SO, LA = 60, 62, 64, 65, 67, 69

# Velocity — pick something close to mezzo-forte
V = 89   # 89 / 127 ≈ 0.70

mid = mido.MidiFile()  # default ticks_per_beat = 480, format = 1
track = mido.MidiTrack()
mid.tracks.append(track)

# Header meta events
track.append(mido.MetaMessage('track_name', name='Twinkle Twinkle Little Star', time=0))
track.append(mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(100), time=0))
track.append(mido.MetaMessage('time_signature', numerator=4, denominator=4, time=0))
track.append(mido.MetaMessage('key_signature', key='C', time=0))

# Note durations in ticks
TPB = mid.ticks_per_beat
QUARTER = TPB        # quarter note
HALF = 2 * TPB       # half note

def add_note(note, duration):
    track.append(mido.Message('note_on',  note=note, velocity=V, time=0))
    track.append(mido.Message('note_off', note=note, velocity=V, time=duration))

# Twinkle melody — 12 measures of 4/4
melody = [
    # m1: "Twin-kle twin-kle"
    (DO, QUARTER), (DO, QUARTER), (SO, QUARTER), (SO, QUARTER),
    # m2: "lit-tle star"
    (LA, QUARTER), (LA, QUARTER), (SO, HALF),
    # m3: "How I won-der"
    (FA, QUARTER), (FA, QUARTER), (MI, QUARTER), (MI, QUARTER),
    # m4: "what you are"
    (RE, QUARTER), (RE, QUARTER), (DO, HALF),
    # measure 5: "Up a-bove the"
    (SO, QUARTER), (SO, QUARTER), (FA, QUARTER), (FA, QUARTER),
    # m6: "world so high"
    (MI, QUARTER), (MI, QUARTER), (RE, HALF),
    # m7: "Like a dia-mond"
    (SO, QUARTER), (SO, QUARTER), (FA, QUARTER), (FA, QUARTER),
    # m8: "in the sky"
    (MI, QUARTER), (MI, QUARTER), (RE, HALF),
    # m9: "Twin-kle twin-kle"
    (DO, QUARTER), (DO, QUARTER), (SO, QUARTER), (SO, QUARTER),
    # m10: "lit-tle star"
    (LA, QUARTER), (LA, QUARTER), (SO, HALF),
    # m11: "How I won-der"
    (FA, QUARTER), (FA, QUARTER), (MI, QUARTER), (MI, QUARTER),
    # m12: "what you are"
    (RE, QUARTER), (RE, QUARTER), (DO, HALF),
]

for note, duration in melody:
    add_note(note, duration)

# End of track meta
track.append(mido.MetaMessage('end_of_track', time=0))

import os
# Resolve the output path relative to this script so it works from any
# workspace root (previously hardcoded a stale per-session sandbox path).
out = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    '..', '..', 'Songs', 'Twinkle_Twinkle_Little_Star.mid'))
os.makedirs(os.path.dirname(out), exist_ok=True)
mid.save(out)

print(f"Wrote {out}")
print(f"Format: {mid.type}, ticks_per_beat: {mid.ticks_per_beat}")
print(f"Length: {mid.length:.2f} seconds")
print(f"Number of tracks: {len(mid.tracks)}")
print(f"Total messages in track 0: {len(mid.tracks[0])}")
print(f"File size: {os.path.getsize(out)} bytes")
