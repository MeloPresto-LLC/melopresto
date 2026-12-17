#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Cut the part of Martin Neil's video "Roneat Ek" that Other_Tunings.html plays at its 7-edo step.

The video (YouTube, https://www.youtube.com/watch?v=jm_agjAY0Ro, 132.6 s) shows one player on the roneat ek, the Khmer
xylophone. It is third-party media, so it never enters this repository: it lives in other_tunings/roneat/ in the
third-party media folder, which this script is told about by --media or by the environment variable MELO_INTRO_MEDIA.
The full copy was downloaded once, with Jim's authorisation, by

    yt-dlp -f "299+140" --merge-output-format mp4 --write-info-json \
        -o "<media>/other_tunings/roneat/roneat_ek_full.%(ext)s" "https://www.youtube.com/watch?v=jm_agjAY0Ro"

(format 299 is the best H.264 picture, 1906 by 1080 at 59.94 frames a second; format 140 is AAC stereo at 44.1 kHz).

This script only reads that copy. It

1. extracts the whole sound track as mono 44.1 kHz PCM (roneat_ek_full_mono.wav), and measures where the music
   restarts after the digital silence that runs under the title card, to decide whether the excerpt needs a fade-in;
2. writes the excerpt, from 0:15.00 for EXCERPT_SECONDS, with picture and sound fading out together, to black and to
   silence, over the last FADE_OUT_SECONDS (from 0:50.00): roneat_excerpt.mp4, H.264 High, yuv420p, AAC, +faststart.
   The source picture is a 4:3 picture pillarboxed in a 16:9 frame; the black side bars are cropped away (CROP) and the
   picture scaled to 976 by 720, which keeps everything the source holds (it was itself scaled up from standard
   definition) at a fraction of the size;
3. writes the excerpt's sound without fades, mono 44.1 kHz, on the excerpt's own time base, for the transcription
   (roneat_excerpt_analysis.wav), and one picture every five seconds of the excerpt (frames/excerpt_SS.SSs.jpg);
4. writes roneat_excerpt.json: the span, the fades, the measurements, and the probed streams of the excerpt.

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 -I \
        Lessons/other_tunings/roneat_video/prepare_roneat_video.py
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys

import numpy

SOURCE_NAME = "roneat_ek_full.mp4"
SOURCE_URL = "https://www.youtube.com/watch?v=jm_agjAY0Ro"
EXCERPT_START = 15.0          # 0:15, Jim's start
FADE_OUT_START = 50.0         # 0:50, Jim's start of the fade-out
FADE_OUT_SECONDS = 2.5        # our choice, inside Jim's "about 2 to 3 s"
EXCERPT_SECONDS = FADE_OUT_START + FADE_OUT_SECONDS - EXCERPT_START
PAGE_FADE_IN_SECONDS = 0.4    # the fade-in the page needs unless the music starts cleanly
SILENCE_LEVEL = 1e-4          # a sample below this (−80 dBFS) counts as silence
CROP = "crop=1464:1080:220:0"  # the 4:3 picture inside the pillarboxed 16:9 frame (ffmpeg cropdetect: 1466:1080:220:0)
SIZE = (976, 720)
SR = 44100
VIDEO = ["-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-preset", "slow", "-crf", "22",
         "-movflags", "+faststart"]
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


def read_wav_mono(path: pathlib.Path) -> numpy.ndarray:
    raw = run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]).stdout
    return numpy.frombuffer(raw, dtype=numpy.float32)


def music_start(samples: numpy.ndarray, after: float) -> dict:
    """Where the sound restarts after the silence under the title card, and how loud the excerpt's first moments are."""
    i0 = int(after * SR)
    loud = numpy.nonzero(numpy.abs(samples[i0:]) > SILENCE_LEVEL)[0]
    first = after + loud[0] / SR
    head = samples[i0:i0 + int(PAGE_FADE_IN_SECONDS * SR)]
    peak = float(numpy.max(numpy.abs(head))) if head.size else 0.0
    # the silence that the excerpt starts in: the last loud sample before it
    before = numpy.nonzero(numpy.abs(samples[:i0]) > SILENCE_LEVEL)[0]
    return {
        "silence_from_s": round(before[-1] / SR, 3) if before.size else 0.0,
        "music_starts_at_source_s": round(first, 3),
        "music_starts_in_excerpt_s": round(first - after, 3),
        "peak_in_first_0.4_s_dbfs": None if peak == 0 else round(20 * numpy.log10(peak), 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--media", default=os.environ.get("MELO_INTRO_MEDIA"),
                        help="the third-party media folder (default: $MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    if not args.media:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    folder = pathlib.Path(args.media).expanduser().resolve() / "other_tunings" / "roneat"
    source = folder / SOURCE_NAME
    if not source.is_file():
        sys.exit(f"missing {source.name} in other_tunings/roneat/ of the media folder; download it as the docstring says")

    full_wav = folder / "roneat_ek_full_mono.wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(full_wav)])
    samples = read_wav_mono(full_wav)
    start = music_start(samples, EXCERPT_START)
    clean = start["peak_in_first_0.4_s_dbfs"] is None and start["music_starts_in_excerpt_s"] >= PAGE_FADE_IN_SECONDS

    excerpt = folder / "roneat_excerpt.mp4"
    fade = FADE_OUT_START - EXCERPT_START
    afilter = f"afade=t=out:st={fade}:d={FADE_OUT_SECONDS}"
    if not clean:
        afilter = f"afade=t=in:st=0:d={PAGE_FADE_IN_SECONDS}," + afilter
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{EXCERPT_START}", "-i", str(source), "-t", f"{EXCERPT_SECONDS}",
         "-vf", f"{CROP},scale={SIZE[0]}:{SIZE[1]}:flags=lanczos,setsar=1,fade=t=out:st={fade}:d={FADE_OUT_SECONDS}:color=black",
         "-af", afilter, *VIDEO, *AUDIO, str(excerpt)])

    analysis = folder / "roneat_excerpt_analysis.wav"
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
        "source": {"title": "Roneat Ek", "creator": "Martin Neil", "url": SOURCE_URL, "file": SOURCE_NAME,
                   "streams": probe(source)},
        "excerpt": {
            "file": excerpt.name,
            "source_start_s": EXCERPT_START,
            "source_end_s": EXCERPT_START + EXCERPT_SECONDS,
            "fade_out": {"source_start_s": FADE_OUT_START, "excerpt_start_s": fade, "seconds": FADE_OUT_SECONDS,
                         "what": "picture to black and sound to silence, together"},
            "fade_in": None if clean else {"seconds": PAGE_FADE_IN_SECONDS, "what": "sound only"},
            "fade_in_needed": not clean,
            "music_start": start,
            "picture": f"{CROP} of the 1906 by 1080 frame (the 4:3 picture without its black side bars), scaled to {SIZE[0]} by {SIZE[1]}",
            "duration_s": float(info["format"]["duration"]),
            "bytes": int(info["format"]["size"]),
            "streams": info["streams"],
        },
        "analysis_audio": {"file": analysis.name, "what": "the excerpt's sound without fades, mono 44.1 kHz, excerpt time base"},
        "full_audio": {"file": full_wav.name, "what": "the whole sound track, mono 44.1 kHz"},
        "frames": sorted(p.name for p in frames.glob("excerpt_*.jpg")),
    }
    (folder / "roneat_excerpt.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report["excerpt"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
