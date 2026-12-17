#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Sing the four parts of music.json with MeloSinger's core, outside MeloPresto Score.

The page's recording is made by MeloPresto Score playing MeloSinger (build_scores.py --audio). This script is a
second reading for comparison: it sings every note of every part with MeloSinger's core
(tools/jammer_lessons_voice), at the pitch the note has in 12-edo with the score's Reference Pitch, and mixes the
parts in the score's time.

    python3 Lessons/crescent_clef_satb/sing_parts.py <output stem>
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import wave

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_scores import DURATION, HERE, MIDI_STEP, lattice

ROOT = HERE.parent.parent
VOICE_TOOL = ROOT / "tools" / "jammer_lessons_voice" / "Cargo.toml"
RATE = 48000


def main() -> None:
    stem = pathlib.Path(sys.argv[1])
    music = json.loads((HERE / "music.json").read_text(encoding="utf-8"))
    reference, beat = music["reference_pitch"], 60.0 / music["tempo_quarters_per_minute"]
    reference_hz = 440.0 * 2 ** ((12 * (reference["octave"] + 1) + MIDI_STEP[reference["step"]] + reference["alter"] - 69) / 12)
    notes = []
    for name, measures in music["satb"].items():
        at = 0.0
        for measure in measures:
            for item in measure:
                what, length = item.split(":")
                quarters = DURATION[length][2]
                if what != "r":
                    n_per, n_gen = lattice(what)
                    notes.append({"part": name, "label": what, "at": at * beat, "seconds": max(0.12, quarters * beat - 0.06), "hz": reference_hz * 2 ** ((1200 * n_per + 700 * n_gen) / 1200), "nGen": n_gen})
                at += quarters
    with tempfile.TemporaryDirectory() as work:
        work = pathlib.Path(work)
        listing = [{"file": f"n{i:03d}", "hz": n["hz"], "nGen": n["nGen"], "seconds": n["seconds"]} for i, n in enumerate(notes)]
        proc = subprocess.run(["cargo", "run", "-q", "--release", "--manifest-path", str(VOICE_TOOL), "--", str(work)], input=json.dumps(listing).encode("utf-8"), capture_output=True)
        if proc.returncode != 0:
            sys.exit(proc.stderr.decode())
        total = max(n["at"] + n["seconds"] for n in notes) + 1.2
        track = np.zeros(int(total * RATE))
        for item, note in zip(listing, notes):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(work / f"{item['file']}.wav"), "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(work / "clip.wav")], check=True)
            with wave.open(str(work / "clip.wav")) as w:
                clip = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16) / 32768.0
            start = int(note["at"] * RATE)
            track[start:start + len(clip)] += clip[:len(track) - start]
    track = 0.85 * track / np.abs(track).max()
    with wave.open(str(stem.with_suffix(".wav")), "w") as out:
        out.setnchannels(1); out.setsampwidth(2); out.setframerate(RATE); out.writeframes((track * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(stem.with_suffix(".wav")), "-codec:a", "libmp3lame", "-b:a", "128k", str(stem.with_suffix(".mp3"))], check=True)
    lowest, highest = min(notes, key=lambda n: n["hz"]), max(notes, key=lambda n: n["hz"])
    print(f"sang {len(notes)} notes in {len(music['satb'])} parts, from {lowest['label']} ({lowest['hz']:.1f} Hz) to {highest['label']} ({highest['hz']:.1f} Hz): {stem.with_suffix('.mp3').name}")


if __name__ == "__main__":
    main()
