# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

import numpy as np


def interval(value: str) -> tuple[float, float]:
    start, end = value.split(":", maxsplit=1)
    result = (float(start), float(end))
    if result[0] < 0.0 or result[1] <= result[0]:
        raise argparse.ArgumentTypeError("interval must be START:END with END greater than START")
    return result


def decode_mono(path: Path) -> tuple[np.ndarray, int]:
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=sample_rate",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    sample_rate = int(json.loads(probe.stdout)["streams"][0]["sample_rate"])
    decode = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-f",
            "f32le",
            "pipe:1",
        ],
        check=True,
        capture_output=True,
    )
    return np.frombuffer(decode.stdout, dtype="<f4").astype(np.float64), sample_rate


def window(samples: np.ndarray, sample_rate: int, bounds: tuple[float, float]) -> np.ndarray:
    return samples[int(bounds[0] * sample_rate) : int(bounds[1] * sample_rate)]


def rms_dbfs(samples: np.ndarray) -> float:
    rms = math.sqrt(float(np.mean(samples * samples)))
    return 20.0 * math.log10(max(rms, 1.0e-30))


def fundamental(samples: np.ndarray, sample_rate: int, band: tuple[float, float]) -> float:
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(samples.size)))
    bins = np.fft.rfftfreq(samples.size, 1.0 / sample_rate)
    candidates = np.where((bins >= band[0]) & (bins <= band[1]))[0]
    peak = int(candidates[np.argmax(spectrum[candidates])])
    alpha, beta, gamma = np.log(spectrum[peak - 1 : peak + 2] + 1.0e-30)
    correction = 0.5 * (alpha - gamma) / (alpha - 2.0 * beta + gamma)
    return float((peak + correction) * sample_rate / samples.size)


def spectral_centroid(samples: np.ndarray, sample_rate: int) -> float:
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(samples.size)))
    bins = np.fft.rfftfreq(samples.size, 1.0 / sample_rate)
    return float(np.sum(bins * spectrum) / max(float(np.sum(spectrum)), 1.0e-30))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path)
    parser.add_argument("--active", required=True, type=interval)
    parser.add_argument("--band", required=True, type=interval)
    parser.add_argument("--tail", type=interval)
    arguments = parser.parse_args()
    samples, sample_rate = decode_mono(arguments.audio)
    active = window(samples, sample_rate, arguments.active)
    result: dict[str, object] = {
        "file": str(arguments.audio),
        "sha256": hashlib.sha256(arguments.audio.read_bytes()).hexdigest(),
        "sample_rate_hz": sample_rate,
        "duration_seconds": samples.size / sample_rate,
        "active_rms_dbfs": rms_dbfs(active),
        "fundamental_hz": fundamental(active, sample_rate, arguments.band),
        "spectral_centroid_hz": spectral_centroid(active, sample_rate),
        "active_peak": float(np.max(np.abs(active))),
    }
    if arguments.tail is not None:
        result["tail_rms_dbfs"] = rms_dbfs(window(samples, sample_rate, arguments.tail))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
