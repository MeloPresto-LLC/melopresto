#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""
midi_to_melody_melo_schema.py — full MIDI → MeloPresto-melody-only MeloPresto Schema pipeline.

Steps:
  1. Load the MIDI file (entire contents).
  2. Analyze: derive tonic syllable, tonic PitchClass, scale, mode, range,
     tonic-bounded-vs-tonic-centered, melody track index.
  3. Compute Re's MIDI anchor from the inferred mode + tonic PC.
  4. Strip to the melody track only.
  5. Convert melody notes to MeloPresto lattice (period, generator) using the correct anchor.
  6. Emit JiMSchema/JSON with the analysis metadata + per-note bundles.

Usage:
    midi_to_melody_melo_schema.py INPUT.mid OUTPUT.json
"""

import argparse
import collections
import json
import os
import sys
import mido

if __package__:
    from .tonic_ambit import estimate_ambit
else:
    from tonic_ambit import estimate_ambit


# ---------------------------------------------------------------------------
# Constants and lookup tables
# ---------------------------------------------------------------------------

# Stack-of-fifths-anchored MIDI → lattice generator mapping (q = offset mod 12).
NGEN_FROM_Q = [0, -5, +2, -3, +4, -1, +6, +1, -4, +3, -2, +5]
SOLFA_FROM_NGEN = {
    -17: "Fu", -16: "Du", -15: "Su", -14: "Ru", -13: "Lu", -12: "Mu",
    -11: "Tu",
    -10: "Fe", -9: "De", -8: "Se", -7: "Ra", -6: "Le", -5: "Me",
    -4: "Te", -3: "Fa", -2: "Do", -1: "So",  0: "Re",
    +1: "La", +2: "Mi", +3: "Ti", +4: "Fi", +5: "Di", +6: "Si",
    +7: "Ri", +8: "Li", +9: "My", +10: "Ty", +11: "Fy", +12: "Dy",
    +13: "Sy", +14: "Ry", +15: "Ly", +16: "Mw", +17: "Tw",
}

# Tonic syllable → (period, generator) lattice position.
TONIC_LATTICE = {
    "Do": (1, -2), "Re": (0, 0), "Mi": (-1, +2), "Fa": (2, -3),
    "So": (1, -1), "La": (0, +1), "Ti": (-1, +3),
}

PC_OF_PITCH_CLASS_NAME = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4,
    "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9,
    "A#": 10, "Bb": 10, "B": 11, "Cb": 11,
}

PITCH_CLASS_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]


def midi_to_lattice_with_anchor(n: int, re_midi: int):
    """Convert MIDI note to lattice (period, generator), anchored such that re_midi is at lattice (0, 0)."""
    offset = n - re_midi
    q = offset % 12
    nGen = NGEN_FROM_Q[q]
    nPer = (offset - 7 * nGen) // 12
    assert 12 * nPer + 7 * nGen == offset
    return nPer, nGen


# ---------------------------------------------------------------------------
# Step 1-2: Load and analyze the entire MIDI file
# ---------------------------------------------------------------------------

def collect_notes_per_track_with_seconds(mid):
    """
    Walk events and emit (start_seconds, duration_seconds, midi_note, velocity, channel)
    per track.
    """
    ppq = mid.ticks_per_beat
    out = {}
    for ti, track in enumerate(mid.tracks):
        cur_tick = 0
        cur_seconds = 0.0
        cur_tempo = 500_000  # default 120 BPM
        active = {}
        notes = []
        for msg in track:
            tick_delta = msg.time
            sec_delta = tick_delta * (cur_tempo / 1_000_000) / ppq
            cur_tick += tick_delta
            cur_seconds += sec_delta
            if msg.is_meta:
                if msg.type == 'set_tempo':
                    cur_tempo = msg.tempo
                continue
            if msg.type == 'note_on' and msg.velocity > 0:
                active[(msg.note, msg.channel)] = (cur_seconds, msg.velocity)
            elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                k = (msg.note, msg.channel)
                if k in active:
                    s, v = active.pop(k)
                    notes.append({
                        "start_seconds": s,
                        "duration_seconds": cur_seconds - s,
                        "note": msg.note,
                        "velocity": v,
                        "channel": msg.channel,
                    })
        out[ti] = notes
    return out


def collect_meta(mid):
    info = {
        "key_signature": None,
        "time_signature": None,
        "initial_tempo_bpm": 120.0,
        "tracks_with_lyrics": [],
        "track_names": {},
    }
    for ti, track in enumerate(mid.tracks):
        cur_tick = 0
        for msg in track:
            cur_tick += msg.time
            if not msg.is_meta:
                continue
            if msg.type == 'key_signature' and info["key_signature"] is None:
                info["key_signature"] = msg.key
            elif msg.type == 'time_signature' and info["time_signature"] is None:
                info["time_signature"] = (msg.numerator, msg.denominator)
            elif msg.type == 'set_tempo' and cur_tick == 0:
                info["initial_tempo_bpm"] = round(mido.tempo2bpm(msg.tempo), 4)
            elif msg.type == 'track_name':
                info["track_names"][ti] = msg.name
            elif msg.type == 'lyrics' and ti not in info["tracks_with_lyrics"]:
                info["tracks_with_lyrics"].append(ti)
    return info


def key_to_melo_mode_and_pc(midi_key: str):
    """'C' → ('Do', 'C', 0); 'Am' → ('La', 'A', 9); 'F' → ('Do', 'F', 5)."""
    is_minor = midi_key.endswith('m')
    base = midi_key[:-1] if is_minor else midi_key
    mode = "La" if is_minor else "Do"
    pc = PC_OF_PITCH_CLASS_NAME.get(base, 0)
    return mode, base, pc


def re_midi_for_key(tonic_syllable: str, tonic_pc: int):
    """
    Compute the MIDI number for Re (lattice origin) given the active key.
    Choose the octave so Re falls in MIDI 60–71 range (i.e., near middle C).
    """
    tonic_period, tonic_generator = TONIC_LATTICE[tonic_syllable]
    # Pitch of tonic in semitones from origin = (12·period + 7·generator).
    # We want tonic_pitch_in_some_octave ≡ tonic_pc (mod 12).
    # Re's MIDI = tonic_PC_in_some_octave - (12·period + 7·generator).
    # Pick the Re octave so Re falls in 60–71 (the middle-octave region).
    tonic_offset = 12 * tonic_period + 7 * tonic_generator  # how many semitones tonic is ABOVE Re
    # If tonic is at MIDI t, Re = t - tonic_offset. We want Re in [60, 72).
    # Pick the t in [60, 72) for the tonic, then compute Re.
    for t_octave_offset in range(60, 84, 12):
        tonic_midi = (tonic_pc + t_octave_offset)
        if 60 <= tonic_midi < 72:
            re_midi = tonic_midi - tonic_offset
            return re_midi, tonic_midi
    # Fallback
    re_midi = (tonic_pc + 60) - tonic_offset
    return re_midi, tonic_pc + 60


def identify_melody_track(notes_by_track, meta):
    candidates = [ti for ti, n in notes_by_track.items() if n]
    if not candidates:
        return None, "no notes anywhere"
    # Prefer track with lyrics
    if len(meta["tracks_with_lyrics"]) == 1:
        ti = meta["tracks_with_lyrics"][0]
        if ti in candidates:
            return ti, f"track {ti} has lyrics"
    # Or highest-mean-pitch
    means = {ti: sum(n["note"] for n in notes_by_track[ti]) / len(notes_by_track[ti]) for ti in candidates}
    best = max(means, key=means.get)
    return best, f"track {best} has highest mean pitch ({means[best]:.1f})"


def classify_scale(pcs_relative: set):
    """Classify the scale from pitch classes relative to tonic."""
    diatonic = {0, 2, 4, 5, 7, 9, 11}
    pent = {0, 2, 4, 7, 9}
    harm_min = {0, 2, 3, 5, 7, 8, 11}
    nat_min = {0, 2, 3, 5, 7, 8, 10}
    melodic_asc = {0, 2, 3, 5, 7, 9, 11}
    chromatic = set(range(12))
    if pcs_relative == diatonic:
        return "diatonic", "M2 m2 M2 M2 M2 m2 M2"
    if pcs_relative == pent:
        return "major-pentatonic", "M2 m3 M2 m3 M2"
    if pcs_relative == harm_min:
        return "harmonic-minor", "M2 m2 A2 m2 M2 m2 M2"
    if pcs_relative == nat_min:
        return "diatonic (La-mode)", "M2 m2 M2 M2 M2 m2 M2"
    if pcs_relative == melodic_asc:
        return "melodic-minor-ascending", "M2 m2 M2 M2 M2 M2 m2"
    if pcs_relative == chromatic:
        return "chromatic-12", "(see catalog)"
    if pcs_relative.issubset(diatonic):
        return f"subset of diatonic ({len(pcs_relative)} pcs)", "M2 m2 M2 M2 M2 m2 M2"
    if pcs_relative.issubset(harm_min):
        return f"subset of harmonic-minor ({len(pcs_relative)} pcs)", "M2 m2 A2 m2 M2 m2 M2"
    return f"non-standard ({sorted(pcs_relative)})", None


def classify_range(melody_notes, tonic_pc):
    """Estimate the melody's tonic ambit using the common Kernel."""
    if not melody_notes:
        return "unknown (no notes)"
    return estimate_ambit([n["note"] for n in melody_notes], tonic_pc)


# ---------------------------------------------------------------------------
# Step 5: Strip to melody and produce MeloPresto Schema bundles
# ---------------------------------------------------------------------------

def melody_to_melo_schema_bundles(melody_notes, re_midi, tempo_bpm, time_sig,
                                tonic_syllable, tonic_pc_label, scale_cycle,
                                player="player_01"):
    """Generate MeloPresto Schema bundles from the melody notes."""
    # Compute the reference frequency for Re given Re's MIDI number.
    a4_freq = 440.0
    re_freq = a4_freq * (2 ** ((re_midi - 69) / 12))

    setup_messages = [
        {"address": "/jims/global/tuning/generator/set", "type": "f", "args": [700.0]},
        {"address": "/jims/global/tone-diamond/set", "type": "ffs", "args": [0.0, 0.0, "major"]},
        {"address": "/jims/global/scale/set", "type": "s", "args": [scale_cycle or "M2 m2 M2 M2 M2 m2 M2"]},
        {"address": "/jims/global/mode/set", "type": "s", "args": [tonic_syllable]},
        {"address": "/jims/global/tonic-pitch-class/set", "type": "s", "args": [tonic_pc_label]},
        {"address": "/jims/global/reference/freq/set", "type": "f", "args": [round(re_freq, 4)]},
        {"address": "/jims/global/tempo/set", "type": "f", "args": [tempo_bpm]},
        {"address": "/jims/global/time-signature/set", "type": "ii",
         "args": [time_sig[0] if time_sig else 4, time_sig[1] if time_sig else 4]},
        {"address": f"/jims/{player}/synth/preset/set", "type": "s", "args": ["default-piano"]},
    ]
    bundles = [{"time": 0.0, "comment": "Setup from MIDI header + JiMS analysis", "messages": setup_messages}]

    # Group note events by their start/end times
    event_buckets = collections.defaultdict(list)
    for n in melody_notes:
        nPer, nGen = midi_to_lattice_with_anchor(n["note"], re_midi)
        solfa = SOLFA_FROM_NGEN.get(nGen, f"nGen={nGen}")
        velocity = round(n["velocity"] / 127.0, 4)
        event_buckets[round(n["start_seconds"], 6)].append({
            "address": f"/jims/{player}/note/on", "type": "iif",
            "args": [nPer, nGen, velocity], "_solfa": solfa,
        })
        end_t = n["start_seconds"] + n["duration_seconds"]
        event_buckets[round(end_t, 6)].append({
            "address": f"/jims/{player}/note/off", "type": "ii",
            "args": [nPer, nGen], "_solfa": solfa,
        })

    for t in sorted(event_buckets):
        msgs = event_buckets[t]
        comment = ", ".join(
            f"{'on' if '/note/on' in m['address'] else 'off'} {m['_solfa']}"
            for m in msgs
        )
        clean = [{k: v for k, v in m.items() if not k.startswith("_")} for m in msgs]
        bundles.append({"time": t, "comment": comment, "messages": clean})

    return bundles


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("midi")
    ap.add_argument("output_json")
    args = ap.parse_args()

    mid = mido.MidiFile(args.midi)
    notes_by_track = collect_notes_per_track_with_seconds(mid)
    meta = collect_meta(mid)
    all_notes = [n for ns in notes_by_track.values() for n in ns]

    # Determine mode + tonic PC
    if meta["key_signature"]:
        tonic_syl, tonic_pc_label, tonic_pc = key_to_melo_mode_and_pc(meta["key_signature"])
    else:
        tonic_syl, tonic_pc_label, tonic_pc = "Do", "C", 0

    re_midi, tonic_midi = re_midi_for_key(tonic_syl, tonic_pc)

    # Identify melody track
    melody_ti, why = identify_melody_track(notes_by_track, meta)
    melody_notes = notes_by_track.get(melody_ti, [])

    # PCs relative to tonic
    pcs_full_rel = {(n["note"] % 12 - tonic_pc) % 12 for n in all_notes}
    pcs_mel_rel = {(n["note"] % 12 - tonic_pc) % 12 for n in melody_notes}
    scale_full, cycle_full = classify_scale(pcs_full_rel)
    scale_mel, cycle_mel = classify_scale(pcs_mel_rel)
    range_class = classify_range(melody_notes, tonic_pc)

    # Build output
    bundles = melody_to_melo_schema_bundles(
        melody_notes, re_midi,
        meta["initial_tempo_bpm"], meta["time_signature"],
        tonic_syl, tonic_pc_label,
        cycle_full or cycle_mel,
    )

    # Lattice positions in the melody (with the correct anchor)
    lattice_positions = sorted(set(midi_to_lattice_with_anchor(n["note"], re_midi) for n in melody_notes))
    solfa_set = sorted(set(SOLFA_FROM_NGEN.get(nGen, str(nGen)) for _, nGen in lattice_positions))

    out = {
        "format": "JiMSchema/JSON",
        "version": "0.1",
        "metadata": {
            "title": meta["track_names"].get(melody_ti) or os.path.splitext(os.path.basename(args.midi))[0],
            "source_midi": os.path.basename(args.midi),
            "JiMS_analysis": {
                "tonic_syllable": tonic_syl,
                "tonic_pitch_class": tonic_pc_label,
                "mode_label": f"{tonic_syl}-mode (= '{('major' if tonic_syl == 'Do' else 'natural minor' if tonic_syl == 'La' else f'{tonic_syl}-mode')}')",
                "scale_inferred_from_full_file": scale_full,
                "scale_inferred_from_melody_only": scale_mel,
                "scale_cycle_starting_at_Re": cycle_full or cycle_mel,
                "tonic_relationship": range_class,
                "melody_track_index": melody_ti,
                "melody_track_reason": why,
                "lattice_anchor": {
                    "Re_MIDI": re_midi,
                    "tonic_MIDI": tonic_midi,
                    "Re_freq_Hz_at_A4_440": round(440.0 * (2 ** ((re_midi - 69) / 12)), 4),
                },
                "lattice_positions_in_melody": [list(p) for p in lattice_positions],
                "solfa_used_in_melody": solfa_set,
                "pitch_classes_relative_to_tonic_full_file": sorted(pcs_full_rel),
                "pitch_classes_relative_to_tonic_melody_only": sorted(pcs_mel_rel),
                "midi_pitch_range_of_melody": [
                    min(n["note"] for n in melody_notes),
                    max(n["note"] for n in melody_notes),
                ] if melody_notes else None,
            },
            "tempo_bpm": meta["initial_tempo_bpm"],
            "time_signature": f"{meta['time_signature'][0]}/{meta['time_signature'][1]}" if meta["time_signature"] else "4/4",
            "duration_seconds": round(mid.length, 4),
        },
        "bundles": bundles,
    }
    with open(args.output_json, 'w') as f:
        json.dump(out, f, indent=2)
    print(f"Wrote {args.output_json}")
    print(f"  Title: {out['metadata']['title']}")
    print(f"  Mode/tonic: {tonic_syl}-mode anchored at {tonic_pc_label}")
    print(f"  Re_MIDI = {re_midi}; tonic_MIDI = {tonic_midi}")
    print(f"  Scale (full file): {scale_full}")
    print(f"  Scale (melody only): {scale_mel}")
    print(f"  Tonic relationship: {range_class}")
    print(f"  Solfa used in melody: {' '.join(solfa_set)}")
    print(f"  Bundles: {len(bundles)}, total messages: {sum(len(b['messages']) for b in bundles)}")


if __name__ == "__main__":
    main()
