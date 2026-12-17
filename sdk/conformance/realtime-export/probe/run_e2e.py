#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""End-to-end pitch verifier for hosted synthesizer plug-ins.

Each unmodified plug-in is driven by the production path and nothing else: the
Rust renderer (melo_output_render in sdk/audio/output), which selects a mode in
the session crate, projects every note with the shared projector in melo-api
and delivers the records through the Jammer Shujaa VST3 host. This script
builds no events of its own; it writes an audio plan (key numbers and offsets
in cents), asks for the render, and measures the pitch that sounds.

Usage:
  run_e2e.py --host-library <libmelo_vst3_host.dylib> --output-library <libmelo_audio_output.dylib>
             --profiles <folder of receiver profiles> --plugins <plugins.json> --out <results.json>
             [--runs <count>] [--mts-esp-route-check]

plugins.json is a list of {"profile_id", "path", "tolerance_cents", "expected_mode"?, "method"?}.
A path may be a VST3 bundle (.vst3) or a CLAP bundle (.clap); the CLAP host
library is expected beside the VST3 host library.
"method" is "peak" (default) or "spectrum_shift" for a sound with many
unrelated partials. A path that does not exist is reported as absent, by name,
and is not a pass. Local-only evidence: the plug-ins are third-party builds
that are not in the repository, so no hosted check runs this.

--runs repeats every plug-in's verification; a plug-in passes only if every
run does.

--mts-esp-route-check checks the mode MtsEspMaster instead. MTS-ESP is
ODDSound's shared tuning table: one program, the master, sets the pitch of
each MIDI 1.0 key number, with a table per MIDI channel if it chooses, and
client synthesizers read it. No shipped profile selects that mode, because
each measured client is reached by a tuning mode or by MPE first. So for each
named plug-in this builds a copy of the profiles in which that plug-in's
tuning facts are stated false and its MPE facts are left out, and hands the
renderer that copy. The result is a check of the route, not of a shipped
selection, and says so. It needs ODDSound's library installed and no other
MTS-ESP master registered; the plan states each note's generators from Re.
"""
import argparse
import ctypes
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

SR = 48000
SECOND = SR

# name, key number, offset in cents, start second, end second
NOTES = [
    ("reference", 69, 0.0, 0.5, 2.3),
    ("plus_50", 69, 50.0, 3.0, 4.8),
    ("minus_31_2", 69, -31.2, 5.5, 7.3),
    ("key_60", 60, 0.0, 8.0, 9.8),
    ("pair_low", 69, -31.2, 10.5, 12.3),
    ("pair_high", 69, 50.0, 10.5, 12.3),
    ("held", 69, 0.0, 13.0, 15.6),
]
HELD_CHANGE_AT, HELD_CHANGE_CENTS = 14.0, 40.0
DURATION = 16.5
EXACT_MODES = {"Vst3TuningExpression", "Vst3NoteOnTuning", "ClapTuningExpression", "LegacyMidi1Mpe"}
MOVES_HELD_NOTES = {"Vst3TuningExpression", "ClapTuningExpression", "LegacyMidi1Mpe"}

# The route check for MtsEspMaster. A fact withheld by being stated false: a
# VST3 plug-in's own listing of the tuning note expression counts when its
# profile says nothing about it. A fact withheld by being left out: MPE.
MTS_ESP_MODE = "MtsEspMaster"
STATED_FALSE = ("vst3_tuning_expression", "vst3_note_on_tuning", "clap_tuning_expression")
LEFT_OUT = ("mpe", "mpe_enable", "mpe_pitch_bend_range_semitones", "mpe_pitch_bend_range_settable", "mpe_pitch_bend_follows_note_on")
# name, key number, offset in cents, generators from Re, start second, end second.
# La is one generator above Re and So one below; the sharp six above and the
# flat six below share key 68; the sharp five above is given key 68 here only
# to need it twice. The double flat thirteen below shares key 67 with So, and
# the double sharp thirteen above shares key 69 with La. The last two notes
# are one note sounded twice.
MTS_ESP_NOTES = [
    ("reference", 69, 0.0, 1, 0.5, 2.3),
    ("natural", 69, 12.5, 1, 3.0, 4.8),
    ("sharp", 68, -20.5, 6, 5.5, 7.3),
    ("flat", 68, 20.5, -6, 5.5, 7.3),
    ("first_sharp", 68, -20.5, 6, 8.0, 9.8),
    ("second_sharp", 68, 30.0, 5, 8.0, 9.8),
    ("held", 69, 0.0, 1, 10.5, 13.1),
    ("so", 67, 3.4, -1, 13.8, 15.6),
    ("double_flat", 67, 44.5, -13, 13.8, 15.6),
    ("la", 69, -3.4, 1, 16.3, 18.1),
    ("double_sharp", 69, -44.5, 13, 16.3, 18.1),
    ("unison_first", 69, 0.0, 1, 18.8, 21.4),
    ("unison_second", 69, 0.0, 1, 18.8, 21.4),
]
# Each held note that is moved, and the second at which it moves by HELD_CHANGE_CENTS.
MTS_ESP_MOVES = {"held": 11.5, "unison_first": 19.8, "unison_second": 19.8}
MTS_ESP_DURATION = 22.3


def key_hz(key):
    return 440.0 * 2 ** ((key - 69) / 12)


def peaks_near(x, f_ref, span_cents=260, n=1, floor=0.25, sr=SR):
    """The n strongest spectral peaks within span_cents of f_ref, in cents from
    f_ref. A second peak counts only if it reaches `floor` of the strongest
    and stands more than 8 cents from it."""
    if len(x) < 1024 or np.max(np.abs(x)) < 1e-6:
        return []
    nfft = 1 << 20
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), nfft))
    freqs = np.fft.rfftfreq(nfft, 1 / sr)
    idx = np.where((freqs >= f_ref * 2 ** (-span_cents / 1200)) & (freqs <= f_ref * 2 ** (span_cents / 1200)))[0]
    seg = spec[idx]
    found = []
    for i in range(1, len(seg) - 1):
        if seg[i] > seg[i - 1] and seg[i] >= seg[i + 1]:
            a, b, c = (np.log(seg[j] + 1e-30) for j in (i - 1, i, i + 1))
            found.append((float(seg[i]), float(freqs[idx[i]] + 0.5 * (a - c) / (a - 2 * b + c) * (freqs[1] - freqs[0]))))
    found.sort(reverse=True)
    top = found[:1]
    for amplitude, hz in found[1:]:
        if len(top) < n and amplitude > floor * top[0][0] and all(abs(1200 * np.log2(hz / g)) > 8 for _, g in top):
            top.append((amplitude, hz))
    return sorted(round(1200 * float(np.log2(hz / f_ref)), 2) for _, hz in top)


def log_spectrum(x):
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 20))
    freqs = np.fft.rfftfreq(1 << 20, 1 / SR)
    cents = np.arange(-2400, 4800, 0.25)
    out = np.interp(440.0 * 2 ** (cents / 1200), freqs, spec)
    return out / (np.linalg.norm(out) + 1e-30)


def spectrum_shift(reference, x):
    """Cents by which x's whole spectrum sits above the reference's."""
    a, b = log_spectrum(reference), log_spectrum(x)
    best = max(range(-800, 801), key=lambda k: float(np.dot(a[800:-800], b[800 + k:len(b) - 800 + k])))
    return [round(best * 0.25, 2)]


def plan_json(mode):
    events, updates = [], []
    for note_id, (name, key, cents, start, end) in enumerate(NOTES, start=1):
        if name == "held" and mode not in MOVES_HELD_NOTES:
            continue
        events.append({"frame": int(start * SECOND), "kind": 1, "note_id": note_id, "pitch_or_type": key, "value": 0.8, "tuning_cents": cents})
        events.append({"frame": int(end * SECOND), "kind": 2, "note_id": note_id, "pitch_or_type": key, "value": 0.0, "tuning_cents": 0.0})
        if name == "held":
            updates.append({"frame": int(HELD_CHANGE_AT * SECOND), "kind": 3, "note_id": note_id, "pitch_or_type": 2, "value": 0.5 + HELD_CHANGE_CENTS / 24000.0, "tuning_cents": 0.0})
    events.sort(key=lambda event: event["frame"])
    return json.dumps({"sample_rate": SR, "count_in_frames": 0, "duration_frames": int(DURATION * SECOND), "events": events, "pitch_updates": updates})


def mts_esp_plan_json():
    events = []
    for note_id, (name, key, cents, generators, start, end) in enumerate(MTS_ESP_NOTES, start=1):
        events.append({"frame": int(start * SECOND), "kind": 1, "note_id": note_id, "pitch_or_type": key, "value": 0.8, "tuning_cents": cents, "generators_from_re": generators})
        events.append({"frame": int(end * SECOND), "kind": 2, "note_id": note_id, "pitch_or_type": key, "value": 0.0, "tuning_cents": 0.0})
    updates = [{"frame": int(MTS_ESP_MOVES[note[0]] * SECOND), "kind": 3, "note_id": note_id, "pitch_or_type": 2, "value": 0.5 + HELD_CHANGE_CENTS / 24000.0, "tuning_cents": 0.0}
               for note_id, note in enumerate(MTS_ESP_NOTES, start=1) if note[0] in MTS_ESP_MOVES]
    updates.sort(key=lambda event: event["frame"])
    events.sort(key=lambda event: event["frame"])
    return json.dumps({"sample_rate": SR, "count_in_frames": 0, "duration_frames": int(MTS_ESP_DURATION * SECOND), "events": events, "pitch_updates": updates})


def route_check_profiles(profile_files, profile_id):
    """The profiles as one JSON array, with the named profile's tuning facts stated false and its MPE facts left out."""
    documents, withheld = [], []
    for path in profile_files:
        document = json.loads(path.read_text())
        if document["profile_id"] == profile_id:
            facts = []
            for fact in document["facts"]:
                if fact["key"] in LEFT_OUT:
                    withheld.append(f"{fact['key']} left out (shipped: {json.dumps(fact['value'])})")
                    continue
                if fact["key"] in STATED_FALSE:
                    withheld.append(f"{fact['key']} stated false (shipped: {json.dumps(fact['value'])})")
                    fact = {"domain": fact["domain"], "key": fact["key"], "value": False}
                facts.append(fact)
            document["facts"] = facts
        documents.append(document)
    return json.dumps(documents), withheld


class Renderer:
    def __init__(self, output_library, host_library, profiles):
        self.api = ctypes.CDLL(str(output_library))
        self.api.melo_output_render.restype = ctypes.c_void_p
        self.api.melo_output_render.argtypes = [ctypes.c_char_p] * 6 + [ctypes.c_void_p]
        self.api.melo_output_error.restype = ctypes.c_char_p
        self.api.melo_output_free_string.argtypes = [ctypes.c_void_p]
        self.host_library = str(host_library).encode()
        self.profiles = profiles.encode()

    def render(self, plugin, plan, destination, profiles=None):
        sound = json.dumps({"version": 1, "instrument": {"path": str(plugin), "parameters": [], "state": None}, "effects": []})
        pointer = self.api.melo_output_render(self.host_library, sound.encode(), plan.encode(), str(destination).encode(), None, profiles.encode() if profiles else self.profiles, None)
        if not pointer:
            raise RuntimeError(self.api.melo_output_error().decode())
        try:
            return json.loads(ctypes.string_at(pointer).decode())
        finally:
            self.api.melo_output_free_string(pointer)


def bundle_digest(bundle):
    digest = hashlib.sha256()
    for path in sorted(p for p in Path(bundle).rglob("*") if p.is_file() and "MacOS" in p.parts):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def close(observed, expected, tolerance):
    return len(observed) == len(expected) and all(abs(o - e) <= tolerance for o, e in zip(sorted(observed), sorted(expected)))


def verify(renderer, entry, profiles_folder, work):
    plugin = Path(entry["path"]).expanduser()
    result = {"profile_id": entry["profile_id"], "plugin_file": plugin.name}
    if not plugin.exists():
        return {**result, "status": "absent", "reason": f"{plugin.name} is not at the configured path"}
    tolerance = float(entry.get("tolerance_cents", 1.0))
    method = entry.get("method", "peak")
    # How strong the weaker of two simultaneous notes must be to count.
    pair_floor = float(entry.get("pair_floor", 0.25))
    try:
        first = renderer.render(plugin, json.dumps({"sample_rate": SR, "count_in_frames": 0, "duration_frames": SR // 10, "events": []}), work / "probe.f32")
        mode = first["output_mode"]
        target = work / f"{entry['profile_id']}.f32"
        report = renderer.render(plugin, plan_json(mode), target)
    except RuntimeError as error:
        return {**result, "status": "fail", "reason": f"the render failed: {error}"}
    audio = np.fromfile(target, dtype=np.float32).astype(np.float64)[0::2]
    if not np.all(np.isfinite(audio)):
        return {**result, "status": "fail", "reason": "the render holds non-finite samples"}
    profile_path = Path(profiles_folder) / f"{report['receiver_profile']}.json" if report.get("receiver_profile") else None
    result.update({
        "plugin_name": report["plugin_name"], "plugin_version": report["plugin_version"], "plugin_sha256": bundle_digest(plugin),
        "selected_profile": report.get("receiver_profile"),
        "profile_sha256": hashlib.sha256(profile_path.read_bytes()).hexdigest() if profile_path and profile_path.exists() else None,
        "output_mode": mode, "note_identity": report["note_identity"], "omitted_notes": report["omitted_notes"],
        "sample_rate": SR, "block_size": 256, "tolerance_cents": tolerance, "method": method, "checks": [],
    })
    exact = mode in EXACT_MODES

    def window(start, end):
        return audio[int(start * SECOND):int(end * SECOND)]

    reference = window(0.8, 1.4)
    if np.max(np.abs(reference), initial=0.0) < 1e-6:
        return {**result, "status": "fail", "reason": "the plug-in is silent as loaded: a measurement gap, not an absence"}

    def measure(start, key, notes=1):
        segment = window(start + 0.3, start + 0.9)
        if method == "spectrum_shift":
            return spectrum_shift(reference, segment) if key == 69 else []
        return peaks_near(segment, key_hz(key), n=notes, floor=pair_floor)

    def check(name, expected, observed):
        passed = close(observed, expected, tolerance)
        result["checks"].append({"name": name, "expected_cents": expected, "observed_cents": observed, "pass": passed})

    by_name = {name: (key, cents, start) for name, key, cents, start, _ in NOTES}
    for name in ("reference", "plus_50", "minus_31_2", "key_60"):
        key, cents, start = by_name[name]
        if method == "spectrum_shift" and key != 69:
            continue
        check(name, [cents if exact else 0.0], measure(start, key))
    if method == "peak":
        pair = sorted([by_name["pair_low"][1], by_name["pair_high"][1]])
        separate = exact and (mode == "LegacyMidi1Mpe" or report["note_identity"] == "NoteId")
        # A plug-in that cannot keep two notes on one key apart is sent the first of them alone.
        expected = pair if separate else [by_name["pair_low"][1] if exact else 0.0]
        check("two_notes_one_key", expected, measure(by_name["pair_low"][2], 69, notes=2))
    if mode in MOVES_HELD_NOTES:
        start = by_name["held"][2]
        segment = window(HELD_CHANGE_AT + 0.4, HELD_CHANGE_AT + 1.0)
        observed = spectrum_shift(reference, segment) if method == "spectrum_shift" else peaks_near(segment, key_hz(69))
        check("held_note_before_change", [0.0], spectrum_shift(reference, window(start + 0.2, start + 0.8)) if method == "spectrum_shift" else peaks_near(window(start + 0.2, start + 0.8), key_hz(69)))
        check("held_note_after_change", [HELD_CHANGE_CENTS], observed)
    result["status"] = "pass" if all(item["pass"] for item in result["checks"]) else "fail"
    if entry.get("expected_mode") and entry["expected_mode"] != mode:
        result["status"], result["reason"] = "fail", f"expected mode {entry['expected_mode']}, selected {mode}"
    return result


def verify_mts_esp_route(renderer, entry, profile_files, profiles_folder, work):
    """The mode MtsEspMaster through the production renderer, with a copy of the profiles that withholds the plug-in's other routes."""
    plugin = Path(entry["path"]).expanduser()
    result = {"profile_id": entry["profile_id"], "plugin_file": plugin.name}
    if not plugin.exists():
        return {**result, "status": "absent", "reason": f"{plugin.name} is not at the configured path"}
    tolerance = float(entry.get("tolerance_cents", 1.0))
    pair_floor = float(entry.get("pair_floor", 0.25))
    profiles, withheld = route_check_profiles(profile_files, entry["profile_id"])
    result.update({"route_check": ROUTE_CHECK_STATEMENT, "withheld_facts": withheld})
    try:
        first = renderer.render(plugin, json.dumps({"sample_rate": SR, "count_in_frames": 0, "duration_frames": SR // 10, "events": []}), work / "probe.f32", profiles)
        mode = first["output_mode"]
        if mode != MTS_ESP_MODE:
            return {**result, "output_mode": mode, "status": "fail", "reason": f"the renderer selected {mode}: the route check needs a profile that states the MTS-ESP facts, ODDSound's library installed, and no other MTS-ESP master registered"}
        target = work / f"{entry['profile_id']}.f32"
        report = renderer.render(plugin, mts_esp_plan_json(), target, profiles)
    except RuntimeError as error:
        return {**result, "status": "fail", "reason": f"the render failed: {error}"}
    audio = np.fromfile(target, dtype=np.float32).astype(np.float64)[0::2]
    if not np.all(np.isfinite(audio)):
        return {**result, "status": "fail", "reason": "the render holds non-finite samples"}
    profile_path = Path(profiles_folder) / f"{entry['profile_id']}.json"
    result.update({
        "plugin_name": report["plugin_name"], "plugin_version": report["plugin_version"], "plugin_sha256": bundle_digest(plugin),
        "selected_profile": report.get("receiver_profile"), "shipped_profile_sha256": hashlib.sha256(profile_path.read_bytes()).hexdigest() if profile_path.exists() else None,
        "output_mode": report["output_mode"], "note_identity": report["note_identity"], "omitted_notes": report["omitted_notes"], "refused_pitch_changes": report["refused_pitch_changes"],
        "sample_rate": SR, "tolerance_cents": tolerance, "method": "peak", "checks": [],
    })

    def window(start, end):
        return audio[int(start * SECOND):int(end * SECOND)]

    if np.max(np.abs(window(0.8, 1.4)), initial=0.0) < 1e-6:
        return {**result, "status": "fail", "reason": "the plug-in is silent as loaded: a measurement gap, not an absence"}

    def check(name, expected, observed):
        result["checks"].append({"name": name, "expected_cents": expected, "observed_cents": observed, "pass": close(observed, expected, tolerance)})

    by_name = {name: (key, cents, start) for name, key, cents, _, start, _ in MTS_ESP_NOTES}

    def sounding(name, notes=2):
        key, _, start = by_name[name]
        return peaks_near(window(start + 0.3, start + 0.9), key_hz(key), n=notes, floor=pair_floor)

    check("reference", [0.0], sounding("reference"))
    # A natural note off its key's 12-TET pitch: the first channel's table is written.
    check("natural_note", [by_name["natural"][1]], sounding("natural"))
    # A sharp and a flat that share key 68 sound two pitches at once, on two channels.
    check("sharp_and_flat_on_one_key", sorted([by_name["sharp"][1], by_name["flat"][1]]), sounding("sharp"))
    # Two sharps that need key 68 at two pitches: the first sounds, the second is left out and counted.
    check("two_sharps_need_one_key", [by_name["first_sharp"][1]], sounding("first_sharp"))
    result["checks"].append({"name": "one_note_left_out_and_counted", "expected_cents": None, "observed_cents": None, "expected_count": 1, "observed_count": report["omitted_notes"], "pass": report["omitted_notes"] == 1})
    # A held note moved by a table write.
    def moved(name):
        start, change = by_name[name][2], MTS_ESP_MOVES[name]
        before = peaks_near(window(start + 0.2, start + 0.8), key_hz(69), n=2, floor=pair_floor)
        return before, peaks_near(window(change + 0.4, change + 1.0), key_hz(69), n=2, floor=pair_floor)

    before, after = moved("held")
    check("held_note_before_change", [0.0], before)
    check("held_note_after_change", [HELD_CHANGE_CENTS], after)
    # A double flat and a natural note that share key 67, and a double sharp and a natural note that share
    # key 69: two pitches at once each time, so the fourth and the fifth channel's tables are read too.
    check("double_flat_and_natural_on_one_key", sorted([by_name["so"][1], by_name["double_flat"][1]]), sounding("so"))
    check("double_sharp_and_natural_on_one_key", sorted([by_name["la"][1], by_name["double_sharp"][1]]), sounding("la"))
    # One note sounded twice: one pitch, and one table write moves both.
    before, after = moved("unison_first")
    check("unison_before_change", [0.0], before)
    check("unison_after_change", [HELD_CHANGE_CENTS], after)
    result["checks"].append({"name": "no_held_note_change_refused", "expected_cents": None, "observed_cents": None, "expected_count": 0, "observed_count": report["refused_pitch_changes"], "pass": report["refused_pitch_changes"] == 0})
    result["status"] = "pass" if all(item["pass"] for item in result["checks"]) else "fail"
    return result


ROUTE_CHECK_STATEMENT = (
    "ROUTE CHECK, NOT A SHIPPED SELECTION. No shipped profile selects MtsEspMaster. This run handed the renderer a copy of the "
    "profiles in which this plug-in's tuning facts are stated false and its MPE facts are left out, so that MtsEspMaster is selected."
)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("host-library", "output-library", "profiles", "plugins", "out"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--mts-esp-route-check", action="store_true")
    args = parser.parse_args()
    profile_files = sorted(p for p in Path(args.profiles).glob("*.json") if p.name != "schema.json")
    profiles = "[" + ",".join(p.read_text() for p in profile_files) + "]"
    renderer = Renderer(args.output_library, args.host_library, profiles)
    results = []
    if args.mts_esp_route_check:
        print(ROUTE_CHECK_STATEMENT)
    with tempfile.TemporaryDirectory(prefix="melo-e2e-") as folder:
        for entry in json.loads(Path(args.plugins).read_text()):
            runs = []
            for _ in range(max(1, args.runs)):
                if args.mts_esp_route_check:
                    runs.append(verify_mts_esp_route(renderer, entry, profile_files, args.profiles, Path(folder)))
                else:
                    runs.append(verify(renderer, entry, args.profiles, Path(folder)))
            # The stored result is the first run that did not pass, or the last run.
            outcome = next((run for run in runs if run["status"] != "pass"), runs[-1])
            if args.runs > 1:
                outcome = {**outcome, "runs": len(runs), "runs_passed": sum(run["status"] == "pass" for run in runs),
                           "observed_by_run": [{item["name"]: item["observed_cents"] if item.get("observed_cents") is not None else item.get("observed_count") for item in run.get("checks", [])} for run in runs]}
            results.append(outcome)
            print(f"{outcome['status'].upper():6s} {outcome['profile_id']:30s} {outcome.get('output_mode', ''):22s} {outcome.get('reason', '')}" + (f" ({outcome['runs_passed']} of {outcome['runs']} runs)" if args.runs > 1 else ""))
            for line in outcome.get("withheld_facts", []):
                print(f"       withheld: {line}")
            for item in outcome.get("checks", []):
                expected = item["expected_cents"] if item["expected_cents"] is not None else item.get("expected_count")
                observed = item["observed_cents"] if item["observed_cents"] is not None else item.get("observed_count")
                print(f"       {'ok ' if item['pass'] else 'BAD'} {item['name']:30s} expected {expected}  observed {observed}")
    document = {"verifier": "sdk/conformance/realtime-export/probe/run_e2e.py", "results": results}
    if args.mts_esp_route_check:
        document = {"verifier": document["verifier"], "route_check": ROUTE_CHECK_STATEMENT, "results": results}
    Path(args.out).write_text(json.dumps(document, indent=1) + "\n")
    failed = [r["profile_id"] for r in results if r["status"] == "fail"]
    absent = [r["profile_id"] for r in results if r["status"] == "absent"]
    print(f"passed {sum(r['status'] == 'pass' for r in results)}, failed {len(failed)}, absent {len(absent)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
