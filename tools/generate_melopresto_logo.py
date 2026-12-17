#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Generate the logo of the MeloPresto Music System.

The logo is one canonical MeloPresto button carrying "Mp" with the version
number of the MeloPresto Music System as its subscript, as a button-field
writes a note name with its octave number: rosewood outline and label, bone
interior, brass ground. Version 0 is Mp₀. MeloPresto Jammer uses the logo as
its application icon, and a website uses it as its favicon.

Everything musical comes from the Kernel: the button outline and the subscript
text are read through `melo-api` by the small program beside this file,
`cargo run -p melopresto-logo-geometry -- <version>`
(`tools/melopresto_logo_geometry`). The label is set in Roboto Medium, the
face Android draws the app's own note names in, and is written as outlines so
no device needs the font.

Outputs:

* Android resources inside the MeloPresto Jammer app module (adaptive icon:
  brass background colour, vector foreground, vector monochrome layer).
* The iPhone and iPad app icon, rendered from the same square logo.
* With `--assets-dir`, the full asset set: SVG masters, PNG exports at every
  standard size, the Android launcher and Play Store bitmaps, a macOS icon
  file, and a website's favicon set.

Run from the repository root:

    python3 tools/generate_melopresto_logo.py --version 0 --assets-dir <dir>

`--check` compares both apps with the generated artwork. Rendering the iOS
icon requires Node and Playwright (npm install -g playwright, then
playwright install chromium). Building either app uses the checked-in files.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "sdk/examples/melopresto-jammer-kotlin"
APP_RES = APP / "app/src/androidMain/res"
IOS_ICON = APP / "iosApp/Assets.xcassets/AppIcon.appiconset/AppIcon.png"

BONE, ROSEWOOD, BRASS = "#F6EFE2", "#4A2220", "#C9A44C"
LETTERS = "Mp"

# The Android adaptive-icon grid: a 108 dp layer of which launchers show the
# central 72 dp, masked to their own shape; content inside the central 66 dp
# circle is always visible.
GRID, VISIBLE, SAFE_RADIUS = 108.0, 72.0, 33.0
CENTRE = GRID / 2
TIP_REACH_DP = 30.0          # button tip to logo centre; inside the safe circle
OUTLINE_WIDTH_UNITS = 22.0   # outline stroke, in button units (fingertip width 1000)
LABEL_WIDTH_RATIO = 0.60     # label width as a share of the button's width

LAUNCHER_PX = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
FOREGROUND_PX = {"mdpi": 108, "hdpi": 162, "xhdpi": 216, "xxhdpi": 324, "xxxhdpi": 432}
GENERAL_PX = [16, 32, 48, 64, 128, 256, 512, 1024]
FAVICON_ICO_PX = [16, 32, 48]
WEB_PX = {"apple-touch-icon.png": 180, "icon-192.png": 192, "icon-512.png": 512}

FONT_CANDIDATES = [
    "platforms/android-36/data/fonts/Roboto-Medium.ttf",
    "platforms/android-35/data/fonts/Roboto-Medium.ttf",
    "platforms/android-34/data/fonts/Roboto-Medium.ttf",
    "platforms/android-29/data/fonts/Roboto-Medium.ttf",
]


def kernel_geometry(version: int) -> dict:
    out = subprocess.run(
        ["cargo", "run", "-q", "-p", "melopresto-logo-geometry", "--", str(version)],
        cwd=ROOT / "Libraries/melo", check=True, capture_output=True, text=True,
    ).stdout
    data = json.loads(out)
    if len(data["outline"]) < 100 or data["version"] != version or not data["version_subscript"]:
        sys.exit("unexpected Kernel logo geometry")
    return data


def find_font(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or str(Path.home() / "Library/Android/sdk")
    for candidate in FONT_CANDIDATES:
        path = Path(sdk) / candidate
        if path.exists():
            return path
    sys.exit("Roboto-Medium.ttf not found in the Android SDK; pass --font")


def fmt(value: float) -> str:
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


class Design:
    """The logo's shapes on the 108 dp adaptive-icon grid (y down)."""

    def __init__(self, geometry: dict, font_path: Path):
        outline = geometry["outline"]
        reach = max(abs(y) for _, y in outline)
        self.scale = TIP_REACH_DP / reach
        half_width = max(abs(x) for x, _ in outline) * self.scale
        if TIP_REACH_DP + OUTLINE_WIDTH_UNITS * self.scale / 2 > SAFE_RADIUS:
            sys.exit("the button would leave the always-visible circle")
        points = [(CENTRE + x * self.scale, CENTRE - y * self.scale) for x, y in outline]
        self.outline_path = "M" + " L".join(f"{fmt(x)},{fmt(y)}" for x, y in points) + " Z"
        self.outline_width = OUTLINE_WIDTH_UNITS * self.scale

        font = TTFont(str(font_path))
        cmap, glyphs, metrics = font.getBestCmap(), font.getGlyphSet(), font["hmtx"]
        label = LETTERS + geometry["version_subscript"]
        missing = [ch for ch in label if ord(ch) not in cmap]
        if missing:
            sys.exit(f"{font_path.name} has no glyph for {''.join(missing)}")
        names = [cmap[ord(ch)] for ch in label]
        advance = sum(metrics[name][0] for name in names)
        size = LABEL_WIDTH_RATIO * 2 * half_width / advance      # dp per font unit
        cap_height = font["OS/2"].sCapHeight
        x = CENTRE - advance * size / 2
        baseline = CENTRE + cap_height * size / 2
        parts = []
        for name in names:
            pen = SVGPathPen(glyphs, ntos=fmt)
            glyphs[name].draw(TransformPen(pen, (size, 0, 0, -size, x, baseline)))
            parts.append(pen.getCommands())
            x += metrics[name][0] * size
        self.version = geometry["version"]
        self.label = label
        self.label_path = " ".join(parts)
        self.font_name = font["name"].getDebugName(4)
        self.font_license = font["name"].getDebugName(13)

    # ---- SVG ---------------------------------------------------------------
    def _shapes(self, fill: str, ink: str) -> str:
        return (
            f'<path d="{self.outline_path}" fill="{fill}" stroke="{ink}" '
            f'stroke-width="{fmt(self.outline_width)}" stroke-linejoin="round"/>'
            f'<path d="{self.label_path}" fill="{ink}"/>'
        )

    def svg(self, kind: str) -> str:
        title = (f"Logo of the MeloPresto™ Music System, version {self.version}: "
                 f"the canonical note-button labelled {self.label}")
        head = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="{px}" height="{px}"><title>{t}</title>'
        if kind == "foreground":
            return head.format(vb=f"0 0 {fmt(GRID)} {fmt(GRID)}", px=432, t=title + " (adaptive foreground layer)") + self._shapes(BONE, ROSEWOOD) + "</svg>\n"
        if kind == "monochrome":
            return head.format(vb=f"0 0 {fmt(GRID)} {fmt(GRID)}", px=432, t=title + " (one-colour layer)") + self._shapes("none", "#000000") + "</svg>\n"
        offset = (GRID - VISIBLE) / 2
        box = f"{fmt(offset)} {fmt(offset)} {fmt(VISIBLE)} {fmt(VISIBLE)}"
        ground = f'<rect x="0" y="0" width="{fmt(GRID)}" height="{fmt(GRID)}" fill="{BRASS}"/>'
        if kind == "square":
            return head.format(vb=box, px=1024, t=title) + ground + self._shapes(BONE, ROSEWOOD) + "</svg>\n"
        if kind == "round":
            clip = f'<clipPath id="c"><circle cx="{fmt(CENTRE)}" cy="{fmt(CENTRE)}" r="{fmt(VISIBLE / 2)}"/></clipPath>'
            return head.format(vb=box, px=1024, t=title + " (round)") + clip + f'<g clip-path="url(#c)">{ground}{self._shapes(BONE, ROSEWOOD)}</g></svg>\n'
        raise ValueError(kind)

    # ---- Android vector drawables -------------------------------------------
    def vector(self, fill: str | None, ink: str) -> str:
        fill_attr = f'\n        android:fillColor="{fill}"' if fill else ""
        return f'''<?xml version="1.0" encoding="utf-8"?>
<!-- Generated by tools/generate_melopresto_logo.py. Do not edit; rerun the generator. -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path{fill_attr}
        android:strokeColor="{ink}"
        android:strokeWidth="{fmt(self.outline_width)}"
        android:strokeLineJoin="round"
        android:pathData="{self.outline_path}" />
    <path
        android:fillColor="{ink}"
        android:pathData="{self.label_path}" />
</vector>
'''


ADAPTIVE = '''<?xml version="1.0" encoding="utf-8"?>
<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Generated by tools/generate_melopresto_logo.py. Do not edit; rerun the generator. -->
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
    <monochrome android:drawable="@drawable/ic_launcher_monochrome" />
</adaptive-icon>
'''

BACKGROUND = f'''<?xml version="1.0" encoding="utf-8"?>
<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Generated by tools/generate_melopresto_logo.py. Do not edit; rerun the generator. -->
<resources>
    <color name="ic_launcher_background">{BRASS}</color>
</resources>
'''


def android_resources(design: Design) -> dict[str, str]:
    return {
        "mipmap-anydpi-v26/ic_launcher.xml": ADAPTIVE,
        "mipmap-anydpi-v26/ic_launcher_round.xml": ADAPTIVE,
        "drawable/ic_launcher_foreground.xml": design.vector(BONE, ROSEWOOD),
        "drawable/ic_launcher_monochrome.xml": design.vector(None, "#FF000000"),
        "values/ic_launcher_background.xml": BACKGROUND,
    }


RASTERISE_JS = r"""
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch();
  for (const job of jobs) {
    const page = await browser.newPage({ viewport: { width: job.px, height: job.px }, deviceScaleFactor: 1 });
    const svg = fs.readFileSync(job.svg, 'utf8').replace(/width="\d+" height="\d+"/, 'width="' + job.px + '" height="' + job.px + '"');
    await page.setContent('<html><body style="margin:0;background:transparent">' + svg + '</body></html>');
    await page.screenshot({ path: job.png, omitBackground: true, clip: { x: 0, y: 0, width: job.px, height: job.px } });
    await page.close();
  }
  await browser.close();
})().catch(error => { console.error(error.message); process.exit(1); });
"""


def write_favicon_ico(frames: list[Path], target: Path) -> None:
    """One .ico holding each PNG frame unchanged, smallest first."""
    from PIL import Image

    images = [Image.open(frame).convert("RGBA") for frame in frames]
    largest = max(images, key=lambda image: image.width)
    largest.save(target, format="ICO", sizes=[(image.width, image.height) for image in images],
                 append_images=[image for image in images if image is not largest])


def rasterise(jobs: list[dict]) -> None:
    node_modules = subprocess.run(["npm", "root", "-g"], check=True, capture_output=True, text=True).stdout.strip()
    with tempfile.TemporaryDirectory() as scratch:
        script, listing = Path(scratch) / "rasterise.js", Path(scratch) / "jobs.json"
        script.write_text(RASTERISE_JS, encoding="utf-8")
        listing.write_text(json.dumps(jobs), encoding="utf-8")
        subprocess.run(["node", str(script), str(listing)], check=True, env={**os.environ, "NODE_PATH": node_modules})

def ios_icon(design: Design) -> bytes:
    with tempfile.TemporaryDirectory() as scratch:
        svg = Path(scratch) / "square.svg"
        png = Path(scratch) / "AppIcon.png"
        svg.write_text(design.svg("square"), encoding="utf-8")
        rasterise([{"svg": str(svg), "px": 1024, "png": str(png)}])
        return png.read_bytes()


def write_assets(design: Design, assets: Path, font_path: Path) -> None:
    (assets / "svg").mkdir(parents=True, exist_ok=True)
    svgs = {kind: assets / "svg" / f"melopresto-logo-{kind}.svg" for kind in ("square", "round", "foreground", "monochrome")}
    for kind, path in svgs.items():
        path.write_text(design.svg(kind), encoding="utf-8")

    jobs = []
    def job(kind: str, px: int, relative: str) -> None:
        target = assets / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        jobs.append({"svg": str(svgs[kind]), "px": px, "png": str(target)})

    for density, px in LAUNCHER_PX.items():
        job("square", px, f"android/mipmap-{density}/ic_launcher.png")
        job("round", px, f"android/mipmap-{density}/ic_launcher_round.png")
    for density, px in FOREGROUND_PX.items():
        job("foreground", px, f"android/mipmap-{density}/ic_launcher_foreground.png")
        job("monochrome", px, f"android/mipmap-{density}/ic_launcher_monochrome.png")
    job("square", 512, "play-store/melopresto-logo-512.png")
    for px in GENERAL_PX:
        job("square", px, f"png/melopresto-logo-{px}.png")
        job("round", px, f"png/melopresto-logo-round-{px}.png")
    for name, px in WEB_PX.items():
        job("square", px, f"web/{name}")

    for relative, text in android_resources(design).items():
        target = assets / "android" / "res" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    rasterise(jobs)
    with tempfile.TemporaryDirectory() as scratch:
        # macOS icon file, for any desktop use of the same artwork.
        if shutil.which("iconutil"):
            iconset = Path(scratch) / "MeloPresto.iconset"
            iconset.mkdir()
            for size in (16, 32, 128, 256, 512):
                for factor in (1, 2):
                    name = f"icon_{size}x{size}" + ("@2x" if factor == 2 else "") + ".png"
                    shutil.copyfile(assets / f"png/melopresto-logo-{size * factor}.png", iconset / name)
            (assets / "macos").mkdir(exist_ok=True)
            subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(assets / "macos/MeloPresto.icns")], check=True)

    # A website's favicon set: the SVG for browsers that take one, a .ico of
    # the 16, 32 and 48 pixel PNGs for the rest, and the touch and app icons.
    shutil.copyfile(svgs["square"], assets / "web/favicon.svg")
    write_favicon_ico([assets / f"png/melopresto-logo-{px}.png" for px in FAVICON_ICO_PX], assets / "web/favicon.ico")

    (assets / "README.md").write_text(readme(design, font_path), encoding="utf-8")
    print(f"wrote {len(svgs)} SVG masters, {len(jobs)} PNG files, the favicon set and the Android resources to {assets}")


def readme(design: Design, font_path: Path) -> str:
    return f"""# Logo of the MeloPresto™ Music System

These files are generated. Do not edit them; rerun the generator.

The logo is one canonical MeloPresto button labelled {design.label}: the letters "{LETTERS}" with the version number of the MeloPresto Music System, {design.version}, as a subscript, placed as a button-field places a note name with its octave number. The outline and the label are rosewood (`{ROSEWOOD}`), the button's interior is bone (`{BONE}`) and the ground is brass (`{BRASS}`). MeloPresto™ Jammer uses the logo as its application icon, and a website uses it as its favicon.

## Source

- Generator: `tools/generate_melopresto_logo.py` in the `melopresto` repository, run from the repository root as `python3 tools/generate_melopresto_logo.py --version {design.version} --assets-dir <this folder>`.
- Button outline and version subscript: the Kernel, read through `melo-api` by `tools/melopresto_logo_geometry` (`cargo run -p melopresto-logo-geometry -- {design.version}`), so the button is the canonical outline and the subscript is the Kernel's.
- Label typeface: {design.font_name}, the face Android draws the app's own note names in ({design.font_license}), read from `{font_path}` and written as outlines.

## Files

- `svg/melopresto-logo-square.svg`: the full logo on its brass ground. The master for every square export.
- `svg/melopresto-logo-round.svg`: the same, cut to a circle.
- `svg/melopresto-logo-foreground.svg`: the button and label alone on the 108 dp Android adaptive-icon grid (the launcher shows the central 72 dp and applies its own mask).
- `svg/melopresto-logo-monochrome.svg`: outline and label in one colour, for Android themed icons.
- `png/`: square and round logos at 16, 32, 48, 64, 128, 256, 512 and 1024 pixels.
- `web/`: a website's favicon set: `favicon.svg` (the square master), `favicon.ico` (the 16, 32 and 48 pixel PNGs), `apple-touch-icon.png` (180 pixels), and `icon-192.png` and `icon-512.png` for a web app manifest.
- `android/res/`: the resources MeloPresto™ Jammer ships (adaptive icon definition, vector foreground and monochrome layers, brass background colour). The same files are in the app module.
- `android/mipmap-*/`: PNG launcher icons at 48, 72, 96, 144 and 192 pixels (square and round), and the foreground and monochrome layers at 108, 162, 216, 324 and 432 pixels, for tools that want bitmaps.
- `play-store/melopresto-logo-512.png`: the 512 pixel icon Google Play asks for. Google Play applies its own rounded mask.
- `macos/MeloPresto.icns`: the square logo as a macOS icon file.

At 16 pixels the label does not resolve; the outline and the three colours still show. The label reads from 32 pixels.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", type=int, default=0,
                        help="version number of the MeloPresto Music System, written as the subscript (default 0)")
    parser.add_argument("--assets-dir", help="also write the full asset set (SVG masters, PNG exports, favicon set, README) here")
    parser.add_argument("--font", help="path to Roboto-Medium.ttf (default: the Android SDK's copy)")
    parser.add_argument("--check", action="store_true", help="fail if the app's tracked icon resources are out of date")
    args = parser.parse_args()
    if args.version < 0:
        parser.error("--version must be a whole number from 0 up")

    font_path = find_font(args.font)
    design = Design(kernel_geometry(args.version), font_path)
    resources = android_resources(design)
    icon = ios_icon(design)
    if args.check:
        stale = [name for name, text in resources.items()
                 if not (APP_RES / name).exists() or (APP_RES / name).read_text(encoding="utf-8") != text]
        if not IOS_ICON.exists() or IOS_ICON.read_bytes() != icon:
            stale.append(str(IOS_ICON.relative_to(ROOT)))
        if stale:
            sys.exit("MeloPresto Jammer icon resources are out of date: " + ", ".join(stale))
        print("MeloPresto Jammer icon resources match the generator")
        return
    for name, text in resources.items():
        target = APP_RES / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    print(f"wrote {len(resources)} Android resource files to {APP_RES}")
    IOS_ICON.write_bytes(icon)
    print(f"wrote iOS icon to {IOS_ICON}")
    if args.assets_dir:
        write_assets(design, Path(args.assets_dir), font_path)


if __name__ == "__main__":
    main()
