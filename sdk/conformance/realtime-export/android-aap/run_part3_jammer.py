#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""MeloPresto Jammer plays an installed AAP synthesizer: the emulator check.

AAP is Audio Plugins For Android: each synthesizer is its own installed app,
which a host app calls across processes. UMP is the Universal MIDI Packet.
MeloPresto Jammer makes no synthesizer's sound itself: a note sounds in the
chosen AAP synthesizer, which is MeloPresto Singer (the plug-in inside
MeloPresto Jammer's own package, in its process `:synth`) until the jammist
chooses another, and whenever a chosen third-party one cannot play.

This driver works MeloPresto Jammer the way a jammist does, through its
screen, with scripted touches sent by `adb` (the Android debug bridge). It
chooses a synthesizer on the menu, opens Free Play, holds note-buttons, and
then reads two things a debug build of MeloPresto Jammer records when it is
started with the extra `org.melopresto.jammer.DEBUG_HOSTED_CAPTURE`: every
UMP word the app handed the plug-in, and the plug-in's first audio channel as
the host library returned it. The driver forms no MIDI message and holds no
pitch table of MeloPresto Jammer's: the pitch it expects of a note-button is
computed here from the lattice definition alone,

    Reference Pitch (the pitch Re0 sounds) x 2 ^ ((nPer x period + nGen x generator) / 1200),

and the pitch that sounded is read from the recording by the estimator of
`aap_analyze.py`, which knows nothing of what was sent.

What the recording is, and is not: it is the plug-in's output buffer inside
MeloPresto Jammer, block after block. It is not sound from a loudspeaker: the
emulator runs with no audio device, and nothing after the buffer (Android's
mixer, a route, a transducer) is in it. It shows pitch and silence; it does
not show loudness at the ear or the time from touch to sound.

Emulator only: the driver refuses any device whose serial does not begin
with `emulator-`.

Usage (the emulator `JiMS_API_36_1_ARM64` running, the four plug-in apps and
a debug build of MeloPresto Jammer installed):

    python run_part3_jammer.py pitch --out <evidence folder> [--runs 3]
    python run_part3_jammer.py pitch --out <evidence folder> --apps melopresto_singer_as_started
    python run_part3_jammer.py held --out <evidence folder> [--runs 3]
    python run_part3_jammer.py early --out <evidence folder> [--runs 3]
    python run_part3_jammer.py lifecycle --out <evidence folder> --ob-xf-apk <the installed OB-Xf port's own file>
    python run_part3_jammer.py lifecycle --out <evidence folder> --cases synth-process-killed
    python run_part3_jammer.py summarize --out <evidence folder> --record results/part3-jammer.json
"""
import argparse
import atexit
import base64
import hashlib
import json
import os
import re
import socket
import struct
import subprocess
import time
from pathlib import Path

import numpy as np

import aap_analyze
import run_measure
from run_measure import ADB, emulator_serial, refuse_retired_app

# The device: the one running emulator, unless `--serial` names another (a phone). On a phone the driver
# never clears the app's data, grants no permission when it installs, and writes no file outside the app.
DEVICE = None


def device_serial():
    return DEVICE or emulator_serial()


def on_phone():
    return DEVICE is not None and not DEVICE.startswith("emulator-")


def adb(*arguments, check=True, capture=True, stdin=None, timeout=600):
    return subprocess.run([ADB, "-s", device_serial(), *arguments], capture_output=capture, check=check, stdin=stdin, timeout=timeout)


def shell(command, check=True):
    return adb("shell", command, check=check).stdout.decode(errors="replace")

JAMMER = "com.melopresto.jammer"
CAPTURE_EXTRA = "org.melopresto.jammer.DEBUG_HOSTED_CAPTURE"
BRIDGE_EXTRA = "org.melopresto.jammer.DEBUG_PARAM_BRIDGE"
AGE_GATE_EXTRA = "org.melopresto.jammer.DEBUG_AGE_GATE_PASSED"
BRIDGE_PORT = 8787
# The Mac's end of the forward, chosen by adb for each start (see `forward_bridge`).
HOST_PORT = None


def _remove_forward(port):
    try:
        adb("forward", "--remove", f"tcp:{port}", check=False)
    except Exception:  # the device may be gone; the forward then went with it
        pass


def forward_bridge():
    """Forwards the debug bridge on a free port of the Mac that adb chooses (tcp:0), and returns it.

    A fixed port is shared by every driver on the Mac: a phone's driver and an
    emulator's, each forwarding it, sent one device's notes to the other's
    MeloPresto Jammer. A port that adb chooses is this device's alone.
    """
    global HOST_PORT
    if HOST_PORT is not None:
        adb("forward", "--remove", f"tcp:{HOST_PORT}", check=False)  # this driver's own earlier forward, never another's
    HOST_PORT = int(adb("forward", "tcp:0", f"tcp:{BRIDGE_PORT}").stdout.decode().strip())
    # The forward ends with the driver.
    atexit.register(_remove_forward, HOST_PORT)
    return HOST_PORT
BRIDGE_PROTOCOL = "melo.jammer.debug.param_bridge.v1"

# The tuning the notes are played in: quarter-comma meantone, whose generator
# (the major fifth, M5) is 696.578 cents; the period is 1200 cents and the
# Reference Pitch, which Re0 sounds, is D4 at A4 = 440 Hz.
PERIOD_CENTS = 1200.0
GENERATOR_CENTS = 696.578
REFERENCE_HZ = 440.0 * 2 ** (-7 / 12)

# The note-buttons played, as the screen names them, with their lattice
# positions (whole periods, whole generators from Re0). Where each is on the
# screen is read from the screen (each note-button's accessibility
# description, "<name> note center, ..."), by `locate_buttons`.
# Each run checks from the words that the touch reached the intended
# note-button: the key number sent must be the lattice pitch's nearest key.
# On the button-field a major fifth (M5) is up and to the right, a minor fourth
# (m4, a period less a generator) up and to the left, and a major second (M2,
# two generators less a period) along the row. In 12-edo (the equal division
# of the octave into 12 steps) the generator is 700 cents, so a note of nGen
# generators stands nGen x (696.578 - 700) cents away from 12-edo in this
# tuning: only Re0 is on it.
NOTE_BUTTONS = [
    {"name": "Re0", "n_per": 0, "n_gen": 0},
    {"name": "La0", "n_per": 0, "n_gen": 1},
    {"name": "Ti0", "n_per": -1, "n_gen": 3},
    {"name": "Fa0", "n_per": 2, "n_gen": -3},
    {"name": "Do1", "n_per": 2, "n_gen": -2},
]
RE0 = NOTE_BUTTONS[0]
LA0 = NOTE_BUTTONS[1]
HOLD_MS = 1600
GAP_SECONDS = 0.9

APPS = {
    "surge_xt": {"label": "Surge-XT AAP", "package": "org.androidaudioplugin.ports.juce.surge_xt", "preset": None},
    "dexed": {"label": "Dexed AAP", "package": "org.androidaudioplugin.ports.juce.dexed", "preset": 16},
    "odin2": {"label": "Odin2 AAP", "package": "org.androidaudioplugin.ports.juce.odin2", "preset": None},
    # Reported and not gated: a sound whose own pitch wanders by about 5 cents (Part 1) says
    # nothing certain about the carrier within the tolerance.
    "ob_xf": {"label": "OB-Xf AAP", "package": "org.androidaudioplugin.ports.juce.ob_xf", "preset": None, "gated": False},
    "dexed_as_loaded": {"label": "Dexed AAP", "package": "org.androidaudioplugin.ports.juce.dexed", "preset": None, "gated": False},
    # MeloPresto Synth, the AAP plug-in inside MeloPresto Jammer's own package (process :synth), with the
    # sound it starts on (Pipes); held to a 1-cent pitch tolerance rather than the 5-cent general threshold.
    "melopresto_synth": {"label": "MeloPresto DT_Synth", "package": "com.melopresto.jammer", "preset": None, "tolerance_cents": 1.0},
    # MeloPresto Singer, the second plug-in of the same library, which sings each note on its syllable.
    "melopresto_singer": {"label": "MeloPresto Singer", "package": "com.melopresto.jammer", "preset": None, "tolerance_cents": 1.0},
    # The same plug-in as MeloPresto Jammer starts it by itself on a new start with nothing stored: no row of the
    # menu is touched, so the run shows that the synthesizer chosen without the jammist is MeloPresto Singer and
    # that it sings in tune.
    "melopresto_singer_as_started": {"label": "MeloPresto Singer", "package": "com.melopresto.jammer", "preset": None, "tolerance_cents": 1.0,
                                     "gated": False, "as_started": True},
}
GATED_APPS = [app for app, spec in APPS.items()
              if spec.get("gated", True) and spec["package"] and app not in ("melopresto_synth", "melopresto_singer", "melopresto_singer_as_started")]

# The synthesizer chosen until the jammist chooses another, and the one a third-party synthesizer gives way to:
# MeloPresto Singer. What the menu says of it (the words are MeloPresto Jammer's, in OutputChoosers.kt).
MELOPRESTO_SYNTH = APPS["melopresto_synth"]["label"]
DEFAULT_SYNTH = APPS["melopresto_singer"]["label"]
DEFAULT_SYNTH_PLAYS = DEFAULT_SYNTH + " plays."
# The end of the notice after a third-party synthesizer was removed, stopped or could not be started.
WENT_TO_THE_DEFAULT_SYNTH = "MeloPresto Jammer went to " + DEFAULT_SYNTH + "."
# After the process of MeloPresto Jammer's own synthesizers stopped once: the chosen one is started again by itself, and the notice says so.
STARTED_AGAIN = DEFAULT_SYNTH + " stopped, and MeloPresto Jammer started it again."
# No sample of MeloPresto Synth or MeloPresto Singer passes this: the plug-in's output limiter.
LIMITER_CEILING = 0.95
# The state in which no synthesizer can sound: its notice, its status, and the one control that starts the chosen one again.
NO_SYNTHESIZER_CAN_SOUND = "No synthesizer can sound:"
NO_SYNTHESIZER_PLAYS = "No synthesizer plays."
RETRY = "Retry"
# The process MeloPresto Synth's plug-in runs in, inside MeloPresto Jammer's package.
SYNTH_PROCESS = f"{JAMMER}:synth"


def gave_way(texts):
    """What the menu says after a third-party synthesizer gave way to MeloPresto Singer: the notice, and whether
    MeloPresto Singer plays yet (it is silent while it starts)."""
    return {"notice_on_screen": next((text for text in texts if WENT_TO_THE_DEFAULT_SYNTH in text), None),
            "default_synth_plays": any(text.startswith(DEFAULT_SYNTH_PLAYS) for text in texts)}


def no_synthesizer(texts):
    """Whether the menu shows the state in which no synthesizer can sound: the one notice, the status, and "Retry"."""
    notice = next((text for text in texts if text.startswith(NO_SYNTHESIZER_CAN_SOUND) or (" " + NO_SYNTHESIZER_CAN_SOUND) in text), None)
    status = any(text.startswith(NO_SYNTHESIZER_PLAYS) for text in texts)
    retry = RETRY in texts
    return {"notice_on_screen": notice, "status_says_no_synthesizer_plays": status, "retry_is_offered": retry,
            "silent_state": bool(notice and status and retry)}


def instances_of(instances, package):
    """The recorded plug-in instances of one package, in order. A run's recording holds MeloPresto Singer's instances
    beside the chosen synthesizer's: MeloPresto Jammer starts it by itself on a new start with nothing stored, and
    again when a third-party synthesizer gives way."""
    return [instance for instance in instances if instance["facts"].get("package") == package]
# Within this many cents the sounding pitch counts as the intended one.
TOLERANCE_CENTS = 5.0
# A stricter tolerance may be asked for with --tolerance; each result names the one it was judged by.


def lattice_hz(note):
    """The pitch the lattice definition gives a note in the tuning above."""
    return REFERENCE_HZ * 2 ** ((note["n_per"] * PERIOD_CENTS + note["n_gen"] * GENERATOR_CENTS) / 1200)


def nearest_key(hz):
    return int(round(69 + 12 * np.log2(hz / 440.0)))


# --- the screen -----------------------------------------------------------------------------

def screen_name(name):
    """A note-button's name as the screen writes it: the number in subscript digits (Re0 is written Re₀, Do-1 Do₋₁)."""
    return re.sub(r"-?\d+$", lambda found: found.group(0).translate(str.maketrans("-0123456789", "₋₀₁₂₃₄₅₆₇₈₉")), name)


def screen_texts():
    """Every text or accessibility description on the screen with the centre of its bounds, read from
    Android's view of the screen and written to no file on the device."""
    for _ in range(5):
        xml = adb("exec-out", "uiautomator dump /dev/tty", check=False).stdout.decode(errors="replace")
        found = re.findall(r'<node[^>]*?text="([^"]*)"[^>]*?content-desc="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml)
        if found:
            return [((text or desc).replace("&amp;", "&").replace("&apos;", "'"), (int(a) + int(c)) // 2, (int(b) + int(d)) // 2)
                    for text, desc, a, b, c, d in found if text or desc]
        time.sleep(0.5)
    return []


def locate_buttons():
    """Reads where each note-button played is on the screen now (the button-field must be shown)."""
    texts = screen_texts()
    for note in NOTE_BUTTONS:
        found = next(((x, y) for text, x, y in texts if text.startswith(screen_name(note["name"]) + " note center")), None)
        if found is None:
            raise SystemExit(f"the button-field shows no note-button {note['name']}")
        note["x"], note["y"] = found


def find_text(part, texts=None):
    for text, x, y in texts if texts is not None else screen_texts():
        if part in text:
            return text, x, y
    return None


def wait_text(part, timeout=40.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        found = find_text(part)
        if found:
            return found
        time.sleep(0.4)
    raise SystemExit(f"the screen never showed: {part!r}; it shows {[text for text, _, _ in screen_texts()]}")


def tap(x, y):
    shell(f"input tap {x} {y}")


def tap_text(part, timeout=40.0):
    _, x, y = wait_text(part, timeout)
    tap(x, y)


def find_exact(whole, texts=None):
    """The text on the screen that is exactly `whole`. A control is found by its whole label: the notice that no
    synthesizer can sound says "Tap Retry …", and a search for a part would find the notice before the control."""
    for text, x, y in texts if texts is not None else screen_texts():
        if text == whole:
            return text, x, y
    return None


def tap_exact(whole, timeout=40.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        found = find_exact(whole)
        if found:
            tap(found[1], found[2])
            return
        time.sleep(0.4)
    raise SystemExit(f"the screen never showed the control {whole!r}; it shows {[text for text, _, _ in screen_texts()]}")


def hold(x, y, milliseconds):
    """One touch held on one spot."""
    shell(f"input swipe {x} {y} {x} {y} {milliseconds}")


def screenshot(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        subprocess.run([ADB, "-s", device_serial(), "exec-out", "screencap", "-p"], stdout=handle, check=True)


def crash_lines():
    log = adb("logcat", "-d", check=False).stdout.decode(errors="replace")
    pattern = re.compile(r"FATAL EXCEPTION|UnsatisfiedLinkError|No implementation found|RegisterNatives failed|SIGSEGV|SIGABRT")
    return [line for line in log.splitlines() if pattern.search(line) and (JAMMER in line or "AndroidRuntime" in line or "libc" in line)], log


# --- MeloPresto Jammer ----------------------------------------------------------------------

def start_jammer(capture, fresh=True):
    refuse_retired_app(shell("pm list packages", check=False))
    if on_phone():
        # Avoid interrupting active device use: nothing is started over another foreground app or over a lock screen.
        window = shell("dumpsys window", check=False)
        front = (re.findall(r"mCurrentFocus=Window\{\S+ \S+ ([^}]*)\}", window) or [""])[-1]
        if "isKeyguardShowing=true" in window or (front and JAMMER not in front and "launcher" not in front.lower()):
            raise SystemExit(f"the phone is locked or another app is in front ({front.split('/')[0]}); nothing is started")
    shell(f"am force-stop {JAMMER}")
    if fresh and not on_phone():
        # A new start with no stored choice (MeloPresto Singer plays until a synthesizer is chosen) and no MIDI
        # destination. Never on a phone: preserve existing user data on the device.
        shell(f"pm clear {JAMMER}")
    if on_phone():
        # Only this run's recording may be read: an earlier run of the same name left its files in the app's folder.
        shell(f"run-as {JAMMER} rm -rf files/hosted-capture/{capture}", check=False)
    adb("logcat", "-c", check=False)
    forward_bridge()
    shell(f"am start -n {JAMMER}/org.melopresto.jammer.MainActivity --es {CAPTURE_EXTRA} {capture} --ez {BRIDGE_EXTRA} true --ez {AGE_GATE_EXTRA} true")
    wait_text("Synthesizer")


def bridge(message):
    """One request to the debug build's parameter bridge (a WebSocket on the device, reached through adb forward).

    The bridge states its parameters when a connection opens; that statement and
    the reply to `message` are returned. With no message only the statement is read.
    """
    with socket.create_connection(("127.0.0.1", HOST_PORT), timeout=10) as link:
        key = base64.b64encode(os.urandom(16)).decode()
        link.sendall((f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{HOST_PORT}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                      f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        pending = b""
        while b"\r\n\r\n" not in pending:
            pending += link.recv(4096)
        pending = pending.split(b"\r\n\r\n", 1)[1]

        def need(count):
            nonlocal pending
            while len(pending) < count:
                more = link.recv(65536)
                if not more:
                    raise SystemExit("the parameter bridge closed the connection")
                pending += more
            taken, pending = pending[:count], pending[count:]
            return taken

        def read_frame():
            head = need(2)
            length = head[1] & 0x7F
            if length == 126:
                length = struct.unpack(">H", need(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", need(8))[0]
            return need(length).decode()

        snapshot = json.loads(read_frame())
        if message is None:
            return snapshot, None
        payload = json.dumps(message).encode()
        mask = os.urandom(4)
        head = bytes([0x81, 0x80 | len(payload)]) if len(payload) < 126 else bytes([0x81, 0x80 | 126]) + struct.pack(">H", len(payload))
        link.sendall(head + mask + bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload)))
        return snapshot, json.loads(read_frame())


def set_tuning():
    """Puts the engine in the tuning above and returns what the app then states its tuning to be."""
    value = {"temperament": "syntonic", "generator_cents": GENERATOR_CENTS, "period_cents": PERIOD_CENTS, "reference_tone": REFERENCE_HZ,
             "prime_limit": 2.0, "tone_diamond": {"x": 0.0, "y": 0.0}}
    _, reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "set_tuning_snapshot", "seq": 1, "id": "tuning.snapshot", "value": value})
    if not reply.get("ok"):
        raise SystemExit(f"the parameter bridge refused the tuning: {reply}")
    time.sleep(0.3)
    snapshot, _ = bridge(None)
    return snapshot["values"]["tuning.snapshot"]


def choose_synth(app, folder):
    """Chooses the synthesizer on the menu (by its row: its name and its package's version), and its preset where the
    app's profile was shown on one. An app marked `as_started` is not chosen: the menu is only read, after a new
    start with nothing stored, and must show MeloPresto Singer playing with no row touched."""
    spec = APPS[app]
    if not spec.get("as_started"):
        tap_text(spec["label"] + ", version")
    status, _, _ = wait_text(spec["label"] + " plays.")
    if spec["preset"] is not None:
        for index in range(spec["preset"] + 1):
            tap_text("Next preset")
            wait_text(f"Preset {index + 1} of ")
        status, _, _ = wait_text(spec["label"] + " plays.")
    screenshot(folder / "menu-chosen.png")
    texts = [text for text, _, _ in screen_texts()]
    return status, texts


def pull_capture(capture, folder):
    folder.mkdir(parents=True, exist_ok=True)
    tar = subprocess.Popen([ADB, "-s", device_serial(), "exec-out", f"run-as {JAMMER} tar -c -C files/hosted-capture {capture}"],
                           stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(folder)], stdin=tar.stdout, check=False)
    tar.wait()
    return folder / capture


def read_instances(capture_folder):
    """Each recorded plug-in instance: its facts, the words handed over by block, and its audio."""
    instances = []
    for facts in sorted(capture_folder.glob("*.json")):
        if facts.name.endswith(".track.json"):
            continue  # what Android granted the instance's audio track, beside its own facts
        handed = []
        ended_block = None
        words_file = facts.with_suffix(".words")
        for line in words_file.read_text().splitlines() if words_file.exists() else []:
            block, *words = line.split()
            if words == ["ENDED"]:
                ended_block = int(block)
            else:
                handed.append((int(block), [int(word, 16) for word in words]))
        audio_file = facts.with_suffix(".f32")
        audio = np.fromfile(audio_file, dtype="<f4") if audio_file.exists() else np.zeros(0, dtype="<f4")
        instances.append({"stem": facts.stem, "facts": json.loads(facts.read_text()), "handed": handed, "ended_block": ended_block, "audio": audio})
    return instances


def channel_voice(word):
    """(status nibble, channel, first data byte, second data byte) of a UMP word of message type 2, else None."""
    if word >> 28 != 2:
        return None
    return (word >> 20) & 0xF, (word >> 16) & 0xF, (word >> 8) & 0x7F, word & 0x7F


def notes_in(instance):
    """The notes in the order they were handed over: key, channel, the block of the Note On and of its Note Off."""
    notes = []
    for block, words in instance["handed"]:
        for word in words:
            voice = channel_voice(word)
            if voice is None:
                continue
            status, channel, key, velocity = voice
            if status == 0x9 and velocity > 0:
                notes.append({"key": key, "channel": channel, "on_block": block, "off_block": None})
            elif status == 0x8 or (status == 0x9 and velocity == 0):
                for note in notes:
                    if note["key"] == key and note["channel"] == channel and note["off_block"] is None:
                        note["off_block"] = block
                        break
    return notes


# --- MeloPresto Support ---------------------------------------------------------------------
#
# When the profile of the synthesizer's build confirms MeloPresto Support, MeloPresto Jammer sends
# each note's lattice position, the stated tuning state and the motion values, not key numbers.
# The driver reads those words with the shared code alone (`run_measure.melo_support_words`, the
# session crate's example program), as a receiver would: it forms and decodes no MIDI message itself.

SUPPORT_STATUS = "(MeloPresto Support)"


def native_read(instance):
    """What a MeloPresto Support receiver reads from the words handed over, block by block."""
    blocks = [{"block": block, "words": words} for block, words in instance["handed"]]
    return run_measure.melo_support_words({"mode": "read", "group": 0, "blocks": blocks}) if blocks else []


def native_notes(read):
    """The notes in the order they were sent: lattice position, the pitch sent, the block of the note start and of its end."""
    notes = []
    for entry in read:
        for item in entry["read"]:
            event = item.get("event") or {}
            if event.get("kind") == "note_on":
                notes.append({"voice": event["voice"], "n_per": event["n_per"], "n_gen": event["n_gen"], "frequency_hz": event["frequency_hz"],
                              "on_block": entry["block"], "off_block": None})
            elif event.get("kind") == "note_off":
                for note in notes:
                    if note["voice"] == event["voice"] and note["off_block"] is None:
                        note["off_block"] = entry["block"]
                        break
    return notes


def native_events(read, kind):
    """(block, event) of every event of one kind (`expression`, `tuning`), and (block, state) for `state`."""
    found = []
    for entry in read:
        for item in entry["read"]:
            if kind == "state" and "state" in item:
                found.append((entry["block"], item["state"]))
            elif (item.get("event") or {}).get("kind") == kind:
                found.append((entry["block"], item["event"]))
    return found


def word_kinds(instance, after_block=-1):
    """How many words of each kind were handed over."""
    names = {0x8: "note_off", 0x9: "note_on", 0xB: "control_change", 0xE: "pitch_bend"}
    counts = {}
    for block, words in instance["handed"]:
        if block <= after_block:
            continue
        at = 0
        while at < len(words):
            word = words[at]
            # A packet of several words (MIDI 2.0 channel voice, SysEx8) is counted once, by its first word.
            at += run_measure.aap_plan.ump.packet_words(word)
            voice = channel_voice(word)
            if voice is not None:
                kind = names.get(voice[0], f"channel_voice_{voice[0]:X}")
            elif word >> 28 == 0 and (word >> 20) & 0xF == 2:
                kind = "jr_timestamp"
            elif word >> 28 == 4:
                kind = "midi2_" + names.get((word >> 20) & 0xF, f"channel_voice_{(word >> 20) & 0xF:X}")
            elif word >> 28 == 5:
                kind = "sysex8_packet"
            else:
                kind = f"other_{word:08X}"
            counts[kind] = counts.get(kind, 0) + 1
    return counts


# --- the pitch check ------------------------------------------------------------------------

def play_series(folder):
    tap_text("Free Play")
    time.sleep(4.0)  # real time for a new instance to settle before the first note (Surge XT needs about half a second)
    locate_buttons()
    screenshot(folder / "button-field.png")
    for note in NOTE_BUTTONS:
        hold(note["x"], note["y"], HOLD_MS)
        time.sleep(GAP_SECONDS)
    shell("input keyevent BACK")
    wait_text("Synthesizer")


def measure_run(app, run, out):
    folder = out / "pitch" / app / f"run{run}"
    capture = f"pitch_{app}_run{run}"
    start_jammer(capture)
    screenshot(folder / "menu-start.png")
    status, texts = choose_synth(app, folder)
    tuning = set_tuning()
    play_series(folder)
    time.sleep(0.5)
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    instances = read_instances(pull_capture(capture, folder))
    native = SUPPORT_STATUS in status
    if native:
        reads = [native_read(instance) for instance in instances]
        playing = [(instance, native_notes(read)) for instance, read in zip(instances, reads) if native_notes(read)]
    else:
        playing = [(instance, notes_in(instance)) for instance in instances if notes_in(instance)]
    if len(playing) != 1:
        raise SystemExit(f"{app} run {run}: {len(playing)} recorded instances hold notes; expected one")
    instance, notes = playing[0]
    rate, frames = instance["facts"]["sample_rate"], instance["facts"]["block_frames"]
    key_numbers_alone = "sent key numbers alone" in status
    rows = []
    for expected, played in zip(NOTE_BUTTONS, notes):
        intended = lattice_hz(expected)
        key = nearest_key(intended)
        start = played["on_block"] * frames + int(0.3 * rate)
        end = (played["off_block"] if played["off_block"] is not None else played["on_block"] + int(HOLD_MS / 1000 * rate / frames)) * frames
        peaks = aap_analyze.peaks_near(instance["audio"][start:end], aap_analyze.key_hz(key), rate)
        sounding = aap_analyze.key_hz(key) * 2 ** (peaks[0] / 1200) if peaks else None
        target = aap_analyze.key_hz(key) if key_numbers_alone else intended
        rows.append({
            "note_button": expected["name"], "n_per": expected["n_per"], "n_gen": expected["n_gen"],
            "lattice_hz": intended, "lattice_cents_from_12tet_key": 1200 * np.log2(intended / aap_analyze.key_hz(key)),
            "nearest_key": key,
            **({"lattice_sent": [played["n_per"], played["n_gen"]], "pitch_sent_hz": played["frequency_hz"]} if native
               else {"key_sent": played["key"], "channel_sent": played["channel"]}),
            "sounding_hz": sounding,
            "error_cents": None if sounding is None else 1200 * np.log2(sounding / target),
            "error_is_against": "the nearest key in 12-edo" if key_numbers_alone else "the lattice pitch",
        })
    errors = [abs(row["error_cents"]) for row in rows if row["error_cents"] is not None]
    kinds = word_kinds(instance)
    passed = (len(notes) == len(NOTE_BUTTONS) and len(errors) == len(NOTE_BUTTONS) and max(errors) <= APPS[app].get("tolerance_cents", TOLERANCE_CENTS)
              and all(row["lattice_sent"] == [row["n_per"], row["n_gen"]] if native else row["key_sent"] == row["nearest_key"] for row in rows)
              and not crashes)
    if key_numbers_alone:
        passed = passed and set(kinds) <= {"note_on", "note_off"}
    result = {
        "app": app, "run": run, "gated": APPS[app].get("gated", True),
        "package": instance["facts"]["package"], "plugin_id": instance["facts"]["plugin_id"],
        "version": f'{instance["facts"]["version_name"]} ({instance["facts"]["version_code"]})',
        "status_on_screen": status, "preset_on_screen": next((text for text in texts if text.startswith("Preset")), None),
        "tuning_stated_by_the_app": tuning,
        "key_numbers_alone": key_numbers_alone, "melopresto_support": native, "words_by_kind": kinds, "notes": rows,
        "worst_error_cents": max(errors) if errors else None, "crash_lines": crashes, "tolerance_cents": APPS[app].get("tolerance_cents", TOLERANCE_CENTS), "pass": bool(passed),
    }
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print(f'{app} run {run}: worst {result["worst_error_cents"]} cents, words {kinds}, pass {passed}', flush=True)
    return result


def pitch(out, runs, apps):
    results = [measure_run(app, run, out) for app in apps for run in range(1, runs + 1)]
    # Runs of other apps made earlier into the same folder are kept.
    record = out / "pitch" / "results.json"
    earlier = [result for result in json.loads(record.read_text()) if result["app"] not in apps] if record.exists() else []
    record.write_text(json.dumps(earlier + results, indent=1) + "\n")


# --- held notes through MeloPresto Support --------------------------------------------------
#
# A held Blue Note follows the Blue Axis, and a held note follows a change of the tuning, as they
# happen. The Blue Axis is moved the way a jammist moves it, by leaning the device: the emulator's
# accelerometer is set to a gravity leaned about the screen's normal, which the game rotation
# vector Android fuses from it follows, and MeloPresto Jammer reads its lean from that. The tuning
# is changed through the debug build's parameter bridge while the note is held: the Reference Pitch
# moves up one generator. (MeloPresto Jammer's own key-change gesture, Shift, ends every note
# when it is released, so a note is not held through it.) The pitch a note is meant to sound after
# each change is the shared code's (`melo_support_words`), for the motion values and the tuning
# the words actually carried.

ME0 = {"name": "Me0", "n_per": 3, "n_gen": -5}  # Me, a Blue Note
HELD_NOTE_MS = 12000
LEAN_AFTER_SECONDS = 2.0
KEY_CHANGE_AFTER_SECONDS = 3.0
LEAN_DEGREES = 75.0  # past the end of the Blue Axis, which then stays at its top
STANDARD_GRAVITY = 9.80665


def lean(degrees):
    """The emulator's accelerometer as for the device upright and leaned by `degrees` about the screen's normal."""
    radians = np.radians(degrees)
    adb("emu", "sensor", "set", "acceleration",
        f"{STANDARD_GRAVITY * np.sin(radians):.5f}:{STANDARD_GRAVITY * np.cos(radians):.5f}:0.81", check=False)


def hold_in_background(note, milliseconds):
    return subprocess.Popen([ADB, "-s", device_serial(), "shell", f"input swipe {note['x']} {note['y']} {note['x']} {note['y']} {milliseconds}"])


def held_tuning(reference_hz, prime_limit_code=0.0):
    """The tuning above with another Reference Pitch, at the prime limit MeloPresto Jammer sounds in Free Play (5)."""
    value = {"temperament": "syntonic", "generator_cents": GENERATOR_CENTS, "period_cents": PERIOD_CENTS, "reference_tone": reference_hz,
             "prime_limit": prime_limit_code, "tone_diamond": {"x": 0.0, "y": 0.0}}
    _, reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "set_tuning_snapshot", "seq": 1, "id": "tuning.snapshot", "value": value})
    if not reply.get("ok"):
        raise SystemExit(f"the parameter bridge refused the tuning: {reply}")


def expected_after(note, tuning, expression):
    """The pitch the Kernel's sound-production component sounds for `note` held under `tuning` with `expression`, from the shared code."""
    request = {"mode": "send", "library": str(run_measure.LIBRARY), "sound": "Pipes", "group": 0, "prime_limit": 5,
               "tuning": {"period_cents": tuning["period_cents"], "generator_cents": tuning["generator_cents"],
                          "reference_tone_hz": tuning["reference_tone_hz"], "tone_diamond_x": tuning["tone_diamond_x"],
                          "tone_diamond_y": tuning["tone_diamond_y"]},
               "events": [{"op": "state"}, {"op": "note_start", "voice": 1, "n_per": note["n_per"], "n_gen": note["n_gen"], "strength": 0.9},
                          {"op": "motion", **expression}]}
    printed = run_measure.melo_support_words(request)
    before, after = printed["events"][1]["sounding"][0], printed["events"][2]["sounding"][0]
    return before["hz"], after["hz"], after["bend_cents"]


def held_case(instance, read, note, frames, rate):
    """The note's pitch in its first span and its last span, against the shared code's pitch for the tuning and motion values sent."""
    notes = [played for played in native_notes(read) if (played["n_per"], played["n_gen"]) == (note["n_per"], note["n_gen"])]
    if len(notes) != 1 or notes[0]["off_block"] is None:
        return {"note_button": note["name"], "pass": False, "problem": f"{len(notes)} notes of {note['name']} were sent"}
    played = notes[0]
    on, off = played["on_block"], played["off_block"]
    # Every tuning the receiver was sent, in order: each stated state's, then each tuning update.
    tunings = sorted([(block, state["tuning"]) for block, state in native_events(read, "state")]
                     + [(block, event["tuning"]) for block, event in native_events(read, "tuning")], key=lambda entry: entry[0])
    expressions = [(block, event["expression"]) for block, event in native_events(read, "expression") if block <= off]
    late_start = off - int(1.2 * rate / frames)
    tuning_early = [tuning for block, tuning in tunings if block <= on][-1]
    tuning_late = [tuning for block, tuning in tunings if block <= late_start][-1]
    expression_early = [e for b, e in expressions if b <= on][-1] if [e for b, e in expressions if b <= on] else None
    expression_late = [e for b, e in expressions if b <= late_start][-1]
    steady = not any(late_start < block < off for block, _ in expressions + tunings)
    neutral = {"arousal": expression_late["arousal"], "blue_axis": 0.0, "motion_vibrato_intensity": 0.0, "tremolo_intensity": 0.0}
    early_hz, _, _ = expected_after(note, tuning_early, expression_early or neutral)
    _, late_hz, bend = expected_after(note, tuning_late, expression_late)
    audio = instance["audio"]
    early = aap_analyze.peaks_near(audio[on * frames + int(0.3 * rate):on * frames + int(1.3 * rate)], early_hz, rate)
    late = aap_analyze.peaks_near(audio[late_start * frames:off * frames], late_hz, rate)
    moved = 1200 * np.log2(late_hz / early_hz)
    errors = [abs(e[0]) for e in (early, late) if e]
    return {"note_button": note["name"], "n_per": note["n_per"], "n_gen": note["n_gen"],
            "expected_early_hz": early_hz, "expected_late_hz": late_hz, "expected_move_cents": moved,
            "blue_axis_sent_late": expression_late["blue_axis"], "bend_cents_in_app": bend,
            "tuning_late": tuning_late, "late_span_steady": steady,
            "error_early_cents": early[0] if early else None, "error_late_cents": late[0] if late else None,
            "worst_error_cents": max(errors) if len(errors) == 2 else None,
            "pass": bool(len(errors) == 2 and max(errors) <= APPS["melopresto_synth"]["tolerance_cents"] and steady)}


def held_run(run, out, app="melopresto_synth"):
    """A held Blue Note under a move of the Blue Axis and a held note through a key change, played to
    `app` (MeloPresto Synth, or MeloPresto Singer, the same library's second plug-in). MeloPresto Synth's
    runs keep the folder and the capture names they always had."""
    folder = out / "held" / (f"run{run}" if app == "melopresto_synth" else f"{app}-run{run}")
    capture = f"held_run{run}" if app == "melopresto_synth" else f"held_{app}_run{run}"
    start_jammer(capture)
    status, _ = choose_synth(app, folder)
    if SUPPORT_STATUS not in status:
        raise SystemExit(f"{APPS[app]['label']} is not sent MeloPresto Support: {status}")
    # The narrowest fingertip MeloPresto Jammer allows, so that the button-field reaches Me, a Blue
    # Note, beside the White Notes; written before a new start of the app, which reads it then.
    shell(f"am force-stop {JAMMER}")
    calibration = b'<?xml version="1.0" encoding="utf-8" standalone="yes" ?><map><float name="finger_width_mm" value="8.0" /></map>\n'
    subprocess.run([ADB, "-s", device_serial(), "shell", f"run-as {JAMMER} sh -c 'mkdir -p shared_prefs && cat > shared_prefs/instrument-calibration.xml'"],
                   input=calibration, check=True, capture_output=True)
    start_jammer(capture, fresh=False)
    status, _ = choose_synth(app, folder)
    held_tuning(REFERENCE_HZ)
    lean(0.0)
    tap_text("Free Play")
    time.sleep(4.0)
    texts = screen_texts()
    for note in (ME0, RE0):
        found = next(((x, y) for text, x, y in texts if text.startswith(screen_name(note["name"]) + " note center")), None)
        if found is None:
            raise SystemExit(f"the button-field shows no note-button {note['name']}")
        note["x"], note["y"] = found
    screenshot(folder / "button-field.png")
    # The held Blue Note, leaned after two seconds and held leaned to its end.
    touch = hold_in_background(ME0, HELD_NOTE_MS)
    time.sleep(LEAN_AFTER_SECONDS)
    lean(LEAN_DEGREES)
    touch.wait()
    lean(0.0)
    time.sleep(GAP_SECONDS + 1.0)
    # The held note through a change of the Reference Pitch by one generator.
    touch = hold_in_background(RE0, HELD_NOTE_MS)
    time.sleep(KEY_CHANGE_AFTER_SECONDS)
    held_tuning(REFERENCE_HZ * 2 ** (GENERATOR_CENTS / 1200))
    touch.wait()
    time.sleep(GAP_SECONDS)
    held_tuning(REFERENCE_HZ)
    shell("input keyevent BACK")
    wait_text("Synthesizer")
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    instances = read_instances(pull_capture(capture, folder))
    reads = [native_read(instance) for instance in instances]
    playing = [(instance, read) for instance, read in zip(instances, reads) if native_notes(read)]
    if len(playing) != 1:
        raise SystemExit(f"held run {run}: {len(playing)} recorded instances hold notes; expected one")
    instance, read = playing[0]
    rate, frames = instance["facts"]["sample_rate"], instance["facts"]["block_frames"]
    cases = {"blue_axis": held_case(instance, read, ME0, frames, rate), "key_change": held_case(instance, read, RE0, frames, rate)}
    refused = run_measure.refused_states(log)
    result = {"run": run, "app": app, "status_on_screen": status, "crash_lines": crashes, "refused_states": refused, "cases": cases,
              "tolerance_cents": APPS[app]["tolerance_cents"],
              "pass": bool(all(case["pass"] for case in cases.values()) and not crashes and not refused)}
    (folder / "result.json").write_text(json.dumps(result, indent=1, default=float) + "\n")
    print(f"held run {run} ({app}): " + ", ".join(f"{name} moved {case.get('expected_move_cents')} cents, worst {case.get('worst_error_cents')}"
                                         for name, case in cases.items()) + f", pass {result['pass']}", flush=True)
    return result


def held(out, runs, apps=("melopresto_synth",)):
    """The held-note case for each of `apps` that reads MeloPresto Support. MeloPresto Synth's results go
    where they always went (held/results.json); another plug-in's go beside them under its own name."""
    for app in apps:
        results = [held_run(run, out, app) for run in range(1, runs + 1)]
        name = "results.json" if app == "melopresto_synth" else f"results-{app}.json"
        (out / "held" / name).write_text(json.dumps(results, indent=1, default=float) + "\n")


# --- notes at once after a stated state ------------------------------------------------------
#
# MeloPresto Jammer sends the stated state when MeloPresto Synth is chosen and again when it
# prepares another state (as for a lesson); the plug-in prepares each before it can read the
# notes behind it, and keeps those notes until then. A series of short notes on Re0, played into
# the engine over the debug bridge (every 40 ms, each held 30 ms), runs while the synthesizer is
# chosen and while another state is prepared: the first note after each state comes within 40 ms
# of it, and a note held at the state is ended by it.

EARLY_SERIES = {"name": "early", "points": [[0, 0]], "count": 300, "period_ms": 40, "hold_ms": 30, "velocity": 0.9}


def note_spans(read):
    """Every state and note in the order read: ('state', block) and note dicts."""
    order, open_notes = [], {}
    for entry in read:
        for item in entry["read"]:
            if "state" in item:
                order.append(("state", entry["block"]))
            if "refused" in item:
                order.append(("refused", entry["block"]))
            event = item.get("event") or {}
            if event.get("kind") == "note_on":
                note = {"on_block": entry["block"], "off_block": None, "n_per": event["n_per"], "n_gen": event["n_gen"]}
                open_notes[event["voice"]] = note
                order.append(("note", note))
            elif event.get("kind") == "note_off" and event["voice"] in open_notes:
                open_notes.pop(event["voice"])["off_block"] = entry["block"]
    return order


# A note the driver sends after a stated state is handed to the plug-in within this many
# milliseconds of being sent. The hosted thread renders, and takes words, when the output
# stream wants a block: at most one callback of the stream and one block of 128 frames after
# the note. On the emulator a callback is one burst of 960 frames (20 ms), so a note may wait
# 22.7 ms; on the test phone 192 frames and 128 frames (6.7 ms). Some milliseconds more are
# a thread waking late.
HANDOVER_LIMIT_MS = 25.0
# The notes sent after each state that are timed.
NOTES_TIMED_AFTER_A_STATE = 3


def notes_after_state(state_ns, sent_ns, handovers, notes, limit_ms=HANDOVER_LIMIT_MS, count=NOTES_TIMED_AFTER_A_STATE):
    """The first `count` notes the driver sent after the state was handed to the plug-in (at
    `state_ns`), timed in wall time on the device's clock: when each was sent (`sent_ns`, the
    driver's series), and when the words of its start were handed over (`handovers`: block,
    clock, words). Each note sent is matched to the earliest note start, not yet matched, whose
    block was handed over at or after it was sent. A note passes when it is handed over within
    `limit_ms` of being sent and starts and ends."""
    handed_at = {block: clock for block, clock, _ in handovers}
    starts = sorted((handed_at[note["on_block"]], index) for index, note in enumerate(notes) if note["on_block"] in handed_at)
    used, rows = set(), []
    for sent in sorted(t for t in sent_ns if t > state_ns)[:count]:
        match = next(((clock, index) for clock, index in starts if clock >= sent and index not in used), None)
        row = {"sent_ms": round((sent - state_ns) / 1e6, 1), "handed_ms": None, "ended": False, "pass": False}
        if match is not None:
            clock, index = match
            used.add(index)
            row.update({"handed_ms": round((clock - state_ns) / 1e6, 1), "on_block": notes[index]["on_block"],
                        "ended": notes[index]["off_block"] is not None})
            row["pass"] = bool(row["ended"] and (clock - sent) / 1e6 <= limit_ms)
        rows.append(row)
    return {"limit_ms": limit_ms, "notes": rows, "pass": bool(rows) and all(row["pass"] for row in rows)}


def early_case(order, audio, frames, rate, which):
    """The first note after the `which`-th state: how soon after it, whether it ended, whether it sounded."""
    states = [block for kind, block in order if kind == "state"]
    if len(states) <= which:
        return {"state": which + 1, "pass": False, "problem": f"{len(states)} stated states were sent"}
    at = states[which]
    after = [item for kind, item in order if kind == "note" and item["on_block"] >= at]
    before = [item for kind, item in order if kind == "note" and item["on_block"] < at]
    if not after:
        return {"state": which + 1, "pass": False, "problem": "no note after the state"}
    first = after[0]
    gap_ms = (first["on_block"] - at) * frames / rate * 1000
    end = (first["off_block"] if first["off_block"] is not None else first["on_block"]) + int(0.3 * rate / frames)
    sounding = aap_analyze.rms(audio[first["on_block"] * frames:end * frames])
    unended_before = [n for n in before if n["off_block"] is None or n["off_block"] > at]
    ended_at_the_state = [n for n in before if n["off_block"] is not None and n["off_block"] == at]
    unended_after = [n for n in after if n["off_block"] is None]
    # How soon a note follows the state is judged in wall time (`notes_after_state`); the block
    # number says nothing of it, because the hosted thread renders a reserve of blocks at once.
    soon = True
    return {"state": which + 1, "state_block": at, "first_note_block": first["on_block"], "stream_ms_after_the_state": round(gap_ms, 1),
            "first_note_ended": first["off_block"] is not None, "first_note_rms": sounding,
            "notes_after": len(after), "notes_after_unended": len(unended_after),
            "notes_held_at_the_state_and_ended_there": len(ended_at_the_state),
            "notes_before_still_held_at_the_state": len(unended_before),
            "pass": bool(soon and first["off_block"] is not None and sounding > 1e-4 and not unended_before
                         and len(unended_after) <= 1)}


def early(out, run=1):
    folder = out / "early"
    capture = "early"
    series = {**EARLY_SERIES, "name": f"early_run{run}"}
    start_jammer(capture)
    screenshot(folder / "menu-start.png")
    reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "play_series", "seq": 7, "value": series})[1]
    if not reply.get("ok"):
        raise SystemExit(f"the series did not start: {reply}")
    status, texts = choose_synth("melopresto_synth", folder)
    if SUPPORT_STATUS not in status:
        raise SystemExit(f"MeloPresto Synth is not sent MeloPresto Support: {status}")
    # Another stated state is prepared while the series plays on, as a lesson prepares its
    # song's (the debug bridge's `prepare_snapshot`; the lesson catalog needs a network the
    # emulator is not given): the Kernel's syntonic definition at its 7-limit, a generator of
    # 697 cents, the Reference Pitch D4.
    song = run_measure.melo_support_words({
        "mode": "send", "library": str(run_measure.LIBRARY), "sound": "Pipes", "group": 0, "prime_limit": 7,
        "tuning": {"period_cents": 1200.0, "generator_cents": 697.0, "reference_tone_hz": REFERENCE_HZ, "tone_diamond_x": 0.0, "tone_diamond_y": 0.0},
        "events": []})["state"]
    time.sleep(1.0)
    reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "prepare_snapshot", "seq": 8, "value": song})[1]
    if not reply.get("ok"):
        raise SystemExit(f"the state was not prepared: {reply}")
    time.sleep(EARLY_SERIES["count"] * EARLY_SERIES["period_ms"] / 1000)
    shell("input keyevent BACK")
    time.sleep(1.0)
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    pull_capture(capture, folder)
    # The driver's series: each note's planned time and the clock as it was sent.
    with (folder / "early.series").open("wb") as handle:
        subprocess.run([ADB, "-s", device_serial(), "exec-out", f"run-as {JAMMER} cat cache/latency-tap/{series['name']}.series"],
                       stdout=handle, check=False)
    return early_result(folder, status, song, crashes, log)


def early_result(folder, status, song, crashes, log):
    """The early-notes check of one pulled run (see `early`)."""
    instances = read_instances(folder / "early")
    reads = [native_read(instance) for instance in instances]
    playing = [(instance, read) for instance, read in zip(instances, reads) if native_notes(read)]
    if not playing:
        raise SystemExit("early: no recorded instance holds notes")
    held = [int(found) for found in re.findall(r"the instance was held (\d+) us", log)]
    series_file = folder / "early.series"
    sent = [int(line.split()[3]) for line in series_file.read_text().splitlines() if line.startswith("on ")] if series_file.exists() else []
    # Each opening of the plug-in is its own recorded instance (MeloPresto Jammer starts
    # MeloPresto Singer by itself on a new start, opens it again when its row is chosen, and
    # again when the output stream's rate is known again): the first state of the first that
    # holds notes is the one stated when it was started or chosen, the first state of a later
    # one an opening again, and every later state of an instance a restated state.
    cases, order_all = {}, []
    for opening, (instance, read) in enumerate(playing):
        rate, frames = instance["facts"]["sample_rate"], instance["facts"]["block_frames"]
        order = note_spans(read)
        order_all += order
        stem = folder / "early" / instance["stem"]
        records = lambda suffix: [tuple(row) for row in np.fromfile(f"{stem}.{suffix}", dtype="<i8").reshape(-1, 3)] if Path(f"{stem}.{suffix}").exists() else []
        handovers, block_clocks = records("handover"), {int(b): int(end) for b, _, end in records("blocks")}
        handed_at = {int(b): int(t) for b, t, _ in handovers}
        notes = [item for kind, item in order if kind == "note"]
        states = [block for kind, block in order if kind == "state"]
        for which in range(len(states)):
            name = ("chosen" if opening == 0 else f"opened_again_{opening}") if which == 0 else ("restated" if which == 1 and opening == len(playing) - 1 else f"restated_{opening}_{which}")
            case = early_case(order, instance["audio"], frames, rate, which)
            if states[which] not in handed_at:
                case.update({"wall_time": {"pass": False, "problem": "no hand-over record of the state"}, "pass": False})
                cases[name] = case
                continue
            state_ns = handed_at[states[which]]
            timing = notes_after_state(state_ns, sent, handovers, notes)
            for row in timing["notes"]:
                if "on_block" in row:
                    first = aap_analyze.first_sounding_sample(instance["audio"], row["on_block"] * frames)
                    block = None if first is None else first // frames
                    row["first_sound_ms"] = None if block not in block_clocks else round((block_clocks[block] - state_ns) / 1e6, 1)
            case["wall_time"] = timing
            case["pass"] = bool(case["pass"] and timing["pass"])
            cases[name] = case
    order = order_all
    refused = run_measure.refused_states(log)
    result = {"status_on_screen": status, "second_state": song, "crash_lines": crashes, "refused_states": refused,
              "refused_reads": sum(1 for kind, _ in order if kind == "refused"),
              "preparation_held_the_instance_us": held, "cases": cases,
              "pass": bool(all(case["pass"] for case in cases.values()) and not crashes and not refused
                           and not any(kind == "refused" for kind, _ in order))}
    (folder / "result.json").write_text(json.dumps(result, indent=1, default=float) + "\n")
    print("early: " + ", ".join(f"{name}: first note sent/handed/sounding at "
                                f"{[(r.get('sent_ms'), r.get('handed_ms'), r.get('first_sound_ms')) for r in case.get('wall_time', {}).get('notes', [])[:1]]} ms, pass {case['pass']}"
                                for name, case in cases.items()) + f"; preparation held the instance {held} us; pass {result['pass']}", flush=True)
    return result


# --- the lifecycle check --------------------------------------------------------------------

def audible(samples):
    return bool(len(samples)) and float(np.max(np.abs(samples))) > aap_analyze.SILENCE


def stale_blocks(instance):
    """How many recorded blocks are sounding and the same, sample for sample, as the block before.

    That is what a host library returns between the moment a plug-in app dies and the moment the
    host learns of it: its buffer still holds the last block. A sounding synthesizer does not
    return the same block twice otherwise.
    """
    frames = instance["facts"]["block_frames"]
    count = len(instance["audio"]) // frames
    blocks = instance["audio"][:count * frames].reshape(count, frames)
    return [index for index in range(1, count) if audible(blocks[index]) and np.array_equal(blocks[index], blocks[index - 1])]


def lifecycle_plugin_stopped(out):
    """The plug-in app is force-stopped while a note-button is held."""
    folder = out / "lifecycle" / "plugin-stopped"
    capture = "life_stopped"
    spec = APPS["dexed"]
    start_jammer(capture)
    tap_text(spec["label"] + ", version")
    wait_text(spec["label"] + " plays.")
    tap_text("Free Play")
    time.sleep(3.0)
    locate_buttons()
    held = subprocess.Popen([ADB, "-s", device_serial(), "shell", "input", "swipe", str(RE0["x"]), str(RE0["y"]), str(RE0["x"]), str(RE0["y"]), "7000"])
    time.sleep(2.5)
    shell(f"am force-stop {spec['package']}")
    time.sleep(1.5)
    screenshot(folder / "button-field-after-stop.png")
    held.wait()
    alive = bool(shell(f"pidof {JAMMER}", check=False).strip())
    shell("input keyevent BACK")
    wait_text("Synthesizer")
    # MeloPresto Singer is started in the stopped synthesizer's place; it is silent while it starts.
    wait_text(DEFAULT_SYNTH_PLAYS)
    texts = [text for text, _, _ in screen_texts()]
    screenshot(folder / "menu-after-stop.png")
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    instance = instances_of(read_instances(pull_capture(capture, folder)), spec["package"])[-1]
    frames = instance["facts"]["block_frames"]
    notes = notes_in(instance)
    ended = instance["ended_block"]
    # The recorder numbers a block after it is rendered, so the block at which the end was
    # noticed is the last one recorded, number `ended` - 1; nothing is rendered after it.
    before = instance["audio"][notes[0]["on_block"] * frames:(ended - 3) * frames] if notes and ended else np.zeros(0)
    last = instance["audio"][(ended - 1) * frames:ended * frames] if ended else np.zeros(0)
    result = {
        "case": "the plug-in app is force-stopped while a note-button is held",
        "jammer_alive": alive, "crash_lines": crashes,
        "note_sounded_before_the_stop": audible(before),
        "connection_end_noticed_at_block": ended,
        "blocks_recorded_in_all": int(len(instance["audio"]) // frames),
        "the_block_at_the_end_is_silence": bool(ended) and len(last) == frames and not audible(last),
        "sounding_blocks_that_repeat_the_block_before": stale_blocks(instance),
        **gave_way(texts),
    }
    notice = result["notice_on_screen"]
    result["pass"] = bool(alive and not crashes and result["note_sounded_before_the_stop"] and result["the_block_at_the_end_is_silence"]
                          and not result["sounding_blocks_that_repeat_the_block_before"]
                          and notice and "stopped" in notice and result["default_synth_plays"])
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("plug-in stopped:", json.dumps(result), flush=True)
    return result


def lifecycle_plugin_hangs(out):
    """A call into the plug-in app does not answer for three seconds while a note-button is held.

    The debug build's recorder is asked, through the debug bridge, to make the
    next block wait inside its call, as a plug-in app that does not answer
    would; the output stream is recorded meanwhile by the latency tap. The
    stream must keep running, MeloPresto Jammer must go to MeloPresto Singer and
    say so, and a note-button touched once MeloPresto Singer plays must sound
    in it.
    """
    import phone_latency
    folder = out / "lifecycle" / "plugin-hangs"
    capture = "life_hangs"
    spec = APPS["dexed"]
    start_jammer(capture)
    tap_text(spec["label"] + ", version")
    wait_text(spec["label"] + " plays.")
    tap_text("Free Play")
    time.sleep(3.0)
    locate_buttons()
    reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "latency_tap", "seq": 2, "command": "start", "name": capture})[1]
    if not reply.get("ok"):
        raise SystemExit(f"the tap did not start: {reply}")
    held = subprocess.Popen([ADB, "-s", device_serial(), "shell", "input", "swipe", str(RE0["x"]), str(RE0["y"]), str(RE0["x"]), str(RE0["y"]), "6000"])
    time.sleep(2.0)
    asked_ms = int(shell("date +%s%3N").strip())
    bridge({"protocol": BRIDGE_PROTOCOL, "type": "hosted_hang", "seq": 3, "ms": 3000})
    held.wait()
    # MeloPresto Singer is started in the place of the synthesizer that did not answer; notes are silent until
    # it plays, which the menu says. The later note-button is touched after that.
    shell("input keyevent BACK")
    wait_text("Synthesizer")
    wait_text(DEFAULT_SYNTH_PLAYS)
    texts = [text for text, _, _ in screen_texts()]
    screenshot(folder / "menu-after-the-hang.png")
    tap_text("Free Play")
    time.sleep(3.0)
    later_began_ms = int(shell("date +%s%3N").strip())
    hold(LA0["x"], LA0["y"], 1200)
    time.sleep(1.0)
    bridge({"protocol": BRIDGE_PROTOCOL, "type": "latency_tap", "seq": 4, "command": "stop", "name": ""})
    screenshot(folder / "button-field-after-the-hang.png")
    alive = bool(shell(f"pidof {JAMMER}", check=False).strip())
    shell("input keyevent BACK")
    wait_text("Synthesizer")
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    folder.mkdir(parents=True, exist_ok=True)
    tar = subprocess.Popen([ADB, "-s", device_serial(), "exec-out", f"run-as {JAMMER} tar -c -C cache latency-tap"], stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(folder)], stdin=tar.stdout, check=False)
    tar.wait()
    shell(f"run-as {JAMMER} rm -rf cache/latency-tap", check=False)
    tap = phone_latency.read_tap(folder / "latency-tap" / capture)
    callbacks = tap["callbacks"]
    gaps = np.diff(callbacks[:, 3]) / 1e6 if len(callbacks) > 1 else np.zeros(0)
    rate = tap["stream"]["sample_rate"]
    # The later note-button's note: the last Note On the stream took, while a hosted synthesizer played (the tap's
    # mark), and the one note handed to the last MeloPresto Singer instance (the recorder's words).
    hosted_ons = [record for record in tap["ons"] if record[5]]
    starts = {int(written): int(start) for written, start in zip(callbacks[:, 1], tap["sample_starts"])}
    later = hosted_ons[-1] if hosted_ons else None
    later_start = starts.get(int(later[4])) if later is not None else None
    later_audio = tap["samples"][later_start:later_start + rate] if later_start is not None else np.zeros(0)
    synth_instances = instances_of(read_instances(pull_capture(capture, folder)), JAMMER)
    synth_notes = native_notes(native_read(synth_instances[-1])) if synth_instances else []
    result = {
        "case": "a call into the plug-in app does not answer for three seconds while a note-button is held",
        "jammer_alive": alive, "crash_lines": crashes,
        "hang_asked_ms_on_the_device_clock": asked_ms, "later_touch_began_ms_on_the_device_clock": later_began_ms,
        "stream_callbacks_recorded": int(len(callbacks)),
        "longest_gap_between_callbacks_ms": float(gaps.max()) if len(gaps) else None,
        "stream_underruns_during_the_case": int(callbacks[-1, 7] - callbacks[0, 7]) if len(callbacks) else None,
        **gave_way(texts),
        "the_later_note_was_played_by_melopresto_synth": later is not None and len(synth_notes) == 1,
        "the_later_note_sounded": bool(len(later_audio)) and float(np.max(np.abs(later_audio))) > aap_analyze.SILENCE,
    }
    result["pass"] = bool(alive and not crashes and result["longest_gap_between_callbacks_ms"] is not None
                          and result["longest_gap_between_callbacks_ms"] < 50 and result["notice_on_screen"] and result["default_synth_plays"]
                          and result["the_later_note_was_played_by_melopresto_synth"] and result["the_later_note_sounded"])
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("plug-in hangs:", json.dumps(result), flush=True)
    return result


def lifecycle_background(out):
    """MeloPresto Jammer goes to the background and comes back."""
    folder = out / "lifecycle" / "background"
    capture = "life_background"
    spec = APPS["dexed"]
    start_jammer(capture)
    tap_text(spec["label"] + ", version")
    wait_text(spec["label"] + " plays.")
    tap_text("Free Play")
    time.sleep(3.0)
    locate_buttons()
    held = subprocess.Popen([ADB, "-s", device_serial(), "shell", "input", "swipe", str(RE0["x"]), str(RE0["y"]), str(RE0["x"]), str(RE0["y"]), "5000"])
    time.sleep(2.0)
    shell("input keyevent HOME")  # the touch is still down as the app leaves the foreground
    held.wait()
    time.sleep(2.0)
    if not on_phone():
        screenshot(folder / "home.png")  # on a phone the home screen is another app's, and is not captured
    shell(f"am start -n {JAMMER}/org.melopresto.jammer.MainActivity")  # it comes back on the button-field, where it was
    time.sleep(5.0)
    screenshot(folder / "button-field-back-in-front.png")
    hold(LA0["x"], LA0["y"], 1500)
    time.sleep(0.5)
    shell("input keyevent BACK")
    status, _, _ = wait_text(spec["label"] + " plays.")
    screenshot(folder / "menu-back-in-front.png")
    alive = bool(shell(f"pidof {JAMMER}", check=False).strip())
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    # The chosen synthesizer's instances alone: a new start also started MeloPresto Singer, before the choice.
    instances = instances_of(read_instances(pull_capture(capture, folder)), spec["package"])
    first, last = instances[0], instances[-1]
    frames = first["facts"]["block_frames"]
    first_notes, last_notes = notes_in(first), notes_in(last)
    released = bool(first_notes) and first_notes[0]["off_block"] is not None
    tail = first["audio"][-2 * frames:]
    result = {
        "case": "to the background with a note-button held, and back",
        "jammer_alive": alive, "crash_lines": crashes, "instances_recorded": len(instances),
        "held_note_was_released_at_the_plug_in": released,
        "first_instance_blocks": int(len(first["audio"]) // frames),
        "level_of_the_first_instances_last_two_blocks": float(np.max(np.abs(tail))) if len(tail) else None,
        "status_after_coming_back": status,
        "a_note_played_after_coming_back_sounded": bool(last_notes) and len(instances) > 1 and audible(
            last["audio"][last_notes[0]["on_block"] * frames:]),
        "notes_handed_to_the_new_instance": [{"key": note["key"], "on_block": note["on_block"]} for note in last_notes],
        "pass": bool(alive and not crashes and released and len(instances) > 1 and len(last_notes) == 1 and audible(
            last["audio"][last_notes[0]["on_block"] * frames:])),
    }
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("background:", json.dumps(result), flush=True)
    return result


def lifecycle_change_while_held(out):
    """A hosted synthesizer takes over while a touch is held.

    On the menu a jammist cannot choose a synthesizer while a note-button is
    down, because the button-field is another screen. Two things do change
    the synthesizer under a held touch. One is a third-party synthesizer
    going away, when MeloPresto Singer is started in its place; that is the
    plug-in-stopped case. The other is made here: MeloPresto Jammer comes back from the background on
    the button-field and starts the stored synthesizer again, which takes
    Surge XT about three seconds from a stopped app, and a note-button is
    pressed at once and held past the moment Surge XT takes over.
    """
    folder = out / "lifecycle" / "takes-over-while-held"
    capture = "life_takeover"
    spec = APPS["surge_xt"]
    start_jammer(capture)
    tap_text(spec["label"] + ", version")
    wait_text(spec["label"] + " plays.")
    tap_text("Free Play")
    time.sleep(2.0)
    locate_buttons()
    shell("input keyevent HOME")
    time.sleep(2.0)
    shell(f"am force-stop {spec['package']}")  # so that the next start binds to a stopped app, which takes longest
    time.sleep(1.0)
    shell(f"am start -n {JAMMER}/org.melopresto.jammer.MainActivity")  # back on the button-field; the stored synthesizer starts again
    hold_began_ms = int(shell("date +%s%3N").strip())
    hold(RE0["x"], RE0["y"], 7000)
    time.sleep(1.0)
    hold(LA0["x"], LA0["y"], 1200)
    time.sleep(0.5)
    shell("input keyevent BACK")
    status, _, _ = wait_text(spec["label"] + " plays.")
    screenshot(folder / "menu-after.png")
    alive = bool(shell(f"pidof {JAMMER}", check=False).strip())
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    instances = read_instances(pull_capture(capture, folder))
    last = instances_of(instances, spec["package"])[-1]
    frames = last["facts"]["block_frames"]
    notes = notes_in(last)
    first_on = notes[0]["on_block"] if notes else 0
    held_key, later_key = nearest_key(REFERENCE_HZ), nearest_key(REFERENCE_HZ * 2 ** (700 / 1200))
    result = {
        "case": "a hosted synthesizer takes over while a note-button is held",
        "jammer_alive": alive, "crash_lines": crashes, "instances_recorded": len(instances),
        "touch_began_ms_on_the_device_clock": hold_began_ms,
        "new_instance_began_ms_on_the_device_clock": last["facts"]["started_ms"],
        "the_touch_was_down_before_the_new_instance_began": hold_began_ms + 300 < last["facts"]["started_ms"] < hold_began_ms + 7000,
        "notes_handed_to_the_new_instance": [{"key": note["key"], "on_block": note["on_block"], "off_block": note["off_block"]} for note in notes],
        "the_held_touch_reached_the_new_instance": any(note["key"] == held_key for note in notes),
        "new_instance_silent_until_the_next_note": not audible(last["audio"][: first_on * frames]),
        "the_next_note_sounded": len(notes) == 1 and notes[0]["key"] == later_key and audible(last["audio"][first_on * frames:]),
        "status_on_screen": status,
        "reading": "The touch lasted seven seconds, past the moment the new instance began, and a later touch was handed over and "
                   "sounded. Had the first touch gone down after the new instance took over, its Note On would be among the words.",
    }
    # At least two instances of Surge XT: the one chosen and the one started again. The stored choice (MeloPresto Singer
    # on a new start; on a phone, whose data is not cleared, an earlier run's) also starts an instance first.
    surge_instances = instances_of(instances, spec["package"])
    result["instances_of_surge_xt"] = len(surge_instances)
    result["pass"] = bool(alive and not crashes and len(surge_instances) >= 2 and result["the_touch_was_down_before_the_new_instance_began"]
                          and not result["the_held_touch_reached_the_new_instance"] and result["new_instance_silent_until_the_next_note"]
                          and result["the_next_note_sounded"])
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("takes over while held:", json.dumps(result), flush=True)
    return result


def lifecycle_plugin_removed(out, apk):
    """The plug-in app is removed from the device while a note-button is held; afterwards the same file is installed again."""
    folder = out / "lifecycle" / "plugin-removed"
    capture = "life_removed"
    label, package = "OB-Xf AAP", "org.androidaudioplugin.ports.juce.ob_xf"
    if not Path(apk).is_file():
        raise SystemExit(f"--ob-xf-apk must name the installed OB-Xf port's own file, to install it again; {apk} is not a file")
    start_jammer(capture)
    tap_text(label + ", version")
    status, _, _ = wait_text(label + " plays.")
    screenshot(folder / "menu-chosen.png")
    tap_text("Free Play")
    time.sleep(3.0)
    locate_buttons()
    held = subprocess.Popen([ADB, "-s", device_serial(), "shell", "input", "swipe", str(RE0["x"]), str(RE0["y"]), str(RE0["x"]), str(RE0["y"]), "8000"])
    try:
        time.sleep(2.5)
        adb("uninstall", package, timeout=120)
        time.sleep(1.5)
        screenshot(folder / "button-field-after-removal.png")
        held.wait()
        alive = bool(shell(f"pidof {JAMMER}", check=False).strip())
        shell("input keyevent BACK")
        wait_text("Synthesizer")
        # MeloPresto Singer is started in the removed synthesizer's place; it is silent while it starts.
        wait_text(DEFAULT_SYNTH_PLAYS)
        texts = [text for text, _, _ in screen_texts()]
        screenshot(folder / "menu-after-removal.png")
        crashes, log = crash_lines()
        (folder / "logcat.txt").write_text(log)
    finally:
        held.wait()
        adb("install", "-r", *([] if on_phone() else ["-g"]), str(apk), timeout=1800)
    time.sleep(2.0)
    listed_again = find_text(label + ", version") is not None
    screenshot(folder / "menu-after-installing-again.png")
    after = [text for text, _, _ in screen_texts()]
    instance = instances_of(read_instances(pull_capture(capture, folder)), package)[-1]
    frames = instance["facts"]["block_frames"]
    notes = notes_in(instance)
    ended = instance["ended_block"]
    last = instance["audio"][(ended - 1) * frames:ended * frames] if ended else np.zeros(0)
    result = {
        "case": "the plug-in app is removed while a note-button is held",
        "status_before": status, "jammer_alive": alive, "crash_lines": crashes,
        "note_sounded_before_the_removal": bool(notes) and bool(ended) and audible(instance["audio"][notes[0]["on_block"] * frames:(ended - 3) * frames]),
        "the_block_at_the_end_is_silence": bool(ended) and len(last) == frames and not audible(last),
        **gave_way(texts),
        "listed_after_the_removal": any(text.startswith(label + ", version") for text in texts),
        "listed_after_installing_again": listed_again,
        "choice_after_installing_again": next((text for text in after if text.endswith("plays.") or " plays. " in text), None),
    }
    # Installed again, the removed synthesizer is listed and is not chosen by itself: MeloPresto Singer still plays.
    result["pass"] = bool(alive and not crashes and result["note_sounded_before_the_removal"] and result["the_block_at_the_end_is_silence"]
                          and result["notice_on_screen"] and result["default_synth_plays"] and not result["listed_after_the_removal"] and listed_again
                          and (result["choice_after_installing_again"] or "").startswith(DEFAULT_SYNTH_PLAYS))
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("plug-in removed:", json.dumps(result), flush=True)
    return result


def screen_midi_destination(out):
    """The MIDI destination chooser, worked beside a chosen synthesizer. What a destination sounds is not measured here."""
    folder = out / "lifecycle" / "midi-destination"
    start_jammer("screen_midi")
    synth = APPS["dexed"]["label"]
    tap_text(synth + ", version")
    wait_text(synth + " plays.")
    tap_text("Odin2, port 0 (input), MIDI 1.0")
    midi_status, _, _ = wait_text("Odin2, port 0 (input), MIDI 1.0 is sent")
    texts = [text for text, _, _ in screen_texts()]
    screenshot(folder / "synthesizer-and-midi-destination.png")
    both = any(text.startswith(synth + " plays.") for text in texts)
    # The same performance goes to both: one note-button, then back to the menu.
    tap_text("Free Play")
    time.sleep(3.0)
    locate_buttons()
    hold(RE0["x"], RE0["y"], 1200)
    time.sleep(0.5)
    shell("input keyevent BACK")
    wait_text("Synthesizer")
    synth_notes = notes_in(instances_of(read_instances(pull_capture("screen_midi", folder)), APPS["dexed"]["package"])[-1])
    # A port whose transport the shared projector has no route for is refused with the reason, and none is then chosen.
    tap_text("Odin2, port 0 (port1), MIDI 2.0")
    refusal, _, _ = wait_text("could not be opened")
    screenshot(folder / "midi-destination-refused.png")
    after_refusal = [text for text, _, _ in screen_texts()]
    still_synth = any(text.startswith(synth + " plays.") for text in after_refusal)
    # The choice is stored: a new start takes both up again.
    tap_text("Odin2, port 0 (input), MIDI 1.0")
    wait_text("Odin2, port 0 (input), MIDI 1.0 is sent")
    start_jammer("screen_midi_again", fresh=False)
    wait_text(synth + " plays.")
    restored, _, _ = wait_text("Odin2, port 0 (input), MIDI 1.0 is sent")
    screenshot(folder / "both-taken-up-again-after-a-new-start.png")
    tap_text("None")
    none_status, _, _ = wait_text("No MIDI destination is chosen.")
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    alive = bool(shell(f"pidof {JAMMER}", check=False).strip())
    result = {
        "case": "a MIDI destination chosen beside a synthesizer, a refused port, and the stored choices taken up again",
        "midi_status_on_screen": midi_status, "synthesizer_still_plays_beside_it": both,
        "notes_handed_to_the_synthesizer_meanwhile": [note["key"] for note in synth_notes],
        "refusal_on_screen": refusal, "synthesizer_untouched_by_the_refusal": still_synth,
        "midi_status_after_a_new_start": restored, "after_choosing_none": none_status,
        "jammer_alive": alive, "crash_lines": crashes,
        "not_measured": "what the MIDI destination sounded: it is another app's own sound, which this driver cannot record",
    }
    result["pass"] = bool(alive and not crashes and both and still_synth and len(synth_notes) == 1)
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("MIDI destination:", json.dumps(result), flush=True)
    return result


def measure_stale_window(out, runs=6):
    """Force-stops the plug-in app under a held note several times and counts the last block's repeats."""
    folder = out / "lifecycle" / "stale-window"
    spec = APPS["dexed"]
    readings = []
    for run in range(1, runs + 1):
        capture = f"life_stale_{run}"
        start_jammer(capture)
        tap_text(spec["label"] + ", version")
        wait_text(spec["label"] + " plays.")
        tap_text("Free Play")
        time.sleep(2.5)
        locate_buttons()
        held = subprocess.Popen([ADB, "-s", device_serial(), "shell", "input", "swipe", str(RE0["x"]), str(RE0["y"]), str(RE0["x"]), str(RE0["y"]), "4000"])
        time.sleep(2.0)
        shell(f"am force-stop {spec['package']}")
        held.wait()
        shell("input keyevent BACK")
        wait_text("Synthesizer")
        instance = instances_of(read_instances(pull_capture(capture, folder)), spec["package"])[-1]
        frames, rate = instance["facts"]["block_frames"], instance["facts"]["sample_rate"]
        notes = notes_in(instance)
        ended = instance["ended_block"]
        stale = stale_blocks(instance)
        readings.append({
            "run": run, "blocks_recorded": int(len(instance["audio"]) // frames), "connection_end_noticed_at_block": ended,
            "note_sounded_before_the_stop": bool(notes) and bool(ended) and audible(instance["audio"][notes[0]["on_block"] * frames:(ended - 3) * frames]),
            "sounding_blocks_that_repeat_the_block_before": stale,
            "milliseconds": round(1000 * len(stale) * frames / rate, 2),
        })
        print("stale window run", run, json.dumps(readings[-1]), flush=True)
    worst = max(len(reading["sounding_blocks_that_repeat_the_block_before"]) for reading in readings)
    result = {
        "case": "blocks played again between the plug-in app dying and the host knowing",
        "runs": readings, "worst_blocks": worst, "worst_milliseconds": max(reading["milliseconds"] for reading in readings),
        "pass": worst == 0 and all(reading["note_sounded_before_the_stop"] for reading in readings),
    }
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("stale window:", json.dumps({key: value for key, value in result.items() if key != "runs"}), flush=True)
    return result


def service_connections(package):
    """Whether Android lists a connection from MeloPresto Jammer to a service of `package`."""
    return JAMMER in shell(f"dumpsys activity services {package}", check=False)


def lifecycle_binding(out):
    """The plug-in app's service is bound only while its synthesizer is the one that plays."""
    folder = out / "lifecycle" / "binding"
    folder.mkdir(parents=True, exist_ok=True)
    dexed, odin = APPS["dexed"], APPS["odin2"]
    start_jammer("life_binding")
    before = service_connections(dexed["package"])
    tap_text(dexed["label"] + ", version")
    wait_text(dexed["label"] + " plays.")
    while_playing = service_connections(dexed["package"])
    tap_text("Next preset")  # a new instance of the same package
    wait_text("Preset 1 of ")
    wait_text(dexed["label"] + " plays.")
    after_new_instance = service_connections(dexed["package"])
    tap_text(odin["label"] + ", version")
    wait_text(odin["label"] + " plays.")
    time.sleep(1.0)
    dexed_after_odin, odin_playing = service_connections(dexed["package"]), service_connections(odin["package"])
    tap_text(MELOPRESTO_SYNTH + ", version")
    wait_text(DEFAULT_SYNTH_PLAYS)
    time.sleep(1.0)
    odin_after_melopresto_synth = service_connections(odin["package"])
    tap_text(dexed["label"] + ", version")
    wait_text(dexed["label"] + " plays.")
    shell("input keyevent HOME")
    time.sleep(2.0)
    in_background = service_connections(dexed["package"])
    shell(f"am start -n {JAMMER}/org.melopresto.jammer.MainActivity")
    wait_text(dexed["label"] + " plays.")
    back_in_front = service_connections(dexed["package"])
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    result = {
        "case": "a plug-in app's service is bound only while its synthesizer plays",
        "read_from": "adb shell dumpsys activity services <plug-in package>, looking for a connection from com.melopresto.jammer",
        "dexed_bound_before_it_is_chosen": before, "dexed_bound_while_it_plays": while_playing,
        "dexed_bound_after_a_new_instance_for_another_preset": after_new_instance,
        "dexed_bound_after_odin2_is_chosen": dexed_after_odin, "odin2_bound_while_it_plays": odin_playing,
        "odin2_bound_after_melopresto_synth_is_chosen": odin_after_melopresto_synth,
        "dexed_bound_while_jammer_is_in_the_background": in_background, "dexed_bound_when_jammer_is_back_in_front": back_in_front,
        "crash_lines": crashes,
    }
    result["pass"] = bool(not crashes and not before and while_playing and after_new_instance and not dexed_after_odin and odin_playing
                          and not odin_after_melopresto_synth and not in_background and back_in_front)
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("binding:", json.dumps(result), flush=True)
    return result


def synth_process_pid():
    """The process identifier of the process of MeloPresto Jammer's own synthesizers (`:synth`), or None while it does not run."""
    found = shell(f"pidof {SYNTH_PROCESS}", check=False).split()
    return int(found[0]) if found else None


def kill_synth_process():
    """Stops the process of MeloPresto Jammer's own synthesizers (`:synth`) alone, as a fault in it would, leaving MeloPresto Jammer's own process.

    The process is the debug build's own, so `run-as` may signal it; nothing outside the app is touched.
    Returns the process identifier that was stopped.
    """
    pid = synth_process_pid()
    if pid is None:
        raise SystemExit(f"{SYNTH_PROCESS} does not run, so it cannot be stopped")
    shell(f"run-as {JAMMER} kill -9 {pid}", check=False)
    deadline = time.time() + 10.0
    while time.time() < deadline:
        if synth_process_pid() != pid:
            return pid
        time.sleep(0.2)
    raise SystemExit(f"{SYNTH_PROCESS} (process {pid}) could not be stopped")


def play_one_note(note, milliseconds=1200):
    """One note-button held on the button-field, from the menu and back to it."""
    tap_text("Free Play")
    time.sleep(3.0)
    locate_buttons()
    hold(note["x"], note["y"], milliseconds)
    time.sleep(0.5)
    shell("input keyevent BACK")
    wait_text("Synthesizer")


def lifecycle_synth_process_killed(out):
    """The process of MeloPresto Jammer's own synthesizers (`:synth`) is stopped from outside, twice, and then "Retry" is tapped.

    A new start with nothing stored plays MeloPresto Singer. Its process `:synth` is stopped alone:
    MeloPresto Jammer must stay alive, start MeloPresto Singer again by itself, once, and say so. The
    process is stopped a second time: now nothing is started; the menu must show the one notice that no
    synthesizer can sound, the status that none plays, and "Retry". A note-button touched in that state
    must still be taken by the engine (the latency tap records it as taken with no hosted synthesizer,
    where the engine records the note) while the output stream is exactly silent. "Retry" must bring
    MeloPresto Singer back, and a note-button touched then must sound in it.
    """
    import phone_latency
    folder = out / "lifecycle" / "synth-process-killed"
    capture = "life_synth_killed"
    start_jammer(capture)
    started_status, _, _ = wait_text(DEFAULT_SYNTH_PLAYS)
    start_texts = [text for text, _, _ in screen_texts()]
    screenshot(folder / "menu-start.png")
    jammer_pid = shell(f"pidof {JAMMER}", check=False).split()
    # The first stop: one start by itself, which the notice tells.
    first_pid = kill_synth_process()
    again_notice, _, _ = wait_text(STARTED_AGAIN)
    wait_text(DEFAULT_SYNTH_PLAYS)
    after_first = [text for text, _, _ in screen_texts()]
    screenshot(folder / "menu-after-the-first-stop.png")
    second_pid = synth_process_pid()
    play_one_note(RE0)
    # The second stop: nothing is started by itself.
    kill_synth_process()
    wait_text(NO_SYNTHESIZER_CAN_SOUND)
    time.sleep(3.0)  # long enough for a second start by itself to show, were one made
    silent_texts = [text for text, _, _ in screen_texts()]
    screenshot(folder / "menu-no-synthesizer.png")
    silent = no_synthesizer(silent_texts)
    pid_while_silent = synth_process_pid()
    # A note-button in the silent state: taken by the engine, and the stream exactly silent.
    reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "latency_tap", "seq": 2, "command": "start", "name": capture})[1]
    if not reply.get("ok"):
        raise SystemExit(f"the tap did not start: {reply}")
    play_one_note(LA0)
    bridge({"protocol": BRIDGE_PROTOCOL, "type": "latency_tap", "seq": 3, "command": "stop", "name": ""})
    still_silent = no_synthesizer([text for text, _, _ in screen_texts()])
    folder.mkdir(parents=True, exist_ok=True)
    tar = subprocess.Popen([ADB, "-s", device_serial(), "exec-out", f"run-as {JAMMER} tar -c -C cache latency-tap"], stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(folder)], stdin=tar.stdout, check=False)
    tar.wait()
    shell(f"run-as {JAMMER} rm -rf cache/latency-tap", check=False)
    tap = phone_latency.read_tap(folder / "latency-tap" / capture)
    taken_silent = phone_latency.notes_taken(tap, hosted=False)
    taken_hosted = phone_latency.notes_taken(tap, hosted=True)
    # "Retry": MeloPresto Singer is started again and plays, and a note sounds in it.
    tap_exact(RETRY)
    retried_status, _, _ = wait_text(DEFAULT_SYNTH_PLAYS)
    after_retry = [text for text, _, _ in screen_texts()]
    screenshot(folder / "menu-after-retry.png")
    play_one_note(RE0)
    alive = shell(f"pidof {JAMMER}", check=False).split()
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    instances = instances_of(read_instances(pull_capture(capture, folder)), JAMMER)
    last = instances[-1] if instances else None
    last_notes = native_notes(native_read(last)) if last else []
    frames = last["facts"]["block_frames"] if last else 1
    result = {
        "case": "the process of MeloPresto Jammer's own synthesizers is stopped from outside, twice, and then Retry is tapped",
        "status_at_the_start": started_status,
        "nothing_on_the_menu_names_a_synthesizer_inside_the_app": not any("built-in" in text.lower() for text in start_texts),
        "jammer_process_unchanged": bool(jammer_pid) and jammer_pid == alive, "crash_lines": crashes,
        "after_the_first_stop": {"notice_on_screen": again_notice, "default_synth_plays": any(text.startswith(DEFAULT_SYNTH_PLAYS) for text in after_first),
                                 "a_new_synth_process_runs": second_pid is not None and second_pid != first_pid,
                                 "retry_is_offered": RETRY in after_first},
        "after_the_second_stop": {**silent, "a_synth_process_runs": pid_while_silent is not None},
        "a_note_in_the_silent_state": {"taken_by_the_engine_with_no_synthesizer": len(taken_silent), "taken_for_a_hosted_synthesizer": len(taken_hosted),
                                       "stream_exactly_silent": bool(len(tap["samples"])) and not bool(np.any(tap["samples"])),
                                       "the_state_is_unchanged_after_it": still_silent["silent_state"]},
        "after_retry": {"status_on_screen": retried_status, "retry_is_still_offered": RETRY in after_retry,
                        "instances_of_melopresto_synth_recorded": len(instances),
                        "a_note_played_then_sounded": len(last_notes) == 1 and audible(last["audio"][last_notes[0]["on_block"] * frames:])},
        "not_shown": "the performance record itself, which no debug reader exposes: the tap's Note On record is made where the engine takes the "
                     "note from its queue, just before it records it; and what a chosen MIDI destination received (none is chosen here)",
    }
    first, second, note, retry = (result["after_the_first_stop"], result["after_the_second_stop"], result["a_note_in_the_silent_state"], result["after_retry"])
    result["pass"] = bool(
        result["jammer_process_unchanged"] and not crashes and result["nothing_on_the_menu_names_a_synthesizer_inside_the_app"]
        and first["default_synth_plays"] and first["a_new_synth_process_runs"] and not first["retry_is_offered"]
        and second["silent_state"]
        and note["taken_by_the_engine_with_no_synthesizer"] == 1 and note["taken_for_a_hosted_synthesizer"] == 0 and note["stream_exactly_silent"]
        and note["the_state_is_unchanged_after_it"]
        and not retry["retry_is_still_offered"] and retry["a_note_played_then_sounded"])
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("the own synthesizers' process stopped:", json.dumps(result), flush=True)
    return result


LESSON_CLICK_SOURCE = Path(__file__).resolve().parents[4] / "sdk" / "examples" / "melopresto-jammer-kotlin" / "engine" / "src" / "lesson_click.rs"


def lesson_click_facts(source=LESSON_CLICK_SOURCE):
    """What the app states of its lesson click, read from the engine's source so that no number is kept twice:
    its length in seconds, and the frequency and the level (of full scale) of an ordinary and of an accented click."""
    text = Path(source).read_text()

    def number(name):
        found = re.search(rf"const {name}: f32 = ([0-9_.]+);", text)
        if not found:
            raise SystemExit(f"{source} states no {name}")
        return float(found.group(1).replace("_", ""))

    return {"seconds": number("CLICK_SECONDS"), "click_hz": number("CLICK_HZ"), "accent_hz": number("ACCENT_HZ"),
            "click_level": number("CLICK_LEVEL"), "accent_level": number("ACCENT_LEVEL")}


def sound_bursts(samples, rate, floor=1.0e-3, gap_ms=20.0):
    """Each stretch of sound in `samples` (one channel of the output stream): where it starts, how many frames it
    lasts, its highest sample and its frequency, counted by the rises through zero. Stretches less than `gap_ms`
    apart are one."""
    x = np.asarray(samples, dtype=np.float64)
    loud = np.flatnonzero(np.abs(x) > floor)
    if not len(loud):
        return []
    breaks = np.flatnonzero(np.diff(loud) > int(gap_ms * rate / 1000))
    starts = np.concatenate([[loud[0]], loud[breaks + 1]])
    ends = np.concatenate([loud[breaks], [loud[-1]]])
    bursts = []
    for start, end in zip(starts, ends):
        part = x[start:end + 1]
        rises = int(np.sum((part[:-1] <= 0) & (part[1:] > 0)))
        bursts.append({"start_frame": int(start), "frames": int(end - start + 1), "peak": float(np.max(np.abs(part))),
                       "hz": rises * rate / max(1, len(part))})
    return bursts


def judge_clicks(bursts, rate, facts, taken_ons, taken_offs):
    """Whether the stream holds exactly an ordinary click and then an accented one, each as the app states it, and no
    note was taken for either."""
    wanted = [("click", facts["click_hz"], facts["click_level"]), ("accent", facts["accent_hz"], facts["accent_level"])]
    found = []
    for (kind, hz, level), burst in zip(wanted, bursts):
        found.append({"kind": kind, **burst,
                      "no_longer_than_stated": burst["frames"] <= round(facts["seconds"] * rate) + 1,
                      "level_as_stated": 0.9 * level <= burst["peak"] <= level * 1.001,
                      "pitch_as_stated": abs(burst["hz"] - hz) <= 0.08 * hz})
    return {"bursts_in_the_stream": len(bursts), "clicks": found, "notes_taken": int(taken_ons), "note_ends_taken": int(taken_offs),
            "pass": len(bursts) == 2 and taken_ons == 0 and taken_offs == 0
                    and all(click["no_longer_than_stated"] and click["level_as_stated"] and click["pitch_as_stated"] for click in found)}


def pull_latency_tap(folder):
    """Brings the latency tap's files of this start of the app into `folder` and removes them from the device."""
    folder.mkdir(parents=True, exist_ok=True)
    tar = subprocess.Popen([ADB, "-s", device_serial(), "exec-out", f"run-as {JAMMER} tar -c -C cache latency-tap"], stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(folder)], stdin=tar.stdout, check=False)
    tar.wait()
    shell(f"run-as {JAMMER} rm -rf cache/latency-tap", check=False)
    return folder / "latency-tap"


def lifecycle_lesson_click(out):
    """The lesson click, with MeloPresto Singer playing and with no synthesizer able to sound.

    The click is the one sound MeloPresto Jammer's engine makes itself. The debug bridge asks for an ordinary
    click and an accented one, as a lesson does, while the latency tap records the output stream. Each must be in
    the stream at the length, pitch and level the app states (`engine/src/lesson_click.rs`), and it is no note:
    the engine takes no note for it, and MeloPresto Singer is handed no word for it. The same is then asked in the
    state in which no synthesizer can sound (the `:synth` process stopped twice), where the clicks must
    sound all the same.
    """
    import phone_latency
    folder = out / "lifecycle" / "lesson-click"
    capture = "life_lesson_click"
    facts = lesson_click_facts()
    start_jammer(capture)
    wait_text(DEFAULT_SYNTH_PLAYS)

    def clicks(name):
        reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "latency_tap", "seq": 2, "command": "start", "name": name})[1]
        if not reply.get("ok"):
            raise SystemExit(f"the tap did not start: {reply}")
        time.sleep(0.4)
        for accent in (False, True):
            reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "lesson_click", "seq": 4, "accent": accent})[1]
            if not reply.get("ok"):
                raise SystemExit(f"the debug bridge refused the lesson click: {reply}")
            time.sleep(0.5)
        bridge({"protocol": BRIDGE_PROTOCOL, "type": "latency_tap", "seq": 3, "command": "stop", "name": ""})

    clicks(f"{capture}_playing")
    playing_texts = [text for text, _, _ in screen_texts()]
    # No synthesizer can sound: the first stop is answered by one start by itself, the second by none.
    kill_synth_process()
    wait_text(STARTED_AGAIN)
    wait_text(DEFAULT_SYNTH_PLAYS)
    kill_synth_process()
    wait_text(NO_SYNTHESIZER_CAN_SOUND)
    time.sleep(1.0)
    clicks(f"{capture}_silent")
    silent_texts = [text for text, _, _ in screen_texts()]
    screenshot(folder / "menu-no-synthesizer.png")
    crashes, log = crash_lines()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "logcat.txt").write_text(log)
    taps = pull_latency_tap(folder)
    states = {}
    for state in ("playing", "silent"):
        tap = phone_latency.read_tap(taps / f"{capture}_{state}")
        rate = tap["stream"]["sample_rate"]
        states[state] = judge_clicks(sound_bursts(tap["samples"], rate), rate, facts, len(tap["ons"]), len(tap["offs"]))
    instances = instances_of(read_instances(pull_capture(capture, folder)), JAMMER)
    note_words = sum(len(native_notes(native_read(instance))) for instance in instances)
    result = {
        "case": "the lesson click, with MeloPresto Singer playing and with no synthesizer able to sound",
        "stated_by_the_app": facts,
        "with_melopresto_synth_playing": {**states["playing"], "default_synth_plays": any(text.startswith(DEFAULT_SYNTH_PLAYS) for text in playing_texts)},
        "with_no_synthesizer_able_to_sound": {**states["silent"], **no_synthesizer(silent_texts)},
        "note_words_handed_to_melopresto_synth": note_words,
        "crash_lines": crashes,
        "not_shown": "a lesson's own timing of its clicks (the bridge asks for each click, as the lesson's loop does); "
                     "and what a chosen MIDI destination received (none is chosen here)",
    }
    result["pass"] = bool(not crashes and note_words == 0 and result["with_melopresto_synth_playing"]["pass"]
                          and result["with_melopresto_synth_playing"]["default_synth_plays"]
                          and result["with_no_synthesizer_able_to_sound"]["pass"] and result["with_no_synthesizer_able_to_sound"]["silent_state"])
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("the lesson click:", json.dumps(result), flush=True)
    return result


# --- Part 4 on the emulator, after MeloPresto Jammer's own sound production was removed ---------
#
# The cases below were added when MeloPresto Jammer's engine stopped making any synthesizer's
# sound: a stored choice written before that, the synthesizer's process stopped while a note
# sounds and the app left and returned to in each state that follows, a lesson click over a
# loud chord, which process maps which native library, and the audio focus.

OUTPUTS_STORE = "shared_prefs/jammer-outputs.xml"
STORE_RULE = "jammer-outputs/3"


def store_xml(values):
    """The app's store of output choices as Android keeps it: one string for each key."""
    def escaped(text):
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    rows = "".join(f'    <string name="{escaped(key)}">{escaped(value)}</string>\n' for key, value in values.items())
    return "<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n" + rows + "</map>\n"


def parse_store(xml):
    def plain(text):
        return text.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'").replace("&amp;", "&")
    return {plain(key): plain(value) for key, value in re.findall(r'<string name="([^"]*)">([^<]*)</string>', xml)}


def write_store(values):
    subprocess.run([ADB, "-s", device_serial(), "shell", f"run-as {JAMMER} sh -c 'mkdir -p shared_prefs && cat > {OUTPUTS_STORE}'"],
                   input=store_xml(values).encode(), check=True, capture_output=True)


def read_store():
    return parse_store(shell(f"run-as {JAMMER} cat {OUTPUTS_STORE}", check=False))


def dropped_choice(texts, store):
    """Whether a stored choice that is no synthesizer was dropped: MeloPresto Singer plays, nothing on the menu names
    what was stored or says that a synthesizer gave way, and the store holds the rule in force and no trace of it."""
    naming = [text for text in texts if "built-in" in text.lower()]
    gave_way_notice = [text for text in texts if WENT_TO_THE_DEFAULT_SYNTH in text or "is no longer installed" in text]
    plays = any(text.startswith(DEFAULT_SYNTH_PLAYS) for text in texts)
    clean = store.get("format") == STORE_RULE and not any("built-in" in value.lower() for value in store.values())
    return {"default_synth_plays": plays, "texts_that_name_the_stored_choice": naming, "a_notice_says_a_synthesizer_gave_way": bool(gave_way_notice),
            "store_afterwards": store, "store_is_under_the_rule_in_force_and_holds_no_trace": clean,
            "pass": bool(plays and not naming and not gave_way_notice and clean)}


STATUS_STARTS = ("Starting ", "Opening ", "The sound output has not started.", NO_SYNTHESIZER_PLAYS)
NOTICE_PARTS = ("No synthesizer can sound:", "stopped, and MeloPresto Jammer started it again", "is starting it again", "could not be started",
                WENT_TO_THE_DEFAULT_SYNTH, "has taken the sound", "is not ready yet", "is being opened again", "fell behind")


def menu_state(texts):
    """What the menu says of the synthesizer: its status, the notice, whether "Retry" is shown, and whether these
    agree: while a synthesizer plays nothing says that none can sound and "Retry" is not shown; the notice that
    none can sound and "Retry" are shown together or not at all."""
    status = next((text for text in texts if " plays." in text and not text.startswith(NO_SYNTHESIZER_PLAYS) or text.startswith(STATUS_STARTS)), None)
    plays = bool(status) and " plays." in status and not status.startswith(NO_SYNTHESIZER_PLAYS)
    notice = next((text for text in texts if text != status and any(part in text for part in NOTICE_PARTS)), None)
    none_can = any(NO_SYNTHESIZER_CAN_SOUND in text for text in texts)
    retry = RETRY in texts
    return {"status": status, "a_synthesizer_plays": plays, "says_none_can_sound": none_can, "retry_is_offered": retry, "notice": notice,
            "the_screen_agrees_with_itself": none_can == retry and not (plays and (none_can or retry))}


def apk_library_ranges(apk):
    """Where each native library lies in the package file: its name, the offset of its bytes and their length.
    Android maps a library straight out of the installed package when it is stored there uncompressed, so a
    process's memory map names the package and an offset, not the library."""
    import zipfile
    ranges = {}
    with zipfile.ZipFile(apk) as archive, open(apk, "rb") as raw:
        for entry in archive.infolist():
            if entry.filename.startswith("lib/") and entry.filename.endswith(".so"):
                raw.seek(entry.header_offset)
                name_length, extra_length = struct.unpack("<HH", raw.read(30)[26:30])
                ranges[entry.filename] = {"offset": entry.header_offset + 30 + name_length + extra_length, "length": entry.compress_size,
                                          "stored": entry.compress_type == zipfile.ZIP_STORED}
    return ranges


def app_libraries(maps, ranges=None):
    """The native libraries of the app's own package that a process maps as code, by name, from the text of
    `/proc/<pid>/maps`: an executable mapping of a library's own file, or of the package file at the offset where
    `ranges` (see `apk_library_ranges`) says a library lies."""
    found = set()
    for line in maps.splitlines():
        fields = line.split()
        if len(fields) < 6 or JAMMER not in fields[5] or "x" not in fields[1]:
            continue
        path = fields[5]
        if path.endswith(".so"):
            found.add(path.rsplit("/", 1)[-1])
        elif path.endswith(".apk") and ranges:
            start, end = (int(part, 16) for part in fields[0].split("-"))
            offset = int(fields[2], 16)
            for name, where in ranges.items():
                if offset < where["offset"] + where["length"] and where["offset"] < offset + (end - start):
                    found.add(name.rsplit("/", 1)[-1])
    return sorted(found)


SYNTH_LIBRARY = "libmelopresto_synth_aap.so"
ENGINE_LIBRARY = "libmelopresto_jammer_engine.so"
JAMMER_APK = Path(__file__).resolve().parents[4] / "sdk" / "examples" / "melopresto-jammer-kotlin" / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"


def judge_libraries(main, synth):
    """MeloPresto Synth's plug-in library is the one library of the package that holds sound production
    (`tools/check_jammer_no_sound_production.py apk`): the main process must not map it, and `:synth` must."""
    return {"main_process": main, "synth_process": synth,
            "main_process_maps_the_engine": ENGINE_LIBRARY in main,
            "main_process_maps_the_synthesizers_library": SYNTH_LIBRARY in main,
            "synth_process_maps_the_synthesizers_library": SYNTH_LIBRARY in synth,
            "pass": ENGINE_LIBRARY in main and SYNTH_LIBRARY not in main and SYNTH_LIBRARY in synth}


def tone_levels(samples, rate, hz, seconds=0.030):
    """The amplitude of a tone of `hz` in each stretch of `seconds` of the stream, a quarter stretch apart (the
    stretch projected on a sine and a cosine of that frequency): the frame each stretch starts at, and its level."""
    x = np.asarray(samples, dtype=np.float64)
    frames = int(seconds * rate)
    if len(x) < frames:
        return [], []
    phase = 2 * np.pi * hz * np.arange(frames) / rate
    sine, cosine = np.sin(phase), np.cos(phase)
    starts = list(range(0, len(x) - frames + 1, max(1, frames // 4)))
    return starts, [2.0 * float(np.hypot(x[start:start + frames] @ sine, x[start:start + frames] @ cosine)) / frames for start in starts]


def tone_level(samples, rate, hz, seconds=0.030):
    """The highest such level anywhere in the stream."""
    return max(tone_levels(samples, rate, hz, seconds)[1], default=0.0)


def judge_loud_click(alone, with_click, rate, facts):
    """An accented lesson click asked for while a loud note sounds: no sample of the stream passes full scale, and
    the accent is in the stream (a tone of its frequency several times as strong as in the note alone). The accent
    is found where that tone is strongest; the stream's level just before it says how loud the note was there."""
    alone, with_click = np.asarray(alone, dtype=np.float64), np.asarray(with_click, dtype=np.float64)
    quiet = tone_level(alone, rate, facts["accent_hz"], facts["seconds"])
    starts, levels = tone_levels(with_click, rate, facts["accent_hz"], facts["seconds"])
    found = max(levels, default=0.0)
    at = starts[int(np.argmax(levels))] if levels else 0
    frames = int(facts["seconds"] * rate)
    before = with_click[max(0, at - 2 * frames):max(1, at - frames // 2)]
    during = with_click[at:at + frames]
    level_before = float(np.max(np.abs(before))) if len(before) else 0.0
    peak = float(np.max(np.abs(with_click))) if len(with_click) else 0.0
    result = {"highest_sample_of_the_note_alone": float(np.max(np.abs(alone))) if len(alone) else 0.0,
              "highest_sample_with_the_click": peak,
              "accent_found_at_seconds": at / rate,
              "level_of_the_note_just_before_the_accent": level_before,
              "highest_sample_while_the_accent_sounds": float(np.max(np.abs(during))) if len(during) else 0.0,
              "plain_sum_would_reach": level_before + facts["accent_level"],
              "no_sample_passes_full_scale": peak <= 1.0,
              "accent_tone_level_in_the_note_alone": quiet, "accent_tone_level_with_the_click": found,
              "the_accent_is_in_the_stream": found > max(3.0 * quiet, 0.1 * facts["accent_level"])}
    result["pass"] = bool(result["no_sample_passes_full_scale"] and result["the_accent_is_in_the_stream"])
    return result


def focus_entry(dump, package):
    """The package's entry in Android's audio focus stack (`dumpsys audio`): what it asked for, what it lost, the
    usage and content it stated, and whether it is at the top. None when it holds no entry."""
    found = re.search(r"Audio Focus stack entries[^\n]*\n((?:[ \t]+source:[^\n]*\n)*)", dump)
    entries = [line for line in (found.group(1).splitlines() if found else []) if line.strip()]
    for index, line in enumerate(entries):
        if f"pack: {package} " in line:
            def field(pattern):
                match = re.search(pattern, line)
                return match.group(1) if match else None
            return {"gain": field(r"gain: (\S+)"), "loss": field(r"loss: (\S+)"), "usage": field(r"usage=(\S+)"), "content": field(r"content=(\S+)"),
                    "top_of_the_stack": index == len(entries) - 1}
    return None


def focus_changes(log):
    """The audio focus changes MeloPresto Jammer's listener was told, in order, from its own log line."""
    return [int(code) for code in re.findall(r"JammerOutputs: audio focus change (-?\d+)", log)]


def menu_now(folder=None, name=None):
    texts = [text for text, _, _ in screen_texts()]
    if folder is not None:
        screenshot(folder / name)
    return texts


def leave_and_return(folder, name):
    """The jammist leaves MeloPresto Jammer for the home screen and returns to it."""
    shell("input keyevent HOME")
    time.sleep(2.5)
    screenshot(folder / f"{name}-home.png")
    shell(f"am start -n {JAMMER}/.MainActivity")
    wait_text("Synthesizer")
    time.sleep(1.0)


def tap_start(name):
    reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "latency_tap", "seq": 2, "command": "start", "name": name})[1]
    if not reply.get("ok"):
        raise SystemExit(f"the tap did not start: {reply}")


def tap_stop():
    bridge({"protocol": BRIDGE_PROTOCOL, "type": "latency_tap", "seq": 3, "command": "stop", "name": ""})


def lifecycle_stored_choice(out):
    """A choice stored before MeloPresto Jammer's own synthesizer was removed is dropped.

    Two stores are written into the app's own folder before a start: one under the rule before this one
    (`jammer-outputs/2`) naming the synthesizer that was inside the app (`built-in`), and one under the rule in
    force with the same identity, as a hand-edited store would hold it. Each time the app must start at
    MeloPresto Singer, play, name what was stored nowhere, and keep no trace of it in the store.
    """
    folder = out / "lifecycle" / "stored-choice"
    stores = {
        "the-rule-before": {"format": "jammer-outputs/2", "synth.identity": "built-in", "synth.label": "Built-in", "synth.preset": "-1"},
        "the-rule-in-force": {"format": STORE_RULE, "synth.identity": "built-in", "synth.label": "Built-in", "synth.preset": "3"},
    }
    results = {}
    for name, store in stores.items():
        capture = "life_stored_" + name.replace("-", "_")
        start_jammer(capture)                 # a new start with nothing stored, so that the store alone differs
        wait_text(DEFAULT_SYNTH_PLAYS)
        shell(f"am force-stop {JAMMER}")
        write_store(store)
        written = read_store()
        start_jammer(capture, fresh=False)
        time.sleep(6.0)                       # long enough for a notice of a synthesizer that gave way to show
        texts = menu_now(folder, f"menu-{name}.png")
        judged = dropped_choice(texts, read_store())
        play_one_note(RE0)
        instances = instances_of(read_instances(pull_capture(capture, folder / name)), JAMMER)
        last = instances[-1] if instances else None
        notes = native_notes(native_read(last)) if last else []
        frames = last["facts"]["block_frames"] if last else 1
        sounded = len(notes) == 1 and audible(last["audio"][notes[0]["on_block"] * frames:])
        results[name] = {"store_written": written, "menu": texts, **judged, "a_note_played_then_sounded_in_melopresto_synth": sounded,
                         "pass": bool(judged["pass"] and written == store and sounded)}
    crashes, log = crash_lines()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "logcat.txt").write_text(log)
    result = {"case": "a stored choice of a synthesizer that is no plug-in is dropped", "stores": results, "crash_lines": crashes,
              "pass": bool(not crashes and all(item["pass"] for item in results.values()))}
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("stored choice:", json.dumps(result), flush=True)
    return result


def lifecycle_leave_and_return(out):
    """MeloPresto Synth's process is stopped while a note sounds, and the app is left and returned to in each state.

    The states: MeloPresto Synth started again by itself and playing; no synthesizer able to sound (the notice and
    "Retry"); and MeloPresto Synth playing again after the return. In each, what the menu says must agree with what
    sounds: while a synthesizer plays, no notice says that none can and "Retry" is not shown; a note-button
    touched then sounds. In the silent state a note-button touched is still taken by the engine and recorded.
    """
    import phone_latency
    folder = out / "lifecycle" / "leave-and-return"
    capture = "life_leave_return"
    start_jammer(capture)
    wait_text(DEFAULT_SYNTH_PLAYS)
    jammer_pid = shell(f"pidof {JAMMER}", check=False).split()
    # The process is stopped while a note sounds.
    tap_text("Free Play")
    time.sleep(3.0)
    locate_buttons()
    touch = hold_in_background(RE0, 6000)
    time.sleep(2.5)
    first_pid = kill_synth_process()
    time.sleep(1.5)
    on_the_button_field = menu_now(folder, "button-field-after-the-stop.png")
    touch.wait()
    time.sleep(0.5)
    shell("input keyevent BACK")
    wait_text("Synthesizer")
    wait_text(DEFAULT_SYNTH_PLAYS)
    states = {"started_again": menu_state(menu_now(folder, "menu-started-again.png"))}
    # Left and returned to while it plays after its start by itself.
    leave_and_return(folder, "started-again")
    wait_text(DEFAULT_SYNTH_PLAYS)
    states["started_again_then_left_and_returned"] = menu_state(menu_now(folder, "menu-started-again-returned.png"))
    play_one_note(LA0)
    # Stopped: one start by itself (the return allows one again). Stopped again: no synthesizer can sound.
    kill_synth_process()
    wait_text(DEFAULT_SYNTH_PLAYS)
    states["stopped_once_after_the_return"] = menu_state(menu_now(folder, "menu-stopped-once-after-the-return.png"))
    kill_synth_process()
    wait_text(NO_SYNTHESIZER_CAN_SOUND)
    time.sleep(3.0)
    states["none_can_sound"] = menu_state(menu_now(folder, "menu-none-can-sound.png"))
    # A note in the silent state, with the engine's own record of taking it.
    tap_start(capture)
    play_one_note(LA0)
    tap_stop()
    tap = phone_latency.read_tap(pull_latency_tap(folder) / capture)
    record = [{key: (value if isinstance(value, (int, float, str, bool, type(None))) else float(value)) for key, value in row.items()}
              for row in phone_latency.notes_taken(tap, hosted=False)]
    silent_note = {"taken_by_the_engine_with_no_synthesizer": len(record), "taken_for_a_hosted_synthesizer": len(phone_latency.notes_taken(tap, hosted=True)),
                   "note_ends_taken": int(len(tap["offs"])), "the_engines_record_of_each": record,
                   "stream_exactly_silent": bool(len(tap["samples"])) and not bool(np.any(tap["samples"]))}
    # Left and returned to in the silent state, without "Retry".
    leave_and_return(folder, "none-can-sound")
    time.sleep(1.0)
    states["none_can_sound_then_left_and_returned_at_once"] = menu_state(menu_now(folder, "menu-none-can-sound-returned-at-once.png"))
    wait_text(DEFAULT_SYNTH_PLAYS)
    states["none_can_sound_then_left_and_returned"] = menu_state(menu_now(folder, "menu-none-can-sound-returned.png"))
    play_one_note(RE0)
    final = menu_state(menu_now(folder, "menu-at-the-end.png"))
    alive = shell(f"pidof {JAMMER}", check=False).split()
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    instances = instances_of(read_instances(pull_capture(capture, folder)), JAMMER)

    def sounded(instance):
        notes = native_notes(native_read(instance))
        frames = instance["facts"]["block_frames"]
        return [bool(audible(instance["audio"][note["on_block"] * frames:])) for note in notes]

    by_instance = [sounded(instance) for instance in instances]
    result = {
        "case": "MeloPresto Synth's process stopped while a note sounds; the app left and returned to in each state",
        "jammer_process_unchanged": bool(jammer_pid) and jammer_pid == alive, "crash_lines": crashes,
        "process_stopped_while_the_note_sounded": first_pid,
        "texts_on_the_button_field_after_the_stop": [text for text in on_the_button_field if any(part in text for part in NOTICE_PARTS)],
        "states": states, "at_the_end": final,
        "a_note_in_the_silent_state": silent_note,
        "instances_of_melopresto_synth_recorded": len(instances),
        "notes_sounded_by_instance": by_instance,
        "not_shown": "the performance record itself, which no debug reader exposes: the record shown is the latency tap's, made where the engine "
                     "takes the note from its queue, just before it records it; and what a chosen MIDI destination received (none is chosen here)",
    }
    agree = all(state["the_screen_agrees_with_itself"] for state in states.values()) and final["the_screen_agrees_with_itself"]
    result["pass"] = bool(
        result["jammer_process_unchanged"] and not crashes and agree
        and states["started_again"]["a_synthesizer_plays"] and "started it again" in (states["started_again"]["notice"] or "")
        and states["started_again_then_left_and_returned"]["a_synthesizer_plays"]
        and states["none_can_sound"]["says_none_can_sound"] and states["none_can_sound"]["retry_is_offered"]
        and silent_note["taken_by_the_engine_with_no_synthesizer"] == 1 and silent_note["taken_for_a_hosted_synthesizer"] == 0
        and silent_note["stream_exactly_silent"]
        and states["none_can_sound_then_left_and_returned"]["a_synthesizer_plays"]
        and not states["none_can_sound_then_left_and_returned"]["says_none_can_sound"]
        and final["a_synthesizer_plays"]
        # The note held at the first stop, the note after the first return, and the note after the last return each sounded.
        and len(instances) >= 4 and by_instance[0] == [True] and any(by_instance[1:-1]) and by_instance[-1] == [True])
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("leave and return:", json.dumps(result), flush=True)
    return result


# One note-button held: in MeloPresto Synth's starting sound a held note rises steadily and reaches full scale
# after about two and a half seconds, so a click asked for two seconds in falls on a note near 0.9 of full scale.
LOUD_NOTE = {"points": [[0, 0]], "count": 1, "period_ms": 20, "hold_ms": 2400, "velocity": 1.0}
LOUD_NOTE_CLICK_AFTER_SECONDS = 2.0


def lifecycle_loud_click(out):
    """An accented lesson click asked for while a loud note sounds in MeloPresto Synth.

    One note is held at full strength (a series played into the engine over the debug bridge), first alone and
    then with an accented click asked for two seconds in, when the note is near full scale. The output stream is
    recorded by the latency tap each time. No sample of the stream may pass full scale, and the accent must be in
    the stream.
    """
    import phone_latency
    folder = out / "lifecycle" / "loud-click"
    capture = "life_loud_click"
    facts = lesson_click_facts()
    start_jammer(capture)
    wait_text(DEFAULT_SYNTH_PLAYS)
    for name, with_click in (("note", False), ("note_and_accent", True)):
        tap_start(f"{capture}_{name}")
        reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "play_series", "seq": 7, "value": {**LOUD_NOTE, "name": f"{capture}_{name}"}})[1]
        if not reply.get("ok"):
            raise SystemExit(f"the note did not start: {reply}")
        time.sleep(LOUD_NOTE_CLICK_AFTER_SECONDS)
        if with_click:
            reply = bridge({"protocol": BRIDGE_PROTOCOL, "type": "lesson_click", "seq": 4, "accent": True})[1]
            if not reply.get("ok"):
                raise SystemExit(f"the debug bridge refused the lesson click: {reply}")
        time.sleep(2.0)
        tap_stop()
        time.sleep(1.5)
    crashes, log = crash_lines()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "logcat.txt").write_text(log)
    taps = pull_latency_tap(folder)
    recorded = {name: phone_latency.read_tap(taps / f"{capture}_{name}") for name in ("note", "note_and_accent")}
    rate = recorded["note"]["stream"]["sample_rate"]
    judged = judge_loud_click(recorded["note"]["samples"], recorded["note_and_accent"]["samples"], rate, facts)
    result = {"case": "an accented lesson click over a loud note in MeloPresto Synth", "stated_by_the_app": facts, "note": LOUD_NOTE,
              "click_asked_after_seconds": LOUD_NOTE_CLICK_AFTER_SECONDS,
              "notes_taken": int(len(recorded["note_and_accent"]["ons"])), **judged,
              "the_knee_was_reached": judged["plain_sum_would_reach"] > 0.9,
              "crash_lines": crashes, "pass": bool(judged["pass"] and not crashes and len(recorded["note_and_accent"]["ons"]) == LOUD_NOTE["count"])}
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("loud click:", json.dumps(result), flush=True)
    return result


def lifecycle_native_libraries(out):
    """Which process maps which native library of the app, read from each process's own memory map."""
    folder = out / "lifecycle" / "native-libraries"
    start_jammer("life_libraries")
    wait_text(DEFAULT_SYNTH_PLAYS)
    play_one_note(RE0)   # the synthesizer has sounded: whatever it loads to sound is loaded
    folder.mkdir(parents=True, exist_ok=True)
    # The package as built here, and the same file as installed: the offsets are read from the first.
    installed = shell(f"pm path {JAMMER}", check=False).strip().removeprefix("package:")
    on_device = shell(f"sha256sum {installed}", check=False).split()[:1]
    here = hashlib.sha256(JAMMER_APK.read_bytes()).hexdigest()
    ranges = apk_library_ranges(JAMMER_APK)
    maps = {}
    for name, process in (("main", JAMMER), ("synth", SYNTH_PROCESS)):
        pid = (shell(f"pidof {process}", check=False).split() or [None])[0]
        text = shell(f"run-as {JAMMER} cat /proc/{pid}/maps", check=False) if pid else ""
        (folder / f"maps-{name}-process.txt").write_text(text)
        maps[name] = {"pid": pid, "process": process, "libraries": app_libraries(text, ranges), "lines": len(text.splitlines())}
    judged = judge_libraries(maps["main"]["libraries"], maps["synth"]["libraries"])
    same = on_device == [here]
    result = {"case": "which process maps which native library of the app", "package_file": str(JAMMER_APK), "package_sha256": here,
              "the_installed_package_is_that_file": same,
              "libraries_in_the_package": {name: where for name, where in ranges.items() if "arm64" in name},
              "processes": maps, **judged, "pass": bool(judged["pass"] and same)}
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("native libraries:", json.dumps(result), flush=True)
    return result


CALLER = "5551234"


def lifecycle_audio_focus(out):
    """The audio focus: what MeloPresto Jammer asks of Android when a synthesizer starts, and what happens to a held
    note when another app takes the sound (an incoming call on the emulator) and gives it back."""
    import phone_latency
    folder = out / "lifecycle" / "audio-focus"
    capture = "life_audio_focus"
    start_jammer(capture)
    wait_text(DEFAULT_SYNTH_PLAYS)
    folder.mkdir(parents=True, exist_ok=True)
    dump = shell("dumpsys audio", check=False)
    (folder / "dumpsys-audio-at-the-start.txt").write_text(dump)
    at_start = focus_entry(dump, JAMMER)
    tap_start(capture)
    tap_text("Free Play")
    time.sleep(3.0)
    locate_buttons()
    touch = hold_in_background(RE0, 8000)
    time.sleep(2.5)
    adb("emu", "gsm", "call", CALLER, check=False)
    time.sleep(3.0)
    during_field = menu_now(folder, "button-field-while-another-app-has-the-sound.png")
    dump = shell("dumpsys audio", check=False)
    (folder / "dumpsys-audio-during.txt").write_text(dump)
    during = focus_entry(dump, JAMMER)
    touch.wait()
    time.sleep(0.5)
    shell("input keyevent BACK")
    wait_text("Synthesizer")
    during_menu = menu_now(folder, "menu-while-another-app-has-the-sound.png")
    adb("emu", "gsm", "cancel", CALLER, check=False)
    time.sleep(3.0)
    after_menu = menu_now(folder, "menu-after-the-sound-is-given-back.png")
    dump = shell("dumpsys audio", check=False)
    (folder / "dumpsys-audio-after.txt").write_text(dump)
    after = focus_entry(dump, JAMMER)
    play_one_note(LA0)
    tap_stop()
    crashes, log = crash_lines()
    (folder / "logcat.txt").write_text(log)
    tap = phone_latency.read_tap(pull_latency_tap(folder) / capture)
    rate = tap["stream"]["sample_rate"]
    bursts = sound_bursts(tap["samples"], rate, gap_ms=400.0)
    taken = [message for message in ("has taken the sound",) if any(message in text for text in during_menu + during_field)]
    result = {
        "case": "the audio focus: asked for when a synthesizer starts; a held note when another app takes the sound and gives it back",
        "focus_entry_at_the_start": at_start, "focus_entry_while_the_call_rings": during, "focus_entry_after_the_call": after,
        "changes_the_listener_was_told": focus_changes(log),
        "notice_while_another_app_has_the_sound": next((text for text in during_menu + during_field if "has taken the sound" in text), None),
        "notice_after_the_sound_is_given_back": next((text for text in after_menu if "has taken the sound" in text), None),
        "status_after": menu_state(after_menu)["status"],
        "stretches_of_sound_in_the_stream": [{"seconds": burst["frames"] / rate, "starts_at_seconds": burst["start_frame"] / rate, "peak": burst["peak"]} for burst in bursts],
        "notes_taken": int(len(tap["ons"])), "held_note_touch_seconds": 8.0, "call_after_seconds": 2.5,
        "crash_lines": crashes,
    }
    held_burst = bursts[0] if bursts else None
    result["the_held_note_ended_when_the_sound_was_taken"] = bool(held_burst) and held_burst["frames"] / rate < 6.0
    result["a_note_after_the_sound_was_given_back_sounded"] = len(bursts) >= 2
    result["pass"] = bool(not crashes and at_start and at_start["gain"] == "GAIN" and at_start["top_of_the_stack"]
                          and taken and result["notice_after_the_sound_is_given_back"] is None
                          and result["the_held_note_ended_when_the_sound_was_taken"] and result["a_note_after_the_sound_was_given_back_sounded"]
                          and (-2 in result["changes_the_listener_was_told"] or -1 in result["changes_the_listener_was_told"]))
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("audio focus:", json.dumps(result), flush=True)
    return result


def lifecycle_held_level(out):
    """MeloPresto Synth chosen on the menu, and one note-button held for four seconds: the plug-in's own output never
    passes its limiter's ceiling."""
    folder = out / "lifecycle" / "held-level"
    capture = "life_held_level"
    start_jammer(capture)
    wait_text(DEFAULT_SYNTH_PLAYS)
    status, texts = choose_synth("melopresto_synth", folder)
    tap_text("Free Play")
    time.sleep(3.0)
    locate_buttons()
    hold(RE0["x"], RE0["y"], 4000)
    time.sleep(0.8)
    shell("input keyevent BACK")
    wait_text("Synthesizer")
    crashes, log = crash_lines()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "logcat.txt").write_text(log)
    instances = [instance for instance in read_instances(pull_capture(capture, folder)) if instance["facts"].get("plugin_id", "").endswith("/synth")]
    playing = [instance for instance in instances if native_notes(native_read(instance))]
    last = playing[-1] if playing else None
    audio = np.asarray(last["audio"], dtype=np.float64) if last else np.zeros(0)
    rate = last["facts"]["sample_rate"] if last else 48000
    step = int(0.5 * rate)
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    result = {"case": "MeloPresto Synth chosen; one note-button held four seconds; the plug-in's own output", "status_on_screen": status,
              "menu_order": [text for text in texts if ", version" in text],
              "highest_sample": peak, "limiter_ceiling": LIMITER_CEILING,
              "highest_sample_in_each_half_second": [float(np.max(np.abs(audio[start:start + step]))) for start in range(0, len(audio), step) if np.any(audio[start:start + step])],
              "crash_lines": crashes,
              "pass": bool(last and not crashes and 0.05 < peak <= LIMITER_CEILING and status.startswith(MELOPRESTO_SYNTH + " plays."))}
    (folder / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print("held level:", json.dumps(result), flush=True)
    return result


LIFECYCLE_CASES = {
    "plugin-stopped": lifecycle_plugin_stopped, "background": lifecycle_background, "takes-over-while-held": lifecycle_change_while_held,
    "plugin-removed": None,  # needs the OB-Xf port's own file; see `lifecycle`
    "midi-destination": screen_midi_destination, "binding": lifecycle_binding, "stale-window": measure_stale_window,
    "plugin-hangs": lifecycle_plugin_hangs, "synth-process-killed": lifecycle_synth_process_killed,
    "lesson-click": lifecycle_lesson_click,
    "stored-choice": lifecycle_stored_choice, "leave-and-return": lifecycle_leave_and_return, "loud-click": lifecycle_loud_click,
    "native-libraries": lifecycle_native_libraries, "audio-focus": lifecycle_audio_focus, "held-level": lifecycle_held_level,
}


def lifecycle(out, cases, ob_xf_apk):
    available = {**LIFECYCLE_CASES, "plugin-removed": lambda folder: lifecycle_plugin_removed(folder, ob_xf_apk)}
    results = [available[case](out) for case in cases]
    # Cases run earlier into the same folder are kept.
    record = out / "lifecycle" / "results.json"
    ran = {result["case"] for result in results}
    earlier = [result for result in json.loads(record.read_text()) if result["case"] not in ran] if record.exists() else []
    record.write_text(json.dumps(earlier + results, indent=1) + "\n")


# --- the stored record ----------------------------------------------------------------------

def summarize(out, record, merge=False):
    pitch_results = json.loads((out / "pitch" / "results.json").read_text())
    lifecycle_results = json.loads((out / "lifecycle" / "results.json").read_text()) if (out / "lifecycle" / "results.json").exists() else []
    held_results = json.loads((out / "held" / "results.json").read_text()) if (out / "held" / "results.json").exists() else []
    early_results = json.loads((out / "early-results.json").read_text()) if (out / "early-results.json").exists() else []
    apps = {}
    for result in pitch_results:
        entry = apps.setdefault(result["app"], {
            "package": result["package"], "plugin_id": result["plugin_id"], "version": result["version"],
            "status_on_screen": result["status_on_screen"], "preset_on_screen": result["preset_on_screen"],
            "key_numbers_alone": result["key_numbers_alone"], "gated": result.get("gated", True),
            "tolerance_cents": result.get("tolerance_cents", TOLERANCE_CENTS), "runs": []})
        worst = result["worst_error_cents"]
        entry["runs"].append({
            "run": result["run"], "pass": result["pass"], "worst_error_cents": None if worst is None else round(worst, 3),
            "words_by_kind": result["words_by_kind"],
            "notes": [{key: (round(value, 3) if isinstance(value, float) else value) for key, value in note.items()} for note in result["notes"]]})
    for entry in apps.values():
        errors = [run["worst_error_cents"] for run in entry["runs"] if run["worst_error_cents"] is not None]
        entry["worst_error_cents"] = max(errors) if errors else None
        entry["within_tolerance"] = all(run["pass"] for run in entry["runs"])
    document = {
        "what": "MeloPresto Jammer, worked through its screen on the Android emulator, playing installed AAP synthesizers",
        "recorded_by": "sdk/conformance/realtime-export/android-aap/run_part3_jammer.py",
        "method": "the plug-in's output buffer inside MeloPresto Jammer (a debug build's recorder); no audio device; see the driver's heading",
        "tuning": {"period_cents": PERIOD_CENTS, "generator_cents": GENERATOR_CENTS, "reference_hz": REFERENCE_HZ},
        "tolerance_cents": TOLERANCE_CENTS,
        "pitch": apps,
        "lifecycle": lifecycle_results,
        "held_notes_through_melopresto_support": held_results,
        "notes_at_once_after_a_stated_state": early_results,
    }
    if merge and Path(record).exists():
        # The apps, lifecycle cases and held notes measured into another folder are kept; what this folder holds replaces them.
        earlier = json.loads(Path(record).read_text())
        document["pitch"] = {**earlier.get("pitch", {}), **apps}
        document["lifecycle"] = lifecycle_results or earlier.get("lifecycle", [])
        document["held_notes_through_melopresto_support"] = held_results or earlier.get("held_notes_through_melopresto_support", [])
        document["notes_at_once_after_a_stated_state"] = early_results or earlier.get("notes_at_once_after_a_stated_state", [])
    Path(record).write_text(json.dumps(document, indent=1) + "\n")
    print(f"wrote {record}")


def main():
    global DEVICE, TOLERANCE_CENTS
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["pitch", "held", "early", "lifecycle", "summarize"])
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--apps", nargs="*", default=GATED_APPS, help=f"any of {list(APPS)}; the default is the gated ones")
    parser.add_argument("--cases", nargs="*", choices=list(LIFECYCLE_CASES),
                        default=["plugin-stopped", "plugin-removed", "background", "takes-over-while-held", "midi-destination", "binding",
                                 "stale-window", "synth-process-killed", "lesson-click"])
    parser.add_argument("--ob-xf-apk", type=Path, help="the installed OB-Xf AAP port's own file, installed again after the removal case")
    parser.add_argument("--record", type=Path)
    parser.add_argument("--merge", action="store_true", help="with summarize: keep what the record holds that this folder does not")
    parser.add_argument("--serial", help="a device other than the one running emulator, such as a phone")
    parser.add_argument("--tolerance", type=float, default=TOLERANCE_CENTS, help="cents within which a pitch passes")
    arguments = parser.parse_args()
    DEVICE = arguments.serial
    TOLERANCE_CENTS = arguments.tolerance
    if arguments.command == "summarize":
        summarize(arguments.out, arguments.record, merge=arguments.merge)
        return
    device_serial()  # without --serial, refuses anything but one running emulator
    arguments.out.mkdir(parents=True, exist_ok=True)
    if arguments.command == "pitch":
        pitch(arguments.out, arguments.runs, arguments.apps)
    elif arguments.command == "held":
        natives = [app for app in arguments.apps if app in ("melopresto_synth", "melopresto_singer")] or ["melopresto_synth"]
        held(arguments.out, arguments.runs, natives)
    elif arguments.command == "early":
        results = [early(arguments.out / f"run{run}", run) for run in range(1, arguments.runs + 1)]
        (arguments.out / "early-results.json").write_text(json.dumps(results, indent=1, default=float) + "\n")
    else:
        lifecycle(arguments.out, arguments.cases, arguments.ob_xf_apk)


if __name__ == "__main__":
    main()
