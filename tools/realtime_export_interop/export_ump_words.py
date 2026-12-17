# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("golden", type=Path)
    arguments = parser.parse_args()
    corpus = json.loads(arguments.golden.read_text(encoding="utf-8"))
    for vector in corpus["vectors"]:
        if vector["protocol"] != "MIDI 2.0":
            continue
        words: list[str] = []
        for encoded in vector["packets_hex"]:
            payload = bytes.fromhex(encoded)
            if len(payload) % 4:
                raise ValueError("UMP packet length must be divisible by four")
            words.extend(payload[offset : offset + 4].hex() for offset in range(0, len(payload), 4))
        print(vector["id"], *words)


if __name__ == "__main__":
    main()
