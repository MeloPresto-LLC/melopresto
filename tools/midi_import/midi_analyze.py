#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""
midi_analyze.py — derive MeloPresto-theoretic info from a complete MIDI file.

Approach:
  - Use the WHOLE file (all tracks: melody + accompaniment + meta).
  - The accompaniment tells us the harmonic context, confirming or
    disambiguating what the melody alone leaves open.
  - The lyrics meta-events (when present) identify the melody track.

Inputs: a .mid file.
Outputs (JSON to stdout):
  - file metadata (format, tracks, ppq, length, etc.)
  - tonic_pitch_class, mode (Do-mode/La-mode/etc.), scale (interval cycle)
  - bounded vs centered
  - melody_track_index (which track is the melody)
  - all unique pitch classes used (cross-track + per-track)
  - notes-of-the-melody-track for downstream MeloPresto Schema generation

This is a heuristic analyzer — it makes reasonable guesses and exposes
its reasoning so a human reviewer can correct mistakes.
"""

import argparse
import collections
import json
import sys
import mido

if __package__:
    from .tonic_ambit import estimate_ambit
else:
    from tonic_ambit import estimate_ambit


# Stack-of-fifths-anchored MIDI → lattice (per MeloPresto Schema §10.2).
NGEN_FROM_Q = [0, -5, +2, -3, +4, -1, +6, +1, -4, +3, -2, +5]
SOLFA_FROM_Q = ["Re", "Me", "Mi", "Fa", "Fi", "So", "Si", "La", "Te", "Ti", "Do", "Di"]


def midi_to_lattice(n: int):
    offset = n - 62
    q = offset % 12
    nGen = NGEN_FROM_Q[q]
    nPer = (offset - 7 * nGen) // 12
    return nPer, nGen


# ---------------------------------------------------------------------------
# Tonic and mode inference from key-signature meta + note-class statistics
# ---------------------------------------------------------------------------

# MIDI key-signature meta event 'key' field convention:
#   "C", "G", "D", ... "Cb" for major keys
#   "Am", "Em", "Bm", ... "Abm" for minor keys
# Mido normalizes these for us.

# Pitch class of each conventional key name. Anchored to A=440 implicitly,
# but we only care about the chromatic identity here.
PC_OF_KEY = {
    "C": 0,  "C#": 1, "Db": 1, "D": 2,  "D#": 3, "Eb": 3, "E": 4,
    "F": 5,  "F#": 6, "Gb": 6, "G": 7,  "G#": 8, "Ab": 8, "A": 9,
    "A#": 10,"Bb": 10,"B": 11, "Cb": 11,
}


def key_to_melo(midi_key: str):
    """
    Translate a MIDI key-signature value to MeloPresto (mode, tonic_pitch_class).
    'C' → ('Do', 'C'); 'Am' → ('La', 'A'); 'Bbm' → ('La', 'Bb'); etc.
    """
    is_minor = midi_key.endswith('m')
    base = midi_key[:-1] if is_minor else midi_key
    mode = "La" if is_minor else "Do"
    return mode, base


# ---------------------------------------------------------------------------
# Note collection
# ---------------------------------------------------------------------------

def collect_notes_per_track(mid):
    """
    Walk through each track maintaining absolute time-in-ticks.
    For each note-on/note-off pair, emit a (start_tick, duration_ticks, note, velocity, channel).
    Returns a dict: track_index → list of note records.
    """
    out = {}
    for ti, track in enumerate(mid.tracks):
        cur_tick = 0
        active = {}  # (note, channel) → start_tick
        notes = []
        for msg in track:
            cur_tick += msg.time
            if msg.is_meta:
                continue
            if msg.type == 'note_on' and msg.velocity > 0:
                active[(msg.note, msg.channel)] = (cur_tick, msg.velocity)
            elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                key = (msg.note, msg.channel)
                if key in active:
                    start_tick, vel = active.pop(key)
                    notes.append({
                        "start_tick": start_tick,
                        "duration_ticks": cur_tick - start_tick,
                        "note": msg.note,
                        "velocity": vel,
                        "channel": msg.channel,
                    })
        out[ti] = notes
    return out


def collect_meta(mid):
    """Pull key-signature, time-signature, initial tempo, and any lyrics from the file."""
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
            elif msg.type == 'lyrics':
                if ti not in info["tracks_with_lyrics"]:
                    info["tracks_with_lyrics"].append(ti)
    return info


def identify_melody_track(mid, notes_by_track, meta):
    """
    Heuristic to pick the melody track:
      1. If exactly one track has lyrics → that's the melody.
      2. Else, of tracks with notes, pick the one with the highest mean pitch
         (melody usually sits above accompaniment).
      3. Tiebreak: track with FEWEST simultaneous notes (melody is monophonic).
    """
    candidates = [ti for ti, notes in notes_by_track.items() if notes]
    if not candidates:
        return None, "no notes"

    if len(meta["tracks_with_lyrics"]) == 1:
        ti = meta["tracks_with_lyrics"][0]
        if ti in candidates:
            return ti, f"track {ti} has lyrics"

    # Highest mean pitch
    means = {ti: sum(n["note"] for n in notes_by_track[ti]) / len(notes_by_track[ti])
             for ti in candidates}
    ti_max = max(means, key=means.get)
    return ti_max, f"track {ti_max} has highest mean pitch ({means[ti_max]:.1f})"


def pitch_class_histogram(notes):
    """Count occurrences of each MIDI pitch class (0-11)."""
    hist = collections.Counter()
    for n in notes:
        hist[n["note"] % 12] += 1
    return hist


def analyze_scale_set(pcs_used: set):
    """
    Given the set of pitch classes used in the music, classify the scale.
    Returns a (scale_name, scale_cycle_string) pair.
    """
    # We need the tonic to interpret. This is a coarse-grained classifier;
    # caller passes in pcs as relative-to-tonic differences.
    sorted_pcs = sorted(pcs_used)
    n_distinct = len(sorted_pcs)

    # Standard scale signatures (relative-to-tonic):
    diatonic = {0, 2, 4, 5, 7, 9, 11}  # major
    pentatonic_major = {0, 2, 4, 7, 9}
    harmonic_minor = {0, 2, 3, 5, 7, 8, 11}  # natural minor with raised 7th
    natural_minor = {0, 2, 3, 5, 7, 8, 10}   # = La-mode of diatonic
    melodic_minor_asc = {0, 2, 3, 5, 7, 9, 11}
    chromatic_12 = set(range(12))

    if pcs_used == diatonic:
        return "diatonic", "M2 m2 M2 M2 M2 m2 M2"
    if pcs_used == pentatonic_major:
        return "major-pentatonic", "M2 m3 M2 m3 M2"
    if pcs_used == harmonic_minor:
        return "harmonic-minor", "M2 m2 A2 m2 M2 m2 M2"
    if pcs_used == natural_minor:
        # Same set as diatonic. Distinguished by which note-class is the tonic.
        return "diatonic (La-mode)", "M2 m2 M2 M2 M2 m2 M2"
    if pcs_used == melodic_minor_asc:
        return "melodic-minor-ascending", "M2 m2 M2 M2 M2 M2 m2"
    if pcs_used == chromatic_12:
        return "chromatic-12", "(see catalog: sharp- or flat-leaning depending on β)"
    if pcs_used.issubset(diatonic):
        return f"subset of diatonic ({n_distinct} notes)", "M2 m2 M2 M2 M2 m2 M2"
    return f"non-standard ({n_distinct} pcs: {sorted_pcs})", None


def melodic_range_classification(melody_notes, tonic_pc):
    """Estimate the melody's tonic ambit using the common Kernel."""
    if not melody_notes:
        return "unknown (no notes)"
    return estimate_ambit([n["note"] for n in melody_notes], tonic_pc)


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------

def analyze(midi_path: str):
    mid = mido.MidiFile(midi_path)
    notes_by_track = collect_notes_per_track(mid)
    meta = collect_meta(mid)

    # Aggregate all notes
    all_notes = []
    for notes in notes_by_track.values():
        all_notes.extend(notes)

    # Identify melody track
    melody_track, why_melody = identify_melody_track(mid, notes_by_track, meta)
    melody_notes = notes_by_track.get(melody_track, []) if melody_track is not None else []

    # Tonic / mode inference
    if meta["key_signature"]:
        mode, tonic_pc_label = key_to_melo(meta["key_signature"])
        tonic_pc = PC_OF_KEY.get(tonic_pc_label)
    else:
        mode, tonic_pc_label, tonic_pc = "?", "?", None

    # Pitch-class histogram (whole file vs melody only)
    full_hist = pitch_class_histogram(all_notes)
    melody_hist = pitch_class_histogram(melody_notes)

    # Pitch classes relative to tonic
    if tonic_pc is not None:
        pcs_full_rel = {(pc - tonic_pc) % 12 for pc in full_hist}
        pcs_melody_rel = {(pc - tonic_pc) % 12 for pc in melody_hist}
        scale_name_full, scale_cycle_full = analyze_scale_set(pcs_full_rel)
        scale_name_mel, scale_cycle_mel = analyze_scale_set(pcs_melody_rel)
    else:
        pcs_full_rel = pcs_melody_rel = set()
        scale_name_full = scale_name_mel = "(no key signature)"
        scale_cycle_full = scale_cycle_mel = None

    range_class = melodic_range_classification(melody_notes, tonic_pc) if tonic_pc is not None else "(no key)"

    # Lattice positions used
    lattice_positions_melody = sorted(set(midi_to_lattice(n["note"]) for n in melody_notes))

    # Output
    return {
        "file": midi_path,
        "format": mid.type,
        "ticks_per_beat": mid.ticks_per_beat,
        "length_seconds": round(mid.length, 4),
        "n_tracks": len(mid.tracks),
        "n_notes_total": len(all_notes),
        "n_notes_per_track": {ti: len(ns) for ti, ns in notes_by_track.items()},
        "track_names": meta["track_names"],
        "tracks_with_lyrics": meta["tracks_with_lyrics"],
        "midi_key_signature": meta["key_signature"],
        "midi_time_signature": meta["time_signature"],
        "midi_initial_tempo_bpm": meta["initial_tempo_bpm"],
        "melody_track_index": melody_track,
        "melody_track_reason": why_melody,
        "JiMS_analysis": {
            "tonic_syllable": mode,
            "tonic_pitch_class": tonic_pc_label,
            "scale_inferred_from_full_file": scale_name_full,
            "scale_inferred_from_melody_only": scale_name_mel,
            "scale_cycle_starting_at_Re": scale_cycle_full or scale_cycle_mel,
            "tonic_relationship": range_class,
            "pitch_classes_used_full_relative_to_tonic": sorted(pcs_full_rel),
            "pitch_classes_used_melody_relative_to_tonic": sorted(pcs_melody_rel),
            "lattice_positions_in_melody": lattice_positions_melody,
            "melody_pitch_range_midi": (
                min(n["note"] for n in melody_notes),
                max(n["note"] for n in melody_notes),
            ) if melody_notes else None,
        },
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("midi")
    args = ap.parse_args()
    result = analyze(args.midi)
    print(json.dumps(result, indent=2, default=str))
