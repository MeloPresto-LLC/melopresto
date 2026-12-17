#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Fail-closed check for Jammer's checked-in licence and notice coverage."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


REQUIRED = {
    "LICENSE": "Apache-2.0",
    "NOTICE.md": "MeloPresto Jammer",
    "Libraries/melo/NOTICE.md": "RUST_THIRD_PARTY_NOTICES.md",
    "THIRD_PARTY_NOTICES.md": "The Regents of",
    "LICENSES/Apache-2.0.txt": "Apache License",
    "LICENSES/MPL-2.0.txt": "Mozilla Public License",
    "sdk/examples/melopresto-jammer-kotlin/notices/android/NOTICE.md": "AndroidX",
    "sdk/examples/melopresto-jammer-kotlin/notices/android/Apache-2.0.txt": "Apache License",
    "sdk/examples/melopresto-jammer-kotlin/notices/android/JNA-LICENSE.txt": "Apache License",
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root.resolve()
    failures: list[str] = []
    for relative, marker in REQUIRED.items():
        path = root / relative
        if not path.is_file():
            failures.append(f"missing required notice: {relative}")
            continue
        if marker not in path.read_text(errors="replace"):
            failures.append(f"notice {relative} does not contain {marker!r}")

    allowlist = root / "tools/jammer-gradle-license-allowlist.json"
    try:
        data = json.loads(allowlist.read_text())
        if not data.get("coordinates") or not data.get("aliases"):
            failures.append("Gradle licence allowlist is empty or incomplete")
    except (OSError, json.JSONDecodeError) as error:
        failures.append(f"cannot read Gradle licence allowlist: {error}")

    if failures:
        for failure in failures:
            print(f"ERROR: {failure}", file=sys.stderr)
        return 1
    print("Jammer licence and notices check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
