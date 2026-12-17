#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/other_tunings/Other_Tunings.html: section 3 of the introduction, "Other tunings".

A narrated animatic of nine steps, one for each sentence of the owner's script in captions.txt. Every step shows the
One fingering page's tuning slider, each tuning's name at the left of the track and its culture-instrument-author
labels at the right, the current tuning's labels highlighted:

1. [tunings.slider]   the slider at 12-edo;
2. [tunings.meantone] the knob glides to 31-edo as the sentence starts;
3. [tunings.standard] the sentence; then the opening of Pachelbel's Canon in D in MeloPresto Score's notation, in
                      31-edo, played on MeloPresto Sound Pipes, each note lit as it sounds and a playhead moving;
4. [tunings.after]    the sentence (the knob stays at 31-edo);
5. [tunings.other]    the sentence;
6. [tunings.slendro]  the knob moves to 5-edo as the sentence starts;
7. [tunings.buganda]  the sentence; then the whole of Steven Sutipen's Slendro video, with its own sound, and beside it
                      the notation of its melody in 5-edo playing silently in step: under the 5-edo melody, then under
                      the traditional one;
8. [tunings.seven]    the knob slides down to 7-edo as the sentence starts; then an excerpt of the video of Venancio
                      Mbande's timbila orchestra, with its own sound, and its notation in 7-edo in MeloPresto's solfa
                      names playing silently in step, by the same mechanism as step 7;
9. [tunings.all]      the sentence.

Sources of everything the page shows and sounds:

- Every word and every link: captions.txt beside this file (this script refuses a sentence holding "too").
- The tunings and their widths of the M5: Lessons/crescent_clef_satb/music.json (`tuning_bars`), the file the One
  fingering page is built from, so that the slider is the same slider.
- The narration: narration-script.json (written from captions.txt by
  Lessons/introduction_narration/make_narration_scripts.py) and its recordings in the owner's cloned voice in
  narration/, read and checked by Lessons/crescent_clef_satb/narration.py: a step whose recording is missing, stale or
  heard to differ stops the build.
- The Canon: a working directory written by meantone/build_meantone.py (canon_page.svg, canon.mp3, timing.json).
- The Slendro notation: a working directory written by slendro_notation/build_slendro_notation.py (slendro_page.svg,
  timing.json, whose times follow the video's sound).
- The timbila notation: a working directory written by timbila_notation/build_timbila_notation.py (timbila_page.svg in
  two systems, timing.json).
- The videos: other_tunings/slendro_5edo_vs_traditional.mp4 and other_tunings/timbila/timbila_excerpt.mp4 (cut by
  timbila_video/prepare_timbila_video.py) in the third-party media folder named by --media or MELO_INTRO_MEDIA
  (third-party, never in this repository). This script converts each once to a smaller copy for the page (its longer
  side at most 960 pixels, at most 30 frames a second, AAC sound) beside it, checks that the copy's sound lies where
  the original's does, and embeds the copy. The built page therefore holds third-party media and is never committed (.gitignore).

Usage, from the repository root:
    MELO_INTRO_MEDIA=<third-party media folder> python3 Lessons/other_tunings/build_other_tunings.py
        [--notation canon=<dir>] [--notation slendro=<dir>] [--notation timbila=<dir>]
    NODE_PATH=$(npm root -g) node Lessons/other_tunings/verify_other_tunings.js Lessons/other_tunings/Other_Tunings.html <directory for pictures>

The working directories default to other_tunings_meantone/, other_tunings_slendro/ and other_tunings_timbila/ in the
workspace's Temp folder (the folder beside GitHub/ that holds Temp/).
"""
import argparse
import base64
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys

import numpy

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "crescent_clef_satb"))
import narration as voice  # noqa: E402
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "introduction_narration"))
import series_controls  # noqa: E402

MUSIC = HERE.parent / "crescent_clef_satb" / "music.json"
TEMPLATE = HERE / "Other_Tunings.template.html"
OUTPUT = HERE / "Other_Tunings.html"
NARRATION_SCRIPT = "narration-script.json"

STEPS = ["tunings.slider", "tunings.meantone", "tunings.standard", "tunings.after", "tunings.other", "tunings.slendro",
         "tunings.buganda", "tunings.seven", "tunings.all"]
# The owner's stage directions: the tuning the knob moves to as a step's sentence starts (it stays there after).
MOVES = {"tunings.slider": "12-edo", "tunings.meantone": "31-edo", "tunings.slendro": "5-edo", "tunings.seven": "7-edo"}
LABELS = ["label.narration-note", "label.canon-credit", "label.slendro-credit", "label.slendro-credit-link", "label.timbila-credit", "label.timbila-credit-link"]

# The Canon, shown and played after the sentence of [tunings.standard].
CANON = {"step": "tunings.standard", "name": "canon", "notation": "canon", "svg": "canon_page.svg", "audio": "canon.mp3",
         "source": HERE / "meantone" / "music.json", "credit": "label.canon-credit"}

# The video steps. Each plays a video of the third-party media folder, whole, with its own sound, after its step's
# sentence, while its notation plays silently in step with it. A notation is a working directory written by a notation
# builder: a page SVG (MeloPresto Score's marks) and timing.json, whose notes carry their notehead's box ("head") and
# either one onset ("on", seconds in the video) or an onset in each pass of the music ("onsets": {pass: seconds});
# "off" (or the next onset of the pass, or the start of a stop of the music, "stops") ends a note's light. A notation in
# several systems ("systems", each note's "system") is shown one system at a time, the system of the note sounding.
# "source" is the transcription the notation is made from: a notation older than it is refused.
VIDEO_STEPS = {
    "tunings.buganda": {"name": "slendro", "video": "other_tunings/slendro_5edo_vs_traditional.mp4", "notation": "slendro", "svg": "slendro_page.svg",
                        "source": "other_tunings/transcription.json", "credit": "label.slendro-credit", "credit_link": "label.slendro-credit-link",
                        "url": "https://www.youtube.com/shorts/u3JdMYRyG-E"},
    # The owner's choice for 7-edo (2026-11-27): "Venancio Mbande - Chopi Timbila" (HiMLBLOZEN / Fragile Cultures), its
    # excerpt from 109.5 s of the source, cut and transcribed into the media folder's other_tunings/timbila/.
    "tunings.seven": {"name": "timbila", "video": "other_tunings/timbila/timbila_excerpt.mp4", "notation": "timbila", "svg": "timbila_page.svg",
                      "source": "other_tunings/timbila/transcription.json", "credit": "label.timbila-credit", "credit_link": "label.timbila-credit-link",
                      "url": "https://www.youtube.com/watch?v=oOWaJs8_Aac"},
}
# The copy of a video that the page embeds: its longer side at most VIDEO_SIDE pixels and its rate at most VIDEO_FPS
# frames a second (never raised), at this quality (the lettering stays sharp).
VIDEO_SIDE, VIDEO_FPS, VIDEO_CRF = 960, 30, 28
SCALE = f"scale=w='min({VIDEO_SIDE},iw)':h='min({VIDEO_SIDE},ih)':force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2"
ENCODE = ["-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-preset", "slow", "-crf", str(VIDEO_CRF), "-fpsmax", str(VIDEO_FPS),
          "-movflags", "+faststart", "-c:a", "aac", "-b:a", "96k", "-ac", "2"]
MOST_VIDEO_BYTES = 6_000_000
# The copy's sound may lie no further than this from the original's (the notation follows the sound).
MOST_SHIFT_SECONDS = 0.010
# Music is played no louder than the narration (EBU R 128 integrated loudness): its element's volume is lowered if need be.
NOTATION_DIRS = {"canon": "other_tunings_meantone", "slendro": "other_tunings_slendro", "timbila": "other_tunings_timbila"}


def sections() -> dict:
    """captions.txt by section: {section: {field: text or [texts]}}. A field given more than once is a list."""
    found, key = {}, None
    for line in (HERE / "captions.txt").read_text(encoding="utf-8").split("\n"):
        head = re.match(r"\[([a-z0-9.\-]+)\]$", line.strip())
        if head:
            key = head.group(1)
            found[key] = {}
        elif key and not line.startswith("#") and re.match(r"[a-z_]+: ", line):
            field, text = line.split(": ", 1)
            if field == "cite":
                found[key].setdefault(field, []).append(text.strip())
            else:
                found[key][field] = text.strip()
    return found


def workspace_temp() -> pathlib.Path:
    for parent in ROOT.parents:
        if (parent / "Temp").is_dir() and (parent / "GitHub").is_dir():
            return parent / "Temp"
    return ROOT.parent


def probe(path: pathlib.Path) -> dict:
    done = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,profile,width,height,pix_fmt,start_time:format=duration",
                           "-of", "json", str(path)], capture_output=True, text=True)
    if done.returncode != 0:
        sys.exit(f"cannot read {path.name}")
    return json.loads(done.stdout)


def mono(path: pathlib.Path, rate: int = 8000) -> numpy.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"], capture_output=True).stdout
    return numpy.frombuffer(raw, dtype=numpy.float32)


def shift_seconds(a: numpy.ndarray, b: numpy.ndarray, rate: int = 8000, most: float = 0.25) -> float:
    """How far b's sound lies after a's: the lag of the largest cross-correlation of their envelopes, within ±most s."""
    n = min(len(a), len(b))
    a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    size = 1 << (2 * n - 1).bit_length()
    corr = numpy.fft.irfft(numpy.fft.rfft(b, size) * numpy.conj(numpy.fft.rfft(a, size)), size)
    reach = int(most * rate)
    lags = numpy.concatenate([numpy.arange(0, reach + 1), numpy.arange(-reach, 0)])
    values = numpy.concatenate([corr[:reach + 1], corr[-reach:]])
    return float(lags[int(numpy.argmax(values))]) / rate


def page_video(media: pathlib.Path, spec: dict) -> dict:
    """The page's copy of a video: made beside the original if missing or older, checked, and embedded."""
    source = media / spec["video"]
    if not source.exists():
        sys.exit(f"the video of [{spec['name']}] is not in the media folder: {spec['video']}")
    # The copy's name carries its settings, so that a change of them makes a new copy.
    copy = source.parent / "page" / f"{source.stem}_page_{VIDEO_SIDE}_{VIDEO_FPS}_{VIDEO_CRF}.mp4"
    if not copy.exists() or copy.stat().st_mtime < source.stat().st_mtime:
        copy.parent.mkdir(exist_ok=True)
        done = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(source), "-vf", SCALE, *ENCODE, str(copy)], capture_output=True, text=True)
        if done.returncode != 0:
            sys.exit(f"could not convert {source.name}: {done.stderr[-800:]}")
    facts, original = probe(copy), probe(source)
    streams = {s["codec_type"]: s for s in facts["streams"]}
    v, a = streams.get("video", {}), streams.get("audio", {})
    if v.get("codec_name") != "h264" or v.get("pix_fmt") != "yuv420p" or v.get("width", 1) % 2 or a.get("codec_name") != "aac":
        sys.exit(f"{copy.name} is not H.264 yuv420p with even dimensions and AAC sound")
    seconds, whole = float(facts["format"]["duration"]), float(original["format"]["duration"])
    if abs(seconds - whole) > 0.1:
        sys.exit(f"{copy.name} lasts {seconds:.2f} s, the original {whole:.2f} s")
    size = copy.stat().st_size
    if size > MOST_VIDEO_BYTES:
        sys.exit(f"{copy.name} is {size} bytes, more than the page should embed ({MOST_VIDEO_BYTES})")
    shift = shift_seconds(mono(source), mono(copy))
    if abs(shift) > MOST_SHIFT_SECONDS:
        sys.exit(f"the sound of {copy.name} lies {shift * 1000:.0f} ms from the original's")
    return {"src": "data:video/mp4;base64," + base64.b64encode(copy.read_bytes()).decode("ascii"), "seconds": round(seconds, 3),
            "width": v["width"], "height": v["height"], "bytes": size, "shift": shift, "lufs": voice.loudness(copy), "file": copy.name}


# The marks of the music itself, as MeloPresto Score's SVG export classes them. Everything at the left of the first of
# them in a system is the system's head (bracket, crescent clef, M5 label, scale dots and their names, part name, time
# signature), which the page keeps in view while the music scrolls.
MUSIC_MARKS = {"Note", "Rest", "Stem", "Beam", "Hook", "NoteDot", "TieSegment", "Accidental", "Articulation", "Tuplet"}
ID_TOKEN = "@@ID@@"


def music_extents(svg: str) -> list:
    """(left, top, bottom) of every mark of the music, in the SVG's units."""
    found = []
    for tag in re.finditer(r"<(path|polyline|polygon)\b[^>]*>", svg):
        text = tag.group(0)
        kind = re.search(r'class="([^"]+)"', text)
        if not kind or kind.group(1) not in MUSIC_MARKS:
            continue
        numbers = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", (re.search(r' (?:d|points)="([^"]+)"', text) or re.search("()", "")).group(1))]
        matrix = re.search(r"matrix\(([^)]+)\)", text)
        a, b, c, d, e, f = [float(v) for v in matrix.group(1).split(",")] if matrix else (1, 0, 0, 1, 0, 0)
        points = [(a * x + c * y + e, b * x + d * y + f) for x, y in zip(numbers[0::2], numbers[1::2])]
        if points:
            found.append((min(x for x, _ in points), min(y for _, y in points), max(y for _, y in points)))
    return found


def notation(folder: pathlib.Path, svg_name: str, source: pathlib.Path) -> dict:
    """A notation's picture and its timing: the notes' boxes, and each pass of the music as lit notes and a playhead."""
    timing_path, svg_path = folder / "timing.json", folder / svg_name
    if not timing_path.exists() or not svg_path.exists():
        sys.exit(f"{folder} lacks timing.json or {svg_name}: run its notation builder first")
    if source and source.exists() and timing_path.stat().st_mtime < source.stat().st_mtime:
        sys.exit(f"{timing_path} is older than {source.name}: run its notation builder again")
    timing = json.loads(timing_path.read_text(encoding="utf-8"))
    svg = svg_path.read_text(encoding="utf-8")
    box = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    if [round(v, 1) for v in box] != [round(float(v), 1) for v in timing["view_box"]]:
        sys.exit(f"{svg_name}'s viewBox {box} is not timing.json's {timing['view_box']}")
    notes = timing["notes"]
    if all("onsets" in n for n in notes):
        order = list(timing.get("melody_spans", {})) or list(notes[0]["onsets"])
        passes = {p: [(n["onsets"][p], k) for k, n in enumerate(notes)] for p in order}
    elif all("on" in n for n in notes):
        passes = {"all": [(n["on"], k) for k, n in enumerate(notes)]}
    else:
        sys.exit(f"{timing_path}: every note needs 'on' or 'onsets'")
    beat = timing.get("beat_seconds") or timing.get("pulse_seconds") or 60.0 / timing.get("tempo_quarters_per_minute", 60)
    stops = [s["from"] for s in timing.get("stops", [])]
    # The systems: each the band of the picture between the gaps that part it from its neighbours.
    bands = timing.get("systems") or [{"top": 0, "bottom": box[3]}]
    cuts = [box[1]] + [(a["bottom"] + b["top"]) / 2 for a, b in zip(bands, bands[1:])] + [box[1] + box[3]]
    system_of = [int(n.get("system", 0)) for n in notes]
    runs = []
    for name, events in passes.items():
        events.sort()
        times = sorted({t for t, _ in events})
        lit = []
        for t, k in events:
            later = [u for u in times if u > t + 1e-6]
            off = notes[k].get("off", later[0] if later else t + notes[k].get("beats", 1) * beat)
            off = min([off] + [s for s in stops if t < s < off])
            lit.append([round(t, 4), round(off, 4), k])
        # The playhead: each onset at the centre of the noteheads struck then (the timing file's x where it gives one).
        given = {round(o["on"], 4): o["x"] for o in timing.get("onsets", [])} if name == "all" else {}
        marks = []
        for t in times:
            heads = [notes[k]["x"] for u, k in events if abs(u - t) < 1e-6]
            system = system_of[next(k for u, k in events if abs(u - t) < 1e-6)]
            marks.append([round(t, 4), round(given.get(round(t, 4), sum(heads) / len(heads)), 2), system])
        runs.append({"name": name, "from": lit[0][0], "to": max(e[1] for e in lit), "lit": lit, "marks": marks})
    # Each note's heads: its own, and those it is tied to, lit together.
    heads = [[n["head"]] + n.get("tied_heads", []) for n in notes]
    head_height = statistics.median(h[0][3] - h[0][1] for h in heads)
    head_width = statistics.median(h[0][2] - h[0][0] for h in heads)
    systems, marks = [], music_extents(svg)
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        # The head ends before the system's first mark of music, far enough before it that a lit note's glow is whole.
        lefts = [x for x, top, bottom in marks if top >= a and bottom <= b]
        if not lefts:
            sys.exit(f"{svg_name}: system {i + 1} holds no mark of music")
        cut = min(lefts) - 0.75 * head_width
        if any(hb[0] < cut for k, h in enumerate(heads) if system_of[k] == i for hb in h):
            sys.exit(f"{svg_name}: a notehead of system {i + 1} stands in its head")
        systems.append({"y": round(a, 2), "h": round(b - a, 2), "head_frac": head_height / (b - a), "cut": round(cut, 2)})
    # The page draws the SVG inline, more than once: each copy's ids are made its own.
    inner = svg[svg.index(">", svg.index("<svg")) + 1:svg.rindex("</svg>")]
    inner = re.sub(r'id="([^"]+)"', rf'id="{ID_TOKEN}\1"', inner)
    inner = re.sub(r"url\(#([^)]+)\)", rf"url(#{ID_TOKEN}\1)", inner)
    inner = re.sub(r'href="#([^"]+)"', rf'href="#{ID_TOKEN}\1"', inner)
    return {"marks": inner, "id_token": ID_TOKEN, "view_box": box,
            "heads": [[[round(v, 1) for v in b] for b in h] for h in heads], "systems": systems, "system_of": system_of, "runs": runs,
            "notes": len(notes), "bytes": len(svg.encode("utf-8"))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--media", type=pathlib.Path, default=os.environ.get("MELO_INTRO_MEDIA"), help="the third-party media folder, outside this repository (default: $MELO_INTRO_MEDIA)")
    parser.add_argument("--notation", action="append", default=[], metavar="NAME=DIR", help="a notation's working directory (canon, slendro, timbila)")
    parser.add_argument("--work", type=pathlib.Path, default=None, help="where the narration is encoded (default: the workspace's Temp/other_tunings_page)")
    args = parser.parse_args()
    if args.media is None:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    media = pathlib.Path(args.media)
    temp = workspace_temp()
    dirs = {name: temp / folder for name, folder in NOTATION_DIRS.items()}
    for given in args.notation:
        name, _, folder = given.partition("=")
        if name not in dirs or not folder:
            sys.exit(f"--notation {given}: say canon=<dir>, slendro=<dir> or timbila=<dir>")
        dirs[name] = pathlib.Path(folder)

    # ---- The words ------------------------------------------------------------------------------------------------
    words = sections()
    errors = []
    for key, fields in words.items():
        for field, text in fields.items():
            for t in text if isinstance(text, list) else [text]:
                if re.search(r"\btoo\b", t, re.I):
                    errors.append(f"[{key}] {field}: a sentence holds the word that sounds like 'two'")
    page, lesson, note = words.get("page.tunings", {}), words.get("lesson.tunings", {}), words.get("tunings.note", {})
    if not (page.get("title") and lesson.get("title") and words.get("tunings.slider", {}).get("slider_title") and note.get("note")):
        errors.append("captions.txt lacks the page title, the lesson title, the slider's title or the note")
    for key in STEPS:
        if not words.get(key, {}).get("caption"):
            errors.append(f"captions.txt lacks the caption of [{key}]")
    for key in LABELS:
        if not words.get(key, {}).get("label"):
            errors.append(f"captions.txt lacks [{key}]")
    for spec in VIDEO_STEPS.values():
        if words.get(spec["credit_link"], {}).get("label", "?") not in words.get(spec["credit"], {}).get("label", ""):
            errors.append(f"captions.txt: the words of [{spec['credit_link']}] do not stand in [{spec['credit']}]")

    # ---- The slider -----------------------------------------------------------------------------------------------
    bars = json.loads(MUSIC.read_text(encoding="utf-8"))["tuning_bars"]["bars"]
    on_slider = {b["name"]: b["generator_cents"] for b in bars}
    labelled = {k.split(".", 1)[1] for k in words if k.startswith("tuning.")}
    for name in sorted(set(on_slider) - labelled):
        errors.append(f"{name} is on the slider but captions.txt gives it no label")
    for name in sorted(labelled - set(on_slider)):
        errors.append(f"captions.txt labels {name}, which is not on the slider")
    for name in MOVES.values():
        if name not in on_slider:
            errors.append(f"a step moves the knob to {name}, which is not on the slider")
    tunings = []
    for name, cents in on_slider.items():
        fields = words.get(f"tuning.{name}", {})
        sets = []
        for cite in fields.get("cite", []):
            parts = [p.strip() for p in cite.split("|")]
            if len(parts) != 5 or not all(parts):
                errors.append(f"[tuning.{name}] cite: '{cite}' is not culture | instrument | author | URL | the work")
                continue
            culture, instrument, author, url, work = parts
            if not url.startswith("https://") or " " in url:
                errors.append(f"[tuning.{name}] {author}: the link is not an https address: {url}")
            sets.append({"culture": culture, "instrument": instrument, "author": author, "url": url, "work": work})
        if not (fields.get("label") or sets):
            errors.append(f"[tuning.{name}] has neither a label nor a set")
        tunings.append({"name": name, "generator_cents": cents, "label": fields.get("label"), "sets": sets})
    if errors:
        sys.exit("\n".join(errors))

    # ---- The narration: the owner's recordings, refused if missing, stale or heard otherwise -----------------------
    script = json.loads((HERE / NARRATION_SCRIPT).read_text(encoding="utf-8"))
    for beat in script["beats"]:
        if beat["key"] in STEPS and beat["text"] != words[beat["key"]]["caption"]:
            errors.append(f"[{beat['key']}]: {NARRATION_SCRIPT}'s text is not captions.txt's caption; write the script again from captions.txt")
    if errors:
        sys.exit("\n".join(errors))
    work = args.work or temp / "other_tunings_page"
    said = voice.narration(HERE, NARRATION_SCRIPT, STEPS, work / "narration")
    loudest_voice = statistics.median(v["lufs"] for v in said.values())
    level = lambda lufs: round(min(1.0, 10 ** ((loudest_voice - lufs) / 20)), 3)

    # ---- The media ------------------------------------------------------------------------------------------------
    media_facts = {}
    folder = dirs[CANON["notation"]]
    canon = notation(folder, CANON["svg"], CANON["source"])
    mp3 = folder / CANON["audio"]
    if not mp3.exists():
        sys.exit(f"{folder} lacks {CANON['audio']}: run meantone/build_meantone.py")
    timing = json.loads((folder / "timing.json").read_text(encoding="utf-8"))
    seconds = voice.seconds_of(mp3)
    if abs(seconds - timing["audio_seconds"]) > 0.1:
        sys.exit(f"{CANON['audio']} lasts {seconds:.2f} s, timing.json says {timing['audio_seconds']} s")
    lufs = voice.loudness(mp3)
    media_facts["canon"] = {"kind": "audio", "src": "data:audio/mpeg;base64," + base64.b64encode(mp3.read_bytes()).decode("ascii"), "seconds": round(seconds, 3),
                            "volume": level(lufs), "notation": canon, "credit": {"text": words[CANON["credit"]]["label"]}}
    reports = [f"canon: {canon['notes']} notes, {len(canon['runs'][0]['marks'])} onsets, {seconds:.2f} s of sound ({mp3.stat().st_size / 1e6:.2f} MB, {lufs:.1f} LUFS, played at volume {level(lufs)})"]
    step_media = {CANON["step"]: "canon"}
    for step, spec in VIDEO_STEPS.items():
        film = page_video(media, spec)
        score = notation(dirs[spec["notation"]], spec["svg"], media / spec["source"])
        if score["runs"][-1]["to"] > film["seconds"] + 0.05:
            sys.exit(f"[{spec['name']}] the notation runs to {score['runs'][-1]['to']:.2f} s, past the video's end ({film['seconds']:.2f} s)")
        media_facts[spec["name"]] = {"kind": "video", **{k: film[k] for k in ("src", "seconds", "width", "height")}, "volume": level(film["lufs"]), "notation": score,
                                     "credit": {"text": words[spec["credit"]]["label"], "link": words[spec["credit_link"]]["label"], "url": spec["url"]}}
        step_media[step] = spec["name"]
        reports.append(f"{spec['name']}: {film['file']}, {film['width']} by {film['height']}, {film['seconds']:.2f} s, {film['bytes'] / 1e6:.2f} MB, its sound {film['shift'] * 1000:+.1f} ms from the original's, "
                       f"{film['lufs']:.1f} LUFS, played at volume {level(film['lufs'])}; notation: {score['notes']} notes in "
                       + ", ".join(f"{r['name']} {r['from']:.2f}–{r['to']:.2f} s" for r in score["runs"]))

    # ---- The steps ------------------------------------------------------------------------------------------------
    steps, at = [], MOVES[STEPS[0]]
    for key in STEPS:
        start = at
        at = MOVES.get(key, at)
        steps.append({"key": key, "caption": words[key]["caption"], "from": start, "tuning": at, "media": step_media.get(key)})
    facts = {"title": lesson["title"], "tunings": tunings, "steps": steps, "media": media_facts,
             "narration": {k: {"src": v["src"], "seconds": v["seconds"]} for k, v in said.items()}, "voice_lufs": loudest_voice,
             "words": {"slider_title": words["tunings.slider"]["slider_title"], "note": note["note"], "narration_note": words["label.narration-note"]["label"]}}
    title = page["title"]
    html = TEMPLATE.read_text(encoding="utf-8")
    html = html.replace("__PLAIN_TITLE__", title.replace("™", "")).replace("__TITLE__", title)
    html = html.replace("__FACTS_JSON__", json.dumps(facts, ensure_ascii=False, separators=(",", ":")))
    if "__" in re.sub(r"<script>.*?</script>", "", html, flags=re.S).replace("__proto__", ""):
        sys.exit("a placeholder of the template was left unfilled")
    if str(media.resolve()) in html or str(media) in html:
        sys.exit("the page names the media folder")
    # The Proceed button and the series order (Lessons/series.json).
    html = series_controls.apply(html, OUTPUT.name)
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"captions: {len(STEPS)} sentences, {len(LABELS)} labels and {len(tunings)} tunings from captions.txt")
    print("narration: " + "; ".join(f"[{k}] {v['recording']}, {v['seconds']:.2f} s" for k, v in said.items()) + f" (median {loudest_voice:.1f} LUFS)")
    for line in reports:
        print(line)
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({len(html.encode('utf-8')) / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
