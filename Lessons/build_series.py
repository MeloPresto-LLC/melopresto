#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/The_MeloPresto_Music_System.html and Credits.html, the index and credits of the narrated introduction:
a link to every page, in series order, with its running time. The links are relative, so the page works opened from
disk. Its colours and type follow the MeloPresto website's design tokens.

With --previews <folder>, it also copies every built page of the series, with the current Proceed script, into that one folder, beside an index page
whose links point to the copies (each page's Proceed button finds its neighbour there too).

Usage, from the repository root:
    python3 Lessons/build_series.py [--previews <folder>]
"""
import argparse
import html
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
SERIES = HERE / "series.json"
sys.path.insert(0, str(HERE / "introduction_narration"))
import series_controls  # noqa: E402
import series_credits  # noqa: E402

PAGE = """<!doctype html>
<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
Built by Lessons/build_series.py from the series metadata and attribution sources. Do not edit the built page.
-->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="The narrated introduction to the MeloPresto Music System, page by page.">
<title>__TITLE__</title>
<style>
  /* The MeloPresto website's design tokens (its design-system tokens.json). */
  :root { --rosewood: #4A2220; --brass: #A8813A; --ground: #FAF5E9; --surface: #FFFDF8; --ink: #2B1A12; --ink-muted: #56514A;
    --ink-label: #6F6353; --link: #8A6A2E; --accent: #A8813A; --line: #E4D8C0; --focus: #4A2220;
    --font-display: "Archivo", "Helvetica Neue", Arial, sans-serif; --font-body: "Work Sans", system-ui, sans-serif;
    --font-mono: "DM Mono", ui-monospace, Menlo, monospace; color-scheme: light; }
  @media (prefers-color-scheme: dark) {
    :root { --ground: #4A2220; --surface: #5C2B2E; --ink: #F6EFE2; --ink-muted: #E4D8C0; --ink-label: #C7AB86; --link: #C9A44C;
      --accent: #C9A44C; --line: #6A3B38; --focus: #F6EFE2; color-scheme: dark; }
  }
  * { box-sizing: border-box; }
  html { -webkit-text-size-adjust: 100%; }
  body { margin: 0; background: var(--ground); color: var(--ink); font-family: var(--font-body); font-size: 15px; line-height: 1.6; }
  main { max-width: 1080px; margin: 0 auto; padding: 48px max(16px, env(safe-area-inset-left, 0px)) 96px; }
  @media (min-width: 720px) { main { padding-left: 56px; padding-right: 56px; } }
  h1 { font-family: var(--font-display); font-size: clamp(28px, 6vw, 40px); font-weight: 600; line-height: 1.15; margin: 0 0 8px; }
  .lede { color: var(--ink-muted); margin: 0 0 32px; max-width: 64ch; }
  ol { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--line); }
  li { border-bottom: 1px solid var(--line); }
  li a { display: grid; grid-template-columns: 2.2em 1fr auto; gap: 12px; align-items: baseline; padding: 14px 4px; color: var(--ink); text-decoration: none; }
  li a:hover .name { color: var(--link); text-decoration: underline; text-underline-offset: 0.15em; }
  :focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
  .number { font-family: var(--font-mono); font-size: 12px; color: var(--ink-label); }
  .name { font-family: var(--font-display); font-size: clamp(16px, 3.6vw, 19px); font-weight: 600; }
  .time { font-family: var(--font-mono); font-size: 12px; color: var(--ink-label); white-space: nowrap; }
  .total { display: flex; justify-content: space-between; padding: 14px 4px; font-family: var(--font-mono); font-size: 12px; color: var(--ink-label); }
  a { color: var(--link); }
  .credits-link { display: inline-block; padding: 12px 4px; }
  .credit-text { max-width: 76ch; overflow-wrap: anywhere; }
</style>
</head>
<body>
<main>
  <h1>__TITLE__</h1>
  <p class="lede">A narrated introduction to the MeloPresto™ Music System, in __COUNT__ animatics. Each plays its own sound; when one ends, its Proceed button opens the next.</p>
  <ol>
__ITEMS__
  </ol>
  <p class="total"><span>All __COUNT__ animatics</span><span>__TOTAL__</span></p>
  <a class="credits-link" href="Credits.html">Credits</a>
</main>
</body>
</html>
"""


def seconds(time: str) -> int:
    minutes, rest = time.split(":")
    return int(minutes) * 60 + int(rest)


def index(series: dict, flat: bool) -> str:
    items = []
    for n, page in enumerate(series["pages"], 1):
        href = page["file"] if flat else f"{page['dir']}/{page['file']}"
        items.append(f'    <li><a href="{html.escape(href, quote=True)}"><span class="number">{n:02d}</span>'
                     f'<span class="name">{html.escape(page["title"])}</span>'
                     f'<span class="time" aria-label="running time">{page["running_time"]}</span></a></li>')
    total = sum(seconds(p["running_time"]) for p in series["pages"])
    text = PAGE.replace("__TITLE__", html.escape(series["title"])).replace("__COUNT__", str(len(series["pages"])))
    return text.replace("__ITEMS__", "\n".join(items)).replace("__TOTAL__", f"{total // 60}:{total % 60:02d}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--previews", type=pathlib.Path, help="copy every built page and a flat index page into this folder")
    parser.add_argument("--restamp", action="store_true", help="refresh shared controls and credits presentation in already-built series pages")
    args = parser.parse_args()
    series = json.loads(SERIES.read_text(encoding="utf-8"))
    out = HERE / series["index"]
    out.write_text(index(series, flat=False), encoding="utf-8")
    credit_body = '<h1>Credits</h1>\n<p><a href="' + html.escape(series["index"], quote=True) + '">Back to animatics</a></p>\n'
    for title, entries in series_credits.sections():
        credit_body += '<section><h2>' + html.escape(title) + '</h2>\n' + '\n'.join('<p class="credit-text">' + entry + '</p>' for entry in entries) + '</section>\n'
    credits = PAGE.replace("__TITLE__", "Animatics — Credits")
    start, end = credits.index("<main>"), credits.index("</main>")
    credits = credits[:start] + "<main>\n" + credit_body + credits[end:]
    (HERE / series_credits.FILE).write_text(credits, encoding="utf-8")
    if args.restamp:
        for page in series["pages"]:
            built = HERE / page["dir"] / page["file"]
            if not built.exists():
                sys.exit(f"not built: {built}")
            built.write_text(series_controls.restamp(built.read_text(encoding="utf-8"), page["file"]), encoding="utf-8")
    print(f"wrote Lessons/{series['index']}: {len(series['pages'])} pages")
    if args.previews:
        missing = [f"{p['dir']}/{p['file']}" for p in series["pages"] if not (HERE / p["dir"] / p["file"]).exists()]
        if missing:
            sys.exit("not built: " + ", ".join(missing))
        args.previews.mkdir(parents=True, exist_ok=True)
        # Each copy carries the current Proceed script (series_controls.restamp), whenever its page was last built.
        for page in series["pages"]:
            built = (HERE / page["dir"] / page["file"]).read_text(encoding="utf-8")
            (args.previews / page["file"]).write_text(series_controls.restamp(built, page["file"]), encoding="utf-8")
        (args.previews / series["index"]).write_text(index(series, flat=True), encoding="utf-8")
        (args.previews / series_credits.FILE).write_text(credits, encoding="utf-8")
        print(f"copied {len(series['pages'])} pages and the index page into {args.previews}")


if __name__ == "__main__":
    main()
