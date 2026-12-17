# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import argparse
import json
import socket
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("golden", type=Path)
    parser.add_argument("--port", type=int, default=57110)
    parser.add_argument("--initial-delay", type=float, default=0.5)
    arguments = parser.parse_args()
    corpus = json.loads(arguments.golden.read_text(encoding="utf-8"))
    vector = next(
        item
        for item in corpus["vectors"]
        if item["id"] == "osc-supercollider-direct-legacy-lifecycle"
    )
    packets = [bytes.fromhex(value) for value in vector["packets_hex"]]
    delays = [0.0, 0.6, 1.0]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        time.sleep(arguments.initial_delay)
        for packet, delay in zip(packets, delays, strict=True):
            time.sleep(delay)
            sender.sendto(packet, ("127.0.0.1", arguments.port))
            print(packet.hex())


if __name__ == "__main__":
    main()
