#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 MeloPresto LLC
# SPDX-License-Identifier: Apache-2.0
"""Hosted headless VST3 plug-in conformance driver.

Drives unmodified third-party VST3 synthesizer plug-ins offline through
`sdk/conformance/realtime-export/probe/vst3_pitch_probe`, reusing the
Hann-windowed spectral partial pitch estimator, note-lifecycle checks,
tolerances, and production MIDI 1.0 / MPE encoders from
`run_hosted_clap_conformance.py` and `run_hosted_synth_conformance.py`.

Supported routes per plug-in:
  - `vst3_channel_pitch_bend`: verifies whole-plug-in MIDI 1.0 channel pitch
    bend via MeloPresto's production `melo_midi::BasicMidi1Encoder`
    (`BasicMidi1Policy::MonophonicResidualBend`) rendered through
    `vst3_pitch_probe ... bytes` (with optional `--state <preset>`). Supports
    optional production `select_hosted_plugin` (`HostedPluginReport::vst3`)
    verification, reachable shift checks, bend-range verification (including
    exact preset macro-scaled spans such as JS80P's `js80p-melo-mpe.js80p`
    0.99x vibrato-headroom mapping), and explicit verification that shifts
    beyond the receiver's pitch-bend range (such as +600 cents on RipplerX's
    2-semitone range) are refused by `BasicMidi1Encoder` with `NoteOutOfRange`
    rather than silently mis-tuned.
  - `vst3_midi_port_bytes_mpe`: invokes MeloPresto's production Rust
    `melo-realtime-session` example `midi_port_bytes` for untuned A4 (440 Hz)
    and +50-cent A4, converts the exact emitted MIDI 1.0 packets into the
    probe's `bytes` text format (preserving `after_note_on` one-sample offset),
    renders each through a fresh `vst3_pitch_probe ... bytes` invocation (with
    optional `--state <preset>`), and verifies untuned pitch, +50-cent shift,
    and release-tail lifecycle.
  - `vst3_native_tuning_probe`: runs `vst3_pitch_probe` in built-in `vst3` mode
    (`t0..t9`) to measure VST3 note-on tuning (`t1`), VST3 tuning note
    expression (`t3`), and MIDI pitch-bend mapping (`t8`, `t9`) — commonly paired
    with `"required": false` to record profile-matching capability telemetry
    (or default-patch behavior before loading a preset).
  - `vst3_mpe_probe`: runs `vst3_pitch_probe` in built-in `mpe` mode (`m0..m3`,
    two simultaneous notes on channels 1 and 2 bent +50 and -31.2 cents) to
    measure whether independent two-voice MPE is active after MPE Configuration
    Message setup (commonly paired with `"required": false` and
    `"expected_followed": false` for plug-ins that do not support MPE or ignore
    MPE Configuration Messages headless).

Python 3 standard library only; cross-platform (Linux, Windows, macOS).
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import run_hosted_clap_conformance as clap  # noqa: E402
import run_hosted_synth_conformance as hosted  # noqa: E402


PROBE_SAMPLE_RATE_HZ = clap.PROBE_SAMPLE_RATE_HZ
TARGET_SHIFT_CENTS = clap.TARGET_SHIFT_CENTS  # +50.0 cents
SHIFT_TOLERANCE_CENTS = clap.SHIFT_TOLERANCE_CENTS  # +/- 5.0 cents
UNTUNED_A4_TOLERANCE_CENTS = clap.UNTUNED_A4_TOLERANCE_CENTS  # +/- 10.0 cents
REFERENCE_A4_HZ = clap.REFERENCE_A4_HZ  # 440.0 Hz
PITCH_MEASUREMENT_METHOD = clap.PITCH_MEASUREMENT_METHOD
SPECTRAL_SEARCH_SPAN_CENTS = clap.SPECTRAL_SEARCH_SPAN_CENTS

DEFAULT_VST3_SDK_VERSION = "v3.8.1_build_84"
DEFAULT_VST3_SDK_COMMIT = "3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96"

# Throwaway Rust helper linking MeloPresto's zero-dependency melo-midi and
# melo-realtime-export crates to verify unreachable residual bend rejection
# (`BasicMidi1Encoder::note_on` returning `MidiError::NoteOutOfRange` when a
# requested shift on a fixed key exceeds `channel_pitch_bend_range_semitones`).
UNREACHABLE_BEND_HELPER_MAIN_RS = """\
// SPDX-FileCopyrightText: 2026 MeloPresto LLC
// SPDX-License-Identifier: Apache-2.0

use std::io::{self, BufRead};

use melo_midi::{BasicMidi1Encoder, BasicMidi1Policy, MidiError};
use melo_realtime_export::{LatticePoint, SoundingPitch, VoiceId};

fn main() {
    let stdin = io::stdin();
    for (idx, line) in stdin.lock().lines().enumerate() {
        let line = match line {
            Ok(text) => text,
            Err(err) => {
                eprintln!("line {}: stdin error: {err}", idx + 1);
                std::process::exit(2);
            }
        };
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let parts: Vec<&str> = trimmed.split_whitespace().collect();
        if parts.len() != 3 {
            eprintln!("line {}: expected 'pitch_bend_range_semitones frequency_hz strength'", idx + 1);
            std::process::exit(2);
        }
        let pitch_bend_range: u8 = parts[0].parse().unwrap_or_else(|e| {
            eprintln!("line {}: invalid range: {e}", idx + 1);
            std::process::exit(2);
        });
        let hz: f64 = parts[1].parse().unwrap_or_else(|e| {
            eprintln!("line {}: invalid hz: {e}", idx + 1);
            std::process::exit(2);
        });
        let strength: f32 = parts[2].parse().unwrap_or_else(|e| {
            eprintln!("line {}: invalid strength: {e}", idx + 1);
            std::process::exit(2);
        });
        let pitch = SoundingPitch::from_frequency_hz(hz).unwrap_or_else(|e| {
            eprintln!("line {}: invalid SoundingPitch: {e}", idx + 1);
            std::process::exit(1);
        });
        let mut encoder = BasicMidi1Encoder::<4>::new(
            BasicMidi1Policy::MonophonicResidualBend { pitch_bend_range },
        )
        .unwrap_or_else(|e| {
            eprintln!("line {}: BasicMidi1Encoder::new failed: {e}", idx + 1);
            std::process::exit(1);
        });
        let voice = VoiceId::new(1).expect("nonzero voice");
        match encoder.note_on(
            voice,
            LatticePoint::new(0, 1),
            LatticePoint::new(0, 0),
            pitch,
            strength,
        ) {
            Ok(_) => println!("encoded"),
            Err(MidiError::NoteOutOfRange) => println!("NoteOutOfRange"),
            Err(other) => println!("{other:?}"),
        }
    }
}
"""


def resolve_vst3_binary_for_hash(plugin_path: Path) -> Path | None:
    """Return the loadable binary file for a single-file .vst3 or .vst3 bundle."""
    if plugin_path.is_file():
        return plugin_path
    if plugin_path.is_dir():
        stem = plugin_path.name
        if stem.endswith(".vst3"):
            stem = stem[:-5]
        for subdir_parts in (
            ("Contents", "x86_64-linux"),
            ("Contents", "aarch64-linux"),
            ("Contents", "x86_64-win"),
            ("Contents", "x86-win"),
            ("Contents", "MacOS"),
        ):
            bin_dir = plugin_path.joinpath(*subdir_parts)
            if bin_dir.is_dir():
                for candidate_name in (f"{stem}.so", f"{stem}.vst3", stem, plugin_path.name):
                    candidate = bin_dir / candidate_name
                    if candidate.is_file():
                        return candidate
                files = sorted(p for p in bin_dir.iterdir() if p.is_file())
                if files:
                    return files[0]
        contents_dir = plugin_path / "Contents"
        if contents_dir.is_dir():
            files = sorted(p for p in contents_dir.rglob("*") if p.is_file())
            if files:
                return files[0]
    return None


def inspect_vst3_profile(repo_root: Path, profile_id: str) -> dict[str, Any]:
    """Inspect a shipped receiver profile under sdk/realtime-export/profiles/."""
    profile_path = repo_root / "sdk" / "realtime-export" / "profiles" / f"{profile_id}.json"
    if not profile_path.is_file():
        return {
            "profile_file": f"sdk/realtime-export/profiles/{profile_id}.json",
            "profile_id": profile_id,
            "exists": False,
            "passed": False,
            "error": f"Profile file not found: {profile_path}",
        }
    raw = json.loads(profile_path.read_text(encoding="utf-8"))
    facts = {
        f"{f.get('domain')}.{f.get('key')}": f.get("value")
        for f in raw.get("facts", [])
        if "domain" in f and "key" in f
    }
    return {
        "profile_file": f"sdk/realtime-export/profiles/{profile_id}.json",
        "profile_sha256": hosted.sha256_file(profile_path),
        "profile_id": raw.get("profile_id"),
        "display_name": raw.get("display_name"),
        "exists": True,
        "facts": {
            "vst3_note_events": facts.get("protocols.vst3_note_events"),
            "vst3_note_on_tuning": facts.get("microtuning.vst3_note_on_tuning"),
            "vst3_tuning_expression": facts.get("microtuning.vst3_tuning_expression"),
            "midi1": facts.get("protocols.midi1"),
            "midi1_pitch_bend_bits": facts.get("resolution.midi1_pitch_bend_bits"),
            "mpe": facts.get("microtuning.mpe"),
            "mpe_enable": facts.get("microtuning.mpe_enable"),
            "mpe_pitch_bend_range_semitones": facts.get("microtuning.mpe_pitch_bend_range_semitones"),
            "mpe_pitch_bend_follows_note_on": facts.get("ordering.mpe_pitch_bend_follows_note_on"),
            "channel_pitch_bend_range_semitones": facts.get("microtuning.channel_pitch_bend_range_semitones"),
        },
        "passed": raw.get("profile_id") == profile_id,
    }


def resolve_state_file(repo_root: Path, raw_path: str | None) -> Path | None:
    """Resolve an optional preset/state file path relative to repo_root when relative."""
    if not raw_path:
        return None
    p = Path(raw_path)
    if not p.is_absolute():
        p = (repo_root / p).resolve()
    if not p.is_file():
        raise RuntimeError(f"Configured VST3 state/preset file not found: {p}")
    return p


def invoke_vst3_probe(
    probe_exe: str,
    plugin_path: Path,
    render_dir: Path,
    class_index: int,
    mode_args: list[str],
    log_path: Path,
    state_file: Path | None = None,
) -> dict[str, Any]:
    """Execute vst3_pitch_probe and return its parsed probe.json."""
    render_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        probe_exe,
        str(plugin_path),
        str(render_dir),
        str(class_index),
    ]
    if state_file is not None:
        cmd.extend(["--state", str(state_file)])
    cmd.extend(mode_args)
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    hosted.write_command_log(log_path, cmd, None, proc.returncode, proc.stdout, proc.stderr)
    if proc.returncode != 0:
        raise RuntimeError(
            f"vst3_pitch_probe failed (exit {proc.returncode}) for {plugin_path.name} "
            f"mode={mode_args}: {proc.stderr.strip()}"
        )
    probe_json_path = render_dir / "probe.json"
    if not probe_json_path.is_file():
        raise RuntimeError(f"vst3_pitch_probe did not write {probe_json_path}")
    return json.loads(probe_json_path.read_text(encoding="utf-8"))


def run_hosted_vst3_selection_request(
    repo_root: Path,
    plugin_name: str,
    plugin_version: str,
    lists_tuning_expression: bool,
    maps_midi_pitch_bend: bool,
    log_path: Path,
    cargo_env: dict[str, str],
) -> dict[str, Any]:
    """Invoke MeloPresto's production hosted_vst3_selection example via cargo run."""
    profiles_dir = (repo_root / "sdk" / "realtime-export" / "profiles").resolve()
    request = {
        "profiles": str(profiles_dir),
        "plugin": {
            "name": plugin_name,
            "version": plugin_version,
            "lists_tuning_expression": lists_tuning_expression,
            "maps_midi_pitch_bend": maps_midi_pitch_bend,
        },
    }
    request_json = json.dumps(request)
    melo_dir = repo_root / "Libraries" / "melo"
    cargo_exe = hosted.resolve_executable("cargo")
    if not cargo_exe:
        raise RuntimeError("cargo executable not found on PATH")
    cmd = [cargo_exe, "run", "-q", "-p", "melo-realtime-session", "--example", "hosted_vst3_selection"]
    proc = subprocess.run(
        cmd,
        cwd=str(melo_dir),
        input=request_json,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=cargo_env,
        check=False,
    )
    hosted.write_command_log(
        log_path,
        cmd,
        melo_dir,
        proc.returncode,
        proc.stdout,
        proc.stderr,
        stdin_text=request_json,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"hosted_vst3_selection failed (exit {proc.returncode}): {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def check_unreachable_bends_production(
    repo_root: Path,
    pitch_bend_range_semitones: int,
    frequencies_hz: list[float],
    strength: float,
    logs_dir: Path,
    cargo_env: dict[str, str],
) -> list[str]:
    """Build and run a zero-dep helper checking BasicMidi1Encoder out-of-range refusal."""
    if not frequencies_hz:
        return []
    cargo_exe = hosted.resolve_executable("cargo")
    if not cargo_exe:
        raise RuntimeError("cargo executable not found on PATH")

    melo_midi_path = hosted.cargo_toml_path(repo_root / "Libraries" / "melo" / "crates" / "melo-midi")
    melo_export_path = hosted.cargo_toml_path(repo_root / "Libraries" / "melo" / "crates" / "melo-realtime-export")

    tmp_dir = Path(tempfile.mkdtemp(prefix="melo-unreachable-bend-helper-"))
    try:
        helper_dir = tmp_dir / "helper"
        src_dir = helper_dir / "src"
        src_dir.mkdir(parents=True, exist_ok=True)
        target_dir = tmp_dir / "target"

        cargo_toml = (
            "# SPDX-FileCopyrightText: 2026 MeloPresto LLC\n"
            "# SPDX-License-Identifier: Apache-2.0\n\n"
            "[package]\n"
            'name = "melo-unreachable-bend-helper"\n'
            'version = "0.1.0"\n'
            'edition = "2021"\n\n'
            "[workspace]\n\n"
            "[dependencies]\n"
            f"melo-midi = {{ path = {json.dumps(melo_midi_path)} }}\n"
            f"melo-realtime-export = {{ path = {json.dumps(melo_export_path)} }}\n"
        )
        (helper_dir / "Cargo.toml").write_text(cargo_toml, encoding="utf-8")
        (src_dir / "main.rs").write_text(UNREACHABLE_BEND_HELPER_MAIN_RS, encoding="utf-8")

        helper_env = dict(cargo_env)
        helper_env["CARGO_TARGET_DIR"] = str(target_dir)
        helper_env.pop("CARGO_BUILD_TARGET", None)

        build_cmd = [cargo_exe, "build", "-q", "--manifest-path", str(helper_dir / "Cargo.toml")]
        build_proc = subprocess.run(
            build_cmd,
            cwd=str(helper_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=helper_env,
            check=False,
        )
        hosted.write_command_log(
            logs_dir / "unreachable_bend_helper_build.log",
            build_cmd,
            helper_dir,
            build_proc.returncode,
            build_proc.stdout,
            build_proc.stderr,
        )
        if build_proc.returncode != 0:
            raise RuntimeError(
                f"Unreachable-bend helper build failed (exit {build_proc.returncode}): "
                f"{build_proc.stderr.strip()}"
            )

        exe_suffix = ".exe" if os.name == "nt" else ""
        exe_name = f"melo-unreachable-bend-helper{exe_suffix}"
        exe_path = target_dir / "debug" / exe_name
        if not exe_path.is_file():
            matches = [p for p in target_dir.rglob(exe_name) if p.is_file()]
            if matches:
                exe_path = matches[0]
            else:
                raise RuntimeError(f"Expected unreachable-bend helper binary not found under {target_dir}")

        stdin_text = "\n".join(
            f"{pitch_bend_range_semitones} {hz:.12f} {strength:.6f}"
            for hz in frequencies_hz
        ) + "\n"
        run_cmd = [str(exe_path)]
        run_proc = subprocess.run(
            run_cmd,
            cwd=str(helper_dir),
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        hosted.write_command_log(
            logs_dir / "unreachable_bend_helper_run.log",
            run_cmd,
            helper_dir,
            run_proc.returncode,
            run_proc.stdout,
            run_proc.stderr,
            stdin_text=stdin_text,
        )
        if run_proc.returncode != 0:
            raise RuntimeError(
                f"Unreachable-bend helper failed (exit {run_proc.returncode}): "
                f"{run_proc.stderr.strip()}"
            )

        output_lines = [ln.strip() for ln in run_proc.stdout.splitlines() if ln.strip()]
        if len(output_lines) != len(frequencies_hz):
            raise RuntimeError(
                f"Unreachable-bend helper returned {len(output_lines)} lines for {len(frequencies_hz)} frequencies"
            )
        return output_lines
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_vst3_channel_pitch_bend_route(
    repo_root: Path,
    probe_exe: str,
    plugin_path: Path,
    class_index: int,
    route_spec: dict[str, Any],
    profile_check: dict[str, Any] | None,
    plugin_out_dir: Path,
    cargo_env: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify whole-plug-in MIDI 1.0 channel pitch bend via BasicMidi1Encoder."""
    logs_dir = plugin_out_dir / "logs"
    bytes_dir = plugin_out_dir / "bytes"
    bytes_dir.mkdir(parents=True, exist_ok=True)

    state_file = resolve_state_file(repo_root, route_spec.get("state_file"))

    profile_range = (
        profile_check.get("facts", {}).get("channel_pitch_bend_range_semitones")
        if profile_check
        else None
    )
    expected_range = int(
        route_spec.get("expected_pitch_bend_range_semitones")
        or profile_range
        or 2
    )
    expected_effective_range = float(
        route_spec.get("expected_effective_bend_range_semitones", expected_range)
    )
    bend_range_tolerance = float(route_spec.get("bend_range_tolerance_semitones", 0.10))
    profile_range_ok = profile_range is None or int(profile_range) == expected_range

    # Optional production hosted VST3 route-selection check.
    hosted_selection_check: dict[str, Any] | None = None
    hosted_selection_ok = True
    if route_spec.get("plugin_name"):
        sel_name = str(route_spec["plugin_name"])
        sel_version = str(route_spec.get("plugin_version") or "1.0")
        lists_expr = bool(route_spec.get("lists_tuning_expression", False))
        maps_pb = bool(route_spec.get("maps_midi_pitch_bend", True))
        expected_profile = route_spec.get("expected_profile")
        expected_mode = route_spec.get("expected_mode", "LegacyMidi1Basic")
        expected_transport = route_spec.get("expected_note_transport", "NoteEvents")
        sel_resp = run_hosted_vst3_selection_request(
            repo_root,
            sel_name,
            sel_version,
            lists_expr,
            maps_pb,
            logs_dir / "hosted_vst3_selection.log",
            cargo_env,
        )
        sel_profile = sel_resp.get("profile")
        sel_mode = sel_resp.get("mode")
        sel_transport = sel_resp.get("note_transport")
        hosted_selection_ok = bool(
            sel_mode == expected_mode
            and (expected_profile is None or sel_profile == expected_profile)
            and sel_transport == expected_transport
        )
        hosted_selection_check = {
            "plugin_request": {
                "name": sel_name,
                "version": sel_version,
                "lists_tuning_expression": lists_expr,
                "maps_midi_pitch_bend": maps_pb,
            },
            "selected_profile": sel_profile,
            "selected_mode": sel_mode,
            "selected_note_transport": sel_transport,
            "reason": sel_resp.get("reason"),
            "expected_profile": expected_profile,
            "expected_mode": expected_mode,
            "expected_note_transport": expected_transport,
            "passed": hosted_selection_ok,
        }

    # Optional unreachable residual-bend check via production BasicMidi1Encoder.
    unreachable_specs: list[dict[str, Any]] = list(route_spec.get("unreachable_shifts") or [])
    unreachable_hz = [clap._shift_cents_to_a4_hz(float(u["shift_cents"])) for u in unreachable_specs]
    unreachable_outcomes = check_unreachable_bends_production(
        repo_root=repo_root,
        pitch_bend_range_semitones=expected_range,
        frequencies_hz=unreachable_hz,
        strength=0.9,
        logs_dir=logs_dir,
        cargo_env=cargo_env,
    )
    unreachable_results: dict[str, Any] = {}
    unreachable_checks_ok = True
    for unreach, encoder_outcome in zip(unreachable_specs, unreachable_outcomes):
        uname = str(unreach["name"])
        shift_c = float(unreach["shift_cents"])
        refused_ok = encoder_outcome == "NoteOutOfRange"
        if not refused_ok:
            unreachable_checks_ok = False
        unreachable_results[uname] = {
            "requested_shift_cents": shift_c,
            "fixed_midi_key": 69,
            "pitch_bend_range_semitones": expected_range,
            "max_reachable_shift_cents": float(expected_range * 100),
            "basic_midi1_encoder_result": encoder_outcome,
            "refused_out_of_range": refused_ok,
            "note": (
                f"Requested {shift_c:+.1f} cents on fixed MIDI key 69 exceeds this "
                f"plug-in's +/-{expected_range}-semitone (+/-{expected_range * 100} cents) "
                f"channel pitch-bend ceiling; production BasicMidi1Encoder refuses the "
                f"unreachable residual bend with NoteOutOfRange (production selects a "
                f"different projected MIDI key when playing notes more than "
                f"{expected_range} semitones away)."
            ),
            "passed": refused_ok,
        }

    # Assemble all reachable shift cases to encode in a single BasicMidi1Encoder run.
    full_scale_cents = float(expected_range * 100)
    half_scale_cents = full_scale_cents * 0.5
    default_extra_specs: list[dict[str, Any]] = [
        {"name": "minus_50c", "shift_cents": -50.0, "verify_bend_range": False},
        {"name": f"plus_{int(half_scale_cents)}c", "shift_cents": half_scale_cents, "verify_bend_range": True},
        {
            "name": f"full_scale_minus_{int(full_scale_cents)}c",
            "shift_cents": -full_scale_cents,
            "verify_bend_range": True,
        },
        {
            "name": f"full_scale_plus_{int(full_scale_cents)}c",
            "shift_cents": full_scale_cents,
            "verify_bend_range": True,
        },
    ]
    extra_specs = route_spec.get("extra_shifts") or default_extra_specs

    all_cases: list[dict[str, Any]] = [
        {"name": "untuned_0c", "shift_cents": 0.0, "verify_bend_range": False},
        {"name": "plus_50c", "shift_cents": TARGET_SHIFT_CENTS, "verify_bend_range": False},
        *extra_specs,
    ]
    frequencies_hz = [clap._shift_cents_to_a4_hz(float(c["shift_cents"])) for c in all_cases]
    encoded_list = clap.encode_basic_midi1_bend_production(
        repo_root=repo_root,
        pitch_bend_range_semitones=expected_range,
        frequencies_hz=frequencies_hz,
        strength=0.9,
        logs_dir=logs_dir,
        cargo_env=cargo_env,
    )

    schedules: dict[str, dict[str, Any]] = {}
    monos: dict[str, list[float]] = {}
    probes: dict[str, dict[str, Any]] = {}
    artifacts_bytes: dict[str, str] = {}
    artifacts_renders: dict[str, str] = {}
    artifacts_logs: list[str] = [
        "logs/basic_bend_helper_build.log",
        "logs/basic_bend_helper_encode.log",
    ]
    if hosted_selection_check is not None:
        artifacts_logs.append("logs/hosted_vst3_selection.log")
    if unreachable_specs:
        artifacts_logs.extend([
            "logs/unreachable_bend_helper_build.log",
            "logs/unreachable_bend_helper_run.log",
        ])

    for case, encoded in zip(all_cases, encoded_list):
        cname = str(case["name"])
        bytes_path = bytes_dir / f"channel_bend_{cname}.bytes"
        sched = clap.schedule_basic_midi1_bend_to_bytes_file(
            encoded=encoded,
            bytes_path=bytes_path,
            pitch_bend_range_semitones=expected_range,
            label=cname,
        )
        render_dir = plugin_out_dir / "renders" / f"channel_pitch_bend_{cname}"
        log_rel = f"logs/probe_channel_bend_{cname}.log"
        pdata = invoke_vst3_probe(
            probe_exe,
            plugin_path,
            render_dir,
            class_index,
            ["bytes", str(bytes_path)],
            plugin_out_dir / log_rel,
            state_file=state_file,
        )
        tests = pdata.get("tests", [])
        if not tests or not tests[0].get("ok"):
            raise RuntimeError(f"VST3 probe bytes render ({cname}) failed in probe.json")
        schedules[cname] = sched
        probes[cname] = pdata
        monos[cname] = clap.load_f32_mono(render_dir / "b0_recorded_bytes.f32")
        artifacts_bytes[cname] = f"bytes/channel_bend_{cname}.bytes"
        artifacts_renders[cname] = f"renders/channel_pitch_bend_{cname}/b0_recorded_bytes.f32"
        artifacts_logs.append(log_rel)

    sr = int(probes["untuned_0c"].get("sample_rate", PROBE_SAMPLE_RATE_HZ))
    u_on, u_off = schedules["untuned_0c"]["note_on_s"], schedules["untuned_0c"]["note_off_s"]
    t_on, t_off = schedules["plus_50c"]["note_on_s"], schedules["plus_50c"]["note_off_s"]

    # Primary check: untuned A4 (+/-10c) and +50c shift (+/-5c) + note lifecycle.
    primary_result = clap.evaluate_pitch_pair(
        untuned_mono=monos["untuned_0c"],
        tuned_mono=monos["plus_50c"],
        sample_rate=sr,
        untuned_pitch_window=(round(u_on + 0.25, 3), round(u_on + 0.85, 3)),
        tuned_pitch_window=(round(t_on + 0.25, 3), round(t_on + 0.85, 3)),
        untuned_tail_window=(round(u_off + 1.20, 3), round(u_off + 1.90, 3)),
        tuned_tail_window=(round(t_off + 1.20, 3), round(t_off + 1.90, 3)),
        requested_shift_cents=TARGET_SHIFT_CENTS,
    )

    untuned_est = primary_result["untuned_estimation"]
    extra_results: dict[str, Any] = {}
    range_measurements: dict[str, float] = {}
    bend_range_checks_ok: list[bool] = []

    for case in extra_specs:
        cname = str(case["name"])
        requested_c = float(case["shift_cents"])
        expected_c = float(case.get("expected_shift_cents", requested_c))
        verify_range = bool(case.get("verify_bend_range", False))
        sched = schedules[cname]
        c_on, c_off = sched["note_on_s"], sched["note_off_s"]
        ev = clap.evaluate_shifted_partial(
            untuned_est=untuned_est,
            tuned_mono=monos[cname],
            sample_rate=sr,
            pitch_window=(round(c_on + 0.25, 3), round(c_on + 0.85, 3)),
            tail_window=(round(c_off + 1.20, 3), round(c_off + 1.90, 3)),
            requested_shift_cents=expected_c,
            pitch_bend_wire_offset=sched.get("pitch_bend_wire_offset") if verify_range else None,
            expected_bend_range_semitones=None,
        )
        # Re-evaluate bend-range tolerance against expected_effective_range
        # (supports both exact integer ranges like 2.0 st and preset-scaled
        # spans like JS80P's 11.88 st without loosening the +/-5c pitch check).
        if verify_range:
            implied = ev.get("implied_bend_range_semitones")
            range_ok = (
                implied is not None
                and abs(float(implied) - expected_effective_range) <= bend_range_tolerance
            )
            ev["expected_effective_bend_range_semitones"] = expected_effective_range
            ev["bend_range_within_tolerance"] = range_ok
            ev["passed"] = bool(ev.get("passed") and range_ok)
            if implied is not None:
                range_measurements[cname] = float(implied)
            bend_range_checks_ok.append(bool(ev["passed"] and range_ok))

        if abs(expected_c - requested_c) > 1e-6:
            measured_c = ev.get("measured_shift_cents")
            ev["nominal_requested_shift_cents"] = requested_c
            ev["expected_preset_scaled_shift_cents"] = expected_c
            ev["error_vs_nominal_requested_cents"] = (
                round(float(measured_c) - requested_c, 3) + 0.0
                if measured_c is not None
                else None
            )
            if case.get("preset_scale_note"):
                ev["preset_scale_note"] = str(case["preset_scale_note"])

        ev["schedule"] = sched
        extra_results[cname] = ev

    bend_range_passed = bool(
        profile_range_ok
        and bend_range_checks_ok
        and all(bend_range_checks_ok)
    )
    all_extras_passed = all(bool(r.get("passed")) for r in extra_results.values())
    overall_route_passed = bool(
        profile_range_ok
        and hosted_selection_ok
        and unreachable_checks_ok
        and primary_result["passed"]
        and all_extras_passed
        and bend_range_passed
    )

    mean_measured_range = (
        round(sum(range_measurements.values()) / len(range_measurements), 4)
        if range_measurements
        else None
    )

    route_report: dict[str, Any] = {
        "route": "vst3_channel_pitch_bend",
        "input_driver": "melo_midi::BasicMidi1Encoder (MonophonicResidualBend) -> vst3_pitch_probe (mode: bytes)",
        "channel_pitch_bend_range_semitones": expected_range,
        "expected_effective_bend_range_semitones": expected_effective_range,
        "profile_pitch_bend_range_semitones": profile_range,
        "profile_range_ok": profile_range_ok,
        "state_file": str(route_spec.get("state_file")) if route_spec.get("state_file") else None,
        "state_file_sha256": hosted.sha256_file(state_file) if state_file is not None else None,
        "hosted_selection_check": hosted_selection_check,
        "sample_rate_hz": sr,
        "untuned_schedule": schedules["untuned_0c"],
        "tuned_schedule": schedules["plus_50c"],
        **primary_result,
        "extra_shifts": extra_results,
        "unreachable_shifts": unreachable_results,
        "bend_range_verification": {
            "declared_semitones": expected_range,
            "expected_effective_semitones": expected_effective_range,
            "tolerance_semitones": bend_range_tolerance,
            "measured_by_case_semitones": range_measurements,
            "mean_measured_semitones": mean_measured_range,
            "passed": bend_range_passed,
        },
        "artifacts": {
            "bytes": artifacts_bytes,
            "renders": artifacts_renders,
            "logs": artifacts_logs,
        },
    }
    route_report["passed"] = overall_route_passed
    return route_report, probes["plus_50c"]


def run_vst3_midi_port_bytes_mpe_route(
    repo_root: Path,
    probe_exe: str,
    plugin_path: Path,
    class_index: int,
    route_spec: dict[str, Any],
    plugin_out_dir: Path,
    cargo_env: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Drive a VST3 plug-in with MeloPresto's production midi_port_bytes MPE output."""
    logs_dir = plugin_out_dir / "logs"
    bytes_dir = plugin_out_dir / "bytes"
    bytes_dir.mkdir(parents=True, exist_ok=True)

    state_file = resolve_state_file(repo_root, route_spec.get("state_file"))

    port_name = str(route_spec.get("port_name") or plugin_path.stem)
    port_version = str(route_spec.get("port_version") or "1.0")
    port_route = str(route_spec.get("port_route") or "midi-port")
    receiver = route_spec.get("receiver")
    expected_mode = route_spec.get("expected_mode", "LegacyMidi1Mpe")
    expected_profile = route_spec.get("expected_profile")

    target_tuned_hz = REFERENCE_A4_HZ * (2.0 ** (TARGET_SHIFT_CENTS / 1200.0))

    untuned_events = [
        {"op": "setup"},
        {"op": "note_start", "voice": 1, "frequency_hz": REFERENCE_A4_HZ, "strength": 0.9},
        {"op": "note_end", "voice": 1},
        {"op": "reset"},
    ]
    tuned_events = [
        {"op": "setup"},
        {"op": "note_start", "voice": 1, "frequency_hz": target_tuned_hz, "strength": 0.9},
        {"op": "note_end", "voice": 1},
        {"op": "reset"},
    ]

    untuned_resp = clap.run_midi_port_bytes_request(
        repo_root,
        port_name,
        port_version,
        port_route,
        receiver,
        untuned_events,
        logs_dir / "midi_port_bytes_untuned.log",
        cargo_env,
    )
    tuned_resp = clap.run_midi_port_bytes_request(
        repo_root,
        port_name,
        port_version,
        port_route,
        receiver,
        tuned_events,
        logs_dir / "midi_port_bytes_tuned.log",
        cargo_env,
    )

    def route_selection_ok(resp: dict[str, Any]) -> bool:
        mode_ok = resp.get("mode") == expected_mode
        prof_ok = expected_profile is None or resp.get("profile") == expected_profile
        no_refusals = all(ev.get("refused") is None for ev in resp.get("events", []))
        return bool(mode_ok and prof_ok and no_refusals)

    selection_ok = route_selection_ok(untuned_resp) and route_selection_ok(tuned_resp)

    untuned_bytes_path = bytes_dir / "mpe_untuned_a4.bytes"
    tuned_bytes_path = bytes_dir / "mpe_tuned_plus50c.bytes"
    untuned_sched = clap.schedule_production_midi_to_bytes_file(untuned_resp, untuned_bytes_path)
    tuned_sched = clap.schedule_production_midi_to_bytes_file(tuned_resp, tuned_bytes_path)

    untuned_render_dir = plugin_out_dir / "renders" / "vst3_midi_port_bytes_mpe_untuned"
    tuned_render_dir = plugin_out_dir / "renders" / "vst3_midi_port_bytes_mpe_tuned"

    untuned_probe = invoke_vst3_probe(
        probe_exe,
        plugin_path,
        untuned_render_dir,
        class_index,
        ["bytes", str(untuned_bytes_path)],
        logs_dir / "probe_mpe_untuned.log",
        state_file=state_file,
    )
    tuned_probe = invoke_vst3_probe(
        probe_exe,
        plugin_path,
        tuned_render_dir,
        class_index,
        ["bytes", str(tuned_bytes_path)],
        logs_dir / "probe_mpe_tuned.log",
        state_file=state_file,
    )

    sr = int(untuned_probe.get("sample_rate", PROBE_SAMPLE_RATE_HZ))
    for label, pdata in (("untuned", untuned_probe), ("tuned", tuned_probe)):
        tests = pdata.get("tests", [])
        if not tests or not tests[0].get("ok"):
            raise RuntimeError(f"VST3 probe bytes render ({label}) failed in probe.json")

    untuned_mono = clap.load_f32_mono(untuned_render_dir / "b0_recorded_bytes.f32")
    tuned_mono = clap.load_f32_mono(tuned_render_dir / "b0_recorded_bytes.f32")

    u_on, u_off = untuned_sched["note_on_s"], untuned_sched["note_off_s"]
    t_on, t_off = tuned_sched["note_on_s"], tuned_sched["note_off_s"]

    result = clap.evaluate_pitch_pair(
        untuned_mono=untuned_mono,
        tuned_mono=tuned_mono,
        sample_rate=sr,
        untuned_pitch_window=(round(u_on + 0.25, 3), round(u_on + 0.85, 3)),
        tuned_pitch_window=(round(t_on + 0.25, 3), round(t_on + 0.85, 3)),
        untuned_tail_window=(round(u_off + 1.20, 3), round(u_off + 1.90, 3)),
        tuned_tail_window=(round(t_off + 1.20, 3), round(t_off + 1.90, 3)),
        requested_shift_cents=TARGET_SHIFT_CENTS,
    )
    result["passed"] = bool(result["passed"] and selection_ok)

    route_report: dict[str, Any] = {
        "route": "vst3_midi_port_bytes_mpe",
        "input_driver": "melo-realtime-session/examples/midi_port_bytes -> vst3_pitch_probe (mode: bytes)",
        "receiver_statement": receiver,
        "selected_profile": tuned_resp.get("profile"),
        "selected_mode": tuned_resp.get("mode"),
        "selection_ok": selection_ok,
        "state_file": str(route_spec.get("state_file")) if route_spec.get("state_file") else None,
        "state_file_sha256": hosted.sha256_file(state_file) if state_file is not None else None,
        "sample_rate_hz": sr,
        "untuned_schedule": untuned_sched,
        "tuned_schedule": tuned_sched,
        **result,
        "artifacts": {
            "untuned_bytes": "bytes/mpe_untuned_a4.bytes",
            "tuned_bytes": "bytes/mpe_tuned_plus50c.bytes",
            "untuned_probe_json": "renders/vst3_midi_port_bytes_mpe_untuned/probe.json",
            "tuned_probe_json": "renders/vst3_midi_port_bytes_mpe_tuned/probe.json",
            "untuned_render": "renders/vst3_midi_port_bytes_mpe_untuned/b0_recorded_bytes.f32",
            "tuned_render": "renders/vst3_midi_port_bytes_mpe_tuned/b0_recorded_bytes.f32",
            "logs": [
                "logs/midi_port_bytes_untuned.log",
                "logs/midi_port_bytes_tuned.log",
                "logs/probe_mpe_untuned.log",
                "logs/probe_mpe_tuned.log",
            ],
        },
    }
    return route_report, tuned_probe


def run_vst3_native_tuning_probe_route(
    repo_root: Path,
    probe_exe: str,
    plugin_path: Path,
    class_index: int,
    route_spec: dict[str, Any],
    plugin_out_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run vst3_pitch_probe built-in `vst3` mode (`t0..t9`) for capability telemetry."""
    state_file = resolve_state_file(repo_root, route_spec.get("state_file"))
    tag = str(route_spec.get("tag") or "vst3_native_tuning_probe")
    render_dir = plugin_out_dir / "renders" / tag
    log_path = plugin_out_dir / "logs" / f"probe_{tag}.log"
    probe_data = invoke_vst3_probe(
        probe_exe,
        plugin_path,
        render_dir,
        class_index,
        ["vst3"],
        log_path,
        state_file=state_file,
    )

    sr = int(probe_data.get("sample_rate", PROBE_SAMPLE_RATE_HZ))
    t0_mono = clap.load_f32_mono(render_dir / "t0_key69_plain.f32")
    t1_mono = clap.load_f32_mono(render_dir / "t1_key69_noteon_tuning_plus50.f32")
    t3_mono = clap.load_f32_mono(render_dir / "t3_key69_expr_plus50_at_start.f32")
    t8_mono = clap.load_f32_mono(render_dir / "t8_key69_pitchbend_0p75.f32")

    t0_est = clap.estimate_pitch_spectral_partial(t0_mono, sr, 0.30, 0.90, REFERENCE_A4_HZ)
    untuned_raw_hz = t0_est.get("raw_peak_hz")

    def measure_vs_t0(mono: list[float], span_c: float = SPECTRAL_SEARCH_SPAN_CENTS) -> tuple[dict[str, Any], float | None]:
        if t0_est.get("peak_found") and untuned_raw_hz is not None:
            p_num, p_den = clap._parse_partial_ratio(str(t0_est["partial_ratio"]))
            est = clap.estimate_pitch_spectral_partial(
                mono,
                sr,
                0.30,
                0.90,
                REFERENCE_A4_HZ,
                tracked_partial=(p_num, p_den, float(untuned_raw_hz)),
                search_span_cents=span_c,
            )
            if est.get("peak_found") and est.get("raw_peak_hz") is not None:
                shift = round(1200.0 * math.log2(float(est["raw_peak_hz"]) / float(untuned_raw_hz)), 3) + 0.0
                return est, shift
            return est, None
        est = clap.estimate_pitch_spectral_partial(mono, sr, 0.30, 0.90, REFERENCE_A4_HZ)
        return est, None

    t1_est, t1_shift = measure_vs_t0(t1_mono)
    t3_est, t3_shift = measure_vs_t0(t3_mono)
    # t8 bends at 0.75 (half-up): search wide enough for up to 12-semitone range (+600c)
    t8_est, t8_shift = measure_vs_t0(t8_mono, span_c=750.0)

    note_on_tuning_followed = bool(t1_shift is not None and abs(t1_shift - 50.0) <= SHIFT_TOLERANCE_CENTS)
    tuning_expr_followed = bool(t3_shift is not None and abs(t3_shift - 50.0) <= SHIFT_TOLERANCE_CENTS)
    channel_bend_followed = bool(t8_shift is not None and abs(t8_shift) >= 25.0)
    implied_range_st = round(abs(t8_shift) * 2.0 / 100.0, 3) if t8_shift is not None else None

    route_report: dict[str, Any] = {
        "route": tag,
        "input_driver": "vst3_pitch_probe_builtin (mode: vst3)",
        "state_file": str(route_spec.get("state_file")) if route_spec.get("state_file") else None,
        "sample_rate_hz": sr,
        "t0_plain": t0_est,
        "t1_noteon_tuning_plus50": {"estimation": t1_est, "measured_shift_cents": t1_shift},
        "t3_tuning_expression_plus50": {"estimation": t3_est, "measured_shift_cents": t3_shift},
        "t8_pitchbend_0p75": {
            "estimation": t8_est,
            "measured_shift_cents": t8_shift,
            "implied_bend_range_semitones": implied_range_st,
        },
        "note_on_tuning_followed": note_on_tuning_followed,
        "tuning_expression_followed": tuning_expr_followed,
        "channel_pitch_bend_followed": channel_bend_followed,
        "followed": bool(note_on_tuning_followed or tuning_expr_followed),
        "passed": bool(note_on_tuning_followed or tuning_expr_followed),
        "artifacts": {
            "probe_json": f"renders/{tag}/probe.json",
            "log": f"logs/probe_{tag}.log",
        },
    }
    return route_report, probe_data


def run_vst3_mpe_probe_route(
    repo_root: Path,
    probe_exe: str,
    plugin_path: Path,
    class_index: int,
    route_spec: dict[str, Any],
    plugin_out_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run vst3_pitch_probe built-in MPE mode (`m0..m3`) to test two-voice MPE."""
    state_file = resolve_state_file(repo_root, route_spec.get("state_file"))
    render_dir = plugin_out_dir / "renders" / "vst3_mpe_probe"
    log_path = plugin_out_dir / "logs" / "probe_vst3_mpe.log"
    probe_data = invoke_vst3_probe(
        probe_exe,
        plugin_path,
        render_dir,
        class_index,
        ["mpe"],
        log_path,
        state_file=state_file,
    )

    sr = int(probe_data.get("sample_rate", PROBE_SAMPLE_RATE_HZ))
    tests_measured: dict[str, Any] = {}
    any_followed = False

    for test_entry in probe_data.get("tests", []):
        tname = str(test_entry.get("name", ""))
        f32_path = render_dir / f"{tname}.f32"
        if not tname or not f32_path.is_file():
            continue
        mono = clap.load_f32_mono(f32_path)
        peaks = clap._find_peaks_near_hz(
            mono,
            sr,
            start_s=0.30,
            end_s=0.90,
            reference_hz=REFERENCE_A4_HZ,
            span_cents=SPECTRAL_SEARCH_SPAN_CENTS,
            max_peaks=2,
        )
        cents_vals = [float(p["cents_from_reference"]) for p in peaks]
        has_plus50 = any(abs(c - 50.0) <= SHIFT_TOLERANCE_CENTS for c in cents_vals)
        has_minus31 = any(abs(c - (-31.2)) <= SHIFT_TOLERANCE_CENTS for c in cents_vals)
        both_present = bool(has_plus50 and has_minus31)
        if both_present:
            any_followed = True
        tests_measured[tname] = {
            "what": test_entry.get("what"),
            "ok": bool(test_entry.get("ok")),
            "expected_mpe_shifts_cents": [50.0, -31.2],
            "detected_peaks": peaks,
            "has_plus50_peak": has_plus50,
            "has_minus31_peak": has_minus31,
            "two_voice_mpe_followed": both_present,
        }

    route_report: dict[str, Any] = {
        "route": "vst3_mpe_probe",
        "input_driver": "vst3_pitch_probe_builtin (mode: mpe)",
        "state_file": str(route_spec.get("state_file")) if route_spec.get("state_file") else None,
        "sample_rate_hz": sr,
        "mpe_followed": any_followed,
        "followed": any_followed,
        "passed": any_followed,
        "tests": tests_measured,
        "artifacts": {
            "probe_json": "renders/vst3_mpe_probe/probe.json",
            "log": "logs/probe_vst3_mpe.log",
        },
    }
    return route_report, probe_data


def run_plugin_conformance(
    repo_root: Path,
    probe_exe: str,
    probe_sha256: str,
    vst3_sdk_version: str,
    vst3_sdk_commit: str,
    spec: dict[str, Any],
    out_root: Path,
    cargo_env: dict[str, str],
) -> dict[str, Any]:
    """Run all configured conformance routes for a single VST3 plug-in."""
    slug = str(spec["id"])
    display_name = str(spec.get("display_name") or slug)
    plugin_path = Path(spec["path"]).resolve()
    class_index = int(spec.get("class_index", 0))
    profile_id = spec.get("profile_id")
    routes_spec = spec.get("routes", [])

    plugin_out_dir = out_root / slug
    (plugin_out_dir / "logs").mkdir(parents=True, exist_ok=True)
    (plugin_out_dir / "renders").mkdir(parents=True, exist_ok=True)

    errors: list[str] = []
    checks: dict[str, Any] = {}

    binary_for_hash = resolve_vst3_binary_for_hash(plugin_path)
    plugin_exists = binary_for_hash is not None and binary_for_hash.is_file()
    plugin_binary_sha256 = hosted.sha256_file(binary_for_hash) if plugin_exists and binary_for_hash else None
    plugin_binary_size = binary_for_hash.stat().st_size if plugin_exists and binary_for_hash else None

    checks["plugin_binary"] = {
        "passed": plugin_exists,
        "path": str(plugin_path),
        "packaging": "bundle" if plugin_path.is_dir() else "single_file",
        "binary_path": str(binary_for_hash) if binary_for_hash else None,
        "size_bytes": plugin_binary_size,
        "sha256": plugin_binary_sha256,
    }
    if not plugin_exists:
        errors.append(f"VST3 plug-in binary not found at {plugin_path}")

    profile_check: dict[str, Any] | None = None
    if profile_id:
        profile_check = inspect_vst3_profile(repo_root, str(profile_id))
        checks["receiver_profile"] = profile_check
        if not profile_check.get("passed"):
            errors.append(f"Receiver profile check failed for {profile_id}")

    descriptor_meta: dict[str, Any] = {}
    routes_results: list[dict[str, Any]] = []

    if plugin_exists:
        for route_spec in routes_spec:
            kind = str(route_spec["kind"])
            required = bool(route_spec.get("required", True))
            route_key = str(route_spec.get("tag") or kind)
            try:
                if kind == "vst3_channel_pitch_bend":
                    route_report, probe_data = run_vst3_channel_pitch_bend_route(
                        repo_root,
                        probe_exe,
                        plugin_path,
                        class_index,
                        route_spec,
                        profile_check,
                        plugin_out_dir,
                        cargo_env,
                    )
                elif kind == "vst3_midi_port_bytes_mpe":
                    route_report, probe_data = run_vst3_midi_port_bytes_mpe_route(
                        repo_root,
                        probe_exe,
                        plugin_path,
                        class_index,
                        route_spec,
                        plugin_out_dir,
                        cargo_env,
                    )
                elif kind == "vst3_native_tuning_probe":
                    route_report, probe_data = run_vst3_native_tuning_probe_route(
                        repo_root,
                        probe_exe,
                        plugin_path,
                        class_index,
                        route_spec,
                        plugin_out_dir,
                    )
                elif kind == "vst3_mpe_probe":
                    route_report, probe_data = run_vst3_mpe_probe_route(
                        repo_root,
                        probe_exe,
                        plugin_path,
                        class_index,
                        route_spec,
                        plugin_out_dir,
                    )
                else:
                    raise ValueError(f"Unsupported VST3 conformance route kind: {kind}")

                route_report["required"] = required
                if "expected_followed" in route_spec:
                    expected_followed = bool(route_spec["expected_followed"])
                    observed_followed = bool(route_report.get("followed", route_report.get("passed")))
                    route_report["expected_followed"] = expected_followed
                    route_report["matches_profile_expectation"] = observed_followed == expected_followed
                if not descriptor_meta and probe_data:
                    descriptor_meta = {
                        "name": probe_data.get("name"),
                        "vendor": probe_data.get("vendor"),
                        "version": probe_data.get("version"),
                        "format": probe_data.get("format", "VST3"),
                        "subcategories": probe_data.get("subcategories"),
                        "sdk_version": probe_data.get("sdk_version"),
                        "has_note_expression_controller": probe_data.get("has_note_expression_controller"),
                        "has_midi_mapping": probe_data.get("has_midi_mapping"),
                        "pitch_bend_mapped_to_parameter": probe_data.get("pitch_bend_mapped_to_parameter"),
                        "pitch_bend_mapped_on_channel_2": probe_data.get("pitch_bend_mapped_on_channel_2"),
                    }
                routes_results.append(route_report)
                checks[f"route_{route_key}"] = route_report
                if required and not route_report.get("passed"):
                    errors.append(f"{display_name} failed route {route_key}")
            except Exception as exc:
                if required:
                    errors.append(f"{display_name} route {route_key} raised error: {exc}")
                fail_rec = {"route": route_key, "required": required, "passed": False, "error": str(exc)}
                routes_results.append(fail_rec)
                checks[f"route_{route_key}"] = fail_rec

    required_routes = [r for r in routes_results if r.get("required", True)]
    required_checks_passed = (
        bool(checks["plugin_binary"].get("passed"))
        and (profile_check is None or bool(profile_check.get("passed")))
        and bool(required_routes)
        and all(bool(r.get("passed")) for r in required_routes)
    )
    overall_pass = bool(required_checks_passed and not errors)

    plugin_meta: dict[str, Any] = {
        "id": slug,
        "display_name": display_name,
        "expected_version": spec.get("expected_version"),
        "reported_name": descriptor_meta.get("name"),
        "reported_vendor": descriptor_meta.get("vendor"),
        "reported_version": descriptor_meta.get("version"),
        "sdk_version": descriptor_meta.get("sdk_version"),
        "subcategories": descriptor_meta.get("subcategories"),
        "has_note_expression_controller": descriptor_meta.get("has_note_expression_controller"),
        "has_midi_mapping": descriptor_meta.get("has_midi_mapping"),
        "pitch_bend_mapped_to_parameter": descriptor_meta.get("pitch_bend_mapped_to_parameter"),
        "pitch_bend_mapped_on_channel_2": descriptor_meta.get("pitch_bend_mapped_on_channel_2"),
        "plugin_path": str(plugin_path),
        "packaging": checks["plugin_binary"]["packaging"],
        "binary_sha256": plugin_binary_sha256,
        "download_url": spec.get("download_url"),
        "archive_sha256": spec.get("archive_sha256"),
        "archive_sha256_pinned": bool(spec.get("sha256_pinned", False)),
    }
    if spec.get("archive_size_bytes") is not None:
        plugin_meta["archive_size_bytes"] = int(spec["archive_size_bytes"])

    report: dict[str, Any] = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "runner_os": os.environ.get("RUNNER_OS") or platform.system(),
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "host": {
            "name": "vst3_pitch_probe",
            "executable": probe_exe,
            "sha256": probe_sha256,
            "vst3_sdk_repo": "https://github.com/steinbergmedia/vst3sdk",
            "vst3_sdk_version": vst3_sdk_version,
            "vst3_sdk_commit": vst3_sdk_commit,
        },
        "plugin": plugin_meta,
        "profile_check": profile_check,
        "routes_tested": [r.get("route") for r in routes_results],
        "checks": checks,
        "errors": errors,
        "overall_pass": overall_pass,
    }

    report_path = plugin_out_dir / "conformance.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Concise console summary.
    reported_ver = descriptor_meta.get("version") or spec.get("expected_version") or "unknown"
    print(f"Hosted VST3 conformance ({display_name} {reported_ver}): {'PASS' if overall_pass else 'FAIL'}")
    print(f"  Plug-in binary SHA-256: {plugin_binary_sha256 or 'n/a'} ({plugin_meta['packaging']})")
    if spec.get("archive_sha256"):
        pin_note = "pinned" if spec.get("sha256_pinned") else "computed-on-runner"
        print(f"  Archive SHA-256:        {spec['archive_sha256']} ({pin_note})")
    for route in routes_results:
        is_required = route.get("required", True)
        if is_required:
            status = "PASS" if route.get("passed") else "FAIL"
        elif "expected_followed" in route:
            status = "INFO"
        else:
            status = "INFO-PASS" if route.get("passed") else "INFO-FAIL"
        rname = route.get("route")
        if "measured_shift_cents" in route:
            u_est = route["untuned_estimation"]
            t_est = route["tuned_estimation"]
            u_hz = u_est.get("frequency_hz")
            t_hz = t_est.get("frequency_hz")
            u_err = route.get("untuned_error_cents")
            shift = route.get("measured_shift_cents")
            partial_ratio = route.get("measured_partial_ratio") or "1/1"
            partial_note = f", partial={partial_ratio}" if partial_ratio != "1/1" else ""
            u_str = f"{u_hz} Hz ({u_err:+.2f}c)" if (u_hz is not None and u_err is not None) else "none"
            t_str = f"{t_hz} Hz" if t_hz is not None else "none"
            s_str = f"{shift:+.2f}c" if shift is not None else "n/a"
            detail = (
                f"driver={route.get('input_driver')}, "
                f"method={route.get('pitch_measurement_method', PITCH_MEASUREMENT_METHOD)}{partial_note}, "
                f"untuned={u_str}, "
                f"tuned={t_str}, "
                f"shift={s_str} "
                f"(target +{TARGET_SHIFT_CENTS:.1f}c +/- {SHIFT_TOLERANCE_CENTS:.1f}c), "
                f"lifecycle={'ok' if (route['untuned_lifecycle_passed'] and route['tuned_lifecycle_passed']) else 'fail'}"
            )
            if "bend_range_verification" in route:
                br = route["bend_range_verification"]
                mean_r = br.get("mean_measured_semitones")
                r_str = f"{mean_r:.3f}" if mean_r is not None else "n/a"
                detail += (
                    f", bend_range={r_str}st "
                    f"(expected {br.get('expected_effective_semitones')}st, "
                    f"{'ok' if br.get('passed') else 'fail'})"
                )
            if "extra_shifts" in route:
                parts = []
                for ex_name, ex_val in route["extra_shifts"].items():
                    ex_s = ex_val.get("measured_shift_cents")
                    ex_s_str = f"{ex_s:+.2f}c" if ex_s is not None else "n/a"
                    parts.append(f"{ex_name}={ex_s_str}({'ok' if ex_val.get('passed') else 'fail'})")
                detail += f", extras=[{', '.join(parts)}]"
            if route.get("unreachable_shifts"):
                uparts = [
                    f"{un}={uv.get('basic_midi1_encoder_result')}({'ok' if uv.get('passed') else 'fail'})"
                    for un, uv in route["unreachable_shifts"].items()
                ]
                detail += f", unreachable=[{', '.join(uparts)}]"
        elif rname == "vst3_mpe_probe":
            per_test = []
            for tname, tval in route.get("tests", {}).items():
                peaks_c = [f"{p['cents_from_reference']:+.2f}c" for p in tval.get("detected_peaks", [])]
                per_test.append(f"{tname}=[{', '.join(peaks_c) or 'none'}]")
            detail = (
                f"driver={route.get('input_driver')}, "
                f"mpe_followed={route.get('mpe_followed')}, "
                f"tests=({'; '.join(per_test)})"
            )
            if "expected_followed" in route:
                detail += (
                    f", expected_followed={route['expected_followed']}, "
                    f"matches_profile={route.get('matches_profile_expectation')}"
                )
        elif "note_on_tuning_followed" in route:
            t8_s = route["t8_pitchbend_0p75"].get("measured_shift_cents")
            t8_str = f"{t8_s:+.2f}c" if t8_s is not None else "n/a"
            detail = (
                f"driver={route.get('input_driver')}, "
                f"note_on_tuning={route.get('note_on_tuning_followed')}, "
                f"tuning_expr={route.get('tuning_expression_followed')}, "
                f"t8_bend_0p75={t8_str}"
            )
            if "expected_followed" in route:
                detail += (
                    f", expected_followed={route['expected_followed']}, "
                    f"matches_profile={route.get('matches_profile_expectation')}"
                )
        else:
            detail = str(route.get("error", "unknown failure"))
        print(f"  [{status}] {rname}: {detail}")
    print(f"  Report written to: {report_path}")

    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run hosted headless VST3 synthesizer plug-in conformance checks."
    )
    parser.add_argument(
        "--probe",
        required=True,
        help="Path to the built vst3_pitch_probe executable.",
    )
    parser.add_argument(
        "--plugins-manifest",
        help="Path to a JSON file listing VST3 plug-in specifications to test.",
    )
    parser.add_argument(
        "--plugin-spec",
        action="append",
        default=[],
        help="Inline JSON object specifying a VST3 plug-in to test (repeatable).",
    )
    parser.add_argument(
        "--vst3-sdk-version",
        default=DEFAULT_VST3_SDK_VERSION,
        help="Pinned Steinberg VST 3 SDK tag recorded in conformance.json.",
    )
    parser.add_argument(
        "--vst3-sdk-commit",
        default=DEFAULT_VST3_SDK_COMMIT,
        help="Pinned steinbergmedia/vst3sdk commit SHA recorded in conformance.json.",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Output directory for conformance.json files, logs, bytes schedules, and renders.",
    )
    args = parser.parse_args()

    plugin_specs: list[dict[str, Any]] = []
    if args.plugins_manifest:
        loaded = json.loads(Path(args.plugins_manifest).read_text(encoding="utf-8"))
        if not isinstance(loaded, list):
            parser.error("--plugins-manifest must contain a JSON list of plug-in specs")
        plugin_specs.extend(loaded)
    for raw_spec in args.plugin_spec:
        plugin_specs.append(json.loads(raw_spec))

    if not plugin_specs:
        parser.error("Provide at least one plug-in via --plugins-manifest or --plugin-spec")

    probe_exe = hosted.resolve_executable(args.probe) or args.probe
    probe_path = Path(probe_exe)
    if not probe_path.is_file():
        print(f"Error: vst3_pitch_probe executable not found: {probe_exe}", file=sys.stderr)
        return 2

    repo_root = hosted.find_repo_root()
    out_root = Path(args.out).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    probe_sha256 = hosted.sha256_file(probe_path)

    cargo_env = dict(os.environ)
    cargo_env.setdefault("CARGO_PROFILE_DEV_DEBUG", "0")
    cargo_env.setdefault("CARGO_INCREMENTAL", "0")

    plugin_reports: list[dict[str, Any]] = []
    for spec in plugin_specs:
        report = run_plugin_conformance(
            repo_root=repo_root,
            probe_exe=probe_exe,
            probe_sha256=probe_sha256,
            vst3_sdk_version=args.vst3_sdk_version,
            vst3_sdk_commit=args.vst3_sdk_commit,
            spec=spec,
            out_root=out_root,
            cargo_env=cargo_env,
        )
        plugin_reports.append(report)

    overall_pass = bool(plugin_reports) and all(bool(r.get("overall_pass")) for r in plugin_reports)
    summary = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "runner_os": os.environ.get("RUNNER_OS") or platform.system(),
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "host": {
            "name": "vst3_pitch_probe",
            "executable": probe_exe,
            "sha256": probe_sha256,
            "vst3_sdk_repo": "https://github.com/steinbergmedia/vst3sdk",
            "vst3_sdk_version": args.vst3_sdk_version,
            "vst3_sdk_commit": args.vst3_sdk_commit,
        },
        "plugins": [
            {
                "id": r["plugin"]["id"],
                "display_name": r["plugin"]["display_name"],
                "reported_name": r["plugin"]["reported_name"],
                "reported_version": r["plugin"]["reported_version"],
                "packaging": r["plugin"]["packaging"],
                "download_url": r["plugin"]["download_url"],
                "archive_sha256": r["plugin"]["archive_sha256"],
                "archive_sha256_pinned": r["plugin"]["archive_sha256_pinned"],
                "binary_sha256": r["plugin"]["binary_sha256"],
                "routes_tested": r["routes_tested"],
                "overall_pass": r["overall_pass"],
                "report": f"{r['plugin']['id']}/conformance.json",
            }
            for r in plugin_reports
        ],
        "overall_pass": overall_pass,
    }
    summary_path = out_root / "conformance.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Hosted VST3 conformance summary: {'PASS' if overall_pass else 'FAIL'} ({summary_path})")
    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())
