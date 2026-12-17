#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Describe Steven Sutipen's slendro Short: its sections, its lettering (with pixel boxes) and its background.

The video (YouTube Short, https://www.youtube.com/shorts/u3JdMYRyG-E) is third-party media and never enters this
repository; it is read from other_tunings/ in the third-party media folder named by --media or MELO_INTRO_MEDIA (see
edit_slendro_title.py for how it was downloaded). Every frame is decoded once. The script measures

1. each lettering item's box (absolute pixels, x0 y0 x1 y1 inclusive, in the 1080 by 1920 frame), from its white
   letter pixels in a frame where it is bright, grown by the outline; and when each item first appears and when it is
   bright or dimmed (its mean level over its box, per frame);
2. which of the ten pentagon corners carries the white dot in each frame, giving the note sequence the video shows
   for each tuning (upper pentagon: 0, 240, 480, 720 and 960 cents; lower pentagon: Ji, Ro, Lu, Må, Nem);
3. whether the background moves: the mean absolute luma change against frame 0 in two regions no overlay touches;
4. the lower pentagon's corner angles, which draw the traditional tuning's degrees as fractions of a turn.

Outputs, in other_tunings/ in the media folder: video_description.json, and in frames/ the full frames at the
times in FRAME_TIMES (JPEG) and text_boxes.png (one bright frame of each pentagon with the boxes drawn).

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 -I \
        Lessons/other_tunings/slendro_video/describe_slendro_video.py
"""
import argparse
import json
import math
import os
import pathlib
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

SOURCE_NAME = "slendro_5tet_vs_traditional_original.mp4"
W, H, FPS = 1080, 1920, 60
# Lettering: name, text as drawn, search window (x0, y0, x1, y1), a time when it is bright.
TEXT = [
    ("upper_title_line1", "Slendro / 5-TET", (300, 515, 780, 572), 20.0),
    ("upper_title_line2", "(Equal Temperament)", (290, 574, 790, 640), 20.0),
    ("label_0c", "0¢", (490, 270, 590, 335), 20.0),
    ("label_240c", "240¢", (752, 455, 860, 520), 20.0),
    ("label_480c", "480¢", (640, 760, 760, 825), 20.0),
    ("label_720c", "720¢", (320, 760, 440, 825), 20.0),
    ("label_960c", "960¢", (220, 455, 326, 520), 20.0),
    ("lower_title_line1", "Slendro", (380, 1280, 700, 1340), 40.0),
    ("lower_title_line2", "(Traditional Tuning)", (300, 1340, 780, 1405), 40.0),
    ("label_Ji", "Ji", (500, 1040, 590, 1095), 40.0),
    ("label_Ro", "Ro", (760, 1210, 840, 1270), 40.0),
    ("label_Lu", "Lu", (650, 1520, 760, 1585), 40.0),
    ("label_Ma", "Må", (340, 1530, 450, 1600), 40.0),
    ("label_Nem", "Nem", (230, 1240, 324, 1300), 40.0),
    ("song_banner_text", "Song: \"Ladrang Wilujeng\"", (100, 900, 980, 990), 40.0),
]
OUTLINE_PX = 4
CORNERS = {"0c": (540, 358), "240c": (762, 502), "480c": (676, 742), "720c": (400, 742), "960c": (338, 496),
           "Ji": (546, 1112), "Ro": (742, 1248), "Lu": (674, 1522), "Ma": (408, 1516), "Nem": (334, 1270)}
UPPER = ["0c", "240c", "480c", "720c", "960c"]
LOWER = ["Ji", "Ro", "Lu", "Ma", "Nem"]
STILL_REGIONS = {"sky_top_left": (0, 0, 200, 250), "foliage_bottom": (0, 1750, 1080, 1920)}
BANNER_BAND = (0, 880, 1080, 1010)
FRAME_TIMES = [0.5, 2.0, 3.5, 7.0, 9.0, 12.0, 14.2, 16.0, 30.0, 36.5, 40.0, 50.0, 58.5]


def run(command: list) -> bytes:
    proc = subprocess.run(command, capture_output=True)
    if proc.returncode != 0:
        sys.exit(f"command failed: {' '.join(map(str, command))}\n{proc.stderr.decode(errors='replace')}")
    return proc.stdout


def media_dir(arg):
    value = arg or os.environ.get("MELO_INTRO_MEDIA")
    if not value:
        sys.exit("Name the third-party media folder with --media or MELO_INTRO_MEDIA.")
    folder = pathlib.Path(value).expanduser().resolve() / "other_tunings"
    if not (folder / SOURCE_NAME).is_file():
        sys.exit(f"{SOURCE_NAME} is not in {folder}")
    return folder


def frame_rgb(src, t):
    raw = run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", "-f", "rawvideo",
               "-pix_fmt", "rgb24", "-"])
    return Image.frombytes("RGB", (W, H), raw)


def runs_of(labels, times):
    out = []
    for i, lab in enumerate(labels):
        if out and out[-1]["label"] == lab:
            out[-1]["last"] = i
        else:
            out.append({"label": lab, "first": i, "last": i})
    return [{"label": r["label"], "from_s": round(times[r["first"]], 3), "to_s": round(times[r["last"]] + 1 / FPS, 3)}
            for r in out]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--media", help="the third-party media folder (else MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    folder = media_dir(args.media)
    src = folder / SOURCE_NAME
    probe = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(src)]))
    report = {"source": SOURCE_NAME, "source_url": "https://www.youtube.com/shorts/u3JdMYRyG-E",
              "title": "Comparing Slendro in 5-TET and Slendro Traditional Tuning", "creator": "@StevenSutipen",
              "streams": [{k: s.get(k) for k in ("codec_name", "width", "height", "r_frame_rate", "nb_frames",
                                                  "duration", "sample_rate", "channels")} for s in probe["streams"]],
              "box_convention": "absolute pixels x0, y0, x1, y1 (inclusive) in the 1080 by 1920 frame"}

    # 1. Boxes from a bright frame of each item.
    boxes = {}
    cache = {}
    for name, text, (x0, y0, x1, y1), t in TEXT:
        if t not in cache:
            raw = run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", "-f", "rawvideo",
                       "-pix_fmt", "yuv420p", "-"])
            cache[t] = np.frombuffer(raw, np.uint8)[:W * H].reshape(H, W)
        win = cache[t][y0:y1, x0:x1]
        white = win > 200
        if name == "song_banner_text":
            white = win > 180
        lab, n = ndi.label(white)
        sizes = ndi.sum(white, lab, range(1, n + 1))
        # Pentagon edges cross the windows from top to bottom; a letter never fills 85% of a window's height.
        tall = [sl[0].stop - sl[0].start >= 0.85 * (y1 - y0) for sl in ndi.find_objects(lab)]
        keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= 6 and not tall[i]])
        ys, xs = np.nonzero(keep)
        if not len(ys):
            sys.exit(f"no lettering found for {name}")
        boxes[name] = [int(x0 + xs.min() - OUTLINE_PX), int(y0 + ys.min() - OUTLINE_PX),
                       int(x0 + xs.max() + OUTLINE_PX), int(y0 + ys.max() + OUTLINE_PX)]

    # 2-3. One pass over every frame.
    yy, xx = np.mgrid[-12:13, -12:13]
    disk = (yy ** 2 + xx ** 2) <= 81
    level = {name: [] for name in boxes}
    corner = {k: [] for k in CORNERS}
    still = {k: [] for k in STILL_REGIONS}
    banner = []
    first = None
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                           stdout=subprocess.PIPE)
    fs = W * H * 3 // 2
    while True:
        buf = dec.stdout.read(fs)
        if len(buf) < fs:
            break
        y = np.frombuffer(buf, np.uint8)[:W * H].reshape(H, W)
        if first is None:
            first = y.astype(np.int16)
        for name, (x0, y0, x1, y1) in boxes.items():
            level[name].append(float(np.percentile(y[y0:y1 + 1, x0:x1 + 1], 98)))
        for k, (cx, cy) in CORNERS.items():
            corner[k].append(float(y[cy - 12:cy + 13, cx - 12:cx + 13][disk].mean()))
        for k, (x0, y0, x1, y1) in STILL_REGIONS.items():
            still[k].append(float(np.abs(y[y0:y1, x0:x1].astype(np.int16) - first[y0:y1, x0:x1]).mean()))
        bx0, by0, bx1, by1 = BANNER_BAND
        banner.append(float(y[by0:by1, bx0:bx1].mean()))
    dec.wait()
    n = len(banner)
    times = np.arange(n) / FPS
    report["frames"] = n

    text_out = []
    for name, text, _, _ in TEXT:
        v = np.array(level[name])
        hi = np.percentile(v, 99)
        lo = np.percentile(v, 1)
        rel = (v - lo) / max(hi - lo, 1)
        bright = rel > 0.75
        shown = np.cumsum(bright) > 0
        # Before it is first bright an item is "not yet shown" or "appearing"; afterwards anything less is "dimmed".
        state = np.where(bright, "bright",
                         np.where(shown, "dimmed", np.where(rel > 0.25, "appearing", "not yet shown")))
        spans = [r for r in runs_of(list(state), times) if r["to_s"] - r["from_s"] >= 0.1]
        text_out.append({"item": name, "text": text, "box": boxes[name], "level_bright": round(hi, 1),
                         "level_low": round(lo, 1), "spans": spans})
    report["lettering"] = text_out
    b = np.array(banner)
    on = b < b[0] - 0.5 * (b[0] - b.min())
    report["song_banner_band"] = {"box": list(BANNER_BAND), "darkened_from_s": round(float(times[np.argmax(on)]), 3),
                                  "note": "a translucent dark band behind the song title"}

    def dot_runs(keys):
        z = []
        for k in keys:
            v = np.array(corner[k])
            lo, hi = np.percentile(v, 5), np.percentile(v, 99.5)
            z.append((v - lo) / max(hi - lo, 1))
        z = np.array(z)
        which = np.where(z.max(0) > 0.5, z.argmax(0), -1)
        lab = [keys[w] if w >= 0 else "-" for w in which]
        return [r for r in runs_of(lab, times) if r["label"] != "-" and r["to_s"] - r["from_s"] >= 0.2]

    report["dots_note"] = ("a corner counts as holding the dot when its mean level is past half-way from its usual "
                           "level to its brightest; runs shorter than 0.2 s (the dot travelling along an edge while a "
                           "pentagon is drawn) are left out")
    report["dots_upper_pentagon"] = dot_runs(UPPER)
    report["dots_lower_pentagon"] = dot_runs(LOWER)
    report["background_motion"] = {k: {"max_mean_abs_change": round(max(v), 2),
                                       "median_mean_abs_change": round(float(np.median(v)), 2)}
                                   for k, v in still.items()}

    # 4. Lower pentagon corner angles: circle through the five corners (least squares), angle clockwise from Ji.
    pts = np.array([CORNERS[k] for k in LOWER], float)
    a = np.c_[2 * pts, np.ones(5)]
    sol, *_ = np.linalg.lstsq(a, (pts ** 2).sum(1), rcond=None)
    cx, cy = sol[0], sol[1]
    ang = [(math.degrees(math.atan2(px - cx, cy - py)) % 360) for px, py in pts]
    report["lower_pentagon_corner_angles"] = {
        "centre": [round(cx, 1), round(cy, 1)],
        "degrees_clockwise_from_Ji": {k: round(g, 1) for k, g in zip(LOWER, ang)},
        "as_cents_of_a_1200_turn": {k: round(g / 360 * 1200, 0) for k, g in zip(LOWER, ang)},
        "note": ("corner positions are where the dot shows brightest, read to about 2 px, so each angle is good to "
                 "about one degree (about 3 cents of a 1200-cent turn); the drawing is a diagram, not a measurement")}

    # Frames and the annotated sheet.
    fdir = folder / "frames"
    fdir.mkdir(exist_ok=True)
    for t in FRAME_TIMES:
        frame_rgb(src, t).save(fdir / f"frame_{t:05.2f}s.jpg", quality=92)
    sheet = Image.new("RGB", (2 * W, H))
    for j, t in enumerate((20.0, 40.0)):
        im = frame_rgb(src, t)
        d = ImageDraw.Draw(im)
        for item in text_out:
            x0, y0, x1, y1 = item["box"]
            d.rectangle([x0, y0, x1, y1], outline=(255, 0, 0), width=2)
        d.text((10, 10), f"t = {t:.1f} s; red: lettering boxes", fill=(255, 255, 0))
        sheet.paste(im, (j * W, 0))
    sheet.save(fdir / "text_boxes.png")
    report["frames_written"] = sorted(p.name for p in fdir.iterdir())
    (folder / "video_description.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
