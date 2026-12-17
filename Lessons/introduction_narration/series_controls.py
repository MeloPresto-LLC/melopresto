# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The Proceed button every narrated introduction page shares, and the series order it follows.

Lessons/series.json lists the pages in order. Every page's builder calls `apply(html, file)` on the page it has made:
it puts a Proceed button after Start again and a script before </body>. Proceed is disabled until the viewer is at the
page's last step and nothing on the page still plays: no narration, sung note, video or other sound, whether the
viewer reached that step by Play or by Next. A Pause pressed on the last step keeps it disabled until that step has
played to its end. Proceed opens the next page of the series at its first step; on the last page it opens the index
page, The_MeloPresto_Music_System.html.

Proceed opens the next page with the marker `?proceed=1`. A page opened with it plays from step 1 by itself, as Play
would (owner, 2026-11-28); a page opened any other way (from the index page, or a typed address) waits for Play. The
page first plays a short silent sound to learn whether the browser lets it start sound without a click on the page; if
the browser refuses, a large Continue button covers the page, and one click on it starts Play. The page removes the
marker from its address, so that reloading it does not start it again.

A page whose counter does not say when it is at its end (a page of several lessons, each with its own "Step X of Y")
defines `window.MELO_SERIES_PAGE = { atLast: () => boolean, busy: () => boolean }`; `busy` adds sounds the page plays
outside media elements, such as Web Audio.

The links are relative. A page in its folder under Lessons/ links to `../<folder>/<next page>`; the same page copied
into one flat folder with the others (the previews) links to `<next page>`.
"""
import json
import pathlib
import re
import series_credits

SERIES = pathlib.Path(__file__).resolve().parent.parent / "series.json"


def load() -> dict:
    return json.loads(SERIES.read_text(encoding="utf-8"))


def neighbours(file: str) -> tuple:
    """The page's own entry, and the entry Proceed opens (the index page after the last)."""
    series = load()
    files = [page["file"] for page in series["pages"]]
    if file not in files:
        raise SystemExit(f"{file} is not in {SERIES.name}")
    i = files.index(file)
    after = series["pages"][i + 1] if i + 1 < len(files) else {"file": series["index"], "dir": "", "title": series["title"]}
    return series["pages"][i], after


SCRIPT = r"""<script>
// The Proceed button (Lessons/introduction_narration/series_controls.py; the order is Lessons/series.json).
(() => {
  "use strict";
  const SELF = __SELF__, NEXT = __NEXT__;
  const proceed = document.getElementById("proceed");
  // Every media element the page plays, whether or not it stands in the document.
  const media = new Set();
  const play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function (...args) { media.add(this); return play.apply(this, args); };
  // Every Web Audio source the page starts, while it sounds (its context running and the source not yet ended).
  const sources = new Set();
  // (AudioBufferSourceNode has a start of its own, in front of AudioScheduledSourceNode's.)
  for (const kind of [window.AudioScheduledSourceNode, window.AudioBufferSourceNode]) {
    if (!kind || !Object.prototype.hasOwnProperty.call(kind.prototype, "start")) continue;
    const begin = kind.prototype.start;
    kind.prototype.start = function (...args) { sources.add(this); this.addEventListener("ended", () => sources.delete(this)); return begin.apply(this, args); };
  }
  const hooks = () => window.MELO_SERIES_PAGE || {};
  const bar = proceed.closest(".controls") || proceed.parentElement;
  const playButton = () => [...bar.querySelectorAll("button")].find(b => /^(Play|Pause)$/.test(b.textContent.trim()));
  const counter = () => {
    const e = [...bar.querySelectorAll("*")].find(e => e.children.length === 0 && /^Step \d+ of \d+$/.test(e.textContent.trim()));
    return e ? e.textContent.trim().match(/\d+/g).map(Number) : null;
  };
  const atLast = () => { if (hooks().atLast) return hooks().atLast(); const c = counter(); return !!c && c[0] === c[1]; };
  const sounding = () => [...media, ...document.querySelectorAll("audio, video")].some(m => !m.loop && !m.paused && !m.ended)
    || [...sources].some(n => n.context.state === "running");
  const busy = () => (playButton() || {}).textContent === "Pause" || sounding() || (hooks().busy ? !!hooks().busy() : false);
  // A Pause on the last step: that step has not ended.
  let cut = false, quiet = 0;
  document.addEventListener("click", e => {
    const b = playButton();
    if (b && e.target instanceof Node && b.contains(e.target)) cut = b.textContent.trim() === "Pause" && atLast();
  }, true);
  const tick = () => {
    if (!atLast()) { cut = false; quiet = 0; proceed.disabled = true; return; }
    if (busy()) { quiet = 0; proceed.disabled = true; return; }
    quiet += 1;
    proceed.disabled = cut || quiet < 3;
  };
  setInterval(tick, 200);
  const here = decodeURIComponent(location.pathname);
  const nested = here.endsWith("/" + SELF.dir + "/" + SELF.file);
  const href = nested ? "../" + (NEXT.dir ? NEXT.dir + "/" : "") + NEXT.file : NEXT.file;
  proceed.title = "Next: " + NEXT.title;
  // The next page plays by itself when it is opened by Proceed (the index page has nothing to play).
  const target = NEXT.dir ? href + "?proceed=1" : href;
  proceed.addEventListener("click", () => { if (!proceed.disabled) location.href = target; });
  const series = window.MELO_SERIES = { self: SELF, next: NEXT, href: target, atLast, busy, sounding, enabled: () => !proceed.disabled, arrived: false, autoplay: null };

  // ---- Arrival by Proceed: play from step 1 by itself ----
  if (new URLSearchParams(location.search).get("proceed") !== "1") return;
  series.arrived = true;
  try { history.replaceState(null, "", location.pathname + location.hash); } catch (error) { /* a page without an address of its own */ }
  const start = () => { const b = playButton(); if (b && b.textContent.trim() === "Play") b.click(); };
  // A tenth of a second of silence: whether it may play says whether the browser lets this page start sound by itself.
  const silence = () => {
    const n = 800, bytes = new Uint8Array(44 + n), view = new DataView(bytes.buffer), text = (at, s) => [...s].forEach((c, i) => { bytes[at + i] = c.charCodeAt(0); });
    text(0, "RIFF"); view.setUint32(4, 36 + n, true); text(8, "WAVEfmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
    view.setUint32(24, 8000, true); view.setUint32(28, 8000, true); view.setUint16(32, 1, true); view.setUint16(34, 8, true); text(36, "data"); view.setUint32(40, n, true);
    bytes.fill(128, 44);
    return URL.createObjectURL(new Blob([bytes], { type: "audio/wav" }));
  };
  const allowed = async () => { try { const a = new Audio(silence()); await play.call(a); a.pause(); return true; } catch (error) { return false; } };
  const ask = () => {
    const cover = document.createElement("div");
    cover.id = "melo-continue";
    cover.style.cssText = "position:fixed;inset:0;z-index:2147483647;display:flex;align-items:center;justify-content:center;background:rgba(251,248,241,0.72)";
    const go = document.createElement("button");
    go.type = "button"; go.textContent = "Continue";
    go.style.cssText = "font:700 clamp(1.4rem,6vmin,2.4rem) Helvetica,Arial,sans-serif;padding:0.7em 1.6em;border-radius:14px;border:2px solid #4A2220;background:#4A2220;color:#F6EFE2;cursor:pointer;box-shadow:0 6px 24px rgba(0,0,0,0.25)";
    cover.appendChild(go);
    cover.addEventListener("click", () => { cover.remove(); start(); });
    document.body.appendChild(cover);
    go.focus();
  };
  window.addEventListener("load", () => setTimeout(async () => {
    series.autoplay = (await allowed()) ? "played" : "continue";
    if (series.autoplay === "played") start(); else ask();
  }, 400));
})();
</script>
"""


def apply(html: str, file: str) -> str:
    """The page with a Proceed button after Start again and the script that runs it."""
    me, after = neighbours(file)
    again = list(re.finditer(r"<button\b[^>]*>Start again</button>", html))
    if len(again) != 1:
        raise SystemExit(f"{file}: the page must hold one Start again button, not {len(again)}")
    if 'id="proceed"' in html:
        raise SystemExit(f"{file}: the page already holds a Proceed button")
    end = again[0].end()
    html = html[:end] + '\n    <button id="proceed" type="button" disabled>Proceed</button>' + html[end:]
    data = lambda entry: json.dumps({"file": entry["file"], "dir": entry["dir"], "title": entry["title"]}, ensure_ascii=False).replace("</", "<\\/")
    script = SCRIPT.replace("__SELF__", data(me)).replace("__NEXT__", data(after))
    at = html.rfind("</body>")
    if at < 0:
        raise SystemExit(f"{file}: the page has no </body>")
    return series_credits.presentation(html[:at] + script + html[at:])


def restamp(html: str, file: str) -> str:
    """A built page with its Proceed script replaced by the current one (the current order of series.json and the
    current behaviour), for copies such as the previews; the page's own build is not run again."""
    head = "<script>\n// The Proceed button (Lessons/introduction_narration/series_controls.py"
    at = html.find(head)
    if at < 0 or html.count(head) != 1:
        raise SystemExit(f"{file}: the page holds no single Proceed script")
    end = html.index("</script>\n", at) + len("</script>\n")
    me, after = neighbours(file)
    data = lambda entry: json.dumps({"file": entry["file"], "dir": entry["dir"], "title": entry["title"]}, ensure_ascii=False).replace("</", "<\\/")
    return series_credits.presentation(html[:at] + SCRIPT.replace("__SELF__", data(me)).replace("__NEXT__", data(after)) + html[end:])
