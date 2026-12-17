#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Make a copy of Steven Sutipen's slendro Short in which the title "Slendro / 5-TET" reads "Slendro / 5-edo".

The video (YouTube Short, https://www.youtube.com/shorts/u3JdMYRyG-E, 60.2 s, 1080 by 1920 at 60 frames a second,
H.264 and AAC) is third-party media, so it never enters this repository. It lives in other_tunings/ in the third-party
media folder, which this script is told about by --media or by the environment variable MELO_INTRO_MEDIA. It was
downloaded once, with Jim's authorisation, by

    yt-dlp -f "bv*[vcodec^=avc1]+ba[acodec^=mp4a]" -S "res,fps" --merge-output-format mp4 \
        -o "<media>/other_tunings/slendro_5tet_vs_traditional_original.%(ext)s" \
        "https://www.youtube.com/shorts/u3JdMYRyG-E"

(format 299, the best H.264 picture, plus format 140, AAC stereo at 44.1 kHz). This script only reads that copy.

What the title looks like, measured from the video. The background is one still photograph. Over it, the title is
white letters with a black outline about four pixels wide, inside a translucent white pentagon. The title region
passes through three steady states: bright letters on the bare photograph (0.08 to 3.0 s, before the pentagon's fill
fades in), bright letters on the filled pentagon, and dimmed letters on the dimmed pentagon (7.5 to 15.0 s and
36.6 to 57.6 s, while the traditional tuning is active). The dimmed letters let the photograph show through, so no
frame shows the photograph under the letters cleanly.

How the edit is made.

1. The average picture of each steady state is taken over the title region (STATE_FRAMES).
2. The pixels the letters touch are found from how each pixel responds to the pentagon's fill: a background pixel
   brightens by the fill's measured opacity, a letter pixel does not.
3. The background under the letters is rebuilt, for each state and each colour plane, by Poisson inpainting from the
   clean pixels around them. The guide for the inpainting is the edge of the mountain, located under the letters by
   recovering the photograph from the dimmed state and smoothing it; the levels come only from the clean pixels.
4. The new letters "edo" are copied from the same title's own "Slendro" (its e, d and o), so the font, size, weight,
   colours and outline are the original's. Each copied pixel keeps its own letter part and takes the rebuilt background
   of its new place through its own transparency (measured in the bright states, modelled for the dimmed state).
   "Slendro / 5-" is not touched. The spacing between letters follows the gaps measured in the title (SPACING).
5. Every frame is then edited by the difference between the new and the old state pictures, weighted by how far that
   frame is into each state (fitted per frame, separately for the letters' white, their outline and the background),
   inside the box PATCH only. Pixels outside PATCH are the decoder's own output, re-encoded once.
6. The sound is copied without re-encoding.

Outputs, all in other_tunings/ in the media folder:
    slendro_5edo_vs_traditional.mp4   the edited copy (H.264 High, yuv420p, 60 frames a second; AAC copied)
    edit_crops/                       enlarged before-and-after crops of the title at several times, and their list
    edit_report.json                  the measurements, the fitted values and the checks

Usage:
    MELO_INTRO_MEDIA=<third-party media folder> python3 -I \
        Lessons/other_tunings/slendro_video/edit_slendro_title.py
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys

import numpy as np
import scipy.sparse as sp
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.sparse.linalg import spsolve

SOURCE_NAME = "slendro_5tet_vs_traditional_original.mp4"
OUTPUT_NAME = "slendro_5edo_vs_traditional.mp4"
FRAME_W, FRAME_H, FPS = 1080, 1920, 60
# Analysis region (absolute pixels; even, so the chroma planes crop exactly).
AX0, AY0, AW, AH = 240, 480, 560, 240
# The only box whose pixels may change (absolute pixels; even).
PATCH = (604, 500, 724, 592)  # x0, y0, x1, y1
# The letters carry a faint glow; the background is rebuilt this far (pixels) beyond the outline-detected mask.
GLOW_PX = 12
TRUST_NEAR, TRUST_FAR = 5.5, 10.0
# In a frame that is changing state, each pixel's own progress is measured (smoothed over PROGRESS_SIGMA px and pulled
# towards the frame's overall progress with the weight of a PROGRESS_PRIOR squared-level difference); a frame within
# SNAP of a steady state is treated as that state.
PROGRESS_SIGMA = 1.5
PROGRESS_COARSE = 6.0
PROGRESS_MIN_STEP = 10.0
PROGRESS_PRIOR = 25.0
SNAP = 0.01
RESIDUAL_SIGMA = 3.0
# The title's first line lies between these rows (absolute pixels).
LINE1_Y = (520, 570)
LINE1_NAMES = list("Slendro") + ["/", "5", "-", "T", "E", "T"]
# Gaps, in pixels, between the white fills of the new letters: hyphen-e, e-d, d-o. Measured gaps in the title:
# straight-to-round 4 (n-d, m-e, n-e), round-to-round 3 (p-e), hyphen-T 4 with T's crossbar at its edge, so
# hyphen-round about 6 (5-hyphen is 6).
SPACING = {"e": 6, "d": 3, "o": 4}
CROP_TIMES = [1.0, 3.2, 5.0, 7.25, 7.3, 10.0, 15.05, 15.1, 20.0, 36.4, 45.0, 57.7, 59.0]
CROP_BOX = (360, 500, 760, 640)
CROP_SCALE = 3
# A tighter box round the changed word, enlarged more and with its contrast raised, so any patching would show.
ZOOM_BOX = (590, 500, 740, 600)  # inside CROP_BOX
ZOOM_SCALE = 6
ZOOM_CONTRAST = 3.0
COLOUR = ["-color_range", "tv", "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709"]
VIDEO = ["-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-preset", "slow", "-crf", "14", *COLOUR,
         "-movflags", "+faststart"]


def run(command: list) -> bytes:
    proc = subprocess.run(command, capture_output=True)
    if proc.returncode != 0:
        sys.exit(f"command failed: {' '.join(map(str, command))}\n{proc.stderr.decode(errors='replace')}")
    return proc.stdout


def media_dir(arg: str | None) -> pathlib.Path:
    value = arg or os.environ.get("MELO_INTRO_MEDIA")
    if not value:
        sys.exit("Name the third-party media folder with --media or MELO_INTRO_MEDIA.")
    folder = pathlib.Path(value).expanduser().resolve() / "other_tunings"
    if not (folder / SOURCE_NAME).is_file():
        sys.exit(f"{SOURCE_NAME} is not in {folder}")
    return folder


def decode_region(src: pathlib.Path):
    """All frames of the analysis region, as Y (n, AH, AW) and U, V (n, AH/2, AW/2) uint8 arrays."""
    raw = run(["ffmpeg", "-v", "error", "-i", str(src), "-vf", f"crop={AW}:{AH}:{AX0}:{AY0}",
               "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"])
    fs = AW * AH * 3 // 2
    a = np.frombuffer(raw, np.uint8).reshape(-1, fs)
    n = a.shape[0]
    y = a[:, :AW * AH].reshape(n, AH, AW)
    u = a[:, AW * AH:AW * AH * 5 // 4].reshape(n, AH // 2, AW // 2)
    v = a[:, AW * AH * 5 // 4:].reshape(n, AH // 2, AW // 2)
    return y, u, v


def rel(x0, y0, x1, y1):
    """An absolute box as slices of the analysis region."""
    return slice(y0 - AY0, y1 - AY0), slice(x0 - AX0, x1 - AX0)


def find_states(y):
    """Label each frame 0 (bright, no fill), 1 (bright, filled), 2 (dim, filled) or -1 (changing)."""
    n = y.shape[0]
    first = y[0].astype(float)
    tet = rel(626, 528, 701, 562)
    white = first[tet] > 240
    text = np.array([f[tet][white].mean() for f in y.astype(np.float32)])
    sky = rel(630, 500, 700, 512)
    fill = y[(slice(None),) + sky].reshape(n, -1).mean(1).astype(float)
    bright = text > 200
    # The fill is measured in bright frames only; the dimmed pentagon is always filled.
    filled = fill - fill[0] > 0.5 * (fill[bright].max() - fill[0])
    raw = np.where(bright & ~filled, 0, np.where(bright & filled, 1, 2))
    state = raw.copy()
    change = np.nonzero(np.diff(raw) != 0)[0]
    # A frame is steady when no state change is within MARGIN frames and its features sit at the state's median.
    margin = 12
    for c in change:
        state[max(0, c - margin + 1):c + margin + 1] = -1
    state[:3] = -1
    for k in range(3):
        sel = state == k
        for feat in (text, fill):
            med = np.median(feat[sel])
            state[sel & (np.abs(feat - med) > 2.5)] = -1
    spans = []
    for k in (0, 1, 2):
        idx = np.nonzero(state == k)[0]
        cuts = np.nonzero(np.diff(idx) > 1)[0]
        starts = np.r_[idx[0], idx[cuts + 1]]
        ends = np.r_[idx[cuts], idx[-1]]
        spans += [(int(k), int(s), int(e)) for s, e in zip(starts, ends)]
    return state, sorted(spans, key=lambda s: s[1]), text, fill


def poisson(target, guide, mask, barrier=None):
    """Replace target inside mask by the solution of Laplace(B) = Laplace(guide), B = target on mask's border.

    Neighbours inside `barrier` are ignored (no flux across it), so a bright line beyond it cannot leak in."""
    h, w = target.shape
    idx = -np.ones((h, w), np.int64)
    ys, xs = np.nonzero(mask)
    n = len(ys)
    idx[ys, xs] = np.arange(n)
    rows, cols, vals = [], [], []
    b = np.zeros(n)
    diag = np.zeros(n)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        yy, xx = ys + dy, xs + dx
        ok = (yy >= 0) & (yy < h) & (xx >= 0) & (xx < w)
        if barrier is not None:
            ok[ok] &= ~barrier[yy[ok], xx[ok]]
        k = np.nonzero(ok)[0]
        yk, xk = yy[ok], xx[ok]
        diag[k] += 1
        b[k] += guide[ys[k], xs[k]] - guide[yk, xk]
        inside = mask[yk, xk]
        rows.append(k[inside])
        cols.append(idx[yk[inside], xk[inside]])
        vals.append(-np.ones(int(inside.sum())))
        b[k[~inside]] += target[yk[~inside], xk[~inside]]
    rows = np.concatenate(rows + [np.arange(n)])
    cols = np.concatenate(cols + [np.arange(n)])
    vals = np.concatenate(vals + [diag])
    a = sp.csr_matrix((vals, (rows, cols)), shape=(n, n))
    out = target.copy()
    out[ys, xs] = spsolve(a, b)
    return out


def subpixel_distance(cover, scale=4):
    """Distance (pixels) from each pixel's sub-samples to the nearest covered sub-sample, and the nearest label."""
    up = ndi.zoom(cover, scale, order=1)
    inside = up >= 0.5
    dist, (iy, ix) = ndi.distance_transform_edt(~inside, return_indices=True)
    return dist / scale, iy // scale, ix // scale


def stroke_profile(dist_sub, radius, soft, scale=4):
    """Outline coverage of each pixel: the mean over its sub-samples of a linear ramp ending at `radius`."""
    a = np.clip((radius - dist_sub) / soft + 0.5, 0, 1)
    h, w = a.shape[0] // scale, a.shape[1] // scale
    return a.reshape(h, scale, w, scale).mean(axis=(1, 3))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--media", help="the third-party media folder (else MELO_INTRO_MEDIA)")
    parser.add_argument("--debug", help="a folder for diagnostic pictures of the state pictures and their changes")
    parser.add_argument("--states-only", action="store_true", help="stop after the state pictures (with --debug)")
    args = parser.parse_args()
    folder = media_dir(args.media)
    src = folder / SOURCE_NAME
    report = {"source": SOURCE_NAME, "source_url": "https://www.youtube.com/shorts/u3JdMYRyG-E"}

    # 1. Region frames and steady states.
    y8, u8, v8 = decode_region(src)
    n = y8.shape[0]
    state, spans, text_level, fill_level = find_states(y8)
    report["frames"] = n
    report["steady_spans"] = [{"state": ["bright, no fill", "bright, filled", "dim, filled"][k],
                               "first_frame": s, "last_frame": e,
                               "from_s": round(s / FPS, 3), "to_s": round((e + 1) / FPS, 3)} for k, s, e in spans]
    M = {}
    for name, arr in (("Y", y8), ("U", u8), ("V", v8)):
        M[name] = [arr[state == k].astype(np.float64).mean(0) for k in range(3)]
    Y0, Y1, Y2 = M["Y"]

    # 2. Pixels the letters touch.
    d1 = Y1 - Y0
    d2 = Y2 - Y0
    bg_guess = (Y0 > 40) & (Y0 < 200) & (d1 > 8)
    # The fill as white (the letters' white level) at a fixed opacity: d1 = opacity * (white - Y0).
    fill_white = float(np.percentile(Y0[(Y0 > 200)], 50))
    fill_op = float(np.median(d1[bg_guess] / (fill_white - Y0[bg_guess])))
    expect = fill_op * (fill_white - Y0)
    ratio = np.median(d2[bg_guess] / d1[bg_guess])
    clean = (np.abs(d1 - expect) < 6) & (np.abs(d2 - ratio * expect) < 5) & (Y0 > 40) & (Y0 < 200)
    letters = ndi.binary_opening(~clean, iterations=1) | (Y0 < 40) | (Y0 > 200)
    letters = ndi.binary_dilation(letters, iterations=4)
    band = np.zeros_like(letters)
    band[rel(300, 515, 780, 650)] = True
    letters &= band
    # The right edge of the pentagon: a bright line, fitted from the rows beside the first line.
    rows = np.arange(505, 571)
    xs_edge = []
    for yy in rows:
        r = Y1[yy - AY0, 712 - AX0:790 - AX0]
        hit = np.nonzero(r > 190)[0]
        xs_edge.append(712 + hit.mean() if hit.size else np.nan)
    xs_edge = np.array(xs_edge)
    good = np.isfinite(xs_edge)
    slope, icept = np.polyfit(rows[good], xs_edge[good], 1)
    gy, gx = np.mgrid[AY0:AY0 + AH, AX0:AX0 + AW]
    barrier = gx >= slope * gy + icept - 4
    report["pentagon_right_edge"] = {"x_at_y505": round(float(slope * 505 + icept), 1),
                                     "x_at_y590": round(float(slope * 590 + icept), 1)}
    band_glow = np.zeros_like(letters)
    band_glow[rel(300, 500, 780, 660)] = True
    hole = ndi.binary_dilation(letters, iterations=GLOW_PX) & band_glow & ~barrier
    report["fill"] = {"opacity": round(float(fill_op), 4), "white_level": round(float(fill_white), 1),
                      "dim_ratio": round(float(ratio), 4)}

    # 3. Rebuilt background under the letters, per state and plane.
    recovered = (Y2 - ratio * Y1) / (1 - ratio)
    smooth = ndi.median_filter(recovered, size=15)
    sky = clean & (Y0 > 95) & (Y0 < 125)
    mtn = clean & (Y0 > 55) & (Y0 < 85)
    threshold = 0.5 * (np.median(Y0[sky]) + np.median(Y0[mtn]))
    mountain = ndi.gaussian_filter((smooth < threshold).astype(float), 1.2)
    mountain_half = mountain.reshape(AH // 2, 2, AW // 2, 2).mean(axis=(1, 3))
    letters_half = letters.reshape(AH // 2, 2, AW // 2, 2).any(axis=(1, 3))
    hole_half = hole.reshape(AH // 2, 2, AW // 2, 2).any(axis=(1, 3))
    barrier_half = barrier.reshape(AH // 2, 2, AW // 2, 2).any(axis=(1, 3)) & ~hole_half
    clean_half = ~letters_half
    sky_half = sky.reshape(AH // 2, 2, AW // 2, 2).all(axis=(1, 3)) & clean_half
    mtn_half = mtn.reshape(AH // 2, 2, AW // 2, 2).all(axis=(1, 3)) & clean_half
    B = {}
    for name in ("Y", "U", "V"):
        B[name] = []
        for k in range(3):
            img = M[name][k]
            if name == "Y":
                step = np.median(img[mtn & ~letters]) - np.median(img[sky & ~letters])
                B[name].append(poisson(img, mountain * step, hole, barrier & ~hole))
            else:
                step = np.median(img[mtn_half]) - np.median(img[sky_half])
                B[name].append(poisson(img, mountain_half * step, hole_half, barrier_half))
    report["sky_mountain_threshold"] = round(float(threshold), 1)

    # 4. The letters of the first line: white fills, outline profile, dim model.
    black = float(np.median(Y0[(Y0 < 12) & letters]))
    whites = Y0[(Y0 > 200) & letters]
    white = float(np.median(whites))
    line = np.zeros_like(letters)
    line[rel(370, LINE1_Y[0], 716, LINE1_Y[1])] = True
    fills = (Y0 > 150) & line
    lab, count = ndi.label(fills)
    comps = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        size = int((lab[sl] == i).sum())
        if size >= 40:
            comps.append((sl[1].start + AX0, sl[1].stop - 1 + AX0, i, size))
    comps.sort()
    if len(comps) != len(LINE1_NAMES):
        sys.exit(f"expected {len(LINE1_NAMES)} letters in the first line, found {len(comps)}: {comps}")
    glyph = {}
    for j, (x0, x1, i, size) in enumerate(comps):
        key = f"{LINE1_NAMES[j]}{j}"
        glyph[key] = {"name": LINE1_NAMES[j], "label": i, "x0": x0, "x1": x1}
    report["first_line_fills"] = [{"letter": g["name"], "x": [g["x0"], g["x1"]]} for g in glyph.values()]
    cover_w = np.clip((Y0 - black) / (white - black), 0, 1)
    # Fill coverage per letter: the component grown by one pixel to take its anti-aliased edge.
    grown = ndi.grey_dilation(lab, size=(3, 3)) * (cover_w > 0.02) * line
    old_keys = [k for k in glyph if glyph[k]["name"] in "TE" and glyph[k]["x0"] > 600]
    src_keys = {nm: next(k for k in glyph if glyph[k]["name"] == nm and glyph[k]["x0"] < 560) for nm in "edo"}
    hyphen = next(k for k in glyph if glyph[k]["name"] == "-")
    x_end = glyph[hyphen]["x1"]
    offsets = {}
    for nm in "edo":
        g = glyph[src_keys[nm]]
        start = x_end + 1 + SPACING[nm]
        offsets[nm] = start - g["x0"]
        x_end = start + (g["x1"] - g["x0"])
    report["new_letters"] = {nm: {"source_x": [glyph[src_keys[nm]]["x0"], glyph[src_keys[nm]]["x1"]],
                                  "shift_px": int(offsets[nm]),
                                  "new_x": [glyph[src_keys[nm]]["x0"] + offsets[nm],
                                            glyph[src_keys[nm]]["x1"] + offsets[nm]]} for nm in "edo"}
    report["old_word_x"] = [glyph[old_keys[0]]["x0"], glyph[old_keys[-1]]["x1"]]
    report["new_word_x"] = [report["new_letters"]["e"]["new_x"][0], report["new_letters"]["o"]["new_x"][1]]

    # Every fill in the whole region (both lines), labelled, for distances.
    all_fills = (Y0 > 150) & letters
    all_lab, _ = ndi.label(all_fills)
    all_cover = cover_w * ndi.binary_dilation(all_fills, iterations=1)
    old_line_ids = {glyph[k]["label"] for k in old_keys}
    old_mask = np.isin(grown, list(old_line_ids))
    # New fill coverage: old minus T, E, T plus shifted e, d, o.
    new_cover = all_cover * ~old_mask
    new_owner = np.zeros(all_cover.shape, np.int32)  # 1, 2, 3 for e, d, o
    shifted = {}
    for j, nm in enumerate("edo", 1):
        m = grown == glyph[src_keys[nm]]["label"]
        m_new = np.roll(m, offsets[nm], axis=1)
        c_new = np.roll(cover_w * m, offsets[nm], axis=1)
        new_cover = np.maximum(new_cover, c_new)
        new_owner[m_new] = j
        shifted[nm] = m_new
    d_old, oy, ox = subpixel_distance(all_cover)
    d_new, ny, nx = subpixel_distance(new_cover)

    def pix(dsub):
        return dsub.reshape(AH, 4, AW, 4).min(axis=(1, 3))

    dsub_old, dsub_new = d_old, d_new
    d_old_px, d_new_px = pix(d_old), pix(d_new)
    # Nearest fill of each pixel, taken at the centre sub-sample.
    cy, cx = np.mgrid[0:AH, 0:AW]
    near_old = grown[oy[cy * 4 + 2, cx * 4 + 2], ox[cy * 4 + 2, cx * 4 + 2]]
    near_new_owner = new_owner[ny[cy * 4 + 2, cx * 4 + 2], nx[cy * 4 + 2, cx * 4 + 2]]

    # Outline coverage measured in the bright states, outside the fills.
    outer = (all_cover < 0.02) & letters & (d_old_px < 9)
    meas = np.where(outer, np.clip((B["Y"][1] - Y1) / np.maximum(B["Y"][1] - black, 1), 0, 1), np.nan)
    meas0 = np.where(outer, np.clip((B["Y"][0] - Y0) / np.maximum(B["Y"][0] - black, 1), 0, 1), np.nan)
    meas = np.nanmean(np.stack([meas, meas0]), 0)
    best = None
    sel = outer & np.isfinite(meas)
    for radius in np.arange(2.0, 7.01, 0.1):
        for soft in (0.6, 0.8, 1.0, 1.25, 1.5, 2.0, 2.5):
            pred = stroke_profile(dsub_old, radius, soft)
            err = np.mean(np.abs(pred[sel] - meas[sel]))
            if best is None or err < best[0]:
                best = (err, radius, soft)
    _, radius, soft = best
    report["outline"] = {"radius_px": round(float(radius), 2), "ramp_px": soft,
                         "mean_abs_error": round(float(best[0]), 4), "black_level": black, "white_level": white}
    # Measured cover is used only inside the outline's reach; beyond it a measurement is the background's error.
    near_outline = d_old[np.mgrid[0:AH, 0:AW][0] * 4 + 2, np.mgrid[0:AH, 0:AW][1] * 4 + 2] <= radius + soft / 2 + 0.5
    alpha_b_old = np.where(all_cover > 0.02, 1.0,
                           np.where(sel & near_outline, meas, stroke_profile(dsub_old, radius, soft)))
    alpha_b_model_new = np.maximum(stroke_profile(dsub_new, radius, soft), (new_cover > 0.02).astype(float))

    # Dim state: outline opacity ob from the outline's black core, then white opacity ow from the white core, on the
    # first line's letters (medians, so the rebuilt background's local errors cancel).
    core_black = line & letters & (alpha_b_old > 0.98) & (all_cover < 0.02) & (Y0 < black + 12)
    core_white = line & letters & (all_cover > 0.98)
    b2 = B["Y"][2]
    ob = float(np.median(((b2 - Y2) / (b2 - black))[core_black]))
    under = (1 - ob) * b2 + ob * black
    ow = float(np.median(((Y2 - under) / (white - under))[core_white]))
    report["dim_letters"] = {"white_opacity": round(ow, 3), "outline_opacity": round(ob, 3),
                             "black_core_pixels": int(core_black.sum()), "white_core_pixels": int(core_white.sum())}
    beta_old = (1 - ow * all_cover) * (1 - ob * alpha_b_old)
    emit_old = (1 - ow * all_cover) * ob * alpha_b_old * black + ow * all_cover * white

    # The glow: the mean difference between each state and its rebuilt background, by distance from the fills,
    # where the outline no longer covers.
    d_old_c = d_old[cy * 4 + 2, cx * 4 + 2]
    d_new_c = d_new[cy * 4 + 2, cx * 4 + 2]
    glow_sel = (np.isin(near_old, list(range(1, count + 1)))) & hole & (all_cover < 0.02)
    edges = np.arange(0, 20.01, 0.5)
    mid = 0.5 * (edges[1:] + edges[:-1])
    a_old_c = stroke_profile(dsub_old, radius, soft)
    glow = []
    for k in range(3):
        curve = np.zeros(len(mid))
        for j in range(len(mid)):
            m = glow_sel & (d_old_c >= edges[j]) & (d_old_c < edges[j + 1]) & (a_old_c < 0.05)
            curve[j] = np.median((M["Y"][k] - B["Y"][k])[m]) if m.sum() >= 20 else np.nan
        first = np.nonzero(np.isfinite(curve))[0][0]
        curve[:first] = curve[first]
        curve = np.where(np.isfinite(curve), curve, 0.0)
        glow.append(curve)
    glow = np.array(glow)
    beyond = np.nonzero((np.abs(glow) >= 0.5).any(0))[0]
    reach = float(min(max(mid[beyond[-1]] + 0.5 if beyond.size else 0, radius + soft + 1), GLOW_PX + 2))
    report["glow"] = {"distance_px": [float(x) for x in mid],
                      "level_by_state": [[round(float(v), 2) for v in g] for g in glow],
                      "changed_zone_reach_px": reach}

    def glow_at(k, d):
        return np.interp(d, mid, glow[k], right=0.0)

    # The background used at a changed pixel: where the old outline barely covered it, the pixel's own value with
    # the old glow taken off (so the photograph's own detail stays); under the old letters, the rebuilt background.
    a_old = alpha_b_old
    # Trust the rebuilt background fully up to TRUST_NEAR px from the old fills and not at all beyond TRUST_FAR, where
    # the glow measured above is smooth; between them the two estimates are blended.
    trust = np.maximum(np.clip((TRUST_FAR - d_old_c) / (TRUST_FAR - TRUST_NEAR), 0, 1), (all_cover > 0.02) * 1.0)
    BX = {"Y": []}
    for k in range(3):
        o = ob if k == 2 else 1.0
        seen = (M["Y"][k] - o * a_old * black) / np.maximum(1 - o * a_old, 0.05) - glow_at(k, d_old_c)
        BX["Y"].append(trust * B["Y"][k] + (1 - trust) * seen)
    trust_h = trust.reshape(AH // 2, 2, AW // 2, 2).mean(axis=(1, 3))
    for name in ("U", "V"):
        BX[name] = [trust_h * B[name][k] + (1 - trust_h) * M[name][k] for k in range(3)]

    # 5. New state pictures inside the changed zone.
    changed = ((np.isin(near_old, list(old_line_ids)) & (d_old_px <= reach))
               | ((near_new_owner > 0) & (d_new_px <= reach))) & ~barrier
    box = np.zeros_like(changed)
    box[rel(*PATCH)] = True
    if (changed & ~box).any():
        sys.exit("the changed zone leaves PATCH; widen PATCH")
    N = {name: [m.copy() for m in M[name]] for name in M}
    a_new = np.zeros((AH, AW))
    beta_new = np.ones((AH, AW))
    ys, xs = np.nonzero(changed)
    for y, x in zip(ys, xs):
        owner = near_new_owner[y, x]
        if owner and d_new_px[y, x] <= reach:
            nm = "edo"[owner - 1]
            sx = x - offsets[nm]
            if near_old[y, sx] == glyph[src_keys[nm]]["label"] and alpha_b_old[y, sx] >= 0.05:
                # Bright: the source pixel itself, with its see-through part moved onto the new background.
                for k in range(2):
                    t = 1 - alpha_b_old[y, sx]
                    N["Y"][k][y, x] = M["Y"][k][y, sx] + t * (BX["Y"][k][y, x] - B["Y"][k][y, sx])
                # Dim: the dim letter model with the source pixel's white and outline cover, over the new background.
                N["Y"][2][y, x] = beta_old[y, sx] * BX["Y"][2][y, x] + emit_old[y, sx]
                a_new[y, x] = alpha_b_old[y, sx]
                beta_new[y, x] = beta_old[y, sx]
                continue
        a = alpha_b_model_new[y, x]
        dd = d_new_c[y, x]
        N["Y"][0][y, x] = (1 - a) * (BX["Y"][0][y, x] + glow_at(0, dd)) + a * black
        N["Y"][1][y, x] = (1 - a) * (BX["Y"][1][y, x] + glow_at(1, dd)) + a * black
        N["Y"][2][y, x] = (1 - ob * a) * (BX["Y"][2][y, x] + glow_at(2, dd)) + ob * a * black
        a_new[y, x] = a
        beta_new[y, x] = 1 - ob * a
    # Chroma: neutral letters over the rebuilt background.
    ch = changed.reshape(AH // 2, 2, AW // 2, 2).any(axis=(1, 3))
    a_h = a_new.reshape(AH // 2, 2, AW // 2, 2).mean(axis=(1, 3))
    b_h = beta_new.reshape(AH // 2, 2, AW // 2, 2).mean(axis=(1, 3))
    core_h = (alpha_b_old > 0.98).reshape(AH // 2, 2, AW // 2, 2).all(axis=(1, 3)) & line[::2, ::2]
    for name in ("U", "V"):
        neutral = float(np.median(M[name][1][core_h]))
        for k in range(3):
            if k < 2:
                val = (1 - a_h) * BX[name][k] + a_h * neutral
            else:
                val = b_h * BX[name][2] + (1 - b_h) * neutral
            N[name][k] = np.where(ch, val, M[name][k])
        report[f"letter_chroma_{name}"] = round(neutral, 2)
    for name in N:
        N[name] = [np.clip(x, 0, 255) for x in N[name]]

    if args.debug:
        dbg = pathlib.Path(args.debug)
        dbg.mkdir(parents=True, exist_ok=True)
        sly, slx = rel(PATCH[0] - 20, PATCH[1], PATCH[2], PATCH[3])
        np.savez(dbg / "state_pictures.npz", **{f"{kind}{name}{k}": arr[name][k] for kind, arr in
                                                (("M", M), ("N", N), ("B", B)) for name in M for k in range(3)},
                 changed=changed)
        for k in range(3):
            diff = (N["Y"][k] - M["Y"][k])[sly, slx]
            img = np.clip(128 + diff * 4, 0, 255).astype(np.uint8)
            big = (img.shape[1] * 6, img.shape[0] * 6)
            Image.fromarray(img).resize(big, Image.NEAREST).save(dbg / f"delta_state{k}.png")
            for nm_, arr in (("old", M["Y"][k]), ("new", N["Y"][k]), ("bg", B["Y"][k])):
                lo, hi = np.percentile(B["Y"][k][sly, slx], [1, 99])
                img = np.clip((arr[sly, slx] - lo + 15) / (hi - lo + 30) * 255, 0, 255).astype(np.uint8)
                Image.fromarray(img).resize((img.shape[1] * 6, img.shape[0] * 6), Image.NEAREST).save(
                    dbg / f"state{k}_{nm_}.png")

    if args.states_only:
        return

    # 6. Per-frame weights by class (white, outline, background of the old letters).
    py, px = rel(*PATCH)
    hpy = slice(py.start // 2, py.stop // 2)
    hpx = slice(px.start // 2, px.stop // 2)
    cls_white = all_cover[py, px]
    cls_out = np.clip(alpha_b_old[py, px] - cls_white, 0, 1)
    cls_bg = 1 - cls_white - cls_out
    m0, m1, m2 = (M["Y"][k][py, px] for k in range(3))
    # Fit only well left of the pentagon's edge, where the drawing dot of the first seconds never passes.
    far_from_edge = ~ndi.binary_dilation(barrier, iterations=24)[py, px]
    sel_bg = (cls_bg > 0.99) & far_from_edge
    sel_w = (cls_white > 0.95) & far_from_edge
    sel_o = (cls_out > 0.95) & far_from_edge
    dN = {name: [N[name][k] - M[name][k] for k in range(3)] for name in N}
    weights = np.zeros((n, 4))  # phi, delta_bg, delta_white, delta_outline
    resid = np.zeros(n)
    for i in range(n):
        f = y8[i][py, px].astype(np.float64)
        a_ = np.stack([(m1 - m0)[sel_bg], (m2 - m1)[sel_bg]], 1)
        sol, *_ = np.linalg.lstsq(a_, (f - m0)[sel_bg], rcond=None)
        phi = float(np.clip(sol[0], 0, 1))
        deltas = []
        for s in (sel_bg, sel_w, sel_o):
            num = ((f - m0 - phi * (m1 - m0)) * (m2 - m1))[s].sum()
            den = (phi * (m2 - m1) ** 2)[s].sum()
            deltas.append(float(np.clip(num / den, 0, 1)) if phi > 0.02 and den > 0 else 0.0)
        weights[i] = [phi] + deltas
        delta = cls_bg * deltas[0] + cls_white * deltas[1] + cls_out * deltas[2]
        pred = (1 - phi) * m0 + phi * (1 - delta) * m1 + phi * delta * m2
        resid[i] = np.sqrt(np.mean((f - pred) ** 2))
    report["per_frame_fit_rms"] = {"median": round(float(np.median(resid)), 3), "max": round(float(resid.max()), 3),
                                   "worst_frame": int(resid.argmax())}

    def progress(f, a, b, prior, fine=True):
        """How far each pixel of frame f is from picture a towards picture b, smoothed, pulled towards prior."""
        if prior <= SNAP:
            return np.zeros_like(f)
        if prior >= 1 - SNAP:
            return np.ones_like(f)
        dab = b - a
        # Pixels whose two pictures differ by less than PROGRESS_MIN_STEP levels say more about the encoder than about
        # the progress, so they do not vote.
        w = dab ** 2 * (np.abs(dab) >= PROGRESS_MIN_STEP)
        raw = np.clip((f - a) * dab / np.maximum(w, 1e-6), -0.2, 1.2)
        # A coarse progress field (the fill does not change everywhere at once) fills in where the pictures agree.
        coarse = ((ndi.gaussian_filter(w * raw, PROGRESS_COARSE) + PROGRESS_PRIOR * prior)
                  / (ndi.gaussian_filter(w, PROGRESS_COARSE) + PROGRESS_PRIOR))
        if not fine:
            return np.clip(coarse, 0, 1)
        gw = ndi.gaussian_filter(w, PROGRESS_SIGMA)
        gp = ndi.gaussian_filter(w * raw, PROGRESS_SIGMA)
        return np.clip((gp + PROGRESS_PRIOR * coarse) / (gw + PROGRESS_PRIOR), 0, 1)

    first_filled = int(np.nonzero(state == 1)[0][0])
    zone = np.clip(ndi.gaussian_filter(changed.astype(float), 1.0) * 2, 0, 1)[py, px]
    zone_h = zone.reshape(zone.shape[0] // 2, 2, zone.shape[1] // 2, 2).mean(axis=(1, 3))

    def frame_weights(i):
        """Per-pixel weights of the three state pictures in frame i (patch box)."""
        f = y8[i][py, px].astype(np.float64)
        phi_g, dbg_, _, _ = weights[i]
        # The pentagon's fill fades in once, before the first steady filled frame; after that only the dimming changes.
        if i < first_filled:
            # The fill fades in evenly over the whole pentagon (measured), so only the coarse field is used.
            phi = progress(f, m0, m1, phi_g, fine=False)
            delta = np.zeros_like(f)
        else:
            phi = np.ones_like(f)
            delta = progress(f, m1, m2, dbg_)
        return phi, delta

    # 7. Edit every frame and encode.
    out_path = folder / OUTPUT_NAME
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                           stdout=subprocess.PIPE)
    # The raw frames are tagged with the source's colour description; tagging only the output would make ffmpeg
    # convert them from its default (BT.601) and shift every level.
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", *COLOUR,
                            "-s", f"{FRAME_W}x{FRAME_H}", "-r", str(FPS), "-i", "-", "-i", str(src),
                            "-map", "0:v", "-map", "1:a", *VIDEO, "-c:a", "copy", str(out_path)],
                           stdin=subprocess.PIPE)
    fs = FRAME_W * FRAME_H * 3 // 2
    ay0, ax0 = PATCH[1], PATCH[0]
    ay1, ax1 = PATCH[3], PATCH[2]
    for i in range(n):
        buf = dec.stdout.read(fs)
        if len(buf) < fs:
            sys.exit(f"decoder stopped at frame {i}")
        frame = np.frombuffer(buf, np.uint8).copy()
        yp = frame[:FRAME_W * FRAME_H].reshape(FRAME_H, FRAME_W)
        up = frame[FRAME_W * FRAME_H:FRAME_W * FRAME_H * 5 // 4].reshape(FRAME_H // 2, FRAME_W // 2)
        vp = frame[FRAME_W * FRAME_H * 5 // 4:].reshape(FRAME_H // 2, FRAME_W // 2)
        phi, delta = frame_weights(i)
        w = [1 - phi, phi * (1 - delta), phi * delta]
        dy = sum(w[k] * dN["Y"][k][py, px] for k in range(3))
        # Each group of pictures was encoded with its own ringing round the old letters' edges. Inside the changed
        # zone that part of the frame (its difference from the mixed state pictures) is dropped: all of it while the
        # title changes state, and its fine detail only (finer than RESIDUAL_SIGMA) in steady frames, so the frame's
        # own slow level changes stay.
        moving = state[i] < 0
        mix = sum(w[k] * M["Y"][k][py, px] for k in range(3))
        r = yp[ay0:ay1, ax0:ax1] - mix
        dy -= zone * (r if moving else r - ndi.gaussian_filter(r, RESIDUAL_SIGMA))
        yp[ay0:ay1, ax0:ax1] = np.clip(np.rint(yp[ay0:ay1, ax0:ax1] + dy), 0, 255).astype(np.uint8)
        dh = delta.reshape(delta.shape[0] // 2, 2, delta.shape[1] // 2, 2).mean(axis=(1, 3))
        ph = phi.reshape(phi.shape[0] // 2, 2, phi.shape[1] // 2, 2).mean(axis=(1, 3))
        wh = [1 - ph, ph * (1 - dh), ph * dh]
        for plane, name in ((up, "U"), (vp, "V")):
            dc = sum(wh[k] * dN[name][k][hpy, hpx] for k in range(3))
            sl = (slice(ay0 // 2, ay1 // 2), slice(ax0 // 2, ax1 // 2))
            mix = sum(wh[k] * M[name][k][hpy, hpx] for k in range(3))
            r = plane[sl] - mix
            dc = dc - zone_h * (r if moving else r - ndi.gaussian_filter(r, RESIDUAL_SIGMA / 2))
            plane[sl] = np.clip(np.rint(plane[sl] + dc), 0, 255).astype(np.uint8)
        enc.stdin.write(frame.tobytes())
    if dec.stdout.read(1):
        sys.exit("decoder has more frames than the analysis")
    enc.stdin.close()
    if enc.wait() != 0 or dec.wait() != 0:
        sys.exit("encoding failed")

    # 8. Checks and before-and-after crops.
    checks = {}
    pcm = [run(["ffmpeg", "-v", "error", "-i", str(p), "-map", "0:a", "-f", "s16le", "-"]) for p in (src, out_path)]
    checks["audio_pcm_identical"] = pcm[0] == pcm[1]
    pk = [run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "packet=pts,size", "-of", "csv",
               str(p)]) for p in (src, out_path)]
    checks["audio_packets_identical"] = pk[0] == pk[1]
    probe = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out_path)]))
    checks["streams"] = [{k: s.get(k) for k in ("codec_name", "width", "height", "r_frame_rate", "nb_frames",
                                                 "duration", "sample_rate")} for s in probe["streams"]]
    crops_dir = folder / "edit_crops"
    crops_dir.mkdir(exist_ok=True)
    x0, y0, x1, y1 = CROP_BOX
    listing = []
    for t in CROP_TIMES:
        pics = []
        for p in (src, out_path):
            raw = run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(p), "-frames:v", "1",
                       "-vf", f"crop={x1 - x0}:{y1 - y0}:{x0}:{y0}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
            pics.append(Image.frombytes("RGB", (x1 - x0, y1 - y0), raw))
        w_, h_ = (x1 - x0) * CROP_SCALE, (y1 - y0) * CROP_SCALE
        sheet = Image.new("RGB", (w_, 2 * h_ + 60), (0, 0, 0))
        for j, (pic, label) in enumerate(zip(pics, ("original", "edited"))):
            sheet.paste(pic.resize((w_, h_), Image.NEAREST), (0, j * (h_ + 30) + 30))
            ImageDraw.Draw(sheet).text((8, j * (h_ + 30) + 8), f"{label}, t = {t:.2f} s, x {x0}-{x1}, y {y0}-{y1}, "
                                       f"enlarged {CROP_SCALE}x", fill=(255, 255, 0))
        name = f"title_t{t:05.2f}s.png"
        sheet.save(crops_dir / name)
        listing.append(name)
        zx0, zy0, zx1, zy1 = ZOOM_BOX
        zooms = [np.asarray(pic, np.float64)[zy0 - y0:zy1 - y0, zx0 - x0:zx1 - x0] for pic in pics]
        centre = np.median(zooms[0])
        zw, zh = (zx1 - zx0) * ZOOM_SCALE, (zy1 - zy0) * ZOOM_SCALE
        sheet = Image.new("RGB", (zw, 2 * zh + 60), (0, 0, 0))
        for j, (z, label) in enumerate(zip(zooms, ("original", "edited"))):
            z = np.clip((z - centre) * ZOOM_CONTRAST + centre, 0, 255).astype(np.uint8)
            sheet.paste(Image.fromarray(z).resize((zw, zh), Image.NEAREST), (0, j * (zh + 30) + 30))
            ImageDraw.Draw(sheet).text((8, j * (zh + 30) + 8), f"{label}, t = {t:.2f} s, x {zx0}-{zx1}, y {zy0}-{zy1}, "
                                       f"enlarged {ZOOM_SCALE}x, contrast x{ZOOM_CONTRAST:g}", fill=(255, 255, 0))
        name = f"word_t{t:05.2f}s_contrast.png"
        sheet.save(crops_dir / name)
        listing.append(name)
    checks["crops"] = listing
    # Ghost test: fine detail (difference from a 2-pixel blur, in luma levels) where the old letters were and the new
    # ones are not, against the same measure on clean sky and on a fixed part of the unchanged "Slendro".
    removed = (alpha_b_old > 0.5) & (alpha_b_model_new < 0.02) & (d_new_px > radius + soft + 2) & changed
    sky_ref = np.zeros_like(removed)
    sky_ref[rel(560, 500, 600, 516)] = True
    ye, _, _ = decode_region(out_path)
    ghost, sky_d = [], []
    for f in ye:
        f = f.astype(np.float64)
        hp = np.abs(f - ndi.gaussian_filter(f, 2.0))
        ghost.append(hp[removed].mean())
        sky_d.append(hp[sky_ref].mean())
    ghost, sky_d = np.array(ghost), np.array(sky_d)
    checks["ghost_test"] = {"removed_pixels": int(removed.sum()),
                            "removed_detail_median": round(float(np.median(ghost)), 3),
                            "removed_detail_max": round(float(ghost.max()), 3),
                            "removed_detail_max_frame": int(ghost.argmax()),
                            "sky_detail_median": round(float(np.median(sky_d)), 3),
                            "sky_detail_max": round(float(sky_d.max()), 3)}
    outside = np.ones((AH, AW), bool)
    outside[rel(*PATCH)] = False
    diff = [np.abs(a.astype(int) - b.astype(int))[outside].mean() for a, b in zip(y8[::60], ye[::60])]
    checks["outside_patch_mean_abs_luma_change_after_reencode"] = round(float(np.mean(diff)), 3)
    report["checks"] = checks
    report["output"] = OUTPUT_NAME
    report["patch_box"] = {"x": [PATCH[0], PATCH[2]], "y": [PATCH[1], PATCH[3]]}
    (folder / "edit_report.json").write_text(json.dumps(report, indent=2, default=float) + "\n")
    print(json.dumps(report, indent=2, default=float))


if __name__ == "__main__":
    main()
