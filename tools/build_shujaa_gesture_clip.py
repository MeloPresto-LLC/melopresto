#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Render/verify the bundled silent demonstration using its actual phone capture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sdk/apps/jammer-shujaa/tutorials"
RESOURCES = ROOT / "sdk/apps/jammer-shujaa/desktop/src/desktopMain/resources"
TARGET = RESOURCES / "tutorials/key-change-gesture.mp4"
CONFIG = SOURCE / "key-change.json"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify(config):
    assert sha(SOURCE / "key-change-source.mp4") == config["source_sha256"], "Source recording changed"
    assert sha(TARGET) == config["rendered_sha256"], "Rendered video changed"
    probe_tool = os.environ.get("FFPROBE_BIN", "ffprobe")
    probe = json.loads(subprocess.check_output([probe_tool, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(TARGET)]))
    assert len(probe["streams"]) == 1, "The tutorial must contain only silent video"
    video = probe["streams"][0]
    assert (video["codec_type"], video["codec_name"], video["width"], video["height"], video["avg_frame_rate"]) == ("video", "h264", 1280, 960, "30/1")
    assert abs(float(probe["format"]["duration"]) - config["duration_seconds"]) < 1 / 30
    assert int(video["nb_frames"]) == config["duration_seconds"] * 30
    print("PASS: original capture hash, bundled video hash, 1280×960, 600 frames at 30 fps, 20 seconds, no audio or metadata tracks")

def build(config):
    assert sha(SOURCE / "key-change-source.mp4") == config["source_sha256"], "Source recording changed"
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = os.environ.get("FFMPEG_BIN", "ffmpeg")
    capabilities = subprocess.check_output([ffmpeg, "-hide_banner", "-filters"], stderr=subprocess.DEVNULL).decode()
    if " drawtext " not in capabilities:
        raise RuntimeError("Caption rendering requires FFmpeg with drawtext. Set FFMPEG_BIN to a full build (for example Homebrew ffmpeg-full).")
    with tempfile.TemporaryDirectory(prefix="shujaa-gesture-") as scratch:
        folder = Path(scratch)
        filters = ["fps=30", "tpad=stop_mode=clone:stop_duration=5", "trim=duration=20", "crop=720:1140:0:0", "scale=600:950", "pad=1280:960:0:5:color=0x101C21"]
        font = "sdk/apps/jammer-shujaa/desktop/src/desktopMain/resources/fonts/NotoSans.ttf"
        def caption(text, y, size, color, enable="1"):
            path = folder / f"caption-{len(filters)}.txt"
            path.write_text(text)
            filters.append(f"drawtext=fontfile='{font}':textfile='{path}':fontcolor={color}:fontsize={size}:x=630:y={y}:line_spacing=16:enable='{enable}'")
        caption("JAMMER SHUJAA", 65, 26, "0xB7D779")
        caption("Key and mode changes", 115, 42, "0xECE7D9")
        for step in config["steps"]:
            enabled = f"gte(t,{step['start']})*lt(t,{step['end']})"
            caption(step["title"], 285, 36, "0xB7D779", enabled)
            caption(step["body"], 370, 32, "0xECE7D9", enabled)
        caption("Practice the movement,\nthen follow your song's timing.", 790, 26, "0xC3CAC7")
        output = folder / "rendered.mp4"
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "warning", "-i", str(SOURCE / "key-change-source.mp4"), "-map", "0:v:0", "-an", "-map_metadata", "-1", "-vf", ",".join(filters), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-threads", "2", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)], cwd=ROOT, check=True)
        TARGET.write_bytes(output.read_bytes())
    config["rendered_sha256"] = sha(TARGET)
    CONFIG.write_text(json.dumps(config, indent=2) + "\n")
    (TARGET.parent / "key-change-gesture.json").write_text(json.dumps({"version": 1, "sha256": config["rendered_sha256"], "duration_seconds": 20, "width": 1280, "height": 960, "frames_per_second": 30, "audio": False}, indent=2) + "\n")
    for name in ["key-change-gesture.mp4", "key-change-gesture.json"]:
        (TARGET.parent / (name + ".license")).write_text("SPDX-FileCopyrightText: 2026 Jim Plamondon\nSPDX-License-Identifier: Apache-2.0\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    config = json.loads(CONFIG.read_text())
    if not args.check:
        build(config)
    verify(config)
