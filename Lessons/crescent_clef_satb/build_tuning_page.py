#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/crescent_clef_satb/One_Fingering.html from MeloPresto Score's own exports.

Four bars hold the same three notes, each bar in another tuning. A tuning slider at the left moves from tuning to
tuning; the scale dots and their names move with it, and each bar's "M5=" label appears as its tuning is reached.

Every mark is from MeloPresto Score's SVG exports (build_scores.py): the four bars; and, for each tuning, the scale
dots, their names and the "M5=" label that Score draws at the head of the staff when that tuning's bar comes first.
Between two tunings the page moves the 12-edo scale dots and names to the heights the notes have at the slider's
width of the M5 (a note's height is its count of P8 and M5, so it is linear in that width); at rest it shows Score's
own drawing for the tuning. The check measures the moved dots against Score's at each tuning.

Usage, from the repository root:
    python3 Lessons/crescent_clef_satb/build_tuning_page.py <directory of exports> [--sound <working directory>]

With --sound the page carries the held chord and the owner's narration (narration/, checked by narration.py).
"""
import argparse
import base64
import collections
import json
import math
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_page import DO_LINE, NUMBER, attr, box, is_clef, read, words
from build_scores import lattice
from narration import TAIL_SECONDS, loudness, narration, page_part
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "introduction_narration"))
import series_controls  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
TEMPLATE = HERE / "One_Fingering.template.html"
OUTPUT = HERE / "One_Fingering.html"
PURE = {"9/8": 1200 * math.log2(9 / 8), "3/2": 1200 * math.log2(3 / 2)}
# Each bar's "M5=" label stands this far above where MeloPresto Score draws the label at the head of the staff,
# clear of the last bar's fermata.
LABEL_LIFT = -270
# Each scale dot's note-class within the staff's frame, with its height above Do as counts of (P8, M5).
CLASSES = {"Do": (0, 0), "Re": (-1, 2), "Mi": (-2, 4), "Fa": (1, -1), "So": (0, 1), "La": (-1, 3)}


def head_of(export: dict) -> dict:
    """The marks MeloPresto Score draws at the head of the staff: the scale dots with their names, and the label."""
    marks = export["marks"]
    time_x = min(box(m)[0] for m in marks if attr(m, "class") == "TimeSig")
    staff_top = min(box(m)[1] for m in marks if attr(m, "class") == "StaffLines" and m.startswith("<polyline") and not is_clef(m))
    head = [m for m in marks if attr(m, "class") == "StaffLines" and m.startswith("<path") and not is_clef(m) and box(m)[2] < time_x]
    label = [m for m in head if box(m)[3] < staff_top - 5]
    rows = [m for m in head if m not in label]
    clef = max((box(m) for m in marks if is_clef(m)), key=lambda b: b[3] - b[1])
    return {"rows": rows, "label": label, "time_x": time_x, "staff_top": staff_top, "do_y": export["do_lines"][-1], "clef": clef}


def translated(mark: str, dx: float) -> str:
    """Translate an exported mark without changing its shape or vertical alignment."""
    old = attr(mark, "transform")
    matrix = [float(v) for v in re.findall(NUMBER, old)] if old else [1, 0, 0, 1, 0, 0]
    if len(matrix) != 6:
        raise ValueError("expected Score's affine matrix")
    matrix[4] += dx
    transform = 'transform="matrix(' + ','.join(f'{v:.9g}' for v in matrix) + ')"'
    return mark.replace(f'transform="{old}"', transform) if old else mark.replace('/>', ' ' + transform + '/>')


# ---- The time of the four bars ------------------------------------------------------------------------------------
# Each bar lasts three beats; the last is held under its fermata. The tuning slider slides to each bar's width of the
# M5 just before that bar begins, easing in and out. The picture and the sound both follow this one path.
TEMPO, BEATS, FERMATA_STRETCH = 72, 3, 2.2
SLIDE_SECONDS, ARRIVE_BEFORE, STEP = 1.1, 0.12, 0.01
# The MeloPresto Sound the chord is held on: the syntonic temperament's sound that MeloPresto Jammer starts on.
SOUND = "Pipes"
# Pipes swells slowly when a note is held (about 14 dB over these four bars), which would leave the first bar faint.
# So the chord is played sforzando: struck loud, dropped at once, then held, as a player does with a loudness
# control. The times are seconds from the chord's start; the levels are decibels from the sound's own level, kept
# low enough that the component never reaches full scale.
SFORZANDO_DB = [[0, 15], [0.3, 9], [0.9, -8], [2.5, -11], [5, -13], [7.5, -14], [60, -14]]
# The intervals of the 7-limit and the 11-limit whose ratio-lines the staff can add, as the Kernel lists them.
LIMIT_RATIOS = {"7/6": 7, "7/5": 7, "7/4": 7, "11/9": 11, "11/8": 11, "11/6": 11}
# The page's narration script, and its narrated sentences in the order of the page.
NARRATION_SCRIPT = "narration-script-one-fingering.json"
NARRATED = ["sus.tuning", "sus.bar-one", "sus.bar-two", "sus.bar-three", "sus.bar-four", "sus.limits", "sus.listen-again", "sus.tension", "sus.polyphonic-bend"]
# With narration: a bar's tuning stands for its sentence and this much more (narration.TAIL_SECONDS); the first bar's
# sentence begins when the sforzando has dropped, at the third point of SFORZANDO_DB.
NARRATION_TAIL = TAIL_SECONDS
STRIKE_SECONDS = SFORZANDO_DB[2][0]
# Under the voice the chord stands at least this far below it (in loudness units, EBU R 128), so that every word is
# heard over the held chord while the chord is still heard under it (my choice, 2026-11-27, to be confirmed by ear).
# Where it does not, the chord is lowered under every sentence by one fixed amount, measured from the recordings;
# DUCK_RAMP is how long the gain takes to turn.
UNDER_VOICE_LU, DUCK_RAMP = 12.0, 0.3
# The release of the chord has died away once it is this far below its held level.
TAIL_DB = 40.0


def timeline(widths: list, spoken: list = None) -> dict:
    """The time of the bars. Without narration each bar lasts its musical length. With narration (`spoken`: each
    bar's sentence, in seconds) the bar's tuning stands while its sentence is said and NARRATION_TAIL more, then the
    slider glides to the next tuning: each bar lasts the longer of its musical length and that. Each bar's sentence
    starts as the bar begins; the first bar's waits for the sforzando to drop (STRIKE_SECONDS), so that the strike
    does not cover its first word."""
    bar_seconds, glide_room = BEATS * 60 / TEMPO, SLIDE_SECONDS + ARRIVE_BEFORE
    durations, said = [], []
    for k in range(len(widths)):
        last = k == len(widths) - 1
        musical = bar_seconds * FERMATA_STRETCH if last else bar_seconds
        if spoken is None:
            durations.append(musical)
            continue
        delay = STRIKE_SECONDS if k == 0 else 0.0
        said.append(delay)
        durations.append(max(musical, delay + spoken[k] + NARRATION_TAIL + (0.0 if last else glide_room)))
    starts = [sum(durations[:k]) for k in range(len(widths))]
    said = [starts[k] + said[k] for k in range(len(said))] if spoken is not None else list(starts)
    end = starts[-1] + durations[-1]
    glides = [{"from": starts[k] - ARRIVE_BEFORE - SLIDE_SECONDS, "to": starts[k] - ARRIVE_BEFORE, "bar": k} for k in range(1, len(widths))]
    ease = lambda x: 2 * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 2 / 2
    def width_at(seconds: float) -> float:
        for glide in reversed(glides):
            if seconds >= glide["to"]:
                return widths[glide["bar"]]
            if seconds > glide["from"]:
                return widths[glide["bar"] - 1] + (widths[glide["bar"]] - widths[glide["bar"] - 1]) * ease((seconds - glide["from"]) / SLIDE_SECONDS)
        return widths[0]
    count = int(math.ceil(end / STEP))
    return {"starts": starts, "durations": durations, "said": said, "end": end, "glides": glides, "step": STEP, "path": [round(width_at(i * STEP), 9) for i in range(count + 1)]}


def held_chord(chord: list, bars: list, time: dict, work: pathlib.Path, name: str = "held_chord") -> tuple:
    """The chord held on the Kernel's sound component while the width of the M5 follows the path: the exporter writes
    the sound and each note's frequency at each bar's tuning. Returns (the 16-bit WAV, the frequencies)."""
    work.mkdir(parents=True, exist_ok=True)
    ask = {"sound": SOUND, "notes": [{"nPer": lattice(label)[0], "nGen": lattice(label)[1]} for label in chord],
           "path": [[i * time["step"], width] for i, width in enumerate(time["path"])], "stops": {bar["name"]: bar["generator_cents"] for bar in bars},
           "hold_seconds": time["end"], "tail_seconds": 2.0, "velocity": 0.7, "level_db": SFORZANDO_DB}
    wav = work / f"{name}_float.wav"
    proc = subprocess.run(["cargo", "run", "-q", "-p", "jammer-lessons-export", "--", "--held-notes", str(wav)], cwd=ROOT / "Libraries" / "melo", input=json.dumps(ask), capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit("the held chord could not be sounded: " + proc.stderr.strip()[-600:])
    # The sound as written may pass full scale: one gain brings its peak to 0.8 of full scale, and nothing else is changed.
    import numpy
    samples = numpy.frombuffer(wav.read_bytes()[44:], dtype="<f4")
    peak = float(numpy.abs(samples).max())
    if not peak > 0:
        sys.exit("the held chord is silent")
    if peak >= 0.999:
        sys.exit("the held chord reaches full scale inside the sound component; lower SFORZANDO_DB")
    # While each bar's tuning stands, every note must sound at the Kernel's frequency for that bar's tuning. The chord
    # is held, not struck again: after the sforzando its level stays within 6 dB from bar to bar, and the accent
    # stands at least 4 dB above the level it drops to.
    hertz, mono, worst = json.loads(proc.stdout)["hertz"], samples.reshape(-1, 2).mean(axis=1), 0.0
    bar_seconds = BEATS * 60 / TEMPO
    loudness = lambda a, b: 20 * math.log10(max(float(numpy.sqrt(numpy.mean(mono[int(a * 48000):int(b * 48000)] ** 2))), 1e-9) / peak)
    levels = []
    for index, bar in enumerate(bars):
        # From just after the bar begins to just before the slider leaves for the next bar's tuning.
        a, b = int((time["starts"][index] + 0.1) * 48000), int((time["starts"][index] + time["durations"][index] - ARRIVE_BEFORE - SLIDE_SECONDS - 0.05) * 48000)
        piece = mono[a:b] * numpy.hanning(b - a)
        spectrum, bins = numpy.abs(numpy.fft.rfft(piece, 1 << 19)), numpy.fft.rfftfreq(1 << 19, 1 / 48000)
        levels.append(loudness(a / 48000, b / 48000) if index else loudness(0.9, 1.25))   # the first bar's level is read after the accent
        for label, want in hertz[bar["name"]].items():
            near = (bins > want * 2 ** (-40 / 1200)) & (bins < want * 2 ** (40 / 1200))
            got = bins[numpy.argmax(numpy.where(near, spectrum, 0))]
            worst = max(worst, abs(1200 * math.log2(got / want)))
    accent = loudness(0.15, 0.45)
    # A note's pitch read from one second of sound scatters by about a cent; the tunings differ by ten cents and more.
    if worst > 2.0 or max(levels) - min(levels) > 6.0 or accent - levels[0] < 4.0:
        sys.exit(f"the held chord is not at the Kernel's pitches (worst {worst:.2f} cents), or its sforzando and hold are not as meant (accent {accent:.1f} dB, then by bar {levels})")
    print(f"held chord on {SOUND}: every note within {worst:.2f} cents of the Kernel's frequency while each bar's tuning stands; sforzando: the accent at {accent:.0f} dB below the peak, then by bar {', '.join(f'{v:.0f}' for v in levels)} dB")
    # One gain brings the peak to 0.8 of full scale; nothing else is changed.
    level = work / f"{name}.wav"
    write_wav(level, samples * (0.8 / peak))
    return level, hertz


def write_wav(path: pathlib.Path, samples) -> None:
    import wave
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2); out.setsampwidth(2); out.setframerate(48000)
        out.writeframes((samples * 32767).astype("<i2").tobytes())


def read_wav(path: pathlib.Path):
    import numpy, wave
    with wave.open(str(path), "rb") as data:
        return numpy.frombuffer(data.readframes(data.getnframes()), dtype="<i2").astype("float32") / 32767


def mp3_of(wav: pathlib.Path) -> bytes:
    mp3 = wav.with_suffix(".mp3")
    if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-codec:a", "libmp3lame", "-b:a", "128k", str(mp3)]).returncode != 0:
        sys.exit(f"could not encode {wav}")
    return mp3.read_bytes()


def audible_end(wav: pathlib.Path, held: float) -> float:
    """When the chord's release has died away: the end of the last 50 ms after the hold whose level is within
    TAIL_DB of the chord's level over its last second of hold."""
    import numpy
    mono = read_wav(wav).reshape(-1, 2).mean(axis=1)
    rms = lambda a, b: float(numpy.sqrt(numpy.mean(mono[int(a * 48000):int(b * 48000)] ** 2)) + 1e-12)
    floor = rms(held - 1.0, held) * 10 ** (-TAIL_DB / 20)
    t, last = held, held
    while (t + 0.05) * 48000 <= len(mono):
        if rms(t, t + 0.05) > floor:
            last = t + 0.05
        t += 0.05
    return round(last, 2)


def ducked(wav: pathlib.Path, windows: list, db: float, out: pathlib.Path) -> pathlib.Path:
    """The chord lowered by `db` decibels while each window's sentence is said, the gain turning over DUCK_RAMP
    seconds before and after each window."""
    import numpy
    samples = read_wav(wav).reshape(-1, 2)
    t = numpy.arange(len(samples)) / 48000
    depth = numpy.zeros(len(samples))
    for a, b in windows:
        depth = numpy.maximum(depth, numpy.clip(numpy.minimum((t - (a - DUCK_RAMP)) / DUCK_RAMP, ((b + DUCK_RAMP) - t) / DUCK_RAMP), 0, 1))
    gain = 10 ** (-db * depth / 20)
    write_wav(out, (samples * gain[:, None]).reshape(-1))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exports", type=pathlib.Path)
    parser.add_argument("--sound", type=pathlib.Path, help="a working directory: sound the held chord there and put it and the narration in the page")
    parser.add_argument("--narration-from", type=pathlib.Path, help="read the recordings from this folder instead of narration/ (for trying the page before the recordings exist)")
    args = parser.parse_args()
    music = json.loads((HERE / "music.json").read_text(encoding="utf-8"))["tuning_bars"]
    captions = words(["narration.credit", "sus.tuning", "sus.bar-one", "sus.bar-two", "sus.bar-three", "sus.bar-four", "sus.limits", "sus.listen-again", "sus.tension", "sus.polyphonic-bend"])
    time = timeline([bar["generator_cents"] for bar in music["bars"]])
    # Where the tuning changes at every bar, MeloPresto Score's SVG export draws the staff's lines bar by bar, so
    # no line is carried across here.
    base = read(args.exports / "tuning_bars-1.svg", "b", carry=False)
    base_head = head_of(base)
    do_y = base_head["do_y"]
    purple = sorted(box(m)[1] for m in base["marks"] if attr(m, "stroke") == "#9040c0" and box(m)[0] < base_head["time_x"])
    per_cent = (purple[-1] - purple[0]) / (PURE["3/2"] - PURE["9/8"])   # page units for one cent, from the 9/8 and 3/2 ratio-lines
    bar_lines = sorted({round(box(m)[0], 1) for m in base["marks"] if attr(m, "class") == "BarLine"})
    lefts = [base_head["time_x"] - 60] + [x for x in bar_lines[:len(music["bars"]) - 1]]
    rights = bar_lines[:len(music["bars"]) - 1] + [bar_lines[-1] + 40]
    clips = dict(base["clips"])
    rest = [m for m in base["marks"] if m not in base_head["rows"] and m not in base_head["label"]]

    # The 12-edo head's marks by note-class, for moving: a mark belongs to the scale dot whose height it is nearest.
    home = music["bars"][0]["generator_cents"]
    height = lambda name, g: 1200 * CLASSES[name][0] + g * CLASSES[name][1]
    moving = collections.defaultdict(list)
    for mark in base_head["rows"]:
        _, y0, _, y1 = box(mark)
        cents = (do_y - (y0 + y1) / 2) / per_cent
        moving[min(CLASSES, key=lambda name: abs(height(name, home) - cents))].append(mark)

    heads, labels = {}, {}
    for index, bar in enumerate(music["bars"]):
        export = read(args.exports / f"tuning_head_{bar['name']}-1.svg", f"h{index}_", carry=False)
        head = head_of(export)
        # Label packing can change Score's left margin. Align the exported head by the clef,
        # preserving Score's dot-to-clef distance and every label's own horizontal offset.
        clef, fixed = head["clef"], base_head["clef"]
        if abs(head["do_y"] - do_y) > 0.01 or any(abs(a - b) > 0.02 for a, b in zip((clef[2] - clef[0], clef[1], clef[3]), (fixed[2] - fixed[0], fixed[1], fixed[3]))):
            sys.exit(f"{bar['name']}: MeloPresto Score drew a different staff frame")
        heads[bar["name"]] = [translated(m, fixed[0] - clef[0]) for m in head["rows"]]
        x0 = min(box(m)[0] for m in head["label"])
        labels[bar["name"]] = {"marks": head["label"], "dx": lefts[index] + 90 - x0}
    svg = ["<defs>" + "".join(f'<clipPath id="{key}">{value}</clipPath>' for key, value in clips.items()) + "</defs>",
           '<g id="base">' + "".join(rest) + "</g>",
           '<g id="covers">' + "".join(f'<rect class="cover" data-bar="{i}" x="{lefts[i] if i else lefts[0] + 330:.1f}" y="{base_head["staff_top"] - 520:.1f}" width="{rights[i] - (lefts[i] if i else lefts[0] + 330):.1f}" height="{do_y - base_head["staff_top"] + 1000:.1f}"/>' for i in range(len(music["bars"]))) + "</g>",
           '<g id="score-label">' + "".join(base_head["label"]) + "</g>",
           '<g id="bar-labels">' + "".join(f'<g class="bar-label" data-bar="{i}" data-tuning="{bar["name"]}" transform="translate({labels[bar["name"]]["dx"]:.2f}, {LABEL_LIFT})">' + "".join(labels[bar["name"]]["marks"]) + "</g>" for i, bar in enumerate(music["bars"])) + "</g>",
           '<g id="rest-heads">' + "".join(f'<g class="rest-head" data-tuning="{name}">' + "".join(marks) + "</g>" for name, marks in heads.items()) + "</g>",
           '<g id="moving-head">' + "".join(f'<g class="moving" data-class="{name}">' + "".join(marks) + "</g>" for name, marks in moving.items()) + "</g>"]
    # ---- The ratio-lines that only the last bar has -----------------------------------------------------------------
    # MeloPresto Score draws the staff's lines bar by bar here. A level line within the last bar that no line of the
    # first bar matches is a ratio-line the last bar's tuning adds; each must be a 7-limit or an 11-limit interval's.
    level = lambda m: attr(m, "class") == "StaffLines" and m.startswith("<polyline") and not is_clef(m) and abs(box(m)[1] - box(m)[3]) < 0.01
    within = lambda m, i: box(m)[0] >= lefts[i] - 5 and box(m)[2] <= rights[i] + 5 and box(m)[2] - box(m)[0] > 200
    first_ys = [box(m)[1] for m in rest if level(m) and box(m)[0] < rights[0] and box(m)[2] > lefts[0] + 200]   # the first bar's lines begin at the head of the staff
    last = len(music["bars"]) - 1
    added, limit_lines = [], []
    for mark in rest:
        if level(mark) and within(mark, last) and all(abs(box(mark)[1] - y) > 1.0 for y in first_ys):
            cents = (do_y - box(mark)[1]) / per_cent
            ratio = min(LIMIT_RATIOS, key=lambda r: abs(1200 * math.log2(eval(r)) - cents))
            if abs(1200 * math.log2(eval(ratio)) - cents) > 1.5:
                sys.exit(f"the last bar has a line at {cents:.1f} cents above Do that is no 7-limit or 11-limit ratio-line")
            added.append(mark)
            limit_lines.append({"ratio": ratio, "limit": LIMIT_RATIOS[ratio], "y": box(mark)[1], "stroke": attr(mark, "stroke")})
    top_cents = (do_y - base_head["staff_top"]) / per_cent
    expected = sorted(r for r in LIMIT_RATIOS if 1200 * math.log2(eval(r)) < top_cents - 1)
    if sorted({line["ratio"] for line in limit_lines}) != expected or {line["limit"] for line in limit_lines} != {7, 11}:
        sys.exit(f"the last bar should add the ratio-lines of {expected} (those within the staff's frame); found {sorted({line['ratio'] for line in limit_lines})}")
    by_ratio = {}
    for line in limit_lines:
        by_ratio.setdefault(line["ratio"], line)
    limit_lines = sorted(by_ratio.values(), key=lambda line: line["y"])
    svg[1] = '<g id="base">' + "".join(m for m in rest if m not in added) + "</g>"
    svg.insert(2, '<g id="limit-lines">' + "".join(added) + "</g>")

    facts = {"bars": [{"name": bar["name"], "generator_cents": bar["generator_cents"], "left": lefts[i], "right": rights[i]} for i, bar in enumerate(music["bars"])],
             "classes": CLASSES, "per_cent": per_cent, "do_y": do_y, "staff_top": base_head["staff_top"], "view": base["view"], "home": home,
             "time": time, "captions": captions, "limit_lines": limit_lines, "sound": SOUND, "chord": music["chord"]}
    # The replay of the third and fourth bars strikes the chord again at the third bar's tuning. Its own timeline is
    # the full one from the third bar on: the same glide into the fourth bar and the same fermata.
    REPLAY_FROM = 2
    replay = timeline([bar["generator_cents"] for bar in music["bars"][REPLAY_FROM:]])
    shift = time["starts"][REPLAY_FROM]
    for k, start in enumerate(replay["starts"]):
        if abs(start + shift - time["starts"][REPLAY_FROM + k]) > 1e-9:
            sys.exit("the replay of the third and fourth bars does not keep the full timeline's bar times")
    for i in range(0, len(replay["path"]), 10):
        j = int(round((i * replay["step"] + shift) / time["step"]))
        if j < len(time["path"]) and abs(replay["path"][i] - time["path"][j]) > 1e-6:
            sys.exit("the replay of the third and fourth bars does not follow the full timeline's tuning path")
    facts["replay"] = {"from_bar": REPLAY_FROM, "offset": shift, "end": replay["end"]}
    audio, receipt, spoken, voice = {}, "none", {}, {}
    if args.sound:
        # The narration: the owner's recordings of the page's sentences (narration.py). The first play of the four
        # bars is narrated, bar by bar, on its own timeline; the replays keep the plain one.
        found = narration(HERE, NARRATION_SCRIPT, NARRATED, args.sound / "narration", args.narration_from)
        voice, spoken = page_part(found)
        bar_keys = NARRATED[1:1 + len(music["bars"])]
        told = timeline([bar["generator_cents"] for bar in music["bars"]], [spoken[key] for key in bar_keys])
        facts["narrated"] = told
        wav, hertz = held_chord(music["chord"], music["bars"], told, args.sound, "held_chord_narrated")
        # The chord's loudness under each bar's sentence, against the voice's own.
        windows = [(told["said"][k], told["said"][k] + spoken[key]) for k, key in enumerate(bar_keys)]
        under = [loudness(wav, a, b - a) for a, b in windows]
        margin = min(found[key]["lufs"] - level for key, level in zip(bar_keys, under))
        lower = max(0.0, math.ceil(UNDER_VOICE_LU - margin))
        if lower > 0:
            wav = ducked(wav, windows, lower, args.sound / "held_chord_narrated_ducked.wav")
        after = [loudness(wav, a, b - a) for a, b in windows]
        facts["under_voice"] = {"voice_lufs": [found[key]["lufs"] for key in bar_keys], "chord_lufs": [round(v, 1) for v in under], "lowered_db": lower, "chord_lufs_after": [round(v, 1) for v in after]}
        print("the chord under the voice, bar by bar: " + "; ".join(f"{key}: voice {found[key]['lufs']:.1f} LUFS, chord {u:.1f} LUFS ({found[key]['lufs'] - u:.1f} LU under)" for key, u in zip(bar_keys, under))
              + (f"; lowered by {lower:.0f} dB under every sentence, now {', '.join(f'{found[key]['lufs'] - v:.1f}' for key, v in zip(bar_keys, after))} LU under the voice" if lower else "; not lowered"))
        audio["narrated"] = "data:audio/mpeg;base64," + base64.b64encode(mp3_of(wav)).decode("ascii")
        ends = {"narrated": audible_end(wav, told["end"])}
        facts["hertz"] = hertz
        wav, _ = held_chord(music["chord"], music["bars"], time, args.sound)
        audio["full"] = "data:audio/mpeg;base64," + base64.b64encode(mp3_of(wav)).decode("ascii")
        ends["full"] = audible_end(wav, time["end"])
        wav, _ = held_chord(music["chord"], music["bars"][REPLAY_FROM:], replay, args.sound, "held_chord_bars_3_4")
        audio["bars34"] = "data:audio/mpeg;base64," + base64.b64encode(mp3_of(wav)).decode("ascii")
        ends["bars34"] = audible_end(wav, replay["end"])
        facts["audible_end"] = ends
        print("the chord's release has died away (" + f"{TAIL_DB:.0f} dB under its held level) at: " + ", ".join(f"{k} {v:.2f} s" for k, v in ends.items()))
        receipt = (f"the chord held on {SOUND} for {told['end']:.1f} s on the narrated timeline (bars of {', '.join(f'{d:.2f}' for d in told['durations'])} s), "
                   f"for {time['end']:.1f} s on the plain one, and again from the third bar for {replay['end']:.1f} s; narration: {len(voice)} sentences, {sum(spoken.values()):.1f} s")
    facts["spoken"] = spoken
    facts["credit"] = captions["narration.credit"]
    html = (TEMPLATE.read_text(encoding="utf-8").replace("__SVG__", "\n".join(svg)).replace("__FACTS_JSON__", json.dumps(facts, ensure_ascii=False, separators=(",", ":"))).replace("__AUDIO_JSON__", json.dumps(audio)).replace("__NARRATION_JSON__", json.dumps(voice)))
    # The Proceed button and the series order (Lessons/series.json).
    html = series_controls.apply(html, OUTPUT.name)
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)}: {len(music['bars'])} bars ({', '.join(bar['name'] for bar in music['bars'])}); scale dots moved: {', '.join(f'{name} ({len(marks)} marks)' for name, marks in moving.items())}; "
          f"one cent is {per_cent:.4f} page units; ratio-lines only the last bar has: {', '.join(line['ratio'] for line in limit_lines)}; sound: {receipt}; {len(html.encode('utf-8')) // 1024} KB")


if __name__ == "__main__":
    main()
