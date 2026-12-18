# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

"""Independently check the Standard MIDI File exported by MeloPresto Score."""

import argparse
from fractions import Fraction
from pathlib import Path

from mido import MidiFile, merge_tracks


def inspect(path: Path) -> list[tuple[int, Fraction, Fraction]]:
    with path.open("rb") as stream:
        if stream.read(4) != b"MThd":
            raise ValueError(f"{path}: not a Standard MIDI File")
    midi = MidiFile(path)
    if midi.type not in (0, 1) or midi.ticks_per_beat <= 0:
        raise ValueError("expected a synchronous MIDI file with quarter-note time")
    tick = 0
    tempos = []
    active = {}
    notes = []
    for event in merge_tracks(midi.tracks):
        tick += event.time
        if event.type == "set_tempo":
            tempos.append((tick, event.tempo))
        elif event.type in ("note_on", "note_off"):
            key = (event.channel, event.note)
            if event.type == "note_on" and event.velocity > 0:
                if key in active:
                    raise ValueError(f"overlapping repeated note {key}")
                active[key] = tick
            else:
                if key not in active:
                    raise ValueError(f"note off without note on: {key}")
                start = active.pop(key)
                notes.append((
                    event.note,
                    Fraction(start, midi.ticks_per_beat),
                    Fraction(tick - start, midi.ticks_per_beat),
                ))
    if active:
        raise ValueError(f"missing note offs: {active}")
    if not tempos or tempos[0][0] != 0 or any(t != 625_000 for _, t in tempos):
        raise ValueError(f"expected 96 BPM from tick zero: {tempos}")
    notes.sort(key=lambda note: (note[1], note[0]))
    timing = [(note, onset) for note, onset, _ in notes]
    if timing != [(60, 0), (64, 0), (67, 0), (72, 2)]:
        raise ValueError(f"wrong MIDI pitches, onsets or chord simultaneity: {notes}")
    # MIDI is performance data: permit bounded articulation shortening, but
    # reject a changed nominal half-note duration (e.g. quarter or whole note).
    if any(not Fraction(17, 10) <= length <= 2 for _, _, length in notes):
        raise ValueError(f"note-off outside the half-note playback window: {notes}")
    return notes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("midi", nargs="+", type=Path)
    args = parser.parse_args()
    reference = None
    for path in args.midi:
        notes = inspect(path)
        if reference is not None and notes != reference:
            raise ValueError(f"native save/reopen changed MIDI note timing: {notes}")
        reference = notes
        print(f"{path.name}: 96 BPM; (key, onset beats, duration beats) "
              f"{[(n, str(on), str(dur)) for n, on, dur in notes]}")


if __name__ == "__main__":
    main()
