#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Reject superseded public terminology in current first-party prose."""

import re
import subprocess
from pathlib import Path


RETIRED = re.compile(r"(?<![a-z])(?:kuna|kunist|lomekuna|wavu)(?![a-z])|\bJimmy\s+Shujaa\b", re.I)
HISTORICAL_PREFIXES = ("History/", "Specs/RealTimeExport/")
# Embedded files (a page's sounds and pictures) are base64 text, not prose; their letters can spell a term by chance.
EMBEDDED_DATA = re.compile(r"data:[\w.+/-]+;base64,[A-Za-z0-9+/=]+")
HISTORICAL_FILES = {"sdk/examples/melopresto-jammer-kotlin/CLOSURE_REPORT.md"}


def violations(root, paths):
    findings = []
    for relative in sorted(set(paths)):
        path = root / relative
        if (relative.startswith(HISTORICAL_PREFIXES)
                or relative in HISTORICAL_FILES
                or path.suffix.lower() not in {".md", ".html"}
                or not path.is_file() or path.is_symlink()):
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if RETIRED.search(EMBEDDED_DATA.sub(" ", line)):
                findings.append(f"{relative}:{number}: superseded current terminology")
    return findings


def main():
    root = Path(__file__).resolve().parent.parent
    paths = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
    ).decode().split("\0")
    findings = violations(root, paths)
    if findings:
        print("\n".join(findings))
        return 1
    print("Current nomenclature check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
