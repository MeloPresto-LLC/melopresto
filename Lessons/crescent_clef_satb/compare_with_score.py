#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Set the page's finished pictures beside MeloPresto Score's PNG exports of the same scores.

Both are reduced to their ink (dark pixels). The page passes when its ink lies on Score's ink: at most a small share
of either picture's ink is more than two pixels from ink of the other, with no shift between them.

    python3 Lessons/crescent_clef_satb/compare_with_score.py <page picture> <Score PNG> [<difference picture>]
"""
import sys

import numpy as np
from PIL import Image


def ink(path: str) -> np.ndarray:
    image = Image.open(path).convert("RGBA")
    ground = Image.new("RGBA", image.size, (255, 255, 255, 255))
    ground.alpha_composite(image)
    # Ink is any pixel visibly darker than paper, so that the thin dotted and dashed ratio-lines, which the two
    # renderers shade differently, count in both pictures.
    return np.asarray(ground.convert("L")) < 225


def grown(mask: np.ndarray, by: int) -> np.ndarray:
    out = mask.copy()
    for dy in range(-by, by + 1):
        for dx in range(-by, by + 1):
            out |= np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
    return out


def main() -> None:
    page, score = ink(sys.argv[1]), ink(sys.argv[2])
    height, width = min(page.shape[0], score.shape[0]), min(page.shape[1], score.shape[1])
    page, score = page[:height, :width], score[:height, :width]
    best = None
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            overlap = (np.roll(np.roll(page, dy, axis=0), dx, axis=1) & score).sum()
            if best is None or overlap > best[0]:
                best = (overlap, dx, dy)
    near_score, near_page = grown(score, 2), grown(page, 2)
    stray_page = (page & ~near_score).sum() / max(1, page.sum())     # the page's ink that Score does not have
    stray_score = (score & ~near_page).sum() / max(1, score.sum())   # Score's ink that the page does not have
    print(f"ink: page {int(page.sum())} pixels, Score {int(score.sum())} pixels; best fit at a shift of ({best[1]}, {best[2]}) pixels; "
          f"{100 * stray_page:.2f}% of the page's ink and {100 * stray_score:.2f}% of Score's ink lie more than 2 pixels from the other's")
    if len(sys.argv) > 3:
        picture = np.full((height, width, 3), 255, dtype=np.uint8)
        picture[page & score] = (60, 60, 60); picture[page & ~near_score] = (220, 30, 30); picture[score & ~near_page] = (30, 80, 220)
        Image.fromarray(picture).save(sys.argv[3])
    if (best[1], best[2]) != (0, 0) or stray_page > 0.02 or stray_score > 0.02:
        sys.exit("the page's picture does not lie on MeloPresto Score's")


if __name__ == "__main__":
    main()
