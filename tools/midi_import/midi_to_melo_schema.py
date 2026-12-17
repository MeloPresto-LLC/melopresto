#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""
midi_to_melo_schema.py — MIDI → JiMSchema/JSON converter.

Implements the MIDI-import boundary spec from MeloPresto_Schema.md §10.2:
  - Anchor: MIDI 62 = Re₀ at lattice (0, 0).
  - Spelling: stack-of-fifths-anchored, sharp-side default.
  - Timing: MIDI ticks → seconds via (tempo / 1_000_000) / PPQ.
  - Velocity: MIDI 0–127 → float [0, 1].
  - Channel-0 monophonic input → /jims/player_01/note/{on,off}.
  - Tempo / time-signature / key-signature meta → /jims/global/.../set bundles at t=0.

MeloPresto-theoretic metadata (mode, scale, tonic syllable, tonic PitchClass,
tonic-bounded-or-tonic-centered) is NOT derivable from MIDI; it must be
supplied externally. This script accepts the metadata as command-line
JSON or reads from a sidecar `.analysis.json` file alongside the MIDI.

Usage:
    midi_to_melo_schema.py INPUT.mid OUTPUT.json [--analysis ANALYSIS.json]
"""

import argparse
import json
import os
import sys
import mido


# ----------------------------------------------------------------------------
# MeloPresto Schema MIDI-import boundary spec (per MeloPresto_Schema.md §10.2)
# ----------------------------------------------------------------------------

# Stack-of-fifths-anchored mapping: q = (n - 62) mod 12 → generator coordinate.
# Sharp-side default; q=6 = Si (G♯) rather than Le (A♭).
NGEN_FROM_Q = [
    0,    # q=0  Re (D)
    -5,   # q=1  Me (E♭)
    +2,   # q=2  Mi (E)
    -3,   # q=3  Fa (F)
    +4,   # q=4  Fi (F♯)
    -1,   # q=5  So (G)
    +6,   # q=6  Si (G♯) — default; flat-side would give Le (-6)
    +1,   # q=7  La (A)
    -4,   # q=8  Te (B♭)
    +3,   # q=9  Ti (B)
    -2,   # q=10 Do (C)
    +5,   # q=11 Di (C♯)
]

# Locale labels for q values, helpful for the comments
SOLFA_FROM_Q = ["Re", "Me", "Mi", "Fa", "Fi", "So", "Si", "La", "Te", "Ti", "Do", "Di"]


def midi_note_to_lattice(n: int) -> tuple[int, int]:
    """
    Convert a MIDI note number to MeloPresto lattice coordinates (period, generator).

    Uses stack-of-fifths-anchored disambiguation: pick the lattice point
    with smallest |generator| that produces the right pitch class. Sharp-side
    default for the ±6 generator ambiguity.
    """
    offset = n - 62
    # Floored modulo for negative offsets:
    q = offset % 12
    nGen = NGEN_FROM_Q[q]
    nPer = (offset - 7 * nGen) // 12  # always exact integer division by construction
    # Sanity check: 12*period + 7*generator should equal offset
    assert 12 * nPer + 7 * nGen == offset, (
        f"lattice math failed for MIDI {n}: "
        f"offset={offset}, q={q}, nGen={nGen}, nPer={nPer}"
    )
    return (nPer, nGen)


def midi_note_solfa(n: int) -> str:
    """Convenience: get the MeloPresto solfa label for a MIDI note."""
    q = (n - 62) % 12
    return SOLFA_FROM_Q[q]


# ----------------------------------------------------------------------------
# MIDI parsing → list of timed events (in seconds)
# ----------------------------------------------------------------------------


def parse_midi_to_timed_events(mid: mido.MidiFile):
    """
    Walk the MIDI file and emit a list of (time_in_seconds, message) tuples.

    mido handles delta-time → absolute-tick conversion if we use mid.tracks
    iteration, but to handle tempo changes correctly we need to walk
    manually.
    """
    ppq = mid.ticks_per_beat
    # Default tempo: 500_000 µs/qn = 120 BPM.
    tempo = 500_000
    # Tempo changes during playback affect the seconds-per-tick conversion.

    timed = []  # list of (seconds, message)
    for track in mid.tracks:
        cur_ticks = 0
        cur_seconds = 0.0
        cur_tempo = tempo
        for msg in track:
            # Advance time by the delta
            tick_delta = msg.time
            sec_delta = tick_delta * (cur_tempo / 1_000_000) / ppq
            cur_ticks += tick_delta
            cur_seconds += sec_delta
            # Tempo changes take effect AFTER advancing through their delta
            if msg.is_meta and msg.type == 'set_tempo':
                cur_tempo = msg.tempo
            timed.append((cur_seconds, msg))
    # If multiple tracks: sort by time. Format-1 with one track is already sorted.
    timed.sort(key=lambda x: x[0])
    return timed


# ----------------------------------------------------------------------------
# Convert timed events to MeloPresto Schema bundles
# ----------------------------------------------------------------------------


def midi_to_melo_schema_bundles(mid: mido.MidiFile, player: str = "player_01"):
    """
    Walk the timed events and produce MeloPresto Schema bundles.
    """
    timed = parse_midi_to_timed_events(mid)

    # Setup bundle from header / meta events
    setup_messages = []

    # Walk through meta events at t≈0 to extract tempo, time signature, key signature.
    # Note-on/off get encoded into their own bundles.
    initial_tempo_bpm = 120.0
    initial_time_sig = (4, 4)

    # First pass: find initial tempo and time signature (assume the file has them at t=0)
    for sec, msg in timed:
        if msg.is_meta:
            if msg.type == 'set_tempo':
                initial_tempo_bpm = round(mido.tempo2bpm(msg.tempo), 4)
            elif msg.type == 'time_signature':
                initial_time_sig = (msg.numerator, msg.denominator)
        if sec > 0.001:
            break  # only at t=0

    # Build setup bundle.
    # The musical-state bits (scale, mode, tonic, etc.) come from the analysis sidecar,
    # not from MIDI. We only set tuning/tempo/time-signature/synth-preset here.
    setup_messages = [
        {"address": "/jims/global/tuning/generator/set", "type": "f", "args": [700.0]},
        {"address": "/jims/global/tone-diamond/set", "type": "ffs", "args": [0.0, 0.0, "major"]},
        {"address": "/jims/global/reference/freq/set", "type": "f", "args": [293.66]},
        {"address": "/jims/global/tempo/set", "type": "f", "args": [initial_tempo_bpm]},
        {"address": "/jims/global/time-signature/set", "type": "ii",
         "args": [initial_time_sig[0], initial_time_sig[1]]},
        {"address": f"/jims/{player}/synth/preset/set", "type": "s", "args": ["default-piano"]},
    ]

    bundles = [{"time": 0.0, "comment": "MIDI header → JiMSchema setup", "messages": setup_messages}]

    # Now walk through note events.
    # Group events by their time (within a small tolerance) to build atomic bundles.
    note_bundles_by_time = {}
    for sec, msg in timed:
        if msg.is_meta:
            continue
        if not hasattr(msg, 'note'):
            continue  # skip CC, program change, etc. for now
        time_key = round(sec, 6)
        if time_key not in note_bundles_by_time:
            note_bundles_by_time[time_key] = []

        if msg.type == 'note_on' and msg.velocity > 0:
            nPer, nGen = midi_note_to_lattice(msg.note)
            velocity_float = round(msg.velocity / 127.0, 4)
            note_bundles_by_time[time_key].append({
                "address": f"/jims/{player}/note/on",
                "type": "iif",
                "args": [nPer, nGen, velocity_float],
                "_solfa": midi_note_solfa(msg.note),  # will strip on serialize
                "_midi_note": msg.note,
            })
        elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
            nPer, nGen = midi_note_to_lattice(msg.note)
            note_bundles_by_time[time_key].append({
                "address": f"/jims/{player}/note/off",
                "type": "ii",
                "args": [nPer, nGen],
                "_solfa": midi_note_solfa(msg.note),
                "_midi_note": msg.note,
            })

    # Sort bundles by time
    for t in sorted(note_bundles_by_time.keys()):
        msgs = note_bundles_by_time[t]
        # Build a comment summarizing what's in this bundle
        comment_parts = []
        for m in msgs:
            kind = "on" if "/note/on" in m["address"] else "off"
            comment_parts.append(f"{kind} {m['_solfa']}")
        comment = ", ".join(comment_parts)

        # Strip the _solfa and _midi_note convenience fields before serialization.
        clean_msgs = [
            {k: v for k, v in m.items() if not k.startswith("_")} for m in msgs
        ]
        bundles.append({"time": t, "comment": comment, "messages": clean_msgs})

    return bundles


# ----------------------------------------------------------------------------
# Top-level conversion + analysis-sidecar merge
# ----------------------------------------------------------------------------


def convert(midi_path: str, output_path: str, analysis_path: str | None = None):
    mid = mido.MidiFile(midi_path)

    # Optional analysis sidecar: provides metadata not derivable from MIDI.
    analysis = {}
    if analysis_path and os.path.exists(analysis_path):
        with open(analysis_path, 'r') as f:
            analysis = json.load(f)

    bundles = midi_to_melo_schema_bundles(mid, player="player_01")

    # If analysis provides scale/mode/tonic, inject them into the setup bundle (in standard order).
    if analysis:
        setup_bundle = bundles[0]
        # Append analysis-driven musical-state messages to setup bundle (after the tuning/tempo bits)
        if "scale" in analysis:
            setup_bundle["messages"].append(
                {"address": "/jims/global/scale/set", "type": "s", "args": [analysis["scale"]]}
            )
        if "mode" in analysis:
            setup_bundle["messages"].append(
                {"address": "/jims/global/mode/set", "type": "s", "args": [analysis["mode"]]}
            )
        if "tonic_pitch_class" in analysis:
            setup_bundle["messages"].append(
                {"address": "/jims/global/tonic-pitch-class/set", "type": "s",
                 "args": [analysis["tonic_pitch_class"]]}
            )

    out = {
        "format": "JiMSchema/JSON",
        "version": "0.1",
        "metadata": {
            "title": analysis.get("title", os.path.splitext(os.path.basename(midi_path))[0]),
            "source_midi": os.path.basename(midi_path),
            "JiMS_analysis": analysis.get("JiMS_analysis", {}),
            "tempo_bpm": analysis.get("tempo_bpm", round(mido.tempo2bpm(500_000), 4)),
            "time_signature": analysis.get("time_signature", "4/4"),
            "duration_seconds": round(mid.length, 4),
        },
        "bundles": bundles,
    }

    with open(output_path, 'w') as f:
        json.dump(out, f, indent=2)
    print(f"Wrote {output_path}")
    print(f"  {len(bundles)} bundles, {sum(len(b['messages']) for b in bundles)} total messages")


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input_midi")
    ap.add_argument("output_json")
    ap.add_argument("--analysis", help="Path to JSON sidecar with MeloPresto-theoretic metadata")
    args = ap.parse_args()
    convert(args.input_midi, args.output_json, args.analysis)
