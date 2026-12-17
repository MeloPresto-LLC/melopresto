#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Generate the tonnetz figures for Theory_Diatonic_Tertian_Uniqueness.md.

Each button sits where the Wicki note-layout puts it. The screen position of
lattice point (nPer, nGen) follows dt-geometry's lattice projection with the
melo-api default spacing (column 100, row 86.6):

    x = nGen * 50,  y_up = (2 * nPer + nGen) * 86.6

The tonnetz is the even-nPer sub-lattice (Theory.md section 2.1); buttons on
odd-nPer rows are drawn faint.

Rebuild:  python3 tools/generate_tertian_tonnetz_svg.py
"""

from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "images" / "diatonic_tertian_uniqueness"

COL = 100.0
ROW = 86.60254037844386
RADIUS = 31.0

NAMES = {
    -7: "Ra", -6: "Le", -5: "Me", -4: "Te", -3: "Fa", -2: "Do", -1: "So",
    0: "Re", 1: "La", 2: "Mi", 3: "Ti", 4: "Fi", 5: "Di", 6: "Si", 7: "Ri",
}
DIATONIC = range(-3, 4)
NGEN_RANGE = range(-5, 6)
ROW_RANGE = range(-4, 4)

M5 = (0, 1)
M3 = (-2, 4)
MINOR_3 = (2, -3)

# Diatonic consonant triads: (root, label, is_major). Roots chosen so the six
# triangles form one connected strip ending at the Ti-Re-Fa line.
TRIADS = [
    ((0, -3), "Fa", True),
    ((-2, 1), "La", False),
    ((0, -2), "Do", True),
    ((-2, 2), "Mi", False),
    ((0, -1), "So", True),
    ((0, 0), "Re", False),
]
TI, RE, FA = (-2, 3), (0, 0), (2, -3)

# Guide-tone pairs (3rd, 7th) for Re m7 -> So 7 -> Do M7, on tonnetz copies.
GUIDE_PAIRS = [
    ("1", "Re m7: Fa–Do", (2, -3), (2, -2)),
    ("2", "So 7: Ti–Fa", TI, FA),
    ("3", "Do M7: Mi–Ti", (-2, 2), TI),
]

BG = "#fbfcfd"
INK = "#1f2a37"
FAINT = "#b8c0cc"
EDGE = "#c9d1dc"
MAJOR_FILL = "#cfe0fb"
MINOR_FILL = "#d6efdc"
LINE_RED = "#d43a4b"
GUIDE = "#e08a00"


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def screen(point):
    n_per, n_gen = point
    return n_gen * COL / 2.0, -(2 * n_per + n_gen) * ROW


def buttons():
    for row in ROW_RANGE:
        for n_gen in NGEN_RANGE:
            if (row - n_gen) % 2:
                continue
            yield ((row - n_gen) // 2, n_gen)


def on_tonnetz(point):
    return point[0] % 2 == 0


class Svg:
    def __init__(self, title, subtitle, height_extra):
        xs = [screen(p)[0] for p in buttons()]
        ys = [screen(p)[1] for p in buttons()]
        self.pad = 70
        self.min_x = min(xs) - self.pad
        self.min_y = min(ys) - self.pad - 90
        self.width = max(xs) - min(xs) + 2 * self.pad + 200
        self.height = max(ys) - min(ys) + 2 * self.pad + 90 + height_extra
        self.parts = []
        self.legend_y = max(ys) + self.pad
        cx = self.min_x + self.width / 2
        self.text(cx, self.min_y + 40, title, size=26, weight="700", anchor="middle")
        self.text(cx, self.min_y + 70, subtitle, size=15, fill="#5b6675", anchor="middle")

    def text(self, x, y, s, size=16, weight="400", fill=INK, anchor="start"):
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" dominant-baseline="middle">{s}</text>'
        )

    def line(self, a, b, stroke, width, dash=None, cap="round"):
        (x1, y1), (x2, y2) = screen(a), screen(b)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{width}" stroke-linecap="{cap}"{dash_attr}/>'
        )

    def polygon(self, points, fill):
        coords = " ".join(f"{x:.1f},{y:.1f}" for x, y in map(screen, points))
        self.parts.append(f'<polygon points="{coords}" fill="{fill}" stroke="none"/>')

    def tonnetz_edges(self):
        members = set(p for p in buttons() if on_tonnetz(p))
        for p in members:
            for step in (M5, M3, MINOR_3):
                q = add(p, step)
                if q in members:
                    self.line(p, q, EDGE, 1.5)

    def buttons(self, emphasis=()):
        for p in buttons():
            x, y = screen(p)
            name = NAMES[p[1]]
            diatonic = p[1] in DIATONIC
            if on_tonnetz(p):
                stroke, fill, text_fill, dash = INK, "#ffffff", INK, ""
            else:
                stroke, fill, text_fill, dash = FAINT, BG, FAINT, ' stroke-dasharray="4 4"'
            if not diatonic:
                text_fill = FAINT
            width = 3.5 if p in emphasis else 1.8
            self.parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{RADIUS}" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="{width}"{dash}/>'
            )
            self.text(x, y + 1, name, size=17, weight="700" if diatonic else "400",
                      fill=text_fill, anchor="middle")

    def legend(self, rows):
        x = self.min_x + 30
        y = self.legend_y + 20
        for kind, colour, label in rows:
            if kind == "fill":
                self.parts.append(
                    f'<rect x="{x:.1f}" y="{y - 10:.1f}" width="34" height="20" fill="{colour}"/>'
                )
            elif kind == "dash":
                self.parts.append(
                    f'<circle cx="{x + 17:.1f}" cy="{y:.1f}" r="10" fill="{BG}" '
                    f'stroke="{FAINT}" stroke-width="1.8" stroke-dasharray="4 4"/>'
                )
            else:
                self.parts.append(
                    f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + 34:.1f}" y2="{y:.1f}" '
                    f'stroke="{colour}" stroke-width="6" stroke-linecap="round"/>'
                )
            self.text(x + 48, y, label, size=15)
            y += 30

    def axes_key(self):
        # Small key showing the layout's interval directions.
        ox = self.min_x + self.width - 150
        oy = self.legend_y + 110
        for (dx, dy), label in [((COL, 0), "M2"), ((COL / 2, -ROW), "M5"), ((0, -2 * ROW), "P8")]:
            scale = 0.55
            ex, ey = ox + dx * scale, oy + dy * scale
            length = (dx * dx + dy * dy) ** 0.5
            ux, uy = dx / length, dy / length
            px, py = -uy, ux
            # Preserve the marker's former butt and tip. Stop the shaft halfway
            # through the head so its stroke stays within the narrowing sides.
            shaft_x, shaft_y = ex - 5.6 * ux, ey - 5.6 * uy
            tip_x, tip_y = ex + 1.4 * ux, ey + 1.4 * uy
            base_x, base_y = ex - 12.6 * ux, ey - 12.6 * uy
            self.parts.append(
                f'<line x1="{ox:.1f}" y1="{oy:.1f}" x2="{shaft_x:.1f}" y2="{shaft_y:.1f}" '
                f'stroke="{INK}" stroke-width="2"/>'
            )
            self.parts.append(
                f'<polygon points="{tip_x:.1f},{tip_y:.1f} '
                f'{base_x + 7 * px:.1f},{base_y + 7 * py:.1f} '
                f'{base_x - 7 * px:.1f},{base_y - 7 * py:.1f}" fill="{INK}"/>'
            )
            self.text(ex + 8, ey, label, size=14, weight="700")
        self.text(ox - 10, oy + 26, "Layout directions", size=13, fill="#5b6675")

    def write(self, path):
        body = "\n".join(self.parts)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{self.min_x:.1f} {self.min_y:.1f} '
            f'{self.width:.1f} {self.height:.1f}" width="{self.width:.0f}" height="{self.height:.0f}" '
            f'font-family="Helvetica, Arial, sans-serif">\n'
            f"<!-- Generated by tools/generate_tertian_tonnetz_svg.py; do not hand-edit. -->\n"
            f'<rect x="{self.min_x:.1f}" y="{self.min_y:.1f}" width="{self.width:.1f}" '
            f'height="{self.height:.1f}" fill="{BG}"/>\n{body}\n</svg>\n'
        )
        path.write_text(svg, encoding="utf-8")


def triad_points(root, major):
    third = M3 if major else MINOR_3
    return [root, add(root, third), add(root, M5)]


def triads_figure():
    svg = Svg(
        "Diatonic triads on the button-field tonnetz",
        "Wicki note-layout positions · tonnetz = every other M5 row (even P8)",
        height_extra=150,
    )
    for root, _, major in TRIADS:
        svg.polygon(triad_points(root, major), MAJOR_FILL if major else MINOR_FILL)
    svg.tonnetz_edges()
    svg.line(TI, FA, LINE_RED, 9)
    svg.buttons(emphasis=(TI, FA))
    svg.legend([
        ("fill", MAJOR_FILL, "Major triad (M3 then m3): Fa, Do, So"),
        ("fill", MINOR_FILL, "Minor triad (m3 then M3): La, Mi, Re"),
        ("line", LINE_RED, "Ti–Re–Fa: the only straight m3–m3 line (holds Fa and Ti)"),
        ("dash", FAINT, "Odd-P8 button (not on the tonnetz overlay)"),
    ])
    svg.axes_key()
    svg.write(OUT_DIR / "tonnetz_diatonic_triads.svg")


def guide_tone_figure():
    svg = Svg(
        "Guide tones of Re m7 → So 7 → Do M7",
        "3rd + 7th of each chord · edge → stretched Ti–Re–Fa line → edge",
        height_extra=150,
    )
    for root, _, major in TRIADS:
        svg.polygon(triad_points(root, major), MAJOR_FILL if major else MINOR_FILL)
    svg.tonnetz_edges()
    svg.line(TI, FA, LINE_RED, 9)
    for _, _, a, b in GUIDE_PAIRS:
        if (a, b) != (TI, FA):
            svg.line(a, b, GUIDE, 9)
    emphasis = {p for _, _, a, b in GUIDE_PAIRS for p in (a, b)}
    svg.buttons(emphasis=emphasis)
    for number, _, a, b in GUIDE_PAIRS:
        (ax, ay), (bx, by) = screen(a), screen(b)
        # Badge 2 sits between Ti and Re so the badge does not cover Re.
        t = 0.25 if number == "2" else 0.5
        mx, my = ax + t * (bx - ax), ay + t * (by - ay)
        svg.parts.append(f'<circle cx="{mx + 22:.1f}" cy="{my - 22:.1f}" r="13" fill="{GUIDE}"/>')
        svg.text(mx + 22, my - 21, number, size=14, weight="700", fill="#ffffff", anchor="middle")
    svg.legend([
        ("line", GUIDE, "1  Re m7 guide tones Fa–Do: one M5 edge"),
        ("line", LINE_RED, "2  So 7 guide tones Ti–Fa: the m5, stretched along m3–m3"),
        ("line", GUIDE, "3  Do M7 guide tones Mi–Ti: one M5 edge"),
        ("dash", FAINT, "Odd-P8 button (not on the tonnetz overlay)"),
    ])
    svg.axes_key()
    svg.write(OUT_DIR / "tonnetz_guide_tones.svg")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    triads_figure()
    guide_tone_figure()


if __name__ == "__main__":
    main()
