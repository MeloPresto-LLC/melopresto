#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Cut the part of "Venancio Mbande - Chopi Timbila" that Other_Tunings.html plays at its 7-edo step.

The video (HiMLBLOZEN, Fragile Cultures; YouTube, https://www.youtube.com/watch?v=oOWaJs8_Aac, 149.6 s) shows an
eleven-piece Chopi timbila (xylophone) orchestra at Venancio Mbande's homestead in Inhambane Province, Mozambique. It
is third-party media, so it never enters this repository: it lives in other_tunings/timbila/ in the third-party media
folder, which this script is told about by --media or by the environment variable MELO_INTRO_MEDIA. The full copy,
timbila_full.mp4 (H.264 640 by 480 at 25 frames a second, AAC stereo 44.1 kHz), is the download that the 7-edo
candidate survey made with Jim's authorisation (other_tunings/candidates_7edo/oOWaJs8_Aac/oOWaJs8_Aac.video.mp4).

This script only reads that copy. It

1. extracts the whole sound track as mono 44.1 kHz PCM (timbila_full_mono.wav) and measures the excerpt's first
   moments, to decide whether the sound needs a fade-in;
2. measures the two near-stops of the sound (NEAR_STOPS): how fast the sound falls and returns, whether any stroke
   sounds inside them, and how much the picture changes from frame to frame across them, to tell a performed stop
   from an edit;
3. writes the excerpt, from EXCERPT_START to the end of a FADE_OUT_SECONDS fade-out that starts at FADE_OUT_START,
   picture to black and sound to silence together, with a PAGE_FADE_IN_SECONDS fade-in of the sound unless the music
   starts cleanly: timbila_excerpt.mp4, H.264 High, yuv420p, 640 by 480, AAC, +faststart. The excerpt keeps the
   cycle's final Do stroke at full level; the picture follows the source's own fade to black (from about 144.2 s),
   which our fade completes before the closing logo;
4. writes the excerpt's sound without fades, mono 44.1 kHz, on the excerpt's own time base (timbila_excerpt_analysis.wav),
   and one picture every five seconds of the excerpt (frames/excerpt_SS.SSs.jpg);
5. writes timbila_excerpt.json: the span, the fades, the measurements and the probed streams of the excerpt.

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 -I \
        Lessons/other_tunings/timbila_video/prepare_timbila_video.py
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys

import librosa
import numpy

SOURCE_NAME = "timbila_full.mp4"
SOURCE_URL = "https://www.youtube.com/watch?v=oOWaJs8_Aac"
EXCERPT_START = 109.5         # Jim's start
# The excerpt ends on the cycle's cadence: the last Do stroke sounds at 144.83 s and peaks at 144.90 s. The source's
# own picture fade to black runs from about 144.2 s to 145.6 s, and its logo rises after that. Our fade starts after
# the cadence stroke's peak and takes picture and sound to black and silence by 145.50 s, before the logo.
FADE_OUT_START = 144.95
FADE_OUT_SECONDS = 0.55
EXCERPT_SECONDS = round(FADE_OUT_START + FADE_OUT_SECONDS - EXCERPT_START, 3)
PAGE_FADE_IN_SECONDS = 0.4
CLEAN_START_DBFS = -50.0      # the excerpt starts cleanly if its first 0.4 s stay below this
NEAR_STOPS = [(132.3, 134.2), (138.4, 140.3)]
SR = 44100
VIDEO = ["-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-preset", "slow", "-crf", "20",
         "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-movflags", "+faststart"]
AUDIO = ["-c:a", "aac", "-b:a", "160k", "-ar", str(SR)]


def run(command: list) -> subprocess.CompletedProcess:
    proc = subprocess.run(command, capture_output=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode(errors="replace")[-2000:])
        sys.exit(f"failed: {' '.join(str(c) for c in command[:6])} …")
    return proc


def probe(path: pathlib.Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-show_entries",
               "stream=codec_type,codec_name,profile,width,height,pix_fmt,r_frame_rate,sample_rate,channels:format=duration,size",
               "-of", "json", str(path)]).stdout
    return json.loads(out)


def level_db(samples: numpy.ndarray, t: float, span: float = 0.02) -> float:
    seg = samples[int(t * SR):int((t + span) * SR)]
    return float(20 * numpy.log10(numpy.sqrt(numpy.mean(seg ** 2)) + 1e-9))


def near_stop(samples: numpy.ndarray, source: pathlib.Path, a: float, b: float) -> dict:
    """The fall and return of the sound, the strokes inside the quiet, and the picture's change across it."""
    times = numpy.arange(a, b, 0.02)
    levels = numpy.array([level_db(samples, t) for t in times])
    before = float(numpy.median(levels[:5]))
    quiet = levels < before - 20
    first_quiet = times[numpy.argmax(quiet)]
    last_quiet = times[len(quiet) - 1 - numpy.argmax(quiet[::-1])]
    deepest = float(levels.min())
    back = times[numpy.argmax((times > last_quiet) & (levels > before - 6))]
    # strokes inside the quiet: peaks of the spectral flux of the dB spectrum (relative, so a faded stroke still counts)
    seg = samples[int(first_quiet * SR):int(last_quiet * SR)]
    spectrum = librosa.amplitude_to_db(numpy.abs(librosa.stft(seg, n_fft=1024, hop_length=256)) + 1e-6)
    freqs = librosa.fft_frequencies(sr=SR, n_fft=1024)
    band = (freqs > 300) & (freqs < 4000)
    flux = numpy.maximum(numpy.diff(spectrum[band], axis=1), 0).mean(axis=0)
    strokes = int(numpy.sum((flux[1:-1] > flux[:-2]) & (flux[1:-1] > flux[2:]) & (flux[1:-1] > 6.0)))
    # picture: mean absolute change between successive frames, grey, 80 by 60
    raw = run(["ffmpeg", "-v", "error", "-ss", f"{a}", "-t", f"{b - a}", "-i", str(source), "-vf", "scale=80:60,format=gray",
               "-f", "rawvideo", "-"]).stdout
    frames = numpy.frombuffer(raw, dtype=numpy.uint8).reshape(-1, 60, 80).astype(numpy.float32)
    change = numpy.abs(numpy.diff(frames, axis=0)).mean(axis=(1, 2))
    return {
        "level_before_dbfs": round(before, 1),
        "quiet_from_s": round(float(first_quiet), 2),
        "quiet_to_s": round(float(last_quiet), 2),
        "deepest_dbfs": round(deepest, 1),
        "fall_db_per_s": round(float((before - deepest) / max(0.02, times[numpy.argmin(levels)] - first_quiet + 0.4)), 1),
        "back_within_6_db_at_s": round(float(back), 2),
        "rise_from_quiet_to_full_s": round(float(back - last_quiet), 2),
        "strokes_inside_quiet": strokes,
        "picture_frame_change": {"median": round(float(numpy.median(change)), 1), "max": round(float(change.max()), 1)},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--media", default=os.environ.get("MELO_INTRO_MEDIA"),
                        help="the third-party media folder (default: $MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    if not args.media:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    folder = pathlib.Path(args.media).expanduser().resolve() / "other_tunings" / "timbila"
    source = folder / SOURCE_NAME
    if not source.is_file():
        sys.exit(f"missing {source.name} in other_tunings/timbila/ of the media folder; copy it as the docstring says")

    full_wav = folder / "timbila_full_mono.wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(full_wav)])
    samples, _ = librosa.load(str(full_wav), sr=SR, mono=True)
    head = samples[int(EXCERPT_START * SR):int((EXCERPT_START + PAGE_FADE_IN_SECONDS) * SR)]
    head_dbfs = float(20 * numpy.log10(numpy.max(numpy.abs(head)) + 1e-9))
    clean = head_dbfs < CLEAN_START_DBFS
    stops = [{"source_s": [a, b], **near_stop(samples, source, a, b)} for a, b in NEAR_STOPS]

    excerpt = folder / "timbila_excerpt.mp4"
    fade = round(FADE_OUT_START - EXCERPT_START, 3)
    afilter = f"afade=t=out:st={fade}:d={FADE_OUT_SECONDS}"
    if not clean:
        afilter = f"afade=t=in:st=0:d={PAGE_FADE_IN_SECONDS}," + afilter
    video = list(VIDEO)
    video[video.index("-vf") + 1] += f",fade=t=out:st={fade}:d={FADE_OUT_SECONDS}:color=black"
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{EXCERPT_START}", "-i", str(source), "-t", f"{EXCERPT_SECONDS}",
         *video, "-af", afilter, *AUDIO, str(excerpt)])

    analysis = folder / "timbila_excerpt_analysis.wav"
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{EXCERPT_START}", "-i", str(full_wav), "-t", f"{EXCERPT_SECONDS}",
         "-c:a", "pcm_s16le", str(analysis)])

    frames = folder / "frames"
    frames.mkdir(exist_ok=True)
    for old in frames.glob("excerpt_*.jpg"):
        old.unlink()
    for t in [*numpy.arange(0.0, EXCERPT_SECONDS, 5.0), EXCERPT_SECONDS - 0.05]:
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(excerpt), "-frames:v", "1", "-q:v", "3",
             str(frames / f"excerpt_{t:05.2f}s.jpg")])

    info = probe(excerpt)
    report = {
        "source": {"title": "Venancio Mbande - Chopi Timbila", "creator": "HiMLBLOZEN (Fragile Cultures)", "url": SOURCE_URL,
                   "file": SOURCE_NAME, "streams": probe(source)},
        "excerpt": {
            "file": excerpt.name,
            "source_start_s": EXCERPT_START,
            "source_end_s": round(EXCERPT_START + EXCERPT_SECONDS, 3),
            "fade_out": {"source_start_s": FADE_OUT_START, "excerpt_start_s": fade, "seconds": FADE_OUT_SECONDS,
                         "what": "picture to black and sound to silence, together"},
            "fade_in": None if clean else {"seconds": PAGE_FADE_IN_SECONDS, "what": "sound only"},
            "fade_in_needed": not clean,
            "first_0.4_s_peak_dbfs": round(head_dbfs, 1),
            "near_stops": stops,
            "duration_s": float(info["format"]["duration"]),
            "bytes": int(info["format"]["size"]),
            "streams": info["streams"],
        },
        "analysis_audio": {"file": analysis.name, "what": "the excerpt's sound without fades, mono 44.1 kHz, excerpt time base"},
        "full_audio": {"file": full_wav.name, "what": "the whole sound track, mono 44.1 kHz"},
        "frames": sorted(p.name for p in frames.glob("excerpt_*.jpg")),
    }
    (folder / "timbila_excerpt.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report["excerpt"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
