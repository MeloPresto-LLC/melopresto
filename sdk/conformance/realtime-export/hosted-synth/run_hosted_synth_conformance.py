#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 MeloPresto LLC
# SPDX-License-Identifier: Apache-2.0
"""Hosted external software-synthesizer conformance harness.

Exercises MeloPresto's production Rust MIDI 1.0 and MIDI Tuning Standard (MTS)
encoders against unmodified external software synthesizers rendering offline to
WAV (FluidSynth, TiMidity++, or OpenJDK Gervill), verifying:
  1. Target synthesizer runs and reports its version.
  2. SoundFont (and/or synthesizer patch configuration) validates cleanly.
  3. Reference receiver profile `fluidsynth-2` declares microtuning MTS support
     and `melo-realtime-session` selects `fluidsynth-2` / `LegacyMidi1Basic`.
  4. Three-note chord lifecycle (audible active chord, clean decay tail).
  5. Single-note lifecycle (audible note, silent release tail).
  6. MTS Single Note Tuning Change (+50 cents on key 69 / A4) encoded by
     `melo_midi::MtsSingleNote::encode` shifts rendered pitch by +50 +/- 5 cents
     from an untuned A4 within +/- 10 cents of 440 Hz.

Python 3 standard library only; cross-platform (Linux, Windows, macOS).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any


# Timing constants for Format 0 Standard MIDI Files (480 ticks/quarter at 120 BPM => 960 ticks/s).
TICKS_PER_QUARTER = 480
TEMPO_US_PER_QUARTER = 500_000
TICKS_PER_SECOND = int(round(TICKS_PER_QUARTER * 1_000_000 / TEMPO_US_PER_QUARTER))

# Documented conformance tolerances.
MIN_ACTIVE_RMS_DBFS = -60.0
SILENCE_THRESHOLD_DBFS = -80.0
MIN_TAIL_ATTENUATION_DB = 40.0
UNTUNED_A4_TOLERANCE_CENTS = 10.0
MTS_TARGET_SHIFT_CENTS = 50.0
MTS_SHIFT_TOLERANCE_CENTS = 5.0
REFERENCE_A4_HZ = 440.0

# Chord frequencies: D4, F#4, A4 (MIDI keys 62, 66, 69).
CHORD_FREQUENCIES_HZ = (293.66, 369.99, 440.0)

SUPPORTED_RENDERERS = ("fluidsynth", "timidity", "gervill")


GERVILL_HELPER_JAVA = """\
// SPDX-FileCopyrightText: 2026 MeloPresto LLC
// SPDX-License-Identifier: Apache-2.0

import com.sun.media.sound.SoftSynthesizer;
import java.io.File;
import java.util.HashMap;
import java.util.Map;
import javax.sound.midi.MetaMessage;
import javax.sound.midi.MidiDevice;
import javax.sound.midi.MidiEvent;
import javax.sound.midi.MidiMessage;
import javax.sound.midi.MidiSystem;
import javax.sound.midi.Receiver;
import javax.sound.midi.Sequence;
import javax.sound.midi.Soundbank;
import javax.sound.midi.Track;
import javax.sound.sampled.AudioFileFormat;
import javax.sound.sampled.AudioFormat;
import javax.sound.sampled.AudioInputStream;
import javax.sound.sampled.AudioSystem;

public final class MeloGervillRender {
    private static long sendSequence(Sequence seq, Receiver recv) {
        float divType = seq.getDivisionType();
        Track[] tracks = seq.getTracks();
        int[] trackPos = new int[tracks.length];
        int mpq = 500_000;
        int resolution = seq.getResolution();
        long lastTick = 0;
        long curTimeUs = 0;

        while (true) {
            MidiEvent nextEvent = null;
            int nextTrack = -1;
            for (int i = 0; i < tracks.length; i++) {
                int pos = trackPos[i];
                Track track = tracks[i];
                if (pos < track.size()) {
                    MidiEvent ev = track.get(pos);
                    if (nextEvent == null || ev.getTick() < nextEvent.getTick()) {
                        nextEvent = ev;
                        nextTrack = i;
                    }
                }
            }
            if (nextTrack == -1) {
                break;
            }
            trackPos[nextTrack]++;

            long tick = nextEvent.getTick();
            if (divType == Sequence.PPQ) {
                curTimeUs += ((tick - lastTick) * mpq) / resolution;
            } else {
                curTimeUs = (long) ((tick * 1_000_000.0 * divType) / resolution);
            }
            lastTick = tick;

            MidiMessage msg = nextEvent.getMessage();
            if (msg instanceof MetaMessage) {
                MetaMessage meta = (MetaMessage) msg;
                if (divType == Sequence.PPQ && meta.getType() == 0x51) {
                    byte[] data = meta.getData();
                    if (data.length >= 3) {
                        mpq = ((data[0] & 0xFF) << 16)
                                | ((data[1] & 0xFF) << 8)
                                | (data[2] & 0xFF);
                    }
                }
            } else {
                recv.send(msg, curTimeUs);
            }
        }
        return curTimeUs;
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            System.err.println("Usage: MeloGervillRender info | render <sf2> <mid> <wav> <sample_rate>");
            System.exit(2);
        }
        if ("info".equals(args[0])) {
            SoftSynthesizer synth = new SoftSynthesizer();
            MidiDevice.Info di = synth.getDeviceInfo();
            System.out.println("synthesizer=" + di.getName());
            System.out.println("vendor=" + di.getVendor());
            System.out.println("version=" + di.getVersion());
            System.out.println("java_version=" + System.getProperty("java.version", "unknown"));
            System.out.println("java_vendor=" + System.getProperty("java.vendor", "unknown"));
            return;
        }
        if ("render".equals(args[0])) {
            if (args.length != 5) {
                System.err.println("Usage: MeloGervillRender render <sf2> <mid> <wav> <sample_rate>");
                System.exit(2);
            }
            File sf2File = new File(args[1]);
            File midiFile = new File(args[2]);
            File wavFile = new File(args[3]);
            int sampleRate = Integer.parseInt(args[4]);

            AudioFormat format = new AudioFormat(sampleRate, 16, 2, true, false);
            Map<String, Object> props = new HashMap<>();
            props.put("reverb", Boolean.FALSE);
            props.put("chorus", Boolean.FALSE);
            props.put("auto gain control", Boolean.FALSE);
            props.put("large mode", Boolean.TRUE);
            props.put("jitter correction", Boolean.FALSE);
            props.put("load default soundbank", Boolean.FALSE);

            SoftSynthesizer synth = new SoftSynthesizer();
            Receiver recv = null;
            try (AudioInputStream synthStream = synth.openStream(format, props)) {
                Soundbank soundbank = MidiSystem.getSoundbank(sf2File);
                if (!synth.loadAllInstruments(soundbank)) {
                    throw new IllegalStateException("SoftSynthesizer failed to load SoundFont: " + sf2File);
                }
                Sequence seq = MidiSystem.getSequence(midiFile);
                recv = synth.getReceiver();
                long curTimeUs = sendSequence(seq, recv);
                long totalUs = Math.max(curTimeUs, seq.getMicrosecondLength());
                long totalFrames = (long) Math.ceil((totalUs / 1_000_000.0) * sampleRate);
                try (AudioInputStream bounded = new AudioInputStream(synthStream, format, totalFrames)) {
                    AudioSystem.write(bounded, AudioFileFormat.Type.WAVE, wavFile);
                }
            } finally {
                if (recv != null) {
                    recv.close();
                }
                synth.close();
            }
            return;
        }
        System.err.println("Unknown command: " + args[0]);
        System.exit(2);
    }
}
"""


MTS_HELPER_MAIN_RS = """\
// SPDX-FileCopyrightText: 2026 MeloPresto LLC
// SPDX-License-Identifier: Apache-2.0

use std::io::{self, BufRead};

use melo_midi::MtsSingleNote;
use melo_realtime_export::SoundingPitch;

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
        if parts.len() != 4 {
            eprintln!("line {}: expected 'device program key hz'", idx + 1);
            std::process::exit(2);
        }
        let device_id: u8 = parts[0].parse().unwrap_or_else(|e| {
            eprintln!("line {}: invalid device_id: {e}", idx + 1);
            std::process::exit(2);
        });
        let tuning_program: u8 = parts[1].parse().unwrap_or_else(|e| {
            eprintln!("line {}: invalid tuning_program: {e}", idx + 1);
            std::process::exit(2);
        });
        let key: u8 = parts[2].parse().unwrap_or_else(|e| {
            eprintln!("line {}: invalid key: {e}", idx + 1);
            std::process::exit(2);
        });
        let hz: f64 = parts[3].parse().unwrap_or_else(|e| {
            eprintln!("line {}: invalid frequency_hz: {e}", idx + 1);
            std::process::exit(2);
        });
        let pitch = SoundingPitch::from_frequency_hz(hz).unwrap_or_else(|e| {
            eprintln!("line {}: invalid SoundingPitch: {e}", idx + 1);
            std::process::exit(1);
        });
        let encoded = MtsSingleNote::encode(device_id, tuning_program, key, pitch)
            .unwrap_or_else(|e| {
                eprintln!("line {}: MtsSingleNote::encode failed: {e}", idx + 1);
                std::process::exit(1);
            });
        // Verify round-trip decode via the same production codec.
        MtsSingleNote::decode(encoded.bytes()).unwrap_or_else(|e| {
            eprintln!("line {}: MtsSingleNote::decode failed: {e}", idx + 1);
            std::process::exit(1);
        });
        let hex: Vec<String> = encoded.bytes().iter().map(|b| format!("{b:02X}")).collect();
        println!("{}", hex.join(" "));
    }
}
"""


def find_repo_root() -> Path:
    """Locate the repository root relative to this script."""
    script_path = Path(__file__).resolve()
    for candidate in script_path.parents:
        if (candidate / "Libraries" / "melo" / "Cargo.toml").is_file() and (
            candidate / "sdk" / "realtime-export" / "profiles"
        ).is_dir():
            return candidate
    raise RuntimeError(
        "Unable to locate repository root containing Libraries/melo/Cargo.toml "
        "and sdk/realtime-export/profiles."
    )


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_executable(name: str) -> str | None:
    """Resolve an executable name or path without dereferencing proxy symlinks.

    Multicall binaries such as rustup proxies (`cargo` -> `rustup`) dispatch on
    `argv[0]`, so symlink targets must not be resolved via `Path.resolve()`.
    """
    candidate = Path(name)
    if candidate.is_file():
        return os.path.abspath(str(candidate))
    if os.name == "nt" and not candidate.suffix:
        exe_candidate = candidate.with_suffix(".exe")
        if exe_candidate.is_file():
            return os.path.abspath(str(exe_candidate))
    found = shutil.which(name)
    if found:
        return os.path.abspath(found)
    return None


def cargo_toml_path(path: Path) -> str:
    """Format a filesystem path safely for a Cargo.toml path dependency across OSes."""
    resolved = str(path.resolve())
    if os.name == "nt" and resolved.startswith("\\\\?\\") and not resolved.startswith("\\\\?\\UNC\\"):
        resolved = resolved[4:]
    if os.name == "nt" and not resolved.startswith("\\\\"):
        return Path(resolved).as_posix()
    return resolved


def write_command_log(
    log_path: Path,
    cmd: list[str],
    cwd: Path | None,
    returncode: int,
    stdout: str,
    stderr: str,
    stdin_text: str | None = None,
) -> None:
    """Persist command execution details for CI inspection."""
    lines = [
        f"command: {json.dumps(cmd)}",
        f"cwd: {str(cwd) if cwd else os.getcwd()}",
        f"returncode: {returncode}",
    ]
    if stdin_text is not None:
        lines.extend(["--- stdin ---", stdin_text])
    lines.extend(["--- stdout ---", stdout, "--- stderr ---", stderr])
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def encode_vlq(value: int) -> bytes:
    """Encode a non-negative integer as a MIDI variable-length quantity."""
    if value < 0:
        raise ValueError(f"VLQ value must be non-negative, got {value}")
    chunks = [value & 0x7F]
    value >>= 7
    while value > 0:
        chunks.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(chunks))


def seconds_to_ticks(seconds: float) -> int:
    """Convert elapsed seconds to SMF ticks at 480 TPQ / 500000 us per quarter."""
    return int(round(seconds * TICKS_PER_SECOND))


def build_smf_format0(
    events: list[tuple[int, bytes]],
    end_tick: int,
    ticks_per_quarter: int = TICKS_PER_QUARTER,
    tempo_us: int = TEMPO_US_PER_QUARTER,
) -> bytes:
    """Build a Standard MIDI File (Format 0, single track) in pure Python.

    Each item in `events` is `(tick, raw_midi_bytes)`. Stable sort preserves
    insertion order for simultaneous events at the same tick. System Exclusive
    messages (`0xF0 ... 0xF7`) are framed with SMF SysEx length encoding.
    """
    track = bytearray()
    # Set Tempo meta event at tick 0.
    track += encode_vlq(0) + b"\xFF\x51\x03" + struct.pack(">I", tempo_us)[1:]

    ordered = sorted(enumerate(events), key=lambda item: (item[1][0], item[0]))
    prev_tick = 0
    for _, (tick, msg) in ordered:
        if tick < prev_tick:
            raise ValueError(f"Non-monotonic tick {tick} < {prev_tick}")
        if not msg:
            continue
        delta = tick - prev_tick
        prev_tick = tick
        if msg[0] == 0xF0:
            # SMF SysEx format: 0xF0 <VLQ length> <data bytes including 0xF7>.
            payload = msg[1:]
            track += encode_vlq(delta) + b"\xF0" + encode_vlq(len(payload)) + payload
        else:
            track += encode_vlq(delta) + msg

    # Ensure the track lasts at least through end_tick for clean tail capture.
    tail_delta = max(0, end_tick - prev_tick)
    track += encode_vlq(tail_delta) + b"\xFF\x2F\x00"

    header = b"MThd" + struct.pack(">IHHH", 6, 0, 1, ticks_per_quarter)
    track_chunk = b"MTrk" + struct.pack(">I", len(track)) + bytes(track)
    return header + track_chunk


def rpn_select_tuning_bank_program(channel: int = 0, bank: int = 0, program: int = 0) -> list[bytes]:
    """Build standard MMA MIDI Tuning Standard RPN messages for bank/program select.

    Explicitly activating tuning bank 0 / program 0 on the channel ensures
    consistent MTS Single Note Tuning Change application across FluidSynth 2.3.x
    (Ubuntu 24.04) and 2.6.x (Windows / macOS).
    """
    cc = 0xB0 | (channel & 0x0F)
    return [
        # RPN 00 04: Tuning Bank Select
        bytes([cc, 101, 0]),
        bytes([cc, 100, 4]),
        bytes([cc, 6, bank & 0x7F]),
        # RPN 00 03: Tuning Program Change
        bytes([cc, 101, 0]),
        bytes([cc, 100, 3]),
        bytes([cc, 6, program & 0x7F]),
        # RPN Null (127, 127)
        bytes([cc, 101, 127]),
        bytes([cc, 100, 127]),
    ]


def load_wav_mono(wav_path: Path) -> tuple[int, list[float]]:
    """Read a PCM WAV file using the stdlib wave module and return (sample_rate, mono_samples)."""
    with wave.open(str(wav_path), "rb") as wf:
        sample_rate = wf.getframerate()
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if sampwidth != 2:
        raise ValueError(f"Expected 16-bit PCM WAV (sampwidth=2), got {sampwidth} in {wav_path}")
    if channels not in (1, 2):
        raise ValueError(f"Expected mono or stereo WAV, got {channels} channels in {wav_path}")

    samples = struct.unpack(f"<{nframes * channels}h", raw)
    if channels == 2:
        inv_scale = 1.0 / (2.0 * 32768.0)
        mono = [(samples[2 * i] + samples[2 * i + 1]) * inv_scale for i in range(nframes)]
    else:
        inv_scale = 1.0 / 32768.0
        mono = [s * inv_scale for s in samples]
    return sample_rate, mono


def window_levels_dbfs(
    mono: list[float], sample_rate: int, start_s: float, end_s: float
) -> dict[str, Any]:
    """Compute RMS and peak levels in dBFS for a time window."""
    i0 = max(0, int(round(start_s * sample_rate)))
    i1 = min(len(mono), int(round(end_s * sample_rate)))
    if i1 <= i0:
        raise ValueError(
            f"Empty analysis window [{start_s:.2f}s, {end_s:.2f}s] "
            f"for render duration {len(mono) / sample_rate:.2f}s"
        )
    segment = mono[i0:i1]
    peak = max(abs(x) for x in segment)
    rms = math.sqrt(sum(x * x for x in segment) / len(segment))
    rms_dbfs = 20.0 * math.log10(rms) if rms > 0.0 else None
    peak_dbfs = 20.0 * math.log10(peak) if peak > 0.0 else None
    return {
        "window_s": [start_s, end_s],
        "sample_count": len(segment),
        "rms_linear": round(rms, 8),
        "peak_linear": round(peak, 8),
        "rms_dbfs": round(rms_dbfs, 3) if rms_dbfs is not None else None,
        "peak_dbfs": round(peak_dbfs, 3) if peak_dbfs is not None else None,
        "exact_digital_silence": peak == 0.0,
    }


def estimate_f0_autocorr(
    mono: list[float],
    sample_rate: int,
    start_s: float = 0.25,
    end_s: float = 1.45,
    f_min_hz: float = 350.0,
    f_max_hz: float = 550.0,
) -> dict[str, float]:
    """Estimate fundamental frequency via Hann-windowed normalized autocorrelation.

    Uses parabolic peak interpolation around the maximum normalized correlation
    lag within [f_min_hz, f_max_hz]. Works accurately on both harmonic piano
    samples and detuned FM patches without external libraries.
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

    min_lag = max(1, int(math.floor(sample_rate / f_max_hz)))
    max_lag = min(n - 2, int(math.ceil(sample_rate / f_min_hz)))

    prefix_energy = [0.0] * (n + 1)
    acc = 0.0
    for i, val in enumerate(windowed):
        acc += val * val
        prefix_energy[i + 1] = acc

    if acc <= 0.0:
        raise ValueError("Cannot estimate pitch of a silent window")

    corr: dict[int, float] = {}
    for lag in range(min_lag, max_lag + 1):
        span = n - lag
        dot = sum(windowed[i] * windowed[i + lag] for i in range(span))
        e1 = prefix_energy[span]
        e2 = prefix_energy[n] - prefix_energy[lag]
        denom = math.sqrt(e1 * e2)
        corr[lag] = dot / denom if denom > 0.0 else 0.0

    best_lag = max(corr, key=lambda k: corr[k])
    delta = 0.0
    if min_lag < best_lag < max_lag:
        y0 = corr[best_lag - 1]
        y1 = corr[best_lag]
        y2 = corr[best_lag + 1]
        denom = y0 - 2.0 * y1 + y2
        if abs(denom) > 1e-12:
            delta = 0.5 * (y0 - y2) / denom

    f0_hz = sample_rate / (best_lag + delta)
    return {
        "frequency_hz": round(f0_hz, 4),
        "peak_correlation": round(corr[best_lag], 6),
        "best_lag_samples": round(best_lag + delta, 4),
        "window_s": [start_s, end_s],
        "search_band_hz": [f_min_hz, f_max_hz],
    }


def strip_win_extended_prefix(path: Path) -> str:
    """Return an OS path string without a Windows \\\\?\\ extended-length prefix."""
    text = str(path.resolve())
    if os.name == "nt" and text.startswith("\\\\?\\") and not text.startswith("\\\\?\\UNC\\"):
        return text[4:]
    return text


def check_fluidsynth_version(fluidsynth_exe: str, logs_dir: Path) -> tuple[bool, str | None, dict[str, Any]]:
    """Run fluidsynth --version and parse the runtime/executable version."""
    cmd = [fluidsynth_exe, "--version"]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as exc:
        write_command_log(logs_dir / "fluidsynth_version.log", cmd, None, -1, "", str(exc))
        return False, None, {
            "passed": False,
            "synthesizer": "fluidsynth",
            "returncode": -1,
            "version": None,
            "error": str(exc),
            "log": "logs/fluidsynth_version.log",
        }
    write_command_log(logs_dir / "fluidsynth_version.log", cmd, None, proc.returncode, proc.stdout, proc.stderr)

    combined = f"{proc.stdout}\n{proc.stderr}"
    version = None
    for pattern in (
        r"FluidSynth runtime version\s+([0-9][^\s]*)",
        r"FluidSynth executable version\s+([0-9][^\s]*)",
        r"FluidSynth\s+([0-9]+\.[0-9]+[^\s]*)",
    ):
        match = re.search(pattern, combined)
        if match:
            version = match.group(1).strip()
            break

    passed = proc.returncode == 0 and version is not None
    return passed, version, {
        "passed": passed,
        "synthesizer": "fluidsynth",
        "returncode": proc.returncode,
        "version": version,
        "log": "logs/fluidsynth_version.log",
    }


def check_timidity_version(timidity_exe: str, logs_dir: Path) -> tuple[bool, str | None, dict[str, Any]]:
    """Run timidity --version and parse the TiMidity++ version string."""
    cmd = [timidity_exe, "--version"]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as exc:
        write_command_log(logs_dir / "timidity_version.log", cmd, None, -1, "", str(exc))
        return False, None, {
            "passed": False,
            "synthesizer": "timidity",
            "returncode": -1,
            "version": None,
            "error": str(exc),
            "log": "logs/timidity_version.log",
        }
    write_command_log(logs_dir / "timidity_version.log", cmd, None, proc.returncode, proc.stdout, proc.stderr)

    combined = f"{proc.stdout}\n{proc.stderr}"
    version = None
    for pattern in (
        r"TiMidity\+\+\s+version\s+([0-9][^\s]*)",
        r"TiMidity\+\+\s+([0-9]+\.[0-9]+[^\s]*)",
        r"TiMidity\+\+\s+(current)\b",
    ):
        match = re.search(pattern, combined)
        if match:
            version = match.group(1).strip()
            break

    passed = proc.returncode == 0 and version is not None
    return passed, version, {
        "passed": passed,
        "synthesizer": "timidity",
        "returncode": proc.returncode,
        "version": version,
        "log": "logs/timidity_version.log",
    }


def check_soundfont(soundfont_path: Path) -> tuple[bool, dict[str, Any]]:
    """Verify SoundFont exists, has RIFF/sfbk header, and compute SHA-256."""
    if not soundfont_path.is_file():
        return False, {
            "path": str(soundfont_path),
            "exists": False,
            "passed": False,
            "error": "SoundFont file not found",
        }
    with soundfont_path.open("rb") as fh:
        header = fh.read(12)
    riff_ok = header[:4] == b"RIFF" and header[8:12] == b"sfbk"
    size_bytes = soundfont_path.stat().st_size
    digest = sha256_file(soundfont_path)
    passed = riff_ok and size_bytes > 0
    return passed, {
        "path": str(soundfont_path),
        "exists": True,
        "size_bytes": size_bytes,
        "sha256": digest,
        "riff_sfbk_header_valid": riff_ok,
        "passed": passed,
    }


def check_timidity_config(config_path: Path) -> tuple[bool, dict[str, Any]]:
    """Verify a user-supplied TiMidity++ configuration file exists and compute SHA-256."""
    if not config_path.is_file():
        return False, {
            "path": str(config_path),
            "exists": False,
            "passed": False,
            "error": "TiMidity++ config file not found",
        }
    size_bytes = config_path.stat().st_size
    digest = sha256_file(config_path)
    passed = size_bytes > 0
    return passed, {
        "path": str(config_path),
        "exists": True,
        "size_bytes": size_bytes,
        "sha256": digest,
        "passed": passed,
    }


def inspect_fluidsynth_profile(repo_root: Path) -> dict[str, Any]:
    """Verify sdk/realtime-export/profiles/fluidsynth-2.json declares microtuning.mts == true."""
    profile_path = repo_root / "sdk" / "realtime-export" / "profiles" / "fluidsynth-2.json"
    raw = json.loads(profile_path.read_text(encoding="utf-8"))
    facts = raw.get("facts", [])
    mts_fact = next(
        (f for f in facts if f.get("domain") == "microtuning" and f.get("key") == "mts"),
        None,
    )
    declares_mts = bool(mts_fact is not None and mts_fact.get("value") is True)
    return {
        "profile_file": "sdk/realtime-export/profiles/fluidsynth-2.json",
        "profile_sha256": sha256_file(profile_path),
        "profile_id": raw.get("profile_id"),
        "declares_microtuning_mts": declares_mts,
        "passed": raw.get("profile_id") == "fluidsynth-2" and declares_mts,
    }


def run_midi_port_bytes(
    repo_root: Path,
    fluidsynth_version: str,
    events: list[dict[str, Any]],
    log_path: Path,
    cargo_env: dict[str, str],
) -> dict[str, Any]:
    """Invoke MeloPresto's production midi_port_bytes example via cargo run."""
    profiles_dir = (repo_root / "sdk" / "realtime-export" / "profiles").resolve()
    request = {
        "profiles": str(profiles_dir),
        "port": {
            "name": "fluidsynth",
            "version": fluidsynth_version,
            "route": "coremidi:fluidsynth",
        },
        "transport": "MIDI1_BYTES",
        "receiver": {
            "kind": "profile_route",
            "profile_id": "fluidsynth-2",
            "mode": "LegacyMidi1Basic",
        },
        "events": events,
    }
    request_json = json.dumps(request)
    melo_dir = repo_root / "Libraries" / "melo"
    cargo_exe = resolve_executable("cargo")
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
    write_command_log(log_path, cmd, melo_dir, proc.returncode, proc.stdout, proc.stderr, stdin_text=request_json)
    if proc.returncode != 0:
        raise RuntimeError(f"midi_port_bytes failed (exit {proc.returncode}): {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def encode_mts_single_note_production(
    repo_root: Path,
    device_id: int,
    tuning_program: int,
    key: int,
    target_hz: float,
    logs_dir: Path,
    cargo_env: dict[str, str],
) -> bytes:
    """Compile and run a throwaway Rust helper calling melo_midi::MtsSingleNote::encode."""
    cargo_exe = resolve_executable("cargo")
    if not cargo_exe:
        raise RuntimeError("cargo executable not found on PATH")

    melo_midi_path = cargo_toml_path(repo_root / "Libraries" / "melo" / "crates" / "melo-midi")
    melo_export_path = cargo_toml_path(repo_root / "Libraries" / "melo" / "crates" / "melo-realtime-export")

    tmp_dir = Path(tempfile.mkdtemp(prefix="melo-mts-helper-"))
    try:
        helper_dir = tmp_dir / "helper"
        src_dir = helper_dir / "src"
        src_dir.mkdir(parents=True, exist_ok=True)
        target_dir = tmp_dir / "target"

        cargo_toml = (
            "# SPDX-FileCopyrightText: 2026 MeloPresto LLC\n"
            "# SPDX-License-Identifier: Apache-2.0\n\n"
            "[package]\n"
            'name = "melo-mts-encode-helper"\n'
            'version = "0.1.0"\n'
            'edition = "2021"\n\n'
            "[workspace]\n\n"
            "[dependencies]\n"
            f"melo-midi = {{ path = {json.dumps(melo_midi_path)} }}\n"
            f"melo-realtime-export = {{ path = {json.dumps(melo_export_path)} }}\n"
        )
        (helper_dir / "Cargo.toml").write_text(cargo_toml, encoding="utf-8")
        (src_dir / "main.rs").write_text(MTS_HELPER_MAIN_RS, encoding="utf-8")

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
        write_command_log(
            logs_dir / "mts_helper_build.log",
            build_cmd,
            helper_dir,
            build_proc.returncode,
            build_proc.stdout,
            build_proc.stderr,
        )
        if build_proc.returncode != 0:
            raise RuntimeError(
                f"MTS helper build failed (exit {build_proc.returncode}): {build_proc.stderr.strip()}"
            )

        exe_suffix = ".exe" if os.name == "nt" else ""
        exe_name = f"melo-mts-encode-helper{exe_suffix}"
        exe_path = target_dir / "debug" / exe_name
        if not exe_path.is_file():
            matches = [p for p in target_dir.rglob(exe_name) if p.is_file()]
            if matches:
                exe_path = matches[0]
            else:
                raise RuntimeError(f"Expected MTS helper binary not found under {target_dir}")

        stdin_line = f"{device_id} {tuning_program} {key} {target_hz:.12f}\n"
        run_cmd = [str(exe_path)]
        run_proc = subprocess.run(
            run_cmd,
            cwd=str(helper_dir),
            input=stdin_line,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        write_command_log(
            logs_dir / "mts_helper_encode.log",
            run_cmd,
            helper_dir,
            run_proc.returncode,
            run_proc.stdout,
            run_proc.stderr,
            stdin_text=stdin_line,
        )
        if run_proc.returncode != 0:
            raise RuntimeError(
                f"MTS helper encode failed (exit {run_proc.returncode}): {run_proc.stderr.strip()}"
            )

        hex_tokens = run_proc.stdout.strip().split()
        raw_bytes = bytes(int(tok, 16) for tok in hex_tokens)
        if len(raw_bytes) != 12 or raw_bytes[0] != 0xF0 or raw_bytes[-1] != 0xF7:
            raise RuntimeError(f"Unexpected MTS Single Note byte sequence: {run_proc.stdout.strip()}")
        return raw_bytes
    finally:
        # Ignore transient antivirus/indexer file locks on newly built Windows binaries.
        shutil.rmtree(tmp_dir, ignore_errors=True)


def render_with_fluidsynth(
    fluidsynth_exe: str,
    soundfont_path: Path,
    midi_path: Path,
    wav_path: Path,
    sample_rate: int,
    log_path: Path,
) -> None:
    """Render an SMF offline to 16-bit PCM WAV using FluidSynth."""
    # Disable reverb (-R 0) and chorus (-C 0) so release-tail silence and pitch
    # measurements reflect the SoundFont voices directly without artificial tail
    # smear or chorus detuning.
    cmd = [
        fluidsynth_exe,
        "-ni",
        "-R",
        "0",
        "-C",
        "0",
        "-T",
        "wav",
        "-O",
        "s16",
        "-F",
        str(wav_path),
        "-r",
        str(sample_rate),
        str(soundfont_path),
        str(midi_path),
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    write_command_log(log_path, cmd, None, proc.returncode, proc.stdout, proc.stderr)
    if proc.returncode != 0:
        raise RuntimeError(
            f"FluidSynth render failed for {midi_path.name} (exit {proc.returncode}): {proc.stderr.strip()}"
        )
    if not wav_path.is_file() or wav_path.stat().st_size < 44:
        raise RuntimeError(f"FluidSynth did not produce a valid WAV file at {wav_path}")


class SynthRenderer:
    """Abstract offline MIDI-to-WAV synthesizer renderer."""

    renderer_id: str = ""
    display_name: str = ""
    version_check_key: str = "synthesizer_version"
    allows_early_eof_after_silence: bool = False

    def check_version(self, logs_dir: Path) -> tuple[bool, str | None, dict[str, Any]]:
        raise NotImplementedError

    def prepare_assets(self, out_dir: Path, logs_dir: Path) -> tuple[bool, dict[str, Any]]:
        raise NotImplementedError

    def render(self, midi_path: Path, wav_path: Path, sample_rate: int, log_path: Path) -> None:
        raise NotImplementedError

    def midi_port_version_hint(self, synth_version: str) -> str:
        return "2.0"

    def cleanup(self) -> None:
        return None


class FluidSynthRenderer(SynthRenderer):
    renderer_id = "fluidsynth"
    display_name = "FluidSynth"
    version_check_key = "fluidsynth_version"
    allows_early_eof_after_silence = False

    def __init__(self, fluidsynth_exe: str, soundfont_path: Path) -> None:
        self.fluidsynth_exe = fluidsynth_exe
        self.soundfont_path = soundfont_path

    def check_version(self, logs_dir: Path) -> tuple[bool, str | None, dict[str, Any]]:
        return check_fluidsynth_version(self.fluidsynth_exe, logs_dir)

    def prepare_assets(self, out_dir: Path, logs_dir: Path) -> tuple[bool, dict[str, Any]]:
        return check_soundfont(self.soundfont_path)

    def render(self, midi_path: Path, wav_path: Path, sample_rate: int, log_path: Path) -> None:
        render_with_fluidsynth(
            self.fluidsynth_exe,
            self.soundfont_path,
            midi_path,
            wav_path,
            sample_rate,
            log_path,
        )

    def midi_port_version_hint(self, synth_version: str) -> str:
        return synth_version


class TimidityRenderer(SynthRenderer):
    renderer_id = "timidity"
    display_name = "TiMidity++"
    version_check_key = "timidity_version"
    # TiMidity++ stops rendering once all active voices decay to zero plus its
    # 1.0 s PLAY_INTERLEAVE_SEC silence tail, rather than padding out to the
    # SMF End-of-Track delta tick.
    allows_early_eof_after_silence = True

    def __init__(
        self,
        timidity_exe: str,
        soundfont_path: Path | None,
        config_path: Path | None,
    ) -> None:
        self.timidity_exe = timidity_exe
        self.soundfont_path = soundfont_path
        self.user_config_path = config_path
        self.effective_config_path: Path | None = None

    def check_version(self, logs_dir: Path) -> tuple[bool, str | None, dict[str, Any]]:
        return check_timidity_version(self.timidity_exe, logs_dir)

    def prepare_assets(self, out_dir: Path, logs_dir: Path) -> tuple[bool, dict[str, Any]]:
        if self.user_config_path is not None:
            cfg_ok, cfg_info = check_timidity_config(self.user_config_path)
            if self.soundfont_path is not None:
                sf_ok, sf_info = check_soundfont(self.soundfont_path)
                cfg_info["soundfont"] = sf_info
                cfg_ok = cfg_ok and sf_ok
                cfg_info["passed"] = cfg_ok
            if cfg_ok:
                self.effective_config_path = self.user_config_path
            return cfg_ok, cfg_info

        if self.soundfont_path is None:
            return False, {
                "passed": False,
                "error": "Either --soundfont or --timidity-config is required for TiMidity++.",
            }

        sf_ok, sf_info = check_soundfont(self.soundfont_path)
        if sf_ok:
            generated_cfg = out_dir / "timidity.cfg"
            sf_cfg_path = strip_win_extended_prefix(self.soundfont_path)
            generated_cfg.write_text(
                "# Generated by run_hosted_synth_conformance.py\n"
                f'soundfont "{sf_cfg_path}" order=0\n',
                encoding="utf-8",
            )
            self.effective_config_path = generated_cfg
            sf_info["timidity_config"] = str(generated_cfg)
        return sf_ok, sf_info

    def render(self, midi_path: Path, wav_path: Path, sample_rate: int, log_path: Path) -> None:
        if self.effective_config_path is None:
            raise RuntimeError("TiMidity++ configuration was not prepared before rendering.")
        # -id selects the non-interactive dumb interface; -Ow1sS writes 16-bit
        # signed linear stereo PCM WAV; --reverb=0 and --chorus=0 disable
        # effects; --temper-control=yes ensures MIDI Tuning Standard SysEx
        # handling is enabled; --preserve-silence preserves leading silence so
        # event timestamps align with the SMF timeline.
        cmd = [
            self.timidity_exe,
            "-id",
            "-c",
            strip_win_extended_prefix(self.effective_config_path),
            "-Ow1sS",
            "-s",
            str(sample_rate),
            "--reverb=0",
            "--chorus=0",
            "--temper-control=yes",
            "--preserve-silence",
            "-o",
            strip_win_extended_prefix(wav_path),
            strip_win_extended_prefix(midi_path),
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        write_command_log(log_path, cmd, None, proc.returncode, proc.stdout, proc.stderr)
        if proc.returncode != 0:
            raise RuntimeError(
                f"TiMidity++ render failed for {midi_path.name} (exit {proc.returncode}): {proc.stderr.strip()}"
            )
        if not wav_path.is_file() or wav_path.stat().st_size < 44:
            raise RuntimeError(f"TiMidity++ did not produce a valid WAV file at {wav_path}")


class GervillRenderer(SynthRenderer):
    renderer_id = "gervill"
    display_name = "OpenJDK Gervill"
    version_check_key = "gervill_version"
    allows_early_eof_after_silence = False

    def __init__(self, java_exe: str, javac_exe: str | None, soundfont_path: Path) -> None:
        self.java_exe = java_exe
        self.javac_exe = javac_exe
        self.soundfont_path = soundfont_path
        self._build_dir: Path | None = None

    def _ensure_helper_compiled(self, logs_dir: Path) -> Path:
        if self._build_dir is not None:
            return self._build_dir
        if not self.javac_exe:
            raise RuntimeError("javac executable not found (pass --javac or ensure JDK bin is on PATH)")
        build_dir = Path(tempfile.mkdtemp(prefix="melo-gervill-helper-"))
        src_path = build_dir / "MeloGervillRender.java"
        src_path.write_text(GERVILL_HELPER_JAVA, encoding="utf-8")
        cmd = [
            self.javac_exe,
            "--add-exports=java.desktop/com.sun.media.sound=ALL-UNNAMED",
            "-d",
            str(build_dir),
            str(src_path),
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        write_command_log(logs_dir / "gervill_helper_build.log", cmd, build_dir, proc.returncode, proc.stdout, proc.stderr)
        if proc.returncode != 0:
            shutil.rmtree(build_dir, ignore_errors=True)
            raise RuntimeError(f"Gervill helper compilation failed (exit {proc.returncode}): {proc.stderr.strip()}")
        self._build_dir = build_dir
        return build_dir

    def _java_cmd(self, build_dir: Path, *args: str) -> list[str]:
        return [
            self.java_exe,
            "-Djava.awt.headless=true",
            "--add-exports=java.desktop/com.sun.media.sound=ALL-UNNAMED",
            "-cp",
            str(build_dir),
            "MeloGervillRender",
            *args,
        ]

    def check_version(self, logs_dir: Path) -> tuple[bool, str | None, dict[str, Any]]:
        try:
            build_dir = self._ensure_helper_compiled(logs_dir)
        except Exception as exc:
            return False, None, {
                "passed": False,
                "synthesizer": "gervill",
                "returncode": -1,
                "version": None,
                "error": str(exc),
                "log": "logs/gervill_helper_build.log",
            }
        cmd = self._java_cmd(build_dir, "info")
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        except OSError as exc:
            write_command_log(logs_dir / "gervill_version.log", cmd, None, -1, "", str(exc))
            return False, None, {
                "passed": False,
                "synthesizer": "gervill",
                "returncode": -1,
                "version": None,
                "error": str(exc),
                "log": "logs/gervill_version.log",
            }
        write_command_log(logs_dir / "gervill_version.log", cmd, None, proc.returncode, proc.stdout, proc.stderr)

        parsed: dict[str, str] = {}
        for line in proc.stdout.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                parsed[k.strip()] = v.strip()

        synth_name = parsed.get("synthesizer")
        synth_ver = parsed.get("version")
        java_ver = parsed.get("java_version")
        version_str = f"{synth_ver} (Java {java_ver})" if synth_ver and java_ver else synth_ver
        passed = proc.returncode == 0 and synth_name == "Gervill" and version_str is not None
        return passed, version_str, {
            "passed": passed,
            "synthesizer": "gervill",
            "returncode": proc.returncode,
            "device_name": synth_name,
            "device_vendor": parsed.get("vendor"),
            "device_version": synth_ver,
            "java_version": java_ver,
            "java_vendor": parsed.get("java_vendor"),
            "version": version_str,
            "log": "logs/gervill_version.log",
        }

    def prepare_assets(self, out_dir: Path, logs_dir: Path) -> tuple[bool, dict[str, Any]]:
        return check_soundfont(self.soundfont_path)

    def render(self, midi_path: Path, wav_path: Path, sample_rate: int, log_path: Path) -> None:
        build_dir = self._ensure_helper_compiled(log_path.parent)
        cmd = self._java_cmd(
            build_dir,
            "render",
            strip_win_extended_prefix(self.soundfont_path),
            strip_win_extended_prefix(midi_path),
            strip_win_extended_prefix(wav_path),
            str(sample_rate),
        )
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        write_command_log(log_path, cmd, None, proc.returncode, proc.stdout, proc.stderr)
        if proc.returncode != 0:
            raise RuntimeError(
                f"OpenJDK Gervill render failed for {midi_path.name} (exit {proc.returncode}): {proc.stderr.strip()}"
            )
        if not wav_path.is_file() or wav_path.stat().st_size < 44:
            raise RuntimeError(f"OpenJDK Gervill did not produce a valid WAV file at {wav_path}")

    def cleanup(self) -> None:
        if self._build_dir is not None:
            shutil.rmtree(self._build_dir, ignore_errors=True)
            self._build_dir = None


def measure_release_tail(
    mono: list[float],
    sample_rate: int,
    release_s: float,
    nominal_start_s: float,
    nominal_end_s: float,
    allows_early_eof: bool,
) -> dict[str, Any]:
    """Measure post-release tail levels.

    When the rendered WAV covers [nominal_start_s, nominal_end_s] (FluidSynth,
    Gervill, or long-tail renders), measure that exact window. For synthesizers
    such as TiMidity++ that stop writing once all voices have decayed plus an
    interleave silence tail, verify that at least 0.70 s of audio follows
    release_s and measure the final 0.50 s window before EOF.
    """
    duration_s = len(mono) / sample_rate
    if duration_s >= nominal_end_s or not allows_early_eof:
        return window_levels_dbfs(mono, sample_rate, nominal_start_s, nominal_end_s)

    min_duration_s = release_s + 0.70
    if duration_s < min_duration_s:
        raise ValueError(
            f"Rendered audio ended too early ({duration_s:.3f}s < {min_duration_s:.3f}s) "
            f"to evaluate release tail after {release_s:.2f}s"
        )
    tail_end_s = round(duration_s - 0.05, 3)
    tail_start_s = round(max(release_s + 0.50, tail_end_s - 0.50), 3)
    result = window_levels_dbfs(mono, sample_rate, tail_start_s, tail_end_s)
    result["early_eof_adapted"] = True
    return result


def evaluate_lifecycle(
    active: dict[str, Any],
    tail: dict[str, Any],
) -> tuple[bool, float | None]:
    """Evaluate active-level non-silence and post-release tail silence/attenuation."""
    active_rms = active["rms_dbfs"]
    tail_rms = tail["rms_dbfs"]
    active_ok = active_rms is not None and active_rms > MIN_ACTIVE_RMS_DBFS

    if tail_rms is None:
        # Exact digital zero in the release tail.
        attenuation_db = None
        tail_ok = True
    else:
        attenuation_db = round(active_rms - tail_rms, 3) if active_rms is not None else None
        tail_ok = tail_rms <= SILENCE_THRESHOLD_DBFS or (
            attenuation_db is not None and attenuation_db >= MIN_TAIL_ATTENUATION_DB
        )

    return (active_ok and tail_ok), attenuation_db


def collect_packets(response: dict[str, Any], op_name: str) -> list[bytes]:
    """Extract raw packet byte sequences for a given event op from midi_port_bytes output."""
    packets: list[bytes] = []
    for ev in response.get("events", []):
        if ev.get("op") != op_name:
            continue
        if ev.get("refused") is not None:
            raise RuntimeError(f"Event {op_name} refused by midi_port_bytes: {ev['refused']}")
        for pkt in ev.get("packets", []):
            packets.append(bytes(pkt["bytes"]))
    return packets


def resolve_javac_for_java(java_exe: str, explicit_javac: str | None) -> str | None:
    """Resolve javac from --javac, alongside --java, or on PATH."""
    if explicit_javac:
        return resolve_executable(explicit_javac) or explicit_javac
    java_path = Path(java_exe)
    javac_name = "javac.exe" if os.name == "nt" else "javac"
    sibling = java_path.parent / javac_name
    if sibling.is_file():
        return os.path.abspath(str(sibling))
    return resolve_executable("javac")


def build_renderer(args: argparse.Namespace) -> SynthRenderer:
    """Instantiate the selected synthesizer renderer from CLI arguments."""
    if args.renderer == "fluidsynth":
        if not args.fluidsynth:
            raise ValueError("--fluidsynth is required when --renderer=fluidsynth")
        if not args.soundfont:
            raise ValueError("--soundfont is required when --renderer=fluidsynth")
        fluidsynth_exe = resolve_executable(args.fluidsynth) or args.fluidsynth
        return FluidSynthRenderer(fluidsynth_exe, Path(args.soundfont).resolve())

    if args.renderer == "timidity":
        timidity_arg = args.timidity or "timidity"
        timidity_exe = resolve_executable(timidity_arg) or timidity_arg
        if not args.soundfont and not args.timidity_config:
            raise ValueError("Either --soundfont or --timidity-config is required when --renderer=timidity")
        sf_path = Path(args.soundfont).resolve() if args.soundfont else None
        cfg_path = Path(args.timidity_config).resolve() if args.timidity_config else None
        return TimidityRenderer(timidity_exe, sf_path, cfg_path)

    if args.renderer == "gervill":
        if not args.soundfont:
            raise ValueError("--soundfont is required when --renderer=gervill")
        java_arg = args.java or "java"
        java_exe = resolve_executable(java_arg) or java_arg
        javac_exe = resolve_javac_for_java(java_exe, args.javac)
        return GervillRenderer(java_exe, javac_exe, Path(args.soundfont).resolve())

    raise ValueError(f"Unsupported renderer: {args.renderer}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run hosted external synthesizer conformance checks."
    )
    parser.add_argument(
        "--renderer",
        choices=SUPPORTED_RENDERERS,
        default="fluidsynth",
        help="Offline synthesizer renderer to test (default: fluidsynth).",
    )
    parser.add_argument(
        "--fluidsynth",
        help="Path or name of the fluidsynth executable (required when --renderer=fluidsynth).",
    )
    parser.add_argument(
        "--timidity",
        default="timidity",
        help="Path or name of the timidity executable (default: timidity).",
    )
    parser.add_argument(
        "--timidity-config",
        help="Optional TiMidity++ .cfg file (otherwise a temporary config loading --soundfont is generated).",
    )
    parser.add_argument(
        "--java",
        default="java",
        help="Path or name of the java executable for OpenJDK Gervill (default: java).",
    )
    parser.add_argument(
        "--javac",
        help="Optional path or name of the javac executable for OpenJDK Gervill (auto-detected beside --java or on PATH).",
    )
    parser.add_argument(
        "--soundfont",
        help="Path to a General MIDI .sf2 SoundFont (required for fluidsynth/gervill, and for timidity without --timidity-config).",
    )
    parser.add_argument("--out", required=True, help="Output directory for conformance.json, logs, MIDI, and WAVs.")
    parser.add_argument("--program", type=int, default=0, help="GM program number on channel 0 (default: 0).")
    parser.add_argument("--sample-rate", type=int, default=44100, help="Audio render sample rate in Hz (default: 44100).")
    args = parser.parse_args()

    try:
        renderer = build_renderer(args)
    except ValueError as exc:
        parser.error(str(exc))

    repo_root = find_repo_root()
    out_dir = Path(args.out).resolve()
    logs_dir = out_dir / "logs"
    midi_dir = out_dir / "midi"
    wav_dir = out_dir / "wav"
    for directory in (out_dir, logs_dir, midi_dir, wav_dir):
        directory.mkdir(parents=True, exist_ok=True)

    cargo_env = dict(os.environ)
    cargo_env.setdefault("CARGO_PROFILE_DEV_DEBUG", "0")
    cargo_env.setdefault("CARGO_INCREMENTAL", "0")

    checks: dict[str, Any] = {}
    profile_check: dict[str, Any] = {}
    mts_message_record: dict[str, Any] = {}
    synth_version: str | None = None
    asset_info: dict[str, Any] = {}
    errors: list[str] = []

    try:
        # 1. Synthesizer version check.
        synth_ok, synth_version, version_check = renderer.check_version(logs_dir)
        checks[renderer.version_check_key] = version_check
        if not synth_ok:
            errors.append(f"{renderer.display_name} failed to run or did not report a version.")

        # 2. SoundFont / patch asset integrity check.
        asset_ok, asset_info = renderer.prepare_assets(out_dir, logs_dir)
        checks["soundfont"] = asset_info
        if not asset_ok:
            errors.append(f"SoundFont/config validation failed for {renderer.display_name}.")

        # 3. Profile check + production MIDI 1.0 route via midi_port_bytes.
        profile_file_info = inspect_fluidsynth_profile(repo_root)
        chord_response: dict[str, Any] | None = None
        single_response: dict[str, Any] | None = None

        if synth_ok and synth_version:
            try:
                port_version = renderer.midi_port_version_hint(synth_version)
                chord_events = [
                    {"op": "setup"},
                    {"op": "note_start", "voice": 1, "frequency_hz": CHORD_FREQUENCIES_HZ[0], "strength": 0.9},
                    {"op": "note_start", "voice": 2, "frequency_hz": CHORD_FREQUENCIES_HZ[1], "strength": 0.9},
                    {"op": "note_start", "voice": 3, "frequency_hz": CHORD_FREQUENCIES_HZ[2], "strength": 0.9},
                    {"op": "note_end", "voice": 1},
                    {"op": "note_end", "voice": 2},
                    {"op": "note_end", "voice": 3},
                    {"op": "reset"},
                ]
                chord_response = run_midi_port_bytes(
                    repo_root, port_version, chord_events, logs_dir / "midi_port_bytes_chord.log", cargo_env
                )

                single_events = [
                    {"op": "setup"},
                    {"op": "note_start", "voice": 1, "frequency_hz": REFERENCE_A4_HZ, "strength": 0.9},
                    {"op": "note_end", "voice": 1},
                    {"op": "reset"},
                ]
                single_response = run_midi_port_bytes(
                    repo_root, port_version, single_events, logs_dir / "midi_port_bytes_single.log", cargo_env
                )

                chord_route_ok = (
                    chord_response.get("profile") == "fluidsynth-2"
                    and chord_response.get("mode") == "LegacyMidi1Basic"
                    and all(ev.get("refused") is None for ev in chord_response.get("events", []))
                )
                single_route_ok = (
                    single_response.get("profile") == "fluidsynth-2"
                    and single_response.get("mode") == "LegacyMidi1Basic"
                    and all(ev.get("refused") is None for ev in single_response.get("events", []))
                )
                profile_check = {
                    **profile_file_info,
                    "selected_profile": chord_response.get("profile"),
                    "selected_mode": chord_response.get("mode"),
                    "chord_route_ok": chord_route_ok,
                    "single_route_ok": single_route_ok,
                    "passed": bool(profile_file_info["passed"] and chord_route_ok and single_route_ok),
                }
            except Exception as exc:
                errors.append(f"midi_port_bytes route check failed: {exc}")
                profile_check = {
                    **profile_file_info,
                    "passed": False,
                    "error": str(exc),
                }
        else:
            profile_check = {
                **profile_file_info,
                "passed": False,
                "error": f"Skipped due to {renderer.display_name} check failure.",
            }

        checks["profile_and_midi1_route"] = profile_check

        # 4. Production MTS Single Note Tuning Change encoding (+50 cents on key 69).
        target_tuned_hz = REFERENCE_A4_HZ * (2.0 ** (MTS_TARGET_SHIFT_CENTS / 1200.0))
        mts_bytes: bytes | None = None
        try:
            mts_bytes = encode_mts_single_note_production(
                repo_root=repo_root,
                device_id=0x7F,
                tuning_program=0,
                key=69,
                target_hz=target_tuned_hz,
                logs_dir=logs_dir,
                cargo_env=cargo_env,
            )
            mts_message_record = {
                "device_id": 0x7F,
                "tuning_program": 0,
                "key": 69,
                "requested_shift_cents": MTS_TARGET_SHIFT_CENTS,
                "target_hz": round(target_tuned_hz, 6),
                "bytes": list(mts_bytes),
                "hex": " ".join(f"{b:02X}" for b in mts_bytes),
                "passed": True,
            }
        except Exception as exc:
            errors.append(f"MTS encoder helper failed: {exc}")
            mts_message_record = {"passed": False, "error": str(exc)}

        checks["mts_encoder"] = mts_message_record

        program_change = bytes([0xC0, args.program & 0x7F])

        # 5. Chord lifecycle render & check.
        if synth_ok and asset_ok and chord_response is not None:
            try:
                chord_setup = collect_packets(chord_response, "setup")
                chord_on = collect_packets(chord_response, "note_start")
                chord_off = collect_packets(chord_response, "note_end")
                chord_reset = collect_packets(chord_response, "reset")

                if len(chord_on) != 3 or len(chord_off) != 3:
                    raise RuntimeError(
                        f"Expected 3 note_start and 3 note_end packets, got {len(chord_on)}/{len(chord_off)}"
                    )

                smf_events: list[tuple[int, bytes]] = [(0, program_change)]
                smf_events.extend((0, pkt) for pkt in chord_setup)
                smf_events.extend((seconds_to_ticks(0.10), pkt) for pkt in chord_on)
                smf_events.extend((seconds_to_ticks(1.30), pkt) for pkt in chord_off)
                smf_events.extend((seconds_to_ticks(1.35), pkt) for pkt in chord_reset)

                chord_mid = midi_dir / "chord.mid"
                chord_wav = wav_dir / "chord.wav"
                chord_mid.write_bytes(build_smf_format0(smf_events, end_tick=seconds_to_ticks(4.50)))
                renderer.render(chord_mid, chord_wav, args.sample_rate, logs_dir / "render_chord.log")

                sr, mono = load_wav_mono(chord_wav)
                active = window_levels_dbfs(mono, sr, 0.20, 1.25)
                tail = measure_release_tail(
                    mono,
                    sr,
                    release_s=1.30,
                    nominal_start_s=3.50,
                    nominal_end_s=4.40,
                    allows_early_eof=renderer.allows_early_eof_after_silence,
                )
                passed, attenuation_db = evaluate_lifecycle(active, tail)
                checks["chord_lifecycle"] = {
                    "passed": passed,
                    "frequencies_hz": list(CHORD_FREQUENCIES_HZ),
                    "note_on_packets": [list(p) for p in chord_on],
                    "note_off_packets": [list(p) for p in chord_off],
                    "duration_s": round(len(mono) / sr, 3),
                    "active": active,
                    "release_tail": tail,
                    "attenuation_db": attenuation_db,
                    "tolerances": {
                        "min_active_rms_dbfs": MIN_ACTIVE_RMS_DBFS,
                        "silence_threshold_dbfs": SILENCE_THRESHOLD_DBFS,
                        "min_tail_attenuation_db": MIN_TAIL_ATTENUATION_DB,
                    },
                    "artifacts": {
                        "midi": "midi/chord.mid",
                        "wav": "wav/chord.wav",
                        "log": "logs/render_chord.log",
                    },
                }
            except Exception as exc:
                errors.append(f"Chord lifecycle check failed: {exc}")
                checks["chord_lifecycle"] = {"passed": False, "error": str(exc)}
        else:
            checks["chord_lifecycle"] = {"passed": False, "error": "Skipped due to prerequisite failure."}

        # 6. Single-note untuned render & release tail check.
        untuned_mono: list[float] | None = None
        untuned_sr = args.sample_rate
        single_setup: list[bytes] = []
        single_on: list[bytes] = []
        single_off: list[bytes] = []
        single_reset: list[bytes] = []

        if synth_ok and asset_ok and single_response is not None:
            try:
                single_setup = collect_packets(single_response, "setup")
                single_on = collect_packets(single_response, "note_start")
                single_off = collect_packets(single_response, "note_end")
                single_reset = collect_packets(single_response, "reset")

                if len(single_on) != 1 or len(single_off) != 1:
                    raise RuntimeError(
                        f"Expected 1 note_start and 1 note_end packet, got {len(single_on)}/{len(single_off)}"
                    )

                smf_events = [(0, program_change)]
                smf_events.extend((0, pkt) for pkt in single_setup)
                smf_events.extend((seconds_to_ticks(0.10), pkt) for pkt in single_on)
                smf_events.extend((seconds_to_ticks(1.60), pkt) for pkt in single_off)
                smf_events.extend((seconds_to_ticks(1.65), pkt) for pkt in single_reset)

                untuned_mid = midi_dir / "single_untuned_a4.mid"
                untuned_wav = wav_dir / "single_untuned_a4.wav"
                untuned_mid.write_bytes(build_smf_format0(smf_events, end_tick=seconds_to_ticks(4.80)))
                renderer.render(
                    untuned_mid,
                    untuned_wav,
                    args.sample_rate,
                    logs_dir / "render_single_untuned.log",
                )

                untuned_sr, untuned_mono = load_wav_mono(untuned_wav)
                active = window_levels_dbfs(untuned_mono, untuned_sr, 0.20, 1.50)
                tail = measure_release_tail(
                    untuned_mono,
                    untuned_sr,
                    release_s=1.60,
                    nominal_start_s=3.80,
                    nominal_end_s=4.70,
                    allows_early_eof=renderer.allows_early_eof_after_silence,
                )
                passed, attenuation_db = evaluate_lifecycle(active, tail)
                checks["single_note_release"] = {
                    "passed": passed,
                    "frequency_hz": REFERENCE_A4_HZ,
                    "note_on_packets": [list(p) for p in single_on],
                    "note_off_packets": [list(p) for p in single_off],
                    "duration_s": round(len(untuned_mono) / untuned_sr, 3),
                    "active": active,
                    "release_tail": tail,
                    "attenuation_db": attenuation_db,
                    "tolerances": {
                        "min_active_rms_dbfs": MIN_ACTIVE_RMS_DBFS,
                        "silence_threshold_dbfs": SILENCE_THRESHOLD_DBFS,
                        "min_tail_attenuation_db": MIN_TAIL_ATTENUATION_DB,
                    },
                    "artifacts": {
                        "midi": "midi/single_untuned_a4.mid",
                        "wav": "wav/single_untuned_a4.wav",
                        "log": "logs/render_single_untuned.log",
                    },
                }
            except Exception as exc:
                errors.append(f"Single-note release check failed: {exc}")
                checks["single_note_release"] = {"passed": False, "error": str(exc)}
        else:
            checks["single_note_release"] = {"passed": False, "error": "Skipped due to prerequisite failure."}

        # 7. MTS Single Note Tuning (+50 cents on key 69) render & pitch check.
        if synth_ok and asset_ok and untuned_mono is not None and mts_bytes is not None and single_on and single_off:
            try:
                smf_events = [(0, program_change)]
                smf_events.extend((0, pkt) for pkt in single_setup)
                # Activate tuning bank 0 / program 0 on channel 0 via standard MTS RPNs.
                for idx, rpn_msg in enumerate(rpn_select_tuning_bank_program(channel=0, bank=0, program=0)):
                    smf_events.append((20 + idx * 2, rpn_msg))
                # Send production-encoded MTS Single Note Tuning Change before Note On.
                smf_events.append((seconds_to_ticks(0.05), mts_bytes))
                smf_events.extend((seconds_to_ticks(0.10), pkt) for pkt in single_on)
                smf_events.extend((seconds_to_ticks(1.60), pkt) for pkt in single_off)
                smf_events.extend((seconds_to_ticks(1.65), pkt) for pkt in single_reset)

                tuned_mid = midi_dir / "single_mts_plus50c.mid"
                tuned_wav = wav_dir / "single_mts_plus50c.wav"
                tuned_mid.write_bytes(build_smf_format0(smf_events, end_tick=seconds_to_ticks(4.80)))
                renderer.render(
                    tuned_mid,
                    tuned_wav,
                    args.sample_rate,
                    logs_dir / "render_single_mts.log",
                )

                tuned_sr, tuned_mono = load_wav_mono(tuned_wav)
                tuned_active = window_levels_dbfs(tuned_mono, tuned_sr, 0.20, 1.50)
                tuned_tail = measure_release_tail(
                    tuned_mono,
                    tuned_sr,
                    release_s=1.60,
                    nominal_start_s=3.80,
                    nominal_end_s=4.70,
                    allows_early_eof=renderer.allows_early_eof_after_silence,
                )
                tuned_lifecycle_ok, tuned_attenuation_db = evaluate_lifecycle(tuned_active, tuned_tail)

                untuned_f0 = estimate_f0_autocorr(untuned_mono, untuned_sr, start_s=0.25, end_s=1.45)
                tuned_f0 = estimate_f0_autocorr(tuned_mono, tuned_sr, start_s=0.25, end_s=1.45)

                untuned_hz = untuned_f0["frequency_hz"]
                tuned_hz = tuned_f0["frequency_hz"]
                untuned_error_cents = 1200.0 * math.log2(untuned_hz / REFERENCE_A4_HZ)
                measured_shift_cents = 1200.0 * math.log2(tuned_hz / untuned_hz)
                shift_error_cents = measured_shift_cents - MTS_TARGET_SHIFT_CENTS

                untuned_ok = abs(untuned_error_cents) <= UNTUNED_A4_TOLERANCE_CENTS
                shift_ok = abs(shift_error_cents) <= MTS_SHIFT_TOLERANCE_CENTS
                passed = bool(tuned_lifecycle_ok and untuned_ok and shift_ok)

                checks["mts_tuning"] = {
                    "passed": passed,
                    "requested_shift_cents": MTS_TARGET_SHIFT_CENTS,
                    "reference_a4_hz": REFERENCE_A4_HZ,
                    "target_tuned_hz": round(target_tuned_hz, 4),
                    "untuned_estimation": untuned_f0,
                    "tuned_estimation": tuned_f0,
                    "untuned_error_cents": round(untuned_error_cents, 3),
                    "measured_shift_cents": round(measured_shift_cents, 3),
                    "shift_error_cents": round(shift_error_cents, 3),
                    "untuned_within_tolerance": untuned_ok,
                    "shift_within_tolerance": shift_ok,
                    "tuned_lifecycle_passed": tuned_lifecycle_ok,
                    "tuned_active": tuned_active,
                    "tuned_release_tail": tuned_tail,
                    "tuned_attenuation_db": tuned_attenuation_db,
                    "tolerances": {
                        "untuned_a4_cents": UNTUNED_A4_TOLERANCE_CENTS,
                        "shift_cents": MTS_SHIFT_TOLERANCE_CENTS,
                    },
                    "artifacts": {
                        "midi": "midi/single_mts_plus50c.mid",
                        "wav": "wav/single_mts_plus50c.wav",
                        "log": "logs/render_single_mts.log",
                    },
                }
            except Exception as exc:
                errors.append(f"MTS tuning check failed: {exc}")
                checks["mts_tuning"] = {"passed": False, "error": str(exc)}
        else:
            checks["mts_tuning"] = {"passed": False, "error": "Skipped due to prerequisite failure."}
    finally:
        renderer.cleanup()

    overall_pass = all(bool(item.get("passed")) for item in checks.values()) and not errors

    report: dict[str, Any] = {
        "schema_version": "1.1.0",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "runner_os": os.environ.get("RUNNER_OS") or platform.system(),
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "synthesizer": renderer.renderer_id,
        "synthesizer_display_name": renderer.display_name,
        "synthesizer_version": synth_version,
        "gm_program": args.program,
        "sample_rate_hz": args.sample_rate,
        "soundfont": asset_info,
        "profile_check": profile_check,
        "mts_message": mts_message_record,
        "checks": checks,
        "errors": errors,
        "overall_pass": overall_pass,
    }
    if renderer.renderer_id == "fluidsynth":
        report["fluidsynth_version"] = synth_version

    report_path = out_dir / "conformance.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Print concise human-readable summary.
    print(f"Hosted synthesizer conformance ({renderer.display_name}): {'PASS' if overall_pass else 'FAIL'}")
    print(f"  Runner OS / Platform: {report['runner_os']} / {report['platform']}")
    print(f"  Synthesizer:          {renderer.display_name} {synth_version or 'unknown'}")
    print(f"  SoundFont SHA-256:    {asset_info.get('sha256', 'n/a')}")
    for name, result in checks.items():
        status = "PASS" if result.get("passed") else "FAIL"
        detail = ""
        if name == renderer.version_check_key:
            detail = f"version={result.get('version')}"
        elif name == "soundfont":
            if "riff_sfbk_header_valid" in result:
                detail = f"size={result.get('size_bytes')} bytes, riff_sfbk={result.get('riff_sfbk_header_valid')}"
            else:
                detail = f"path={result.get('path')}, size={result.get('size_bytes')} bytes"
        elif name == "profile_and_midi1_route":
            detail = (
                f"profile={result.get('selected_profile')}, mode={result.get('selected_mode')}, "
                f"mts={result.get('declares_microtuning_mts')}"
            )
        elif name == "mts_encoder":
            detail = f"bytes={result.get('hex')}"
        elif name in ("chord_lifecycle", "single_note_release") and "active" in result:
            tail_dbfs = result["release_tail"]["rms_dbfs"]
            tail_str = "-inf dBFS (exact silence)" if tail_dbfs is None else f"{tail_dbfs} dBFS"
            atten_str = "+inf dB" if result["attenuation_db"] is None else f"{result['attenuation_db']} dB"
            detail = (
                f"active={result['active']['rms_dbfs']} dBFS, "
                f"tail={tail_str}, "
                f"attenuation={atten_str}"
            )
        elif name == "mts_tuning" and "measured_shift_cents" in result:
            detail = (
                f"untuned={result['untuned_estimation']['frequency_hz']} Hz "
                f"({result['untuned_error_cents']:+.2f}c), "
                f"tuned={result['tuned_estimation']['frequency_hz']} Hz, "
                f"shift={result['measured_shift_cents']:+.2f}c "
                f"(target +{MTS_TARGET_SHIFT_CENTS:.1f}c +/- {MTS_SHIFT_TOLERANCE_CENTS:.1f}c)"
            )
        elif "error" in result:
            detail = str(result["error"])
        print(f"  [{status}] {name}: {detail}")
    print(f"  Report written to: {report_path}")

    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())
