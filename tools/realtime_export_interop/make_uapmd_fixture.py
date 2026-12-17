# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import argparse
import json
import struct
import zipfile
from pathlib import Path


DELTA_CLOCKSTAMP_ZERO = 0x00400000
DELTA_CLOCKSTAMP_LEAD_IN = 0x00400180
DELTA_CLOCKSTAMP_NOTE_DURATION = 0x004000C0
DCTPQ_48 = 0x00300030
START_OF_CLIP = (0xF0200000, 0, 0, 0)
END_OF_CLIP = (0xF0210000, 0, 0, 0)
SURGE_XT_VST3_CLASS_ID = "ABCDEF019182FAEB566D624153675854"
SURGE_XT_CLAP_ID = "org.surge-synth-team.surge-xt"


def word(value: int) -> bytes:
    return struct.pack(">I", value)


def clip_bytes(
    corpus: dict[str, object], vector_id: str, delayed_packets: dict[int, int]
) -> bytes:
    vector = next(
        item
        for item in corpus["vectors"]
        if item["id"] == vector_id
    )
    packets = [bytes.fromhex(item) for item in vector["packets_hex"]]
    output = bytearray(b"SMF2CLIP")
    output.extend(word(DELTA_CLOCKSTAMP_ZERO))
    output.extend(word(DCTPQ_48))
    output.extend(word(DELTA_CLOCKSTAMP_ZERO))
    output.extend(b"".join(word(item) for item in START_OF_CLIP))
    for index, packet in enumerate(packets):
        if index == 0:
            delta = DELTA_CLOCKSTAMP_LEAD_IN
        elif index == len(packets) - 1:
            delta = DELTA_CLOCKSTAMP_NOTE_DURATION
        elif index in delayed_packets:
            delta = DELTA_CLOCKSTAMP_ZERO | delayed_packets[index]
        else:
            delta = DELTA_CLOCKSTAMP_ZERO
        output.extend(word(delta))
        output.extend(packet)
    output.extend(word(DELTA_CLOCKSTAMP_ZERO))
    output.extend(b"".join(word(item) for item in END_OF_CLIP))
    return bytes(output)


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def write_entry(archive: zipfile.ZipFile, name: str, contents: bytes) -> None:
    info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_STORED
    archive.writestr(info, contents)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("golden", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--plugin-state", type=Path)
    parser.add_argument(
        "--plugin-format", choices=("VST3", "CLAP"), default="VST3"
    )
    parser.add_argument(
        "--vector-id", default="midi2-native-note-lifecycle"
    )
    parser.add_argument(
        "--delay-before",
        action="append",
        default=[],
        metavar="PACKET:TICKS",
    )
    arguments = parser.parse_args()
    delayed_packets: dict[int, int] = {}
    for value in arguments.delay_before:
        packet, ticks = (int(part) for part in value.split(":", maxsplit=1))
        if packet < 0 or not 0 < ticks <= 0xFFFF:
            raise ValueError("delayed packet and tick count are out of range")
        delayed_packets[packet] = ticks
    corpus = json.loads(arguments.golden.read_text(encoding="utf-8"))
    project = {
        "settings": {},
        "tracks": [
            {
                "volume": 1.0,
                "graph": {
                    "graph_type": "",
                    "external_file": "graphs/track0.graph.json",
                },
                "clips": [
                    {
                        "position_samples": 0,
                        "file": "clips/melo-midi2-note-lifecycle.midi2",
                        "clip_type": "midi",
                        "tick_resolution": 48,
                    }
                ],
            }
        ],
        "master_track": {
            "volume": 1.0,
            "graph": {
                "graph_type": "",
                "external_file": "graphs/master.graph.json",
            },
            "clips": [],
        },
    }
    plugin_id = (
        SURGE_XT_CLAP_ID
        if arguments.plugin_format == "CLAP"
        else SURGE_XT_VST3_CLASS_ID
    )
    track_graph = {
        "graph_type": "",
        "plugins": [
            {
                "plugin_id": plugin_id,
                "format": arguments.plugin_format,
                "display_name": "Surge XT",
                "group_index": -1,
            }
        ],
    }
    if arguments.plugin_state:
        track_graph["plugins"][0]["state_file"] = "plugin_states/surge.state"
    master_graph = {"graph_type": "", "plugins": []}
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(arguments.output, "w") as archive:
        write_entry(archive, "project.uapmd", json_bytes(project))
        write_entry(archive, "graphs/track0.graph.json", json_bytes(track_graph))
        write_entry(archive, "graphs/master.graph.json", json_bytes(master_graph))
        write_entry(
            archive,
            "clips/melo-midi2-note-lifecycle.midi2",
            clip_bytes(corpus, arguments.vector_id, delayed_packets),
        )
        if arguments.plugin_state:
            write_entry(
                archive,
                "plugin_states/surge.state",
                arguments.plugin_state.read_bytes(),
            )


if __name__ == "__main__":
    main()
