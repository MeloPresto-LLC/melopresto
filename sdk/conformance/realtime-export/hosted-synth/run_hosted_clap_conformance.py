#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 MeloPresto LLC
# SPDX-License-Identifier: Apache-2.0
"""Hosted headless CLAP plug-in conformance driver.

Drives unmodified third-party CLAP synthesizer plug-ins offline through
`sdk/conformance/realtime-export/probe/clap_pitch_probe`, reusing the
note-lifecycle checks and tolerances from `run_hosted_synth_conformance.py`
while measuring pitch via a Hann-windowed spectral partial estimator (real FFT
plus log-magnitude parabolic and Goertzel DTFT peak refinement) that handles
plug-ins whose strongest partial is not at the played key's fundamental.

Supported routes per plug-in:
  - `clap_tuning_expression`: runs `clap_pitch_probe` in built-in `clap` mode
    to verify untuned A4 (`c0_key69_plain`) and a +50-cent CLAP tuning note
    expression (`c1_key69_expr_plus50_at_start`, +0.5 semitone on key 69),
    along with release-tail attenuation and supplementary expression telemetry
    (`c2_key69_expr_minus31_at_start`, `c3_key69_expr_plus50_at_1s`).
  - `midi_port_bytes_mpe`: invokes MeloPresto's production Rust
    `melo-realtime-session` example `midi_port_bytes` for untuned A4 (440 Hz)
    and +50-cent A4, converts the exact emitted MIDI 1.0 packets into the
    probe's `bytes` text format (preserving `after_note_on` one-sample offset),
    renders each through a fresh `clap_pitch_probe ... bytes` invocation, and
    verifies untuned pitch, +50-cent shift, and release-tail lifecycle.
  - `hosted_clap_bytes_mpe`: invokes MeloPresto's production Rust
    `melo-realtime-session` example `hosted_clap_bytes` (which calls
    `select_hosted_plugin` with `HostedPluginReport::clap` and emits MIDI 1.0
    MPE packets via `MidiPortOutput`), scheduling the exact emitted packets
    and `after_note_on` flags through `clap_pitch_probe ... bytes`.
  - Any route spec may set `"required": false` to record telemetry as
    informational without affecting the plug-in's `overall_pass`.

Python 3 standard library only; cross-platform (Linux, Windows, macOS).
"""

from __future__ import annotations

import argparse
import array
import datetime
import json
import math
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import run_hosted_synth_conformance as hosted  # noqa: E402


PROBE_SAMPLE_RATE_HZ = 48_000
TARGET_SHIFT_CENTS = hosted.MTS_TARGET_SHIFT_CENTS  # +50.0 cents
SHIFT_TOLERANCE_CENTS = hosted.MTS_SHIFT_TOLERANCE_CENTS  # +/- 5.0 cents
UNTUNED_A4_TOLERANCE_CENTS = hosted.UNTUNED_A4_TOLERANCE_CENTS  # +/- 10.0 cents
REFERENCE_A4_HZ = hosted.REFERENCE_A4_HZ  # 440.0 Hz

# Spectral partial pitch-estimation parameters (stdlib-only Hann-windowed FFT +
# log-magnitude parabolic and Goertzel DTFT refinement).
PITCH_MEASUREMENT_METHOD = "hann_fft_parabolic_goertzel"
SPECTRAL_GLOBAL_BAND_HZ = (55.0, 4000.0)
SPECTRAL_SEARCH_SPAN_CENTS = 250.0
DIRECT_PARTIAL_MIN_RELATIVE_AMP = 0.05  # -26 dB relative to strongest spectral peak
TUNED_PARTIAL_MIN_RELATIVE_AMP = 0.02  # -34 dB relative to strongest spectral peak
MIN_PARTIAL_PROMINENCE_DB = 18.0  # peak-to-local-median magnitude ratio
# Exact harmonic / sub-octave ratios accepted only if no direct 1/1 partial is
# present near the expected pitch, and only when the implied fundamental is
# within UNTUNED_A4_TOLERANCE_CENTS of REFERENCE_A4_HZ.
ALLOWED_FALLBACK_PARTIAL_RATIOS: tuple[tuple[int, int], ...] = (
    (1, 2),
    (2, 1),
    (1, 4),
    (3, 1),
    (4, 1),
)

# Timing for production midi_port_bytes -> clap_pitch_probe bytes-mode renders.
# Spacing setup messages by 3 ms ensures repeated writes to the same controller
# on one channel (such as RPN 101=0 followed by RPN Null 101=127) land in
# separate 512-sample (10.67 ms) audio blocks.
SETUP_START_S = 0.010
SETUP_STEP_S = 0.003
SETUP_SETTLE_S = 0.200
PRE_NOTE_BEND_GAP_S = 0.005
NOTE_HOLD_S = 1.500
RESET_AFTER_OFF_S = 0.050

DEFAULT_CLAP_HEADERS_COMMIT = "a47f6badb49d948fd009998f28309cdab78979c9"


def load_f32_mono(path: Path) -> list[float]:
    """Read a raw little-endian mono float32 render produced by clap_pitch_probe."""
    raw = path.read_bytes()
    if len(raw) == 0 or len(raw) % 4 != 0:
        raise ValueError(f"Invalid float32 render length ({len(raw)} bytes) in {path}")
    samples = array.array("f")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    return list(samples)


def resolve_plugin_binary_for_hash(plugin_path: Path) -> Path | None:
    """Return the loadable binary file for a .clap file (Linux/Windows) or bundle."""
    if plugin_path.is_file():
        return plugin_path
    if plugin_path.is_dir():
        stem = plugin_path.name
        if stem.endswith(".clap"):
            stem = stem[:-5]
        for subdir_parts in (
            ("Contents", "MacOS"),
            ("Contents", "x86_64-linux"),
            ("Contents", "aarch64-linux"),
        ):
            bin_dir = plugin_path.joinpath(*subdir_parts)
            if bin_dir.is_dir():
                for candidate_name in (stem, f"{stem}.so", plugin_path.name):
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


def inspect_clap_profile(repo_root: Path, profile_id: str) -> dict[str, Any]:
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
            "clap_tuning_expression": facts.get("microtuning.clap_tuning_expression"),
            "mpe": facts.get("microtuning.mpe"),
            "mpe_enable": facts.get("microtuning.mpe_enable"),
            "mpe_pitch_bend_range_semitones": facts.get("microtuning.mpe_pitch_bend_range_semitones"),
            "mpe_pitch_bend_follows_note_on": facts.get("ordering.mpe_pitch_bend_follows_note_on"),
        },
        "passed": raw.get("profile_id") == profile_id,
    }


def run_midi_port_bytes_request(
    repo_root: Path,
    port_name: str,
    port_version: str,
    port_route: str,
    receiver: dict[str, Any] | None,
    events: list[dict[str, Any]],
    log_path: Path,
    cargo_env: dict[str, str],
) -> dict[str, Any]:
    """Invoke MeloPresto's production midi_port_bytes example via cargo run."""
    profiles_dir = (repo_root / "sdk" / "realtime-export" / "profiles").resolve()
    request = {
        "profiles": str(profiles_dir),
        "port": {
            "name": port_name,
            "version": port_version,
            "route": port_route,
        },
        "transport": "MIDI1_BYTES",
        "receiver": receiver,
        "events": events,
    }
    request_json = json.dumps(request)
    melo_dir = repo_root / "Libraries" / "melo"
    cargo_exe = hosted.resolve_executable("cargo")
    if not cargo_exe:
        raise RuntimeError("cargo executable not found on PATH")
    cmd = [cargo_exe, "run", "-q", "-p", "melo-realtime-session", "--example", "midi_port_bytes"]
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
        raise RuntimeError(f"midi_port_bytes failed (exit {proc.returncode}): {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def run_hosted_clap_bytes_request(
    repo_root: Path,
    plugin_name: str,
    plugin_version: str,
    takes_note_events: bool,
    takes_midi_bytes: bool,
    events: list[dict[str, Any]],
    log_path: Path,
    cargo_env: dict[str, str],
) -> dict[str, Any]:
    """Invoke MeloPresto's production hosted_clap_bytes example via cargo run."""
    profiles_dir = (repo_root / "sdk" / "realtime-export" / "profiles").resolve()
    request = {
        "profiles": str(profiles_dir),
        "plugin": {
            "name": plugin_name,
            "version": plugin_version,
            "takes_note_events": takes_note_events,
            "takes_midi_bytes": takes_midi_bytes,
        },
        "events": events,
    }
    request_json = json.dumps(request)
    melo_dir = repo_root / "Libraries" / "melo"
    cargo_exe = hosted.resolve_executable("cargo")
    if not cargo_exe:
        raise RuntimeError("cargo executable not found on PATH")
    cmd = [cargo_exe, "run", "-q", "-p", "melo-realtime-session", "--example", "hosted_clap_bytes"]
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
        raise RuntimeError(f"hosted_clap_bytes failed (exit {proc.returncode}): {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def extract_packets_with_timing_flags(response: dict[str, Any], op_name: str) -> list[dict[str, Any]]:
    """Extract packets (bytes + after_note_on) for one event op from midi_port_bytes output."""
    out: list[dict[str, Any]] = []
    for ev in response.get("events", []):
        if ev.get("op") != op_name:
            continue
        if ev.get("refused") is not None:
            raise RuntimeError(f"Event {op_name} refused by midi_port_bytes: {ev['refused']}")
        for pkt in ev.get("packets", []):
            out.append({
                "bytes": [int(b) for b in pkt["bytes"]],
                "after_note_on": bool(pkt.get("after_note_on", False)),
            })
    return out


def schedule_production_midi_to_bytes_file(
    response: dict[str, Any],
    bytes_path: Path,
    sample_rate: int = PROBE_SAMPLE_RATE_HZ,
) -> dict[str, Any]:
    """Convert midi_port_bytes output into clap_pitch_probe `bytes` mode input.

    Preserves every emitted byte unchanged and honors `after_note_on` by placing
    post-Note-On packets strictly one sample after Note On (`+1.5 / sample_rate`
    so `static_cast<int64_t>(t * sr)` always lands on `note_sample + 1`).
    """
    setup_pkts = extract_packets_with_timing_flags(response, "setup")
    start_pkts = extract_packets_with_timing_flags(response, "note_start")
    end_pkts = extract_packets_with_timing_flags(response, "note_end")
    reset_pkts = extract_packets_with_timing_flags(response, "reset")

    if not start_pkts or not end_pkts:
        raise RuntimeError(
            f"Expected non-empty note_start and note_end packets, got {len(start_pkts)}/{len(end_pkts)}"
        )

    scheduled: list[tuple[float, list[int]]] = []
    if setup_pkts:
        for idx, pkt in enumerate(setup_pkts):
            scheduled.append((SETUP_START_S + idx * SETUP_STEP_S, pkt["bytes"]))
        last_setup_s = SETUP_START_S + (len(setup_pkts) - 1) * SETUP_STEP_S
        note_on_s = round(last_setup_s + SETUP_SETTLE_S, 3)
    else:
        note_on_s = 0.100

    before_or_at = [p for p in start_pkts if not p["after_note_on"]]
    after = [p for p in start_pkts if p["after_note_on"]]

    # Schedule pre-Note-On packets (for example MPE pitch bend when
    # mpe_pitch_bend_follows_note_on is false) cleanly before Note On.
    count_before = len(before_or_at)
    for idx, pkt in enumerate(before_or_at):
        steps_before_note = (count_before - 1) - idx
        t = note_on_s - steps_before_note * PRE_NOTE_BEND_GAP_S
        scheduled.append((t, pkt["bytes"]))

    # Schedule post-Note-On packets (such as Dexed MPE pitch bend) strictly one
    # sample after Note On.
    for idx, pkt in enumerate(after):
        t = note_on_s + (1.5 + idx) / float(sample_rate)
        scheduled.append((t, pkt["bytes"]))

    note_off_s = round(note_on_s + NOTE_HOLD_S, 3)
    for idx, pkt in enumerate(end_pkts):
        scheduled.append((note_off_s + idx * 0.001, pkt["bytes"]))

    for idx, pkt in enumerate(reset_pkts):
        scheduled.append((note_off_s + RESET_AFTER_OFF_S + idx * 0.001, pkt["bytes"]))

    lines = [
        "# Generated by run_hosted_clap_conformance.py from melo-realtime-session midi_port_bytes",
        f"# mode={response.get('mode')} profile={response.get('profile')}",
    ]
    for t, raw_bytes in scheduled:
        hex_bytes = " ".join(f"{b:02X}" for b in raw_bytes)
        lines.append(f"{t:.8f} {hex_bytes}")
    bytes_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "bytes_file": bytes_path.name,
        "setup_packet_count": len(setup_pkts),
        "note_start_packets": start_pkts,
        "note_end_packets": end_pkts,
        "reset_packet_count": len(reset_pkts),
        "note_on_s": note_on_s,
        "note_off_s": note_off_s,
    }


def invoke_clap_probe(
    probe_exe: str,
    plugin_path: Path,
    render_dir: Path,
    plugin_index: int,
    mode_args: list[str],
    log_path: Path,
) -> dict[str, Any]:
    """Execute clap_pitch_probe and return its parsed probe.json."""
    render_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        probe_exe,
        str(plugin_path),
        str(render_dir),
        str(plugin_index),
        *mode_args,
    ]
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
            f"clap_pitch_probe failed (exit {proc.returncode}) for {plugin_path.name} "
            f"mode={mode_args}: {proc.stderr.strip()}"
        )
    probe_json_path = render_dir / "probe.json"
    if not probe_json_path.is_file():
        raise RuntimeError(f"clap_pitch_probe did not write {probe_json_path}")
    return json.loads(probe_json_path.read_text(encoding="utf-8"))


def _rfft_magnitudes(samples: list[float], nfft: int) -> list[float]:
    """Compute real-input FFT magnitudes (bins 0..nfft//2) in pure Python.

    Packs `nfft` real samples into `nfft // 2` complex values, runs an
    iterative radix-2 Cooley-Tukey FFT, and unpacks Hermitian-symmetric bins.
    """
    if nfft < 4 or (nfft & (nfft - 1)) != 0:
        raise ValueError(f"nfft must be a power of two >= 4, got {nfft}")
    half = nfft >> 1
    z = [0j] * half
    limit = min(len(samples), nfft)
    full_pairs = limit >> 1
    for k in range(full_pairs):
        z[k] = complex(samples[2 * k], samples[2 * k + 1])
    if limit & 1:
        z[full_pairs] = complex(samples[limit - 1], 0.0)

    # Bit-reversal permutation.
    j = 0
    for i in range(1, half):
        bit = half >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            z[i], z[j] = z[j], z[i]

    # Iterative radix-2 butterflies.
    length = 2
    while length <= half:
        ang = -2.0 * math.pi / length
        wlen = complex(math.cos(ang), math.sin(ang))
        hl = length >> 1
        twiddles = [1.0 + 0j] * hl
        w = 1.0 + 0j
        for k in range(1, hl):
            w *= wlen
            twiddles[k] = w
        for i in range(0, half, length):
            for k in range(hl):
                u = z[i + k]
                v = z[i + k + hl] * twiddles[k]
                z[i + k] = u + v
                z[i + k + hl] = u - v
        length <<= 1

    # Unpack complex half-size FFT into real-input magnitude spectrum.
    mags = [0.0] * (half + 1)
    mags[0] = abs(z[0].real + z[0].imag)
    mags[half] = abs(z[0].real - z[0].imag)
    ang_step = -2.0 * math.pi / nfft
    for k in range(1, (half >> 1) + 1):
        zk = z[k]
        znk = z[half - k].conjugate()
        even = 0.5 * (zk + znk)
        odd = -0.5j * (zk - znk)
        ang = ang_step * k
        w_odd = complex(math.cos(ang), math.sin(ang)) * odd
        mags[k] = abs(even + w_odd)
        mirror = half - k
        if k != mirror:
            mags[mirror] = abs(even - w_odd)
    return mags


def _goertzel_magnitude(windowed: list[float], sample_rate: int, freq_hz: float) -> float:
    """Evaluate exact DTFT magnitude at continuous frequency `freq_hz`."""
    w = 2.0 * math.pi * freq_hz / sample_rate
    coeff = 2.0 * math.cos(w)
    s1 = 0.0
    s2 = 0.0
    for x in windowed:
        s0 = x + coeff * s1 - s2
        s2 = s1
        s1 = s0
    real = s1 - s2 * math.cos(w)
    imag = s2 * math.sin(w)
    return math.hypot(real, imag)


def _refine_peak_frequency(
    windowed: list[float],
    sample_rate: int,
    mags: list[float],
    best_k: int,
    df: float,
    f_lo: float,
    f_hi: float,
) -> float:
    """Refine a discrete FFT peak bin with log-parabolic and Goertzel DTFT interpolation."""
    a = math.log(mags[best_k - 1] + 1e-30)
    b = math.log(mags[best_k] + 1e-30)
    c = math.log(mags[best_k + 1] + 1e-30)
    denom = a - 2.0 * b + c
    delta = 0.5 * (a - c) / denom if denom < -1e-12 else 0.0
    delta = max(-0.5, min(0.5, delta))
    f_coarse = (best_k + delta) * df

    step = df * 0.25
    if f_coarse - step <= 0.0:
        return f_coarse
    m0 = math.log(_goertzel_magnitude(windowed, sample_rate, f_coarse - step) + 1e-30)
    m1 = math.log(_goertzel_magnitude(windowed, sample_rate, f_coarse) + 1e-30)
    m2 = math.log(_goertzel_magnitude(windowed, sample_rate, f_coarse + step) + 1e-30)
    g_denom = m0 - 2.0 * m1 + m2
    if g_denom < -1e-12 and m1 >= m0 and m1 >= m2:
        p = max(-1.0, min(1.0, 0.5 * (m0 - m2) / g_denom))
        f_refined = f_coarse + p * step
        if f_lo <= f_refined <= f_hi:
            return f_refined
    return f_coarse


def _strongest_local_peak_in_band(
    windowed: list[float],
    sample_rate: int,
    mags: list[float],
    df: float,
    f_lo: float,
    f_hi: float,
) -> dict[str, Any] | None:
    """Locate the strongest interior local spectral maximum within [f_lo, f_hi]."""
    max_bin = len(mags) - 2
    k_lo = max(1, int(math.floor(f_lo / df)))
    k_hi = min(max_bin, int(math.ceil(f_hi / df)))
    if k_hi < k_lo:
        return None

    best_k = -1
    best_mag = -1.0
    for k in range(k_lo, k_hi + 1):
        mk = mags[k]
        if mk >= mags[k - 1] and mk >= mags[k + 1] and (mk > mags[k - 1] or mk > mags[k + 1]):
            if mk > best_mag:
                best_mag = mk
                best_k = k

    if best_k < 0 or best_mag <= 0.0:
        return None

    band_sorted = sorted(mags[k_lo : k_hi + 1])
    median_mag = band_sorted[len(band_sorted) // 2]
    prominence_db = 20.0 * math.log10(best_mag / max(median_mag, 1e-30))
    freq_hz = _refine_peak_frequency(windowed, sample_rate, mags, best_k, df, f_lo, f_hi)
    return {
        "frequency_hz": freq_hz,
        "magnitude": best_mag,
        "median_magnitude": median_mag,
        "prominence_db": prominence_db,
        "bin_index": best_k,
    }


def estimate_pitch_spectral_partial(
    mono: list[float],
    sample_rate: int,
    start_s: float,
    end_s: float,
    reference_hz: float = REFERENCE_A4_HZ,
    tracked_partial: tuple[int, int, float] | None = None,
    search_span_cents: float = SPECTRAL_SEARCH_SPAN_CENTS,
) -> dict[str, Any]:
    """Estimate sounding pitch from a Hann-windowed spectrum with peak refinement.

    When `tracked_partial` is None (untuned / reference measurement):
      1. Prefer a prominent spectral peak directly near `reference_hz`
         (within +/- `search_span_cents`, amplitude >= 5% of the global
         strongest peak, and >= 18 dB above the local band median). This
         measures the 1/1 partial directly even when a plug-in's strongest
         partial is a sub-octave (for example 220 Hz with 440 Hz present).
      2. If no direct 1/1 partial is present, inspect the global strongest
         spectral peak in [55, 4000] Hz and map it to the nearest allowed
         harmonic or subharmonic ratio (1/2, 2/1, 1/4, 3/1, 4/1) if within
         +/- `search_span_cents`, recording the exact partial ratio and raw
         peak frequency so callers can verify it against untuned tolerance.

    When `tracked_partial` is `(num, den, center_hz)` (tuned / comparison
    measurement):
      Track the exact same partial within +/- `search_span_cents` of
      `center_hz`, allowing pitch shift to be computed directly from the ratio
      of tuned to untuned partial frequencies.
    """
    i0 = max(0, int(round(start_s * sample_rate)))
    i1 = min(len(mono), int(round(end_s * sample_rate)))
    segment = mono[i0:i1]
    n = len(segment)
    if n < 2048:
        raise ValueError(f"Sustain window too short for pitch estimation: {n} samples")

    mean = sum(segment) / n
    inv = 2.0 * math.pi / (n - 1)
    windowed = [(segment[i] - mean) * (0.5 - 0.5 * math.cos(inv * i)) for i in range(n)]
    energy = sum(v * v for v in windowed)
    if energy <= 0.0:
        return {
            "method": PITCH_MEASUREMENT_METHOD,
            "peak_found": False,
            "error": "Cannot estimate pitch of a silent window",
            "frequency_hz": None,
            "raw_peak_hz": None,
            "partial_ratio": None,
            "partial_multiplier": None,
            "partial_relation": "silent",
            "window_s": [start_s, end_s],
        }

    nfft = 1 << max(16, (n - 1).bit_length())
    mags = _rfft_magnitudes(windowed, nfft)
    df = sample_rate / float(nfft)
    span_factor = 2.0 ** (search_span_cents / 1200.0)

    global_peak = _strongest_local_peak_in_band(
        windowed, sample_rate, mags, df, SPECTRAL_GLOBAL_BAND_HZ[0], SPECTRAL_GLOBAL_BAND_HZ[1]
    )
    if global_peak is None or global_peak["prominence_db"] < MIN_PARTIAL_PROMINENCE_DB:
        return {
            "method": PITCH_MEASUREMENT_METHOD,
            "peak_found": False,
            "error": "No prominent spectral peak found in global search band",
            "frequency_hz": None,
            "raw_peak_hz": None,
            "partial_ratio": None,
            "partial_multiplier": None,
            "partial_relation": "no_prominent_peak",
            "global_strongest_peak_hz": round(global_peak["frequency_hz"], 4) if global_peak else None,
            "window_s": [start_s, end_s],
            "search_band_hz": list(SPECTRAL_GLOBAL_BAND_HZ),
            "fft_size": nfft,
        }

    global_mag = global_peak["magnitude"]
    global_hz = global_peak["frequency_hz"]

    if tracked_partial is not None:
        num, den, center_hz = tracked_partial
        mult = num / float(den)
        band_lo = max(SPECTRAL_GLOBAL_BAND_HZ[0], center_hz / span_factor)
        band_hi = min(sample_rate * 0.49, center_hz * span_factor)
        peak = _strongest_local_peak_in_band(windowed, sample_rate, mags, df, band_lo, band_hi)
        if peak is None:
            return {
                "method": PITCH_MEASUREMENT_METHOD,
                "peak_found": False,
                "error": f"Tracked partial {num}/{den} not found in [{band_lo:.2f}, {band_hi:.2f}] Hz",
                "frequency_hz": None,
                "raw_peak_hz": None,
                "partial_ratio": f"{num}/{den}",
                "partial_multiplier": round(mult, 6),
                "partial_relation": "tracked_partial_missing",
                "expected_partial_hz": round(center_hz, 4),
                "global_strongest_peak_hz": round(global_hz, 4),
                "window_s": [start_s, end_s],
                "search_band_hz": [round(band_lo, 4), round(band_hi, 4)],
                "fft_size": nfft,
            }
        rel_amp = peak["magnitude"] / global_mag
        if rel_amp < TUNED_PARTIAL_MIN_RELATIVE_AMP or peak["prominence_db"] < MIN_PARTIAL_PROMINENCE_DB:
            return {
                "method": PITCH_MEASUREMENT_METHOD,
                "peak_found": False,
                "error": (
                    f"Tracked partial {num}/{den} peak too weak "
                    f"(rel_amp={rel_amp:.4f}, prominence={peak['prominence_db']:.2f} dB)"
                ),
                "frequency_hz": None,
                "raw_peak_hz": round(peak["frequency_hz"], 4),
                "partial_ratio": f"{num}/{den}",
                "partial_multiplier": round(mult, 6),
                "partial_relation": "tracked_partial_too_weak",
                "expected_partial_hz": round(center_hz, 4),
                "relative_amplitude_to_strongest": round(rel_amp, 6),
                "prominence_db": round(peak["prominence_db"], 2),
                "global_strongest_peak_hz": round(global_hz, 4),
                "window_s": [start_s, end_s],
                "search_band_hz": [round(band_lo, 4), round(band_hi, 4)],
                "fft_size": nfft,
            }
        raw_hz = peak["frequency_hz"]
        implied_f0 = raw_hz / mult
        relation = "direct_expected_pitch" if (num == 1 and den == 1) else (
            "subharmonic" if num < den else "harmonic"
        )
        return {
            "method": PITCH_MEASUREMENT_METHOD,
            "peak_found": True,
            "frequency_hz": round(implied_f0, 4),
            "raw_peak_hz": round(raw_hz, 4),
            "partial_ratio": f"{num}/{den}",
            "partial_multiplier": round(mult, 6),
            "partial_relation": relation,
            "expected_partial_hz": round(center_hz, 4),
            "peak_magnitude": round(peak["magnitude"], 4),
            "relative_amplitude_to_strongest": round(rel_amp, 6),
            "prominence_db": round(peak["prominence_db"], 2),
            "global_strongest_peak_hz": round(global_hz, 4),
            "window_s": [start_s, end_s],
            "search_band_hz": [round(band_lo, 4), round(band_hi, 4)],
            "fft_size": nfft,
        }

    # Untuned / reference measurement: prefer measuring the 1/1 partial near reference_hz directly.
    direct_lo = max(SPECTRAL_GLOBAL_BAND_HZ[0], reference_hz / span_factor)
    direct_hi = min(sample_rate * 0.49, reference_hz * span_factor)
    direct_peak = _strongest_local_peak_in_band(windowed, sample_rate, mags, df, direct_lo, direct_hi)
    if direct_peak is not None:
        direct_rel = direct_peak["magnitude"] / global_mag
        if (
            direct_rel >= DIRECT_PARTIAL_MIN_RELATIVE_AMP
            and direct_peak["prominence_db"] >= MIN_PARTIAL_PROMINENCE_DB
        ):
            raw_hz = direct_peak["frequency_hz"]
            return {
                "method": PITCH_MEASUREMENT_METHOD,
                "peak_found": True,
                "frequency_hz": round(raw_hz, 4),
                "raw_peak_hz": round(raw_hz, 4),
                "partial_ratio": "1/1",
                "partial_multiplier": 1.0,
                "partial_relation": "direct_expected_pitch",
                "expected_partial_hz": round(reference_hz, 4),
                "peak_magnitude": round(direct_peak["magnitude"], 4),
                "relative_amplitude_to_strongest": round(direct_rel, 6),
                "prominence_db": round(direct_peak["prominence_db"], 2),
                "global_strongest_peak_hz": round(global_hz, 4),
                "window_s": [start_s, end_s],
                "search_band_hz": [round(direct_lo, 4), round(direct_hi, 4)],
                "fft_size": nfft,
            }

    # Fallback: no prominent 1/1 partial near reference_hz. Check whether the
    # global strongest peak matches an allowed exact harmonic or subharmonic.
    best_ratio: tuple[int, int] | None = None
    best_abs_err = float("inf")
    for num, den in ALLOWED_FALLBACK_PARTIAL_RATIOS:
        cand_hz = reference_hz * (num / float(den))
        err_c = abs(1200.0 * math.log2(global_hz / cand_hz))
        if err_c < best_abs_err:
            best_abs_err = err_c
            best_ratio = (num, den)

    if best_ratio is not None and best_abs_err <= search_span_cents:
        num, den = best_ratio
        mult = num / float(den)
        implied_f0 = global_hz / mult
        relation = "subharmonic" if num < den else "harmonic"
        expected_partial = reference_hz * mult
    else:
        num, den = 1, 1
        mult = 1.0
        implied_f0 = global_hz
        relation = "unmatched_strongest_peak"
        expected_partial = reference_hz

    return {
        "method": PITCH_MEASUREMENT_METHOD,
        "peak_found": True,
        "frequency_hz": round(implied_f0, 4),
        "raw_peak_hz": round(global_hz, 4),
        "partial_ratio": f"{num}/{den}",
        "partial_multiplier": round(mult, 6),
        "partial_relation": relation,
        "expected_partial_hz": round(expected_partial, 4),
        "peak_magnitude": round(global_mag, 4),
        "relative_amplitude_to_strongest": 1.0,
        "prominence_db": round(global_peak["prominence_db"], 2),
        "global_strongest_peak_hz": round(global_hz, 4),
        "window_s": [start_s, end_s],
        "search_band_hz": list(SPECTRAL_GLOBAL_BAND_HZ),
        "fft_size": nfft,
    }


def _parse_partial_ratio(ratio_text: str) -> tuple[int, int]:
    """Parse a 'num/den' partial ratio string into integer (num, den)."""
    num_s, den_s = ratio_text.split("/", 1)
    return int(num_s), int(den_s)


def evaluate_pitch_pair(
    untuned_mono: list[float],
    tuned_mono: list[float],
    sample_rate: int,
    untuned_pitch_window: tuple[float, float],
    tuned_pitch_window: tuple[float, float],
    untuned_tail_window: tuple[float, float],
    tuned_tail_window: tuple[float, float],
    requested_shift_cents: float = TARGET_SHIFT_CENTS,
) -> dict[str, Any]:
    """Evaluate pitch accuracy and note lifecycle for an untuned/tuned A4 pair."""
    untuned_active = hosted.window_levels_dbfs(untuned_mono, sample_rate, *untuned_pitch_window)
    untuned_tail = hosted.window_levels_dbfs(untuned_mono, sample_rate, *untuned_tail_window)
    untuned_lifecycle_ok, untuned_attenuation_db = hosted.evaluate_lifecycle(untuned_active, untuned_tail)

    tuned_active = hosted.window_levels_dbfs(tuned_mono, sample_rate, *tuned_pitch_window)
    tuned_tail = hosted.window_levels_dbfs(tuned_mono, sample_rate, *tuned_tail_window)
    tuned_lifecycle_ok, tuned_attenuation_db = hosted.evaluate_lifecycle(tuned_active, tuned_tail)

    untuned_est = estimate_pitch_spectral_partial(
        untuned_mono,
        sample_rate,
        start_s=untuned_pitch_window[0],
        end_s=untuned_pitch_window[1],
        reference_hz=REFERENCE_A4_HZ,
    )

    tuned_span_cents = max(SPECTRAL_SEARCH_SPAN_CENTS, abs(requested_shift_cents) + 150.0)
    if untuned_est.get("peak_found") and untuned_est.get("raw_peak_hz") is not None:
        p_num, p_den = _parse_partial_ratio(str(untuned_est["partial_ratio"]))
        tuned_est = estimate_pitch_spectral_partial(
            tuned_mono,
            sample_rate,
            start_s=tuned_pitch_window[0],
            end_s=tuned_pitch_window[1],
            reference_hz=REFERENCE_A4_HZ,
            tracked_partial=(p_num, p_den, float(untuned_est["raw_peak_hz"])),
            search_span_cents=tuned_span_cents,
        )
    else:
        tuned_est = estimate_pitch_spectral_partial(
            tuned_mono,
            sample_rate,
            start_s=tuned_pitch_window[0],
            end_s=tuned_pitch_window[1],
            reference_hz=REFERENCE_A4_HZ,
        )

    untuned_error_cents: float | None = None
    untuned_ok = False
    if untuned_est.get("peak_found") and untuned_est.get("frequency_hz") is not None:
        untuned_error_cents = 1200.0 * math.log2(float(untuned_est["frequency_hz"]) / REFERENCE_A4_HZ)
        untuned_ok = bool(
            untuned_est.get("partial_relation") != "unmatched_strongest_peak"
            and abs(untuned_error_cents) <= UNTUNED_A4_TOLERANCE_CENTS
        )
    untuned_est["partial_exact_within_tolerance"] = untuned_ok

    measured_shift_cents: float | None = None
    shift_error_cents: float | None = None
    shift_ok = False
    if (
        untuned_est.get("peak_found")
        and tuned_est.get("peak_found")
        and untuned_est.get("raw_peak_hz") is not None
        and tuned_est.get("raw_peak_hz") is not None
    ):
        measured_shift_cents = 1200.0 * math.log2(
            float(tuned_est["raw_peak_hz"]) / float(untuned_est["raw_peak_hz"])
        )
        shift_error_cents = measured_shift_cents - requested_shift_cents
        shift_ok = abs(shift_error_cents) <= SHIFT_TOLERANCE_CENTS

    passed = bool(untuned_lifecycle_ok and tuned_lifecycle_ok and untuned_ok and shift_ok)

    return {
        "passed": passed,
        "pitch_measurement_method": PITCH_MEASUREMENT_METHOD,
        "measured_partial_ratio": untuned_est.get("partial_ratio"),
        "measured_partial_relation": untuned_est.get("partial_relation"),
        "untuned_raw_peak_hz": untuned_est.get("raw_peak_hz"),
        "tuned_raw_peak_hz": tuned_est.get("raw_peak_hz"),
        "requested_shift_cents": requested_shift_cents,
        "reference_a4_hz": REFERENCE_A4_HZ,
        "target_tuned_hz": round(REFERENCE_A4_HZ * (2.0 ** (requested_shift_cents / 1200.0)), 4),
        "untuned_estimation": untuned_est,
        "tuned_estimation": tuned_est,
        "untuned_error_cents": round(untuned_error_cents, 3) + 0.0 if untuned_error_cents is not None else None,
        "measured_shift_cents": round(measured_shift_cents, 3) + 0.0 if measured_shift_cents is not None else None,
        "shift_error_cents": round(shift_error_cents, 3) + 0.0 if shift_error_cents is not None else None,
        "untuned_within_tolerance": untuned_ok,
        "shift_within_tolerance": shift_ok,
        "untuned_lifecycle_passed": untuned_lifecycle_ok,
        "untuned_active": untuned_active,
        "untuned_release_tail": untuned_tail,
        "untuned_attenuation_db": untuned_attenuation_db,
        "tuned_lifecycle_passed": tuned_lifecycle_ok,
        "tuned_active": tuned_active,
        "tuned_release_tail": tuned_tail,
        "tuned_attenuation_db": tuned_attenuation_db,
        "tolerances": {
            "untuned_a4_cents": UNTUNED_A4_TOLERANCE_CENTS,
            "shift_cents": SHIFT_TOLERANCE_CENTS,
            "min_active_rms_dbfs": hosted.MIN_ACTIVE_RMS_DBFS,
            "silence_threshold_dbfs": hosted.SILENCE_THRESHOLD_DBFS,
            "min_tail_attenuation_db": hosted.MIN_TAIL_ATTENUATION_DB,
        },
    }


def run_clap_tuning_expression_route(
    probe_exe: str,
    plugin_path: Path,
    plugin_index: int,
    plugin_out_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run clap_pitch_probe built-in CLAP tuning note expression tests."""
    render_dir = plugin_out_dir / "renders" / "clap_tuning_expression"
    log_path = plugin_out_dir / "logs" / "probe_clap_tuning_expression.log"
    probe_data = invoke_clap_probe(probe_exe, plugin_path, render_dir, plugin_index, ["clap"], log_path)

    sr = int(probe_data.get("sample_rate", PROBE_SAMPLE_RATE_HZ))
    tests_by_name = {t["name"]: t for t in probe_data.get("tests", [])}
    for required in ("c0_key69_plain", "c1_key69_expr_plus50_at_start"):
        if required not in tests_by_name:
            raise RuntimeError(f"Expected test {required} missing from probe.json")
        if not tests_by_name[required].get("ok"):
            raise RuntimeError(f"CLAP probe test {required} reported ok=false")

    c0_mono = load_f32_mono(render_dir / "c0_key69_plain.f32")
    c1_mono = load_f32_mono(render_dir / "c1_key69_expr_plus50_at_start.f32")

    # Built-in clap_pitch_probe tests hold key 69 from 0.05 s to 1.90 s inside a
    # 2.50 s render; evaluate pitch/active over [0.30, 0.90] s and release tail
    # over [2.25, 2.48] s.
    result = evaluate_pitch_pair(
        untuned_mono=c0_mono,
        tuned_mono=c1_mono,
        sample_rate=sr,
        untuned_pitch_window=(0.30, 0.90),
        tuned_pitch_window=(0.30, 0.90),
        untuned_tail_window=(2.25, 2.48),
        tuned_tail_window=(2.25, 2.48),
        requested_shift_cents=TARGET_SHIFT_CENTS,
    )

    # Record supplementary CLAP note-expression telemetry when available.
    supplementary: dict[str, Any] = {}
    untuned_est = result["untuned_estimation"]
    c2_path = render_dir / "c2_key69_expr_minus31_at_start.f32"
    if c2_path.is_file():
        c2_mono = load_f32_mono(c2_path)
        if untuned_est.get("peak_found") and untuned_est.get("raw_peak_hz") is not None:
            p_num, p_den = _parse_partial_ratio(str(untuned_est["partial_ratio"]))
            c2_est = estimate_pitch_spectral_partial(
                c2_mono,
                sr,
                start_s=0.30,
                end_s=0.90,
                reference_hz=REFERENCE_A4_HZ,
                tracked_partial=(p_num, p_den, float(untuned_est["raw_peak_hz"])),
            )
        else:
            c2_est = estimate_pitch_spectral_partial(c2_mono, sr, start_s=0.30, end_s=0.90)
        c2_shift = (
            round(
                1200.0 * math.log2(float(c2_est["raw_peak_hz"]) / float(untuned_est["raw_peak_hz"])),
                3,
            )
            if (
                c2_est.get("peak_found")
                and untuned_est.get("peak_found")
                and c2_est.get("raw_peak_hz") is not None
                and untuned_est.get("raw_peak_hz") is not None
            )
            else None
        )
        supplementary["c2_key69_expr_minus31_at_start"] = {
            "requested_shift_cents": -31.2,
            "estimation": c2_est,
            "measured_shift_cents": c2_shift,
        }

    c3_path = render_dir / "c3_key69_expr_plus50_at_1s.f32"
    if c3_path.is_file():
        c3_mono = load_f32_mono(c3_path)
        c3_early = estimate_pitch_spectral_partial(
            c3_mono, sr, start_s=0.30, end_s=0.90, reference_hz=REFERENCE_A4_HZ
        )
        if c3_early.get("peak_found") and c3_early.get("raw_peak_hz") is not None:
            p_num, p_den = _parse_partial_ratio(str(c3_early["partial_ratio"]))
            c3_late = estimate_pitch_spectral_partial(
                c3_mono,
                sr,
                start_s=1.20,
                end_s=1.80,
                reference_hz=REFERENCE_A4_HZ,
                tracked_partial=(p_num, p_den, float(c3_early["raw_peak_hz"])),
            )
        else:
            c3_late = estimate_pitch_spectral_partial(
                c3_mono, sr, start_s=1.20, end_s=1.80, reference_hz=REFERENCE_A4_HZ
            )
        c3_shift = (
            round(
                1200.0 * math.log2(float(c3_late["raw_peak_hz"]) / float(c3_early["raw_peak_hz"])),
                3,
            )
            if (
                c3_early.get("peak_found")
                and c3_late.get("peak_found")
                and c3_early.get("raw_peak_hz") is not None
                and c3_late.get("raw_peak_hz") is not None
            )
            else None
        )
        supplementary["c3_key69_expr_plus50_at_1s_held_retune"] = {
            "requested_shift_cents": 50.0,
            "early_estimation": c3_early,
            "late_estimation": c3_late,
            "measured_shift_cents": c3_shift,
        }

    route_report = {
        "route": "clap_tuning_expression",
        "input_driver": "clap_pitch_probe_builtin (mode: clap)",
        "tests_evaluated": ["c0_key69_plain", "c1_key69_expr_plus50_at_start"],
        "sample_rate_hz": sr,
        **result,
        "supplementary": supplementary,
        "artifacts": {
            "probe_json": "renders/clap_tuning_expression/probe.json",
            "untuned_render": "renders/clap_tuning_expression/c0_key69_plain.f32",
            "tuned_render": "renders/clap_tuning_expression/c1_key69_expr_plus50_at_start.f32",
            "log": "logs/probe_clap_tuning_expression.log",
        },
    }
    return route_report, probe_data


def run_midi_port_bytes_mpe_route(
    repo_root: Path,
    probe_exe: str,
    plugin_path: Path,
    plugin_index: int,
    route_spec: dict[str, Any],
    plugin_out_dir: Path,
    cargo_env: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Drive a CLAP plug-in with MeloPresto's production midi_port_bytes MPE output."""
    logs_dir = plugin_out_dir / "logs"
    bytes_dir = plugin_out_dir / "bytes"
    bytes_dir.mkdir(parents=True, exist_ok=True)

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

    untuned_resp = run_midi_port_bytes_request(
        repo_root,
        port_name,
        port_version,
        port_route,
        receiver,
        untuned_events,
        logs_dir / "midi_port_bytes_untuned.log",
        cargo_env,
    )
    tuned_resp = run_midi_port_bytes_request(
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
    untuned_sched = schedule_production_midi_to_bytes_file(untuned_resp, untuned_bytes_path)
    tuned_sched = schedule_production_midi_to_bytes_file(tuned_resp, tuned_bytes_path)

    untuned_render_dir = plugin_out_dir / "renders" / "midi_port_bytes_mpe_untuned"
    tuned_render_dir = plugin_out_dir / "renders" / "midi_port_bytes_mpe_tuned"

    untuned_probe = invoke_clap_probe(
        probe_exe,
        plugin_path,
        untuned_render_dir,
        plugin_index,
        ["bytes", str(untuned_bytes_path)],
        logs_dir / "probe_mpe_untuned.log",
    )
    tuned_probe = invoke_clap_probe(
        probe_exe,
        plugin_path,
        tuned_render_dir,
        plugin_index,
        ["bytes", str(tuned_bytes_path)],
        logs_dir / "probe_mpe_tuned.log",
    )

    sr = int(untuned_probe.get("sample_rate", PROBE_SAMPLE_RATE_HZ))
    for label, pdata in (("untuned", untuned_probe), ("tuned", tuned_probe)):
        tests = pdata.get("tests", [])
        if not tests or not tests[0].get("ok"):
            raise RuntimeError(f"CLAP probe bytes render ({label}) failed in probe.json")

    untuned_mono = load_f32_mono(untuned_render_dir / "b0_recorded_bytes.f32")
    tuned_mono = load_f32_mono(tuned_render_dir / "b0_recorded_bytes.f32")

    u_on, u_off = untuned_sched["note_on_s"], untuned_sched["note_off_s"]
    t_on, t_off = tuned_sched["note_on_s"], tuned_sched["note_off_s"]

    result = evaluate_pitch_pair(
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

    route_report = {
        "route": "midi_port_bytes_mpe",
        "input_driver": "melo-realtime-session/examples/midi_port_bytes -> clap_pitch_probe (mode: bytes)",
        "receiver_statement": receiver,
        "selected_profile": tuned_resp.get("profile"),
        "selected_mode": tuned_resp.get("mode"),
        "selection_ok": selection_ok,
        "sample_rate_hz": sr,
        "untuned_schedule": untuned_sched,
        "tuned_schedule": tuned_sched,
        **result,
        "artifacts": {
            "untuned_bytes": "bytes/mpe_untuned_a4.bytes",
            "tuned_bytes": "bytes/mpe_tuned_plus50c.bytes",
            "untuned_probe_json": "renders/midi_port_bytes_mpe_untuned/probe.json",
            "tuned_probe_json": "renders/midi_port_bytes_mpe_tuned/probe.json",
            "untuned_render": "renders/midi_port_bytes_mpe_untuned/b0_recorded_bytes.f32",
            "tuned_render": "renders/midi_port_bytes_mpe_tuned/b0_recorded_bytes.f32",
            "logs": [
                "logs/midi_port_bytes_untuned.log",
                "logs/midi_port_bytes_tuned.log",
                "logs/probe_mpe_untuned.log",
                "logs/probe_mpe_tuned.log",
            ],
        },
    }
    return route_report, tuned_probe


def run_hosted_clap_bytes_mpe_route(
    repo_root: Path,
    probe_exe: str,
    plugin_path: Path,
    plugin_index: int,
    route_spec: dict[str, Any],
    plugin_out_dir: Path,
    cargo_env: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Drive a CLAP plug-in with MeloPresto's production hosted_clap_bytes MPE output."""
    logs_dir = plugin_out_dir / "logs"
    bytes_dir = plugin_out_dir / "bytes"
    bytes_dir.mkdir(parents=True, exist_ok=True)

    plugin_name = str(route_spec.get("plugin_name") or plugin_path.stem)
    plugin_version = str(route_spec.get("plugin_version") or "1.0")
    takes_note_events = bool(route_spec.get("takes_note_events", False))
    takes_midi_bytes = bool(route_spec.get("takes_midi_bytes", True))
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

    untuned_resp = run_hosted_clap_bytes_request(
        repo_root,
        plugin_name,
        plugin_version,
        takes_note_events,
        takes_midi_bytes,
        untuned_events,
        logs_dir / "hosted_clap_bytes_untuned.log",
        cargo_env,
    )
    tuned_resp = run_hosted_clap_bytes_request(
        repo_root,
        plugin_name,
        plugin_version,
        takes_note_events,
        takes_midi_bytes,
        tuned_events,
        logs_dir / "hosted_clap_bytes_tuned.log",
        cargo_env,
    )

    def route_selection_ok(resp: dict[str, Any]) -> bool:
        mode_ok = resp.get("mode") == expected_mode
        prof_ok = expected_profile is None or resp.get("profile") == expected_profile
        transport_ok = resp.get("note_transport") == "MidiBytes"
        no_refusals = all(ev.get("refused") is None for ev in resp.get("events", []))
        return bool(mode_ok and prof_ok and transport_ok and no_refusals)

    selection_ok = route_selection_ok(untuned_resp) and route_selection_ok(tuned_resp)

    untuned_bytes_path = bytes_dir / "hosted_mpe_untuned_a4.bytes"
    tuned_bytes_path = bytes_dir / "hosted_mpe_tuned_plus50c.bytes"
    untuned_sched = schedule_production_midi_to_bytes_file(untuned_resp, untuned_bytes_path)
    tuned_sched = schedule_production_midi_to_bytes_file(tuned_resp, tuned_bytes_path)

    untuned_render_dir = plugin_out_dir / "renders" / "hosted_clap_bytes_mpe_untuned"
    tuned_render_dir = plugin_out_dir / "renders" / "hosted_clap_bytes_mpe_tuned"

    untuned_probe = invoke_clap_probe(
        probe_exe,
        plugin_path,
        untuned_render_dir,
        plugin_index,
        ["bytes", str(untuned_bytes_path)],
        logs_dir / "probe_hosted_mpe_untuned.log",
    )
    tuned_probe = invoke_clap_probe(
        probe_exe,
        plugin_path,
        tuned_render_dir,
        plugin_index,
        ["bytes", str(tuned_bytes_path)],
        logs_dir / "probe_hosted_mpe_tuned.log",
    )

    sr = int(untuned_probe.get("sample_rate", PROBE_SAMPLE_RATE_HZ))
    for label, pdata in (("untuned", untuned_probe), ("tuned", tuned_probe)):
        tests = pdata.get("tests", [])
        if not tests or not tests[0].get("ok"):
            raise RuntimeError(f"CLAP probe bytes render ({label}) failed in probe.json")

    untuned_mono = load_f32_mono(untuned_render_dir / "b0_recorded_bytes.f32")
    tuned_mono = load_f32_mono(tuned_render_dir / "b0_recorded_bytes.f32")

    u_on, u_off = untuned_sched["note_on_s"], untuned_sched["note_off_s"]
    t_on, t_off = tuned_sched["note_on_s"], tuned_sched["note_off_s"]

    result = evaluate_pitch_pair(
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

    route_report = {
        "route": "hosted_clap_bytes_mpe",
        "input_driver": "melo-realtime-session/examples/hosted_clap_bytes -> clap_pitch_probe (mode: bytes)",
        "plugin_request": {
            "name": plugin_name,
            "version": plugin_version,
            "takes_note_events": takes_note_events,
            "takes_midi_bytes": takes_midi_bytes,
        },
        "selected_profile": tuned_resp.get("profile"),
        "selected_mode": tuned_resp.get("mode"),
        "selected_note_transport": tuned_resp.get("note_transport"),
        "selection_ok": selection_ok,
        "sample_rate_hz": sr,
        "untuned_schedule": untuned_sched,
        "tuned_schedule": tuned_sched,
        **result,
        "artifacts": {
            "untuned_bytes": "bytes/hosted_mpe_untuned_a4.bytes",
            "tuned_bytes": "bytes/hosted_mpe_tuned_plus50c.bytes",
            "untuned_probe_json": "renders/hosted_clap_bytes_mpe_untuned/probe.json",
            "tuned_probe_json": "renders/hosted_clap_bytes_mpe_tuned/probe.json",
            "untuned_render": "renders/hosted_clap_bytes_mpe_untuned/b0_recorded_bytes.f32",
            "tuned_render": "renders/hosted_clap_bytes_mpe_tuned/b0_recorded_bytes.f32",
            "logs": [
                "logs/hosted_clap_bytes_untuned.log",
                "logs/hosted_clap_bytes_tuned.log",
                "logs/probe_hosted_mpe_untuned.log",
                "logs/probe_hosted_mpe_tuned.log",
            ],
        },
    }
    return route_report, tuned_probe


def run_plugin_conformance(
    repo_root: Path,
    probe_exe: str,
    probe_sha256: str,
    clap_headers_commit: str,
    spec: dict[str, Any],
    out_root: Path,
    cargo_env: dict[str, str],
) -> dict[str, Any]:
    """Run all configured conformance routes for a single CLAP plug-in."""
    slug = str(spec["id"])
    display_name = str(spec.get("display_name") or slug)
    plugin_path = Path(spec["path"]).resolve()
    plugin_index = int(spec.get("plugin_index", 0))
    profile_id = spec.get("profile_id")
    routes_spec = spec.get("routes", [])

    plugin_out_dir = out_root / slug
    (plugin_out_dir / "logs").mkdir(parents=True, exist_ok=True)
    (plugin_out_dir / "renders").mkdir(parents=True, exist_ok=True)

    errors: list[str] = []
    checks: dict[str, Any] = {}

    binary_for_hash = resolve_plugin_binary_for_hash(plugin_path)
    plugin_exists = binary_for_hash is not None and binary_for_hash.is_file()
    plugin_binary_sha256 = hosted.sha256_file(binary_for_hash) if plugin_exists and binary_for_hash else None
    plugin_binary_size = binary_for_hash.stat().st_size if plugin_exists and binary_for_hash else None

    checks["plugin_binary"] = {
        "passed": plugin_exists,
        "path": str(plugin_path),
        "binary_path": str(binary_for_hash) if binary_for_hash else None,
        "size_bytes": plugin_binary_size,
        "sha256": plugin_binary_sha256,
    }
    if not plugin_exists:
        errors.append(f"CLAP plug-in binary not found at {plugin_path}")

    profile_check: dict[str, Any] | None = None
    if profile_id:
        profile_check = inspect_clap_profile(repo_root, str(profile_id))
        checks["receiver_profile"] = profile_check
        if not profile_check.get("passed"):
            errors.append(f"Receiver profile check failed for {profile_id}")

    descriptor_meta: dict[str, Any] = {}
    routes_results: list[dict[str, Any]] = []

    if plugin_exists:
        for route_spec in routes_spec:
            kind = str(route_spec["kind"])
            required = bool(route_spec.get("required", True))
            try:
                if kind == "clap_tuning_expression":
                    route_report, probe_data = run_clap_tuning_expression_route(
                        probe_exe, plugin_path, plugin_index, plugin_out_dir
                    )
                elif kind == "midi_port_bytes_mpe":
                    route_report, probe_data = run_midi_port_bytes_mpe_route(
                        repo_root,
                        probe_exe,
                        plugin_path,
                        plugin_index,
                        route_spec,
                        plugin_out_dir,
                        cargo_env,
                    )
                elif kind == "hosted_clap_bytes_mpe":
                    route_report, probe_data = run_hosted_clap_bytes_mpe_route(
                        repo_root,
                        probe_exe,
                        plugin_path,
                        plugin_index,
                        route_spec,
                        plugin_out_dir,
                        cargo_env,
                    )
                else:
                    raise ValueError(f"Unsupported CLAP conformance route kind: {kind}")

                route_report["required"] = required
                if not descriptor_meta and probe_data:
                    descriptor_meta = {
                        "name": probe_data.get("name"),
                        "vendor": probe_data.get("vendor"),
                        "version": probe_data.get("version"),
                        "format": probe_data.get("format"),
                        "note_dialects_supported": probe_data.get("note_dialects_supported"),
                        "note_dialect_preferred": probe_data.get("note_dialect_preferred"),
                    }
                routes_results.append(route_report)
                checks[f"route_{kind}"] = route_report
                if required and not route_report.get("passed"):
                    errors.append(f"{display_name} failed route {kind}")
            except Exception as exc:
                if required:
                    errors.append(f"{display_name} route {kind} raised error: {exc}")
                fail_rec = {"route": kind, "required": required, "passed": False, "error": str(exc)}
                routes_results.append(fail_rec)
                checks[f"route_{kind}"] = fail_rec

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
        "note_dialects_supported": descriptor_meta.get("note_dialects_supported"),
        "note_dialect_preferred": descriptor_meta.get("note_dialect_preferred"),
        "plugin_path": str(plugin_path),
        "binary_sha256": plugin_binary_sha256,
        "download_url": spec.get("download_url"),
        "archive_sha256": spec.get("archive_sha256"),
        "archive_md5": spec.get("archive_md5"),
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
            "name": "clap_pitch_probe",
            "executable": probe_exe,
            "sha256": probe_sha256,
            "clap_headers_repo": "https://github.com/free-audio/clap",
            "clap_headers_commit": clap_headers_commit,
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
    print(f"Hosted CLAP conformance ({display_name} {reported_ver}): {'PASS' if overall_pass else 'FAIL'}")
    print(f"  Plug-in binary SHA-256: {plugin_binary_sha256 or 'n/a'}")
    if spec.get("archive_sha256"):
        pin_note = "pinned" if spec.get("sha256_pinned") else "computed-on-runner"
        print(f"  Archive SHA-256:        {spec['archive_sha256']} ({pin_note})")
    for route in routes_results:
        is_required = route.get("required", True)
        if is_required:
            status = "PASS" if route.get("passed") else "FAIL"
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
        else:
            detail = str(route.get("error", "unknown failure"))
        print(f"  [{status}] {rname}: {detail}")
    print(f"  Report written to: {report_path}")

    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run hosted headless CLAP synthesizer plug-in conformance checks."
    )
    parser.add_argument(
        "--probe",
        required=True,
        help="Path to the built clap_pitch_probe executable.",
    )
    parser.add_argument(
        "--plugins-manifest",
        help="Path to a JSON file listing CLAP plug-in specifications to test.",
    )
    parser.add_argument(
        "--plugin-spec",
        action="append",
        default=[],
        help="Inline JSON object specifying a CLAP plug-in to test (repeatable).",
    )
    parser.add_argument(
        "--clap-headers-commit",
        default=DEFAULT_CLAP_HEADERS_COMMIT,
        help="Pinned free-audio/clap commit SHA recorded in conformance.json.",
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
        print(f"Error: clap_pitch_probe executable not found: {probe_exe}", file=sys.stderr)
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
            clap_headers_commit=args.clap_headers_commit,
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
            "name": "clap_pitch_probe",
            "executable": probe_exe,
            "sha256": probe_sha256,
            "clap_headers_repo": "https://github.com/free-audio/clap",
            "clap_headers_commit": args.clap_headers_commit,
        },
        "plugins": [
            {
                "id": r["plugin"]["id"],
                "display_name": r["plugin"]["display_name"],
                "reported_name": r["plugin"]["reported_name"],
                "reported_version": r["plugin"]["reported_version"],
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
    print(f"Hosted CLAP conformance summary: {'PASS' if overall_pass else 'FAIL'} ({summary_path})")
    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())
