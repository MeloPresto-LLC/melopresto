#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Stage the notices of the AAP host library into a MeloPresto Jammer package.

AAP is Audio Plugins For Android. MeloPresto Jammer's Android package
contains its host library, `androidaudioplugin-release.aar` of
`atsushieno/aap-core` 0.12.2, whose MIT licence asks that its copyright line
and permission text go with every copy. The library file carries no licence
text, so the texts are kept in this repository, each with the address it was
read from and its SHA-256, and this tool copies them into a package's notices
after checking that not one byte has changed.
"""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "sdk/apps/jammer-shujaa/packaging/notices/aap"


def stage(source, notices):
    """Copies the recorded texts from `source` into `notices/aap`; returns that folder."""
    record_file = Path(source) / "sources.json"
    record = json.loads(record_file.read_text())
    texts = []
    for entry in record["files"]:
        path = Path(source) / entry["file"]
        if not path.is_file():
            sys.exit(f"AAP notices: {entry['file']} is missing from {source}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            sys.exit(f"AAP notices: {entry['file']} is not the text recorded in sources.json")
        texts.append((entry["file"], data))
    output = Path(notices) / "aap"
    output.mkdir(parents=True, exist_ok=True)
    for name, data in texts:
        (output / name).write_bytes(data)
    shutil.copy2(record_file, output / "sources.json")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="the package's notices folder")
    args = parser.parse_args()
    output = stage(SOURCE, args.output)
    print(json.dumps({"passed": True, "files": sorted(path.name for path in output.iterdir()), "output": str(output)}))


if __name__ == "__main__":
    main()
