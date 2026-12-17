# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The narration of a page of the introduction: the owner's recordings, set into the page.

Each page's narration script (narration-script*.json, written by Lessons/introduction_narration/make_narration_scripts.py
from the page's captions.txt) names, for each caption key, the sentence the voice says and its recording. The
recordings are made by Lessons/jammer_first_lessons/narrate_beats.py into the page's narration/ folder, with their
measurements in narration/report.json. This module reads them, refuses a missing, stale or misheard recording, and
gives each one to the page as a mono MP3 data URI with its length and its loudness.
"""
import base64
import json
import pathlib
import re
import subprocess
import sys

# Speech needs no more than this.
BITRATE = "64k"
# A step lasts as long as its narration and this much more.
TAIL_SECONDS = 0.6


def seconds_of(path: pathlib.Path) -> float:
    done = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    if done.returncode != 0:
        sys.exit(f"cannot read the length of {path}")
    return float(done.stdout.strip())


def loudness(path: pathlib.Path, start: float = None, length: float = None) -> float:
    """Integrated loudness (EBU R 128, in LUFS) of a sound file, or of a stretch of it."""
    command = ["ffmpeg", "-hide_banner", "-nostats"]
    if start is not None:
        command += ["-ss", f"{start:.3f}"]
    if length is not None:
        command += ["-t", f"{length:.3f}"]
    command += ["-i", str(path), "-af", "ebur128=framelog=quiet", "-f", "null", "-"]
    done = subprocess.run(command, capture_output=True, text=True)
    found = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", done.stderr)
    if done.returncode != 0 or not found:
        sys.exit(f"cannot measure the loudness of {path}")
    return float(found[-1]) if found[-1] != "-inf" else float("-inf")


def narration(folder: pathlib.Path, script_name: str, keys: list, work: pathlib.Path, recordings: pathlib.Path = None) -> dict:
    """The recording of each key, by caption key: {key: {"src", "seconds", "lufs", "recording", "speak"}}.

    Stops if a key has no beat in the script, if its recording is missing, if the report's sentence differs from
    the script's (a stale recording), or if the transcription of the recording differs from the sentence."""
    script = json.loads((folder / script_name).read_text(encoding="utf-8"))
    beats = {beat["key"]: beat for beat in script["beats"]}
    recordings = recordings or folder / "narration"
    report_path = recordings / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    problems, found = [], {}
    work.mkdir(parents=True, exist_ok=True)
    for key in keys:
        beat = beats.get(key)
        if not beat:
            problems.append(f"[{key}] has no sentence in {script_name}")
            continue
        flac, made = recordings / f"{beat['recording']}.flac", report.get(beat["recording"])
        if not flac.exists() or not made:
            problems.append(f"[{key}] is not recorded yet ({flac.name})")
            continue
        if made.get("speak") != beat["speak"]:
            problems.append(f"[{key}] {flac.name} is stale: it says “{made.get('speak')}”, the script says “{beat['speak']}”")
            continue
        if made.get("words_differ", 1) > 0:
            problems.append(f"[{key}] {flac.name}: {made.get('words_differ')} words were heard otherwise (“{made.get('heard')}”)")
            continue
        mp3 = work / f"{beat['recording']}.mp3"
        if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(flac), "-ac", "1", "-codec:a", "libmp3lame", "-b:a", BITRATE, str(mp3)]).returncode != 0:
            sys.exit(f"could not encode {flac}")
        found[key] = {"src": "data:audio/mpeg;base64," + base64.b64encode(mp3.read_bytes()).decode("ascii"), "seconds": round(seconds_of(mp3), 3),
                      "lufs": round(loudness(flac), 1), "recording": beat["recording"], "speak": beat["speak"]}
    if problems:
        sys.exit("the narration is not ready:\n  " + "\n  ".join(problems))
    return found


def page_part(found: dict) -> tuple:
    """What the page carries: (the data URIs by key, the lengths by key)."""
    return {key: entry["src"] for key, entry in found.items()}, {key: entry["seconds"] for key, entry in found.items()}
