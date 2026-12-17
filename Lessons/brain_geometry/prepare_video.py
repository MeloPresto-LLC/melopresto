#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Choose and convert the part of Janata's tonal-map video that Brain_Geometry.html plays at [why.ipanema].

The source is the tonal-map visualization of "The Girl from Ipanema" from Janata's group (key names over a moving
colour field; QuickTime, H.264 Main 435 by 343 at 15 frames a second, AAC mono 32 kHz). This script

1. measures how much the map moves: every frame is decoded grey and small (109 by 86), and the change from one frame
   to the next is the mean absolute difference of its pixels (0 to 255);
2. chooses the CHUNK_SECONDS-long span, starting on a whole second, whose mean change is largest;
3. writes that span as a small modern MP4 (H.264 High, yuv420p, even dimensions, +faststart, AAC), with a short fade of
   the sound at each end, for the builder to embed: ipanema_chunk.mp4 and ipanema_chunk.json (the span and the
   measurements) in the brain_geometry/ folder of the third-party media folder (--media or MELO_INTRO_MEDIA);
4. writes the whole video, converted and compressed the same way, to the preview directory named on the command line.

The source file is only read.

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 Lessons/brain_geometry/prepare_video.py <source .mov> <preview directory>
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys

import numpy

HERE = pathlib.Path(__file__).resolve().parent
# Third-party media never enters this repository. Its folder, outside the repository, holds brain_geometry/ and
# instruments/; the builders are told where it is by --media or by the environment variable MELO_INTRO_MEDIA.
CHUNK_SECONDS = 60
SMALL = (109, 86)
FPS = 15
# Encoding: the picture is a smooth colour field with a few letters; CRF 30 keeps the letters sharp at this size.
VIDEO = ["-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-preset", "veryslow", "-crf", "30",
         "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-r", str(FPS), "-movflags", "+faststart"]
AUDIO = ["-c:a", "aac", "-b:a", "40k", "-ac", "1", "-ar", "32000"]


def run(command: list) -> subprocess.CompletedProcess:
    proc = subprocess.run(command, capture_output=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode(errors="replace")[-2000:])
        sys.exit(f"failed: {' '.join(command[:6])} …")
    return proc


def motion(source: pathlib.Path) -> numpy.ndarray:
    raw = run(["ffmpeg", "-v", "error", "-i", str(source), "-vf", f"scale={SMALL[0]}:{SMALL[1]},format=gray", "-r", str(FPS), "-f", "rawvideo", "-"]).stdout
    frames = numpy.frombuffer(raw, dtype=numpy.uint8).reshape(-1, SMALL[1], SMALL[0]).astype(numpy.float32)
    return numpy.abs(numpy.diff(frames, axis=0)).mean(axis=(1, 2))


def probe(path: pathlib.Path) -> dict:
    out = run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,profile,width,height,pix_fmt,sample_rate,channels:format=duration,size", "-of", "json", str(path)]).stdout
    return json.loads(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=pathlib.Path)
    parser.add_argument("previews", type=pathlib.Path)
    parser.add_argument("--media", type=pathlib.Path, default=os.environ.get("MELO_INTRO_MEDIA"), help="the third-party media folder, outside this repository (default: $MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    change = motion(args.source)
    seconds = len(change) / FPS
    per_second = [float(change[int(s * FPS):int((s + 1) * FPS)].mean()) for s in range(int(seconds))]
    windows = [(float(numpy.mean(per_second[s:s + CHUNK_SECONDS])), s) for s in range(0, int(seconds) - CHUNK_SECONDS + 1)]
    best, start = max(windows)
    overall = float(numpy.mean(per_second))
    lowest = min(windows)
    if args.media is None:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    MEDIA = pathlib.Path(args.media) / "brain_geometry"
    MEDIA.mkdir(parents=True, exist_ok=True)
    chunk = MEDIA / "ipanema_chunk.mp4"
    fade = f"afade=t=in:st=0:d=0.4,afade=t=out:st={CHUNK_SECONDS - 0.6}:d=0.6"
    run(["ffmpeg", "-y", "-v", "error", "-ss", str(start), "-t", str(CHUNK_SECONDS), "-i", str(args.source), *VIDEO, *AUDIO, "-af", fade, str(chunk)])
    args.previews.mkdir(parents=True, exist_ok=True)
    whole = args.previews / "girl_from_ipanema_lbl.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(args.source), *VIDEO, *AUDIO, str(whole)])
    facts = {"source": args.source.name, "source_bytes": args.source.stat().st_size, "start_seconds": start, "seconds": CHUNK_SECONDS,
             "mean_change": round(best, 3), "mean_change_whole": round(overall, 3), "mean_change_quietest_span": round(lowest[0], 3), "quietest_span_start": lowest[1],
             "per_second_change": [round(v, 3) for v in per_second], "chunk_bytes": chunk.stat().st_size, "whole_bytes": whole.stat().st_size,
             "chunk_probe": probe(chunk), "whole_file": str(whole)}
    (MEDIA / "ipanema_chunk.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
    print(f"motion: {seconds:.1f} s measured; the {CHUNK_SECONDS}-second span from {start // 60}:{start % 60:02d} changes most "
          f"(mean {best:.2f} grey levels a frame, against {overall:.2f} over the whole video and {lowest[0]:.2f} in its stillest span, from {lowest[1] // 60}:{lowest[1] % 60:02d})")
    print(f"chunk: {chunk.name}, {chunk.stat().st_size / 1e6:.2f} MB; whole video: {whole}, {whole.stat().st_size / 1e6:.2f} MB (source {args.source.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
