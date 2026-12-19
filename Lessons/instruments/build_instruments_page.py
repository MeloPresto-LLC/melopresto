#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/instruments/Instruments.html: section 6 of the introduction, "Instruments: from a phone to a jammer".

A page of one step per sentence of captions.txt; a clip's step may say one more sentence once its clip ends (the
step's `after` sentence: inst.joysticks-after, said in step 4 after the clip "Thummer - Healy 01"). Every sentence and every word drawn on a picture is read from
captions.txt; the build stops if one is missing or holds the word that sounds like "two".

Where each picture comes from. Real instruments are shown by real photographs and video, never by drawings:
- The phone and its button-field, wherever a phone is drawn (the households' phones included): the Kernel, by way of
  tools/jammer_lessons_export (the phone held sideways, as MeloPresto Jammer's Free Play asks for it). The check compares
  every drawn screen with the exporter's own output.
- The Thummer: Jim Plamondon's photograph of the prototype, File:Thummer_prototype.png on Wikimedia Commons
  (CC BY-SA 4.0), its labels changed to MeloPresto's terms: Thummer_prototype_MeloPresto_terms.png beside this file.
  Its two author-recorded clips are in clips/.
- The Striso: its maker's photographs (striso.org) and its maker's video "Striso @ Boombalfestival 2014" (Piers Titus
  van der Torren, YouTube UqE_IPaVa_I), its first musical phrase (0:00 to 0:23), faded out and made smaller here.
- The Axis: John Moriarty's video "How to Make Microtonal Music with an AXiS-49 or QWERTY Keyboard" (YouTube
  aIdWYl2e0es), its first section (1:44 to 1:56.9, before the instrument leaves the screen), cropped here to the window
  that shows the instrument being played.
  Third-party photographs and video are read from --media and carried inside the built page only; none is copied into
  the repository.

The three motion demonstrations are sounded on the Kernel's sound component (tools/jammer_lessons_export --held-notes,
with control paths that the component's own setters follow block by block), on the MeloPresto Sound "Pipes" (syntonic
temperament), played sforzando because Pipes swells when held: Do0 alone for vibrato, tremolo and arousal; the chord
Do0, Me0, So0, Te0 for the Blue Axis, the jammer's pitch bend. The phone on the page tilts by
the same paths. Each sound is measured here, and the build stops if a demonstration does not do what its sentence says.

Usage, from the repository root:
    MELO_INTRO_MEDIA=<third-party media folder> python3 Lessons/instruments/build_instruments_page.py [--work <directory>] [--no-sound]
"""
import argparse
import base64
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import wave

import numpy
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "introduction_narration"))
import series_controls  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MELO = ROOT / "Libraries" / "melo"
TEMPLATE = HERE / "Instruments.template.html"
OUTPUT = HERE / "Instruments.html"
RATE = 48000

# The steps, in the order of captions.txt, and the picture each one shows (its "# Shows:" line).
STEPS = [
    ("inst.phone", "phone"), ("inst.thummer", "thummer"), ("inst.motion", "media"), ("inst.joysticks", "media"),
    ("inst.striso", "media"), ("inst.axis", "media"), ("inst.step-up", "step-up"), ("inst.everyone", "everyone"),
    ("inst.expressive", "expressive"), ("inst.vibrato", "tilt"), ("inst.arousal", "tilt"), ("inst.bend", "tilt"),
    ("inst.free", "phone"), ("inst.sixty", "sixty"),
]
# Author-recorded Thummer clips on YouTube: the video ID and the second it starts at.
CLIPS = {"inst.motion": {"id": "Oe6WiJazJwI", "start": 17, "title": "clip.motion", "file": "motion_horns.mp4"},
         "inst.joysticks": {"id": "PE8nJaZhq6U", "start": 0, "title": "clip.joysticks", "file": "healy_01.mp4", "after": "inst.joysticks-after"}}
# YouTube's embedded player refuses to play in a page opened from disk, so the page carries the clips' own files, from
# the clips folder; a link to each clip on YouTube stays under it.
CLIPS_FOLDER = HERE / "clips"
# Third-party media never enters this repository. Its folder, outside the repository, holds brain_geometry/ and
# instruments/; the builders are told where it is by --media or by the environment variable MELO_INTRO_MEDIA.
# The photographs and video are made smaller and carried inside the built page only, which is never committed.
STRISO_PHOTOS = ["schuin_uit_IMG_0786cs.jpg", "strisoboard_kickstarter2.jpg", "strisoboard_piano2a_s.jpg"]
STRISO_VIDEO, AXIS_VIDEO = "striso_boombal.mp4", "axis49_104_200.mp4"
# The Axis video shows the instrument in a window beside the player's software: x 548 to 1228, y 96 to 550 of 1280 by
# 720. The page shows that window alone, so the instrument can be seen on a phone's screen.
AXIS_WINDOW = (680, 454, 548, 96)
# The part of each video the page plays: (seconds kept from the start of the media file, seconds of the fade to black
# and silence that ends it). Chosen from the sound and the pictures:
# - Striso: the tune is in G; its first phrase ends with the run C5, B4, A4 landing on G4 at 23.12 s, and the next
#   phrase starts at 23.34 s with the strongest note onset between 18 and 30 s. The page keeps 23.25 s, fading over
#   the cadence, so the fade ends on the tonic G as it sounds.
# - Axis: the instrument is on the screen until the frame at 13.95 s; from 13.98 s the window shows only the software's
#   hexagon grid. The last chord sounds from 9.33 s and is released at 12.3 s; a short stray sound follows at 13.05 s.
#   The page keeps 12.9 s, fading after the chord's release.
EXCERPTS = {"striso": (23.25, 2.0), "axis": (12.9, 0.6)}
# The bit rate both videos are made smaller to, sound included, in kilobits per second.
VIDEO_KBPS = 376
# A still of the Axis being played, for the picture of the three jammers: seconds into its media file, within its excerpt.
AXIS_STILL_SECONDS = 11.0
# Each third-party picture's credit: the words in captions.txt, and the page the linked words open.
CREDITS = {"thummer": "https://commons.wikimedia.org/wiki/File:Thummer_prototype.png", "striso-photos": "https://www.striso.org/",
           "striso-video": "https://www.youtube.com/watch?v=UqE_IPaVa_I", "axis-video": "https://www.youtube.com/watch?v=aIdWYl2e0es&t=104s"}
# How long each of the Striso's photographs stands before its video plays, in seconds.
PHOTO_SECONDS = 3.0
# The chords the phone is seen playing, as note-buttons lit together; every one must be on the phone held sideways.
PLAYED = [["Do₀", "Mi₀", "So₀"], ["Fa₀", "La₀", "Do₁"], ["So₀", "Ti₀", "Re₁"], ["La₋₁", "Do₀", "Mi₀"]]
PHOTO = HERE / "Thummer_prototype_MeloPresto_terms.png"
# The narration: the script made from captions.txt, and its recordings in Jim Plamondon's cloned voice.
NARRATION_SCRIPT = HERE / "narration-script.json"
NARRATION = HERE / "narration"
PHOTO_HEIGHT = 1000   # pixels: the page never draws the photograph taller
# The same clip on YouTube's own page, for when its embedded player refuses a page opened from disk.
WATCH = "https://www.youtube.com/watch?v="

# ---- The motion demonstrations -----------------------------------------------------------------------------------
# The MeloPresto Sound MeloPresto Jammer starts on, of the syntonic temperament (Sounds/library/index.json).
SOUND = "Pipes"
# Pipes swells slowly when a note is held, so the note is played sforzando: struck loud, dropped at once, then held.
# Decibels from the sound's own level. The level is still from 2.4 s on, before any motion begins: arousal keeps the
# level it started from, so the exporter refuses a level that changes while arousal is away from rest.
SFORZANDO_DB = [[0, 15], [0.3, 9], [0.9, -8], [2.4, -11], [60, -11]]
# How far the phone turns for a control's full value. MeloPresto Jammer reaches each motion control's full value at 60
# degrees of tilt from rest (Specs/MeloPresto_Jammer_Spec.md section 7.3), the Blue Axis included.
FULL_TILT_DEGREES = 60
# Each demonstration: the steps it sounds, the axis the phone turns about (as Specs/MeloPresto_Jammer_Spec.md section
# 7.3 names them: yaw, a turn; pitch, a bow; roll, a lean), the seconds the note is held, and the control paths
# ([seconds, value], from the note's start). The jammer's axes: yaw rightward is vibrato and leftward is tremolo;
# pitch is arousal; roll (a lean, left and right) is the Blue Axis, the jammer's pitch bend on a phone. The Blue Axis
# bends only the blue notes Me, Te and Fi (Me and Te as a pair) toward its landings; every other note stands still.
# The Blue Axis landings the lean holds at: the septimal optimum (Me, Te, Fi at 7/6, 7/4, 7/5) and the undecimal
# optimum (11/9, 11/6, 11/8). The build stops unless both are among the Kernel's own landings.
SEPTIMAL, UNDECIMAL = -0.474, 0.445
# Seconds of the bend demonstration where the Blue Axis stands still, by the position it stands at.
BLUE_HOLDS = {"before": (1.5, 2.5, 0.0), "septimal": (3.9, 5.1, SEPTIMAL), "between": (6.4, 7.1, 0.0), "undecimal": (8.5, 9.7, UNDECIMAL), "after": (11.0, 12.4, 0.0)}
DEMOS = {
    "vibrato": {"step": "inst.vibrato", "axis": "yaw", "hold": 12.0, "controls": {
        "vibrato_intensity": [[0, 0], [2.5, 0], [3.5, 0.7], [5.5, 0.7], [6.3, 0], [30, 0]],
        "tremolo_intensity": [[0, 0], [7.0, 0], [8.0, 0.9], [10.0, 0.9], [10.8, 0], [30, 0]]}},
    "arousal": {"step": "inst.arousal", "axis": "pitch", "hold": 9.5, "controls": {
        "arousal": [[0, 0], [2.5, 0], [4.0, 1], [6.0, 1], [7.5, 0], [30, 0]]}},
    "bend": {"step": "inst.bend", "axis": "roll", "hold": 12.5, "controls": {
        "blue_axis": [[0, 0], [2.6, 0], [3.6, SEPTIMAL], [5.2, SEPTIMAL], [6.0, 0], [7.2, 0], [8.2, UNDECIMAL], [9.8, UNDECIMAL], [10.6, 0], [30, 0]]}},
}
TAIL = 1.5
# The note the first two demonstrations hold, and the chord the Blue Axis demonstration holds: Do, Me, So and Te, two
# blue notes and two that are not.
NOTE = "Do₀"
CHORD = ["Do₀", "Me₀", "So₀", "Te₀"]
BLUE = {"Me", "Te", "Fi"}


def words() -> dict:
    """Every title, caption and word of captions.txt, by name."""
    entries, key = {}, None
    for line in (HERE / "captions.txt").read_text(encoding="utf-8").split("\n"):
        if line.startswith("#") or not line.strip():
            continue
        found = re.match(r"\[([a-z0-9.\-]+)\]$", line.strip())
        if found:
            key = found.group(1)
            continue
        name, _, text = line.partition(": ")
        if key == "inst.words":
            entries[name.strip()] = text.strip()
        elif key and name in ("caption", "title", "spoken"):
            entries[key if name != "spoken" else key + ".spoken"] = text.strip()
    needed = ["page.instruments", "lesson.instruments"] + [key for key, _ in STEPS] + AFTER
    needed += ["name.striso", "name.axis", "sensors.heading", "axis.turn", "axis.bow", "axis.lean", "meter.vibrato", "meter.tremolo",
               "meter.arousal", "meter.bend", "clip.motion", "clip.joysticks", "clip.link", "meter.septimal", "meter.undecimal",
               "note.clip", "note.sound", "note.narration"] + [f"credit.{k}{part}" for k in CREDITS for part in ("", ".link")]
    missing = [k for k in needed if not entries.get(k)]
    if missing:
        sys.exit(f"captions.txt lacks {missing}")
    for name, text in entries.items():
        if re.search(r"\btoo\b", text, re.I):
            sys.exit(f"captions.txt [{name}]: the word that sounds like the number two; write \"also\"")
    for k in CREDITS:
        if entries[f"credit.{k}.link"] not in entries[f"credit.{k}"]:
            sys.exit(f"captions.txt: the words of credit.{k}.link are not in credit.{k}")
    return entries


def kernel_facts() -> dict:
    """The exporter's facts: the phone and its button-field."""
    proc = subprocess.run(["cargo", "run", "-q", "-p", "jammer-lessons-export"], cwd=MELO, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit("the exporter failed: " + proc.stderr.strip()[-800:])
    return json.loads(proc.stdout)


# ---- Sound and its measurement -----------------------------------------------------------------------------------
def along(path: list, seconds) -> numpy.ndarray:
    return numpy.interp(seconds, [p[0] for p in path], [p[1] for p in path])


def sounded(notes: list, demo: dict, work: pathlib.Path, name: str) -> tuple:
    """The notes held on the Kernel's sound component while the controls follow their paths: (samples, exporter's reply)."""
    ask = {"sound": SOUND, "notes": [{"nPer": n["nPer"], "nGen": n["nGen"]} for n in notes], "path": [[0, 700], [demo["hold"] + TAIL, 700]],
           "stops": {"12-edo": 700}, "hold_seconds": demo["hold"], "tail_seconds": TAIL, "velocity": 0.7, "level_db": SFORZANDO_DB, "controls": demo["controls"]}
    if "blue_axis" in demo["controls"]:
        ask["blue_axis_stops"] = {"rest": 0.0, "septimal": SEPTIMAL, "undecimal": UNDECIMAL}
    wav = work / f"{name}_float.wav"
    proc = subprocess.run(["cargo", "run", "-q", "-p", "jammer-lessons-export", "--", "--held-notes", str(wav.resolve())], cwd=MELO, input=json.dumps(ask), capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit(f"{name}: the note could not be sounded: " + proc.stderr.strip()[-800:])
    samples = numpy.frombuffer(wav.read_bytes()[44:], dtype="<f4").reshape(-1, 2)
    if not numpy.abs(samples).max() > 0:
        sys.exit(f"{name}: silent")
    if numpy.abs(samples).max() >= 0.999:
        sys.exit(f"{name}: the sound component reaches full scale; lower SFORZANDO_DB")
    return samples, json.loads(proc.stdout)


def pitch_cents(mono: numpy.ndarray, hertz: float) -> numpy.ndarray:
    """The held note's pitch at every sample, in cents from `hertz`: the phase of its fundamental, taken alone."""
    spectrum, bins = numpy.fft.fft(mono), numpy.fft.fftfreq(len(mono), 1 / RATE)
    band = (bins > hertz * 2 ** (-300 / 1200)) & (bins < hertz * 2 ** (300 / 1200))
    phase = numpy.unwrap(numpy.angle(numpy.fft.ifft(numpy.where(band, 2 * spectrum, 0))))
    frequency = numpy.convolve(numpy.diff(phase) * RATE / (2 * math.pi), numpy.ones(480) / 480, mode="same")
    return 1200 * numpy.log2(numpy.maximum(frequency, 1) / hertz)


def level_db(mono: numpy.ndarray) -> numpy.ndarray:
    """The level in decibels every 10 ms."""
    frame = RATE // 100
    return 20 * numpy.log10(numpy.sqrt(numpy.convolve(mono ** 2, numpy.ones(frame) / frame, mode="same"))[::frame] + 1e-9)


def swing(series: numpy.ndarray, rate: float, a: float, b: float) -> tuple:
    """A regular swing within seconds a to b: (its half-height, as a sine's, and its rate in hertz)."""
    piece = series[int(a * rate):int(b * rate)]
    x = numpy.arange(len(piece))
    piece = piece - numpy.polyval(numpy.polyfit(x, piece, 2), x)
    spectrum, bins = numpy.abs(numpy.fft.rfft(piece * numpy.hanning(len(piece)), 1 << 18)), numpy.fft.rfftfreq(1 << 18, 1 / rate)
    keep = (bins > 2) & (bins < 12)
    return math.sqrt(2) * float(piece.std()), float(bins[keep][numpy.argmax(spectrum[keep])])


def brightness(mono: numpy.ndarray, a: float, b: float) -> float:
    """The spectral centroid from seconds a to b, in hertz."""
    piece = mono[int(a * RATE):int(b * RATE)]
    spectrum, bins = numpy.abs(numpy.fft.rfft(piece * numpy.hanning(len(piece)))), numpy.fft.rfftfreq(len(piece), 1 / RATE)
    keep = (bins > 50) & (bins < 10000)
    return float((spectrum[keep] * bins[keep]).sum() / spectrum[keep].sum())


def loudness(mono: numpy.ndarray, a: float, b: float) -> float:
    piece = mono[int(a * RATE):int(b * RATE)]
    return 20 * math.log10(math.sqrt(float((piece ** 2).mean())))


def peak_hz(mono: numpy.ndarray, a: float, b: float, near: float) -> float:
    """The frequency of the strongest partial within 80 cents of `near`, from seconds a to b."""
    piece = mono[int(a * RATE):int(b * RATE)] * numpy.hanning(int(b * RATE) - int(a * RATE))
    spectrum, bins = numpy.log(numpy.abs(numpy.fft.rfft(piece, 1 << 20)) + 1e-12), numpy.fft.rfftfreq(1 << 20, 1 / RATE)
    keep = numpy.nonzero((bins > near * 2 ** (-80 / 1200)) & (bins < near * 2 ** (80 / 1200)))[0]
    i = keep[numpy.argmax(spectrum[keep])]
    shift = 0.5 * (spectrum[i - 1] - spectrum[i + 1]) / (spectrum[i - 1] - 2 * spectrum[i] + spectrum[i + 1])
    return float(bins[i] + shift * (bins[1] - bins[0]))


def blue_axis_measured(mono: numpy.ndarray, kernel: dict) -> dict:
    """Each chord note's frequency in each still stretch of the bend demonstration, against the Kernel's: for each
    stretch and note, (measured Hz, the Kernel's Hz, the Kernel's bend in cents). The Kernel's frequency is the note's
    frequency without the bend (`note_frequency`) raised by the Kernel's bend (`blue_axis_delta_cents`)."""
    stop_of = {0.0: "rest", SEPTIMAL: "septimal", UNDECIMAL: "undecimal"}
    table = {}
    for stretch, (a, b, position) in BLUE_HOLDS.items():
        for label, at in kernel["stops"][stop_of[position]].items():
            want = at["unbent_hz"] * 2 ** (at["bend_cents"] / 1200)
            table.setdefault(stretch, {})[label] = (peak_hz(mono, a, b, at["unbent_hz"]), want, at["bend_cents"])
    return table


def measure(name: str, mono: numpy.ndarray, hertz: float, still: numpy.ndarray, kernel: dict = None) -> dict:
    """What the demonstration does, measured from its sound; stops the build if it does not do what its sentence says.
    `still` is the same note held the same way with no motion, for comparison."""
    failures, found = [], {}
    if name == "vibrato":
        cents, levels = pitch_cents(mono, hertz), level_db(mono)
        rest_pitch, _ = swing(cents, RATE, 1.5, 2.45)
        vib_depth, vib_rate = swing(cents, RATE, 3.7, 5.4)
        vib_level, _ = swing(levels, 100, 3.7, 5.4)
        gap_pitch, _ = swing(cents, RATE, 6.4, 6.95)
        trem_depth, trem_rate = swing(levels, 100, 8.2, 9.9)
        trem_pitch, _ = swing(cents, RATE, 8.2, 9.9)
        rest_level, _ = swing(levels, 100, 1.5, 2.45)
        found = {"vibrato_depth_cents": vib_depth, "vibrato_rate_hz": vib_rate, "tremolo_depth_db": trem_depth, "tremolo_rate_hz": trem_rate,
                 "pitch_swing_at_rest_cents": rest_pitch, "pitch_swing_between_cents": gap_pitch, "pitch_swing_during_tremolo_cents": trem_pitch,
                 "level_swing_at_rest_db": rest_level, "level_swing_during_vibrato_db": vib_level}
        if not (vib_depth >= 10 and 4 <= vib_rate <= 8):
            failures.append(f"the vibrato is {vib_depth:.1f} cents at {vib_rate:.2f} Hz")
        if not (rest_pitch < 2 and gap_pitch < 3):
            failures.append(f"the pitch swings {rest_pitch:.1f} cents at rest and {gap_pitch:.1f} cents between vibrato and tremolo")
        if not (trem_depth >= 3 and 4 <= trem_rate <= 8 and trem_depth >= 3 * max(vib_level, rest_level)):
            failures.append(f"the tremolo is {trem_depth:.1f} dB at {trem_rate:.2f} Hz (during vibrato the level swings {vib_level:.1f} dB)")
        if not trem_pitch < vib_depth / 3:
            failures.append(f"during the tremolo the pitch swings {trem_pitch:.1f} cents, against {vib_depth:.1f} in the vibrato")
    elif name == "arousal":
        windows = {"before": (1.5, 2.45), "aroused": (4.3, 6.0), "after": (8.0, 9.5)}
        moved = {k: (brightness(mono, *w), loudness(mono, *w)) for k, w in windows.items()}
        rest = {k: (brightness(still, *w), loudness(still, *w)) for k, w in windows.items()}
        found = {"brightness_hz": {k: v[0] for k, v in moved.items()}, "level_db": {k: v[1] for k, v in moved.items()},
                 "still_brightness_hz": {k: v[0] for k, v in rest.items()}, "still_level_db": {k: v[1] for k, v in rest.items()}}
        found["brightness_ratio_aroused"] = moved["aroused"][0] / rest["aroused"][0]
        found["level_change_aroused_db"] = moved["aroused"][1] - rest["aroused"][1]
        found["brightness_fall_after"] = moved["after"][0] / moved["aroused"][0]
        found["level_change_after_db"] = moved["after"][1] - moved["aroused"][1]
        if abs(moved["before"][0] - rest["before"][0]) > 1 or abs(moved["before"][1] - rest["before"][1]) > 0.1:
            failures.append("before the phone moves the note is not the same as the note held still")
        if not (found["brightness_ratio_aroused"] >= 1.5 and found["level_change_aroused_db"] >= 0.5):
            failures.append(f"aroused, the note is {found['brightness_ratio_aroused']:.2f} times as bright and {found['level_change_aroused_db']:+.1f} dB against the note held still")
        if not (found["brightness_fall_after"] <= 0.8 and found["level_change_after_db"] < 0):
            failures.append(f"after the phone comes back the note does not calm: brightness x{found['brightness_fall_after']:.2f}, level {found['level_change_after_db']:+.1f} dB")
    elif name == "bend":
        landings = kernel["landings"]
        if not all(any(abs(x - want) < 1e-6 for x in landings) for want in (SEPTIMAL, UNDECIMAL)):
            failures.append(f"{SEPTIMAL} and {UNDECIMAL} are not both among the Kernel's Blue Axis landings {landings}")
        table = blue_axis_measured(mono, kernel)
        cents = lambda x, y: 1200 * math.log2(x / y)
        found = {"kernel_landings": landings, "landings": {}, "blue_error_cents": 0.0, "non_blue_drift_cents": 0.0, "return_cents": 0.0}
        for stretch, notes in table.items():
            for label, (got, want, bend) in notes.items():
                blue = label.rstrip("₀₁₂₋₃") in BLUE
                if stretch in ("septimal", "undecimal"):
                    found["landings"].setdefault(stretch, {})[label] = {"measured_hz": got, "kernel_hz": want, "kernel_bend_cents": bend, "error_cents": cents(got, want)}
                if blue and stretch in ("septimal", "undecimal"):
                    found["blue_error_cents"] = max(found["blue_error_cents"], abs(cents(got, want)))
                    if abs(bend) < 20:
                        failures.append(f"at the {stretch} landing the Kernel bends {label} by only {bend:.1f} cents")
                elif not blue:
                    # A note that is not blue stays where it was before the phone moved.
                    found["non_blue_drift_cents"] = max(found["non_blue_drift_cents"], abs(cents(got, table["before"][label][0])), abs(bend))
                if stretch in ("between", "after"):
                    found["return_cents"] = max(found["return_cents"], abs(cents(got, table["before"][label][0])))
        if found["blue_error_cents"] > 1.0:
            failures.append(f"a blue note misses the Kernel's frequency for its landing by {found['blue_error_cents']:.2f} cents")
        if found["non_blue_drift_cents"] > 0.2:
            failures.append(f"a note that is not blue moves {found['non_blue_drift_cents']:.3f} cents")
        if found["return_cents"] > 0.2:
            failures.append(f"at 0 the chord does not come back to its starting pitches (off by {found['return_cents']:.3f} cents)")
    if failures:
        sys.exit(f"{name}: the sound does not do what its sentence says: " + "; ".join(failures))
    return found


def in_time(name: str, mono: numpy.ndarray, hertz: float, controls: dict, kernel: dict = None) -> dict:
    """The sound follows the phone's path: in every half second where the path holds a control high, the sound shows
    the control; where the path holds every control at rest, it does not. Returns the count of half seconds checked."""
    checked, wrong = 0, []
    cents = pitch_cents(mono, hertz) if name == "vibrato" else None
    levels = level_db(mono) if name == "vibrato" else None
    for start in numpy.arange(1.0, max(p[0] for path in controls.values() for p in path if p[0] < 29) + 0.5, 0.5):
        a, b = float(start), float(start) + 0.5
        values = {key: along(path, numpy.linspace(a - 0.3, b, 9)) for key, path in controls.items()}   # 0.3 s for the sound to answer
        steady = {key: float(v[0]) for key, v in values.items() if numpy.ptp(v) < 1e-9}
        if len(steady) != len(values):
            continue   # the path moves within this half second
        checked += 1
        if name == "vibrato":
            pitch, _ = swing(cents, RATE, a, b)
            level, _ = swing(levels, 100, a, b)
            if steady["vibrato_intensity"] > 0.5 and pitch < 10 or steady["vibrato_intensity"] == 0 and steady["tremolo_intensity"] == 0 and (pitch > 3 or level > 1.0):
                wrong.append(f"{a:.1f} s: pitch swings {pitch:.1f} cents, level {level:.1f} dB")
            if steady["tremolo_intensity"] > 0.5 and level < 3:
                wrong.append(f"{a:.1f} s: the level swings {level:.1f} dB in the tremolo")
        elif name == "bend":
            # Me, the blue note heard most, against the Kernel's bend for the position the path holds.
            stop = {0.0: "rest", SEPTIMAL: "septimal", UNDECIMAL: "undecimal"}.get(round(steady["blue_axis"], 6))
            at = kernel["stops"][stop]["Me₀"]
            got = 1200 * math.log2(peak_hz(mono, a, b, at["unbent_hz"]) / at["unbent_hz"])
            if abs(got - at["bend_cents"]) > 1.5:
                wrong.append(f"{a:.1f} s: Me is {got:+.1f} cents from its unbent pitch where the path's position gives {at['bend_cents']:+.1f}")
        elif name == "arousal":
            pass   # measured against the note held still, in measure()
    if wrong:
        sys.exit(f"{name}: the sound is not in time with the phone's path: " + "; ".join(wrong[:6]))
    return {"half_seconds_checked": checked}


def mp3_of(samples: numpy.ndarray, work: pathlib.Path, name: str) -> bytes:
    """One gain brings the peak to 0.8 of full scale; nothing else is changed."""
    peak = float(numpy.abs(samples).max())
    level = work / f"{name}.wav"
    with wave.open(str(level), "wb") as out:
        out.setnchannels(2); out.setsampwidth(2); out.setframerate(RATE)
        out.writeframes((samples * (0.8 / peak) * 32767).astype("<i2").tobytes())
    mp3 = work / f"{name}.mp3"
    if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(level), "-codec:a", "libmp3lame", "-b:a", "128k", str(mp3)]).returncode != 0:
        sys.exit(f"could not encode {name}")
    return mp3.read_bytes()


def jpeg(image, longest: int) -> dict:
    """A picture on white, no larger than `longest` pixels on its longer side, as a JPEG data address."""
    from PIL import Image
    import io
    image = image.convert("RGBA")
    ground = Image.new("RGB", image.size, "white")
    ground.paste(image, mask=image.split()[3])
    scale = min(1.0, longest / max(ground.size))
    if scale < 1:
        ground = ground.resize((round(ground.width * scale), round(ground.height * scale)), Image.LANCZOS)
    out = io.BytesIO()
    ground.save(out, "JPEG", quality=82, optimize=True)
    return {"src": "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii"), "width": ground.width, "height": ground.height}


def made_smaller(source: pathlib.Path, target: pathlib.Path, video_filter: str, audio_kbps: int, excerpt: tuple) -> pathlib.Path:
    """The video's excerpt (its first `excerpt[0]` seconds, picture and sound faded out over the last `excerpt[1]`) as
    H.264 with AAC sound at VIDEO_KBPS, by a two-pass encoding. Kept in the working directory and remade only when the
    source or the settings change."""
    keep, fade = excerpt
    seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(source)], capture_output=True, text=True).stdout)
    if not 0 < fade < keep <= seconds:
        sys.exit(f"{source.name}: the excerpt {excerpt} does not fit its {seconds:.2f} s")
    stamp = target.with_suffix(".settings")
    settings = json.dumps([str(source), source.stat().st_size, source.stat().st_mtime, video_filter, audio_kbps, VIDEO_KBPS, keep, fade])
    if target.exists() and stamp.exists() and stamp.read_text() == settings:
        return target
    video_kbps = VIDEO_KBPS - audio_kbps
    log = str(target.with_suffix(".passlog"))
    common = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(source), "-t", f"{keep}", "-vf", f"{video_filter},fade=t=out:st={keep - fade}:d={fade}",
              "-c:v", "libx264", "-preset", "slow", "-b:v", f"{video_kbps}k", "-pix_fmt", "yuv420p", "-passlogfile", log]
    if subprocess.run(common + ["-pass", "1", "-an", "-f", "mp4", "/dev/null"]).returncode or \
       subprocess.run(common + ["-pass", "2", "-af", f"afade=t=out:st={keep - fade}:d={fade}", "-c:a", "aac", "-b:a", f"{audio_kbps}k", "-movflags", "+faststart", str(target)]).returncode:
        sys.exit(f"could not make {source.name} smaller")
    stamp.write_text(settings)
    return target


def media(args, said: dict) -> dict:
    """Every photograph and video the page carries: the Thummer photograph and author-recorded clips, and the Striso's and
    the Axis's (read from --media, never copied into the repository)."""
    from PIL import Image
    data = lambda path: "data:video/mp4;base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    missing = [str(p) for p in [args.clips / c["file"] for c in CLIPS.values()] + [args.media / n for n in STRISO_PHOTOS + [STRISO_VIDEO, AXIS_VIDEO]] if not p.exists()]
    if missing:
        sys.exit(f"missing media: {missing}")
    photos = {"thummer": jpeg(Image.open(PHOTO), PHOTO_HEIGHT)}
    for i, name in enumerate(STRISO_PHOTOS):
        photos[f"striso{i}"] = jpeg(Image.open(args.media / name), 1280)
    w, h, x, y = AXIS_WINDOW
    striso = made_smaller(args.media / STRISO_VIDEO, args.work / "striso_640.mp4", "scale=640:-2", 96, EXCERPTS["striso"])
    axis = made_smaller(args.media / AXIS_VIDEO, args.work / "axis_window.mp4", f"crop={w}:{h}:{x}:{y},scale=640:-2", 64, EXCERPTS["axis"])
    # A still of the Axis being played, from its video, for the picture of the three jammers.
    still = args.work / "axis_still.png"
    if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(AXIS_STILL_SECONDS), "-i", str(args.media / AXIS_VIDEO), "-frames:v", "1", "-vf", f"crop={w}:{h}:{x}:{y}", str(still)]).returncode:
        sys.exit("could not take a still of the Axis")
    photos["axis-still"] = jpeg(Image.open(still), 800)
    videos = {"inst.motion": data(args.clips / CLIPS["inst.motion"]["file"]), "inst.joysticks": data(args.clips / CLIPS["inst.joysticks"]["file"]), "striso": data(striso), "axis": data(axis)}
    return {"photos": photos, "videos": videos}


# The sentences said within a clip's step once its clip ends, in the order of the steps.
AFTER = [clip["after"] for clip in CLIPS.values() if clip.get("after")]


def narration(said: dict, work: pathlib.Path) -> dict:
    """Each step's recorded sentence, in Jim Plamondon's cloned voice, as a mono MP3 data address, by caption key. Stops
    if a step has no recording, if a recording says other words than the script, or if its words were heard to differ."""
    script = json.loads(NARRATION_SCRIPT.read_text(encoding="utf-8"))
    report = json.loads((NARRATION / "report.json").read_text(encoding="utf-8")) if (NARRATION / "report.json").exists() else {}
    beats, problems, voices = {b["key"]: b for b in script["beats"]}, [], {}
    for key in [key for key, _ in STEPS] + AFTER:
        beat = beats.get(key)
        if beat is None:
            problems.append(f"{key}: no sentence in the narration script"); continue
        if beat["text"] != said[key]:
            problems.append(f"{key}: the narration script's sentence is not captions.txt's (remake the script)"); continue
        flac, made = NARRATION / f"{beat['recording']}.flac", report.get(beat["recording"])
        if not flac.exists() or made is None:
            problems.append(f"{key}: no recording {beat['recording']}"); continue
        if made["speak"] != beat["speak"]:
            problems.append(f"{key}: the recording says other words than the script (stale)"); continue
        if made.get("words_differ", 0) > 0:
            problems.append(f"{key}: {made['words_differ']} words of the recording were heard to differ"); continue
        mp3 = work / f"voice_{beat['recording']}.mp3"
        if not mp3.exists() or mp3.stat().st_mtime < flac.stat().st_mtime:
            if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(flac), "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "64k", str(mp3)]).returncode:
                sys.exit(f"could not encode {flac.name}")
        seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)], capture_output=True, text=True).stdout)
        voices[key] = {"src": "data:audio/mpeg;base64," + base64.b64encode(mp3.read_bytes()).decode("ascii"), "seconds": seconds, "recording": beat["recording"]}
    if problems:
        sys.exit("the narration cannot be set into the page: " + "; ".join(problems))
    print(f"narration: {len(voices)} sentences, {sum(v['seconds'] for v in voices.values()):.1f} s in all")
    return voices


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work", type=pathlib.Path, default=ROOT.parent / "instruments_page_work", help="a working directory for the sounds")
    parser.add_argument("--no-sound", action="store_true", help="build the page without sound")
    parser.add_argument("--clips", type=pathlib.Path, default=CLIPS_FOLDER, help="the folder of the clips' own files (default: clips/ beside this file)")
    parser.add_argument("--without-narration", action="store_true", help="build without the narration (only while its recordings are being made)")
    parser.add_argument("--media", type=pathlib.Path, default=os.environ.get("MELO_INTRO_MEDIA"), help="the third-party media folder, outside this repository, holding instruments/ (default: $MELO_INTRO_MEDIA)")
    parser.add_argument("--output", type=pathlib.Path, default=OUTPUT, help="the page to write")
    args = parser.parse_args()
    if args.media is None:
        sys.exit("name the third-party media folder with --media or MELO_INTRO_MEDIA")
    args.media = pathlib.Path(args.media) / "instruments"
    said = words()
    kernel = kernel_facts()
    cells = [{k: c[k] for k in ("label", "name", "nPer", "nGen", "white", "cx", "cy", "vertices")} for c in kernel["cells"] if c["landscape"]]
    by_label = {c["label"]: c for c in cells}
    missing = [label for label in [NOTE] + CHORD + [n for chord_ in PLAYED for n in chord_] if label not in by_label]
    if missing:
        sys.exit(f"the phone held sideways has no note-button for {missing}")
    note, chord = by_label[NOTE], [by_label[label] for label in CHORD]
    args.work.mkdir(parents=True, exist_ok=True)
    carried = media(args, said)
    voices = {} if args.without_narration else narration(said, args.work)
    steps = []
    for key, scene in STEPS:
        step = {"key": key, "scene": scene, "caption": said[key]}
        if key in CLIPS:
            clip = CLIPS[key]
            step["media"] = {"video": key, "start": clip["start"], "title": said[clip["title"]], "watch": f"{WATCH}{clip['id']}{'&t=' + str(clip['start']) + 's' if clip['start'] else ''}"}
            if clip.get("after"):
                # Said in the same step once the clip ends; then the page goes on.
                step["after"] = {"key": clip["after"], "caption": said[clip["after"]]}
        if key == "inst.striso":
            step["media"] = {"title": said["name.striso"], "photos": [f"striso{i}" for i in range(len(STRISO_PHOTOS))], "photo_seconds": PHOTO_SECONDS,
                             "photo_credit": "striso-photos", "video": "striso", "start": 0, "credit": "striso-video"}
        if key == "inst.axis":
            step["media"] = {"title": said["name.axis"], "video": "axis", "start": 0, "credit": "axis-video"}
        steps.append(step)
    demos, sounds, report = {}, {}, {}
    for name, demo in DEMOS.items():
        demos[name] = {"step": demo["step"], "axis": demo["axis"], "hold": demo["hold"], "length": demo["hold"] + TAIL, "controls": demo["controls"], "notes": CHORD if name == "bend" else [NOTE]}
    if not args.no_sound:
        args.work.mkdir(parents=True, exist_ok=True)
        still_samples, _ = sounded([note], {"hold": DEMOS["arousal"]["hold"], "controls": {"arousal": [[0, 0], [30, 0]]}}, args.work, "still")
        still = still_samples.mean(axis=1)
        for name, demo in DEMOS.items():
            samples, reply = sounded(chord if name == "bend" else [note], demo, args.work, name)
            mono, hertz = samples.mean(axis=1), reply["hertz"]["12-edo"][NOTE]
            found = measure(name, mono, hertz, still, reply.get("blue_axis"))
            found.update(in_time(name, mono, hertz, demo["controls"], reply.get("blue_axis")))
            found["note_hz"] = hertz
            report[name] = found
            sounds[name] = "data:audio/mpeg;base64," + base64.b64encode(mp3_of(samples, args.work, name)).decode("ascii")
            print(f"{name}: " + json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in found.items() if not isinstance(v, dict)}))
            for k, v in found.items():
                if isinstance(v, dict) and k != "landings":
                    print(f"  {k}: " + ", ".join(f"{w} {x:.1f}" for w, x in v.items()))
            for stretch, notes in found.get("landings", {}).items():
                print(f"  {stretch} landing: " + "; ".join(f"{label} measured {v['measured_hz']:.3f} Hz, Kernel {v['kernel_hz']:.3f} Hz (bend {v['kernel_bend_cents']:+.2f} cents), off by {v['error_cents']:+.3f} cents" for label, v in notes.items()))
        (args.work / "measurements.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    facts = {"title": said["page.instruments"], "lesson": said["lesson.instruments"], "steps": steps, "words": {k: v for k, v in said.items() if "." in k and not k.startswith(("inst.", "page.", "lesson."))},
             "phone": {"width": kernel["phone"]["landscape"]["width"], "height": kernel["phone"]["landscape"]["height"], "active_diameter_px": kernel["phone"]["active_diameter_px"], "cells": cells},
             "note": NOTE, "demos": demos, "full_tilt_degrees": FULL_TILT_DEGREES, "landings": {"septimal": SEPTIMAL, "undecimal": UNDECIMAL},
             "sound": SOUND, "measured": report, "photos": carried["photos"], "videos": carried["videos"], "played": PLAYED,
             "narration": voices,
             "credits": {k: {"text": said[f"credit.{k}"], "link": said[f"credit.{k}.link"], "href": href} for k, href in CREDITS.items()}}
    template = TEMPLATE.read_text(encoding="utf-8")
    html = (template.replace("__TITLE__", said["page.instruments"]).replace("__FACTS_JSON__", json.dumps(facts, ensure_ascii=False, separators=(",", ":")))
            .replace("__SOUNDS_JSON__", json.dumps(sounds)))
    # The Proceed button and the series order (Lessons/series.json).
    html = series_controls.apply(html, OUTPUT.name)
    args.output.write_text(html, encoding="utf-8")
    print(f"carried media: " + ", ".join(f"{k} {len(v) * 3 // 4 // 1024} KB" for k, v in list(carried["videos"].items()) + [(k, p["src"]) for k, p in carried["photos"].items()]))
    print(f"wrote {args.output}: {len(steps)} steps; {len(cells)} note-buttons on the phone held sideways; "
          f"sounds: {', '.join(sounds) or 'none'}; {len(html.encode('utf-8')) // 1024} KB")


if __name__ == "__main__":
    main()
