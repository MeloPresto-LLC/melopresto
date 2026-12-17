#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/staff_cross_field/Staff_Across_Field_and_Brain_Geometry.html: one page of the narrated introduction
series (Lessons/series.json), "The staff laid across the button-field, and the geometry the brain uses".

1. Builds the two pages it hosts, each with its own builder and unchanged: Staff_Across_Field.html
   (build_staff_across_field.py) and Brain_Geometry.html (Lessons/brain_geometry/build_brain_geometry.py, which reads
   the third-party video from --media or MELO_INTRO_MEDIA).
2. Embeds each, whole, in Staff_Across_Field_and_Brain_Geometry.template.html as the document of its own frame, with
   two additions: a line that lets the host page know every sound the hosted page plays, and a style that hides the
   hosted page's own title and controls (the host page shows the title once and one row of controls for both).
3. Adds the series' Proceed button (Lessons/introduction_narration/series_controls.py).

The built page embeds third-party video, so Git ignores it; it is kept in the previews.

Usage, from the repository root:
    MELO_INTRO_MEDIA=<third-party media folder> python3 Lessons/staff_cross_field/build_staff_and_brain.py [--no-build]
"""
import argparse
import html as markup
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "introduction_narration"))
import series_controls  # noqa: E402

TEMPLATE = HERE / "Staff_Across_Field_and_Brain_Geometry.template.html"
OUTPUT = HERE / "Staff_Across_Field_and_Brain_Geometry.html"
PARTS = {
    "__STAFF_SRCDOC__": (HERE / "build_staff_across_field.py", HERE / "Staff_Across_Field.html"),
    "__BRAIN_SRCDOC__": (HERE.parent / "brain_geometry" / "build_brain_geometry.py", HERE.parent / "brain_geometry" / "Brain_Geometry.html"),
}
# Put at the head of each hosted page: every media element it plays, whether or not it stands in its document; and its
# own title and controls hidden (the checks of the hosted pages remove this style to press the page's own buttons).
HOSTED = ('<script>window.__MELO_MEDIA__ = new Set(); (() => { const play = HTMLMediaElement.prototype.play; '
          'HTMLMediaElement.prototype.play = function (...a) { window.__MELO_MEDIA__.add(this); return play.apply(this, a); }; })();</script>\n'
          '<style id="melo-hosted">main > h1, main > .controls { display: none !important; }</style>\n')


def hosted(page: str, name: str) -> str:
    at = page.find("<head>")
    if at < 0:
        sys.exit(f"{name} has no <head>")
    at += len("<head>")
    return page[:at] + "\n" + HOSTED + page[at:]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-build", action="store_true", help="use the two hosted pages as they are built already")
    parser.add_argument("--media", type=pathlib.Path, default=os.environ.get("MELO_INTRO_MEDIA"), help="the third-party media folder, outside this repository (default: $MELO_INTRO_MEDIA)")
    args = parser.parse_args()
    if not args.no_build:
        if not args.media:
            sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
        for builder, _ in PARTS.values():
            command = [sys.executable, str(builder)] + (["--media", str(args.media)] if "brain" in builder.name else [])
            if subprocess.run(command, cwd=ROOT).returncode != 0:
                sys.exit(f"{builder.name} failed")
    me, _ = series_controls.neighbours(OUTPUT.name)
    page = TEMPLATE.read_text(encoding="utf-8")
    for placeholder, (_, built) in PARTS.items():
        if page.count(placeholder) != 1:
            sys.exit(f"the template must hold {placeholder} once")
        page = page.replace(placeholder, markup.escape(hosted(built.read_text(encoding="utf-8"), built.name), quote=True))
    if page.count("__TITLE__") != 2:
        sys.exit("the template must hold __TITLE__ twice")
    page = page.replace("__TITLE__", markup.escape(me["title"]))
    # The Proceed button and the series order (Lessons/series.json).
    page = series_controls.apply(page, OUTPUT.name)
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({len(page.encode('utf-8')) / 1e6:.2f} MB): {', '.join(b.name for _, b in PARTS.values())}, one after the other")


if __name__ == "__main__":
    main()
