# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Shared credits presentation and the original attribution sources for the series."""
import ast
import html
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent.parent
FILE = "Credits.html"
STYLE = '<style id="melo-series-credits">#credit, #note { display: none !important; }</style>'


def presentation(page: str) -> str:
    """Keep playback's data containers, but give credits no screen space.

    Hosted documents need the same rule: a parent's style cannot reach a frame.
    This is shared by fresh builds and restamped distribution copies.
    """
    page = re.sub(r'<style id="melo-series-credits">.*?</style>\s*', '', page, flags=re.S)
    page = re.sub(r'srcdoc="([^"]*)"', lambda m: 'srcdoc="' + html.escape(presentation(html.unescape(m[1])), quote=True) + '"', page)
    if "</head>" not in page:
        raise ValueError("animatic has no head for its shared presentation rule")
    return page.replace("</head>", STYLE + "\n</head>", 1)


def labels(folder: str) -> dict:
    """Read the two established caption-file formats without loading media builders."""
    result, section = {}, None
    for line in (HERE / folder / "captions.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
        elif line and not line.startswith("#") and ": " in line:
            key, value = line.split(": ", 1)
            if key == "label" and section:
                result[section] = value
            else:
                result[key] = value
    return result


def literal(file: str, name: str):
    """Reuse a builder's literal source links without importing its build dependencies."""
    for node in ast.parse((HERE / file).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(f"missing attribution source {file}: {name}")


def linked(text: str, phrase: str, url: str) -> str:
    if text.count(phrase) != 1:
        raise ValueError(f"credit must contain its linked phrase once: {phrase}")
    before, after = text.split(phrase)
    return html.escape(before) + f'<a href="{html.escape(url, quote=True)}">{html.escape(phrase)}</a>' + html.escape(after)


def sections() -> list:
    # This original notice includes authorship, licence, changes and endorsement.
    template = (HERE / "jammer_first_lessons/Jammer_First_Lessons.template.html").read_text(encoding="utf-8")
    notice = re.search(r'<p id="credit">(.*?)</p>', template, re.S).group(1)
    for url in ["freesound.org/people/digifishmusic/packs/2576", "creativecommons.org/licenses/by/4.0"]:
        notice = notice.replace(url, f'<a href="https://{url}">{url}</a>')
    result = [("Narration and sung notes", [notice]),
              ("Notation and diagrams", ["Notation: MeloPresto Score. Note-buttons, triads, intervals and geometry: the MeloPresto Kernel."])]
    words = labels("instruments")
    sources = literal("instruments/build_instruments_page.py", "CREDITS")
    result.append(("Instruments", [linked(words[f"credit.{key}"], words[f"credit.{key}.link"], url) for key, url in sources.items()]))
    words = labels("other_tunings")
    entries = [html.escape(words["label.canon-credit"])]
    for source in literal("other_tunings/build_other_tunings.py", "VIDEO_STEPS").values():
        entries.append(linked(words[source["credit"]], words[source["credit_link"]], source["url"]))
    result.append(("Other tunings", entries))
    words = labels("brain_geometry")
    result.append(("The geometry the brain uses", [linked(words["label.video-credit"], words["label.video-credit-link"], literal("brain_geometry/build_brain_geometry.py", "VIDEO_PAGE"))]))
    return result
