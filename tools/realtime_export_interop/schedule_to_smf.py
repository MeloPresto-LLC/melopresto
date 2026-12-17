# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import argparse
from pathlib import Path

import mido


SAMPLE_RATE = 48_000
TICKS_PER_BEAT = 480
TEMPO = mido.bpm2tempo(120)


def frame_to_tick(frame: int) -> int:
    seconds = frame / SAMPLE_RATE
    return round(seconds * 1_000_000 * TICKS_PER_BEAT / TEMPO)


def convert(source: Path, destination: Path) -> None:
    events: list[tuple[int, list[int]]] = []
    for line in source.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        fields = line.split()
        events.append((int(fields[0]), [int(value, 16) for value in fields[1:]]))
    track = mido.MidiTrack()
    track.append(mido.MetaMessage("set_tempo", tempo=TEMPO, time=0))
    previous_tick = 0
    for frame, raw in events:
        tick = frame_to_tick(frame)
        delta = tick - previous_tick
        if delta < 0:
            raise ValueError("schedule is not ordered")
        if raw[0] == 0xF0 and raw[-1] == 0xF7:
            message = mido.Message("sysex", data=raw[1:-1], time=delta)
        else:
            message = mido.Message.from_bytes(raw).copy(time=delta)
        track.append(message)
        previous_tick = tick
    midi = mido.MidiFile(type=0, ticks_per_beat=TICKS_PER_BEAT)
    midi.tracks.append(track)
    midi.save(destination)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    arguments = parser.parse_args()
    convert(arguments.source, arguments.destination)
    print(arguments.destination)


if __name__ == "__main__":
    main()
