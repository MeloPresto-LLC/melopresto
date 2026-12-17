#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Check Jammer's Rust/Gradle dependency policy and optional native binaries.

The app is allowed to link Apache, MIT, BSD, ISC, Zlib, Unlicense, CC0 and
MPL code. An SPDX expression containing a permissive choice is accepted; a
copyleft-only GPL/AGPL/LGPL expression is rejected. The check is deliberately
metadata-based because it runs before platform signing and does not need keys.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


PERMISSIVE = (
    "Apache-2.0",
    "MIT",
    "MPL-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "ISC",
    "Zlib",
    "Unlicense",
    "CC0-1.0",
    "Unicode-3.0",
)
FORBIDDEN = re.compile(r"(?:GPL|AGPL|LGPL)", re.IGNORECASE)
COORDINATE = re.compile(r"\b([A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+)(?::[^\"']+)?")
DEPENDENCY = re.compile(
    r"\b(?:implementation|api|compileOnly|runtimeOnly|testImplementation|"
    r"debugImplementation|releaseImplementation)\s*\(\s*\"([^\"]+)\""
)


def expression_is_allowed(expression: str) -> bool:
    """Return whether the declared SPDX expression has no copyleft blocker.

    A dual-licensed dependency is acceptable when its permissive option is
    available.  The allowlist records the option Jammer uses for the linked
    code; a package such as r-efi may also publish an LGPL option.
    """
    # Evaluate SPDX alternatives as choices and conjunctions as obligations.
    # Collapse innermost groups first, rejecting unknown licence identifiers.
    def allowed_group(group: str) -> bool:
        return any(
            all(term.strip() in (*PERMISSIVE, "Apache-2.0 WITH LLVM-exception")
                for term in choice.split(" AND "))
            for choice in re.split(r" OR |/", group)
        )

    while match := re.search(r"\(([^()]*)\)", expression):
        replacement = "MIT" if allowed_group(match[1]) else "NOASSERTION"
        expression = expression[:match.start()] + replacement + expression[match.end():]
    return allowed_group(expression)


def cargo_packages(root: Path, metadata_json: Path | None) -> list[dict]:
    lock = root / "Libraries/melo/Cargo.lock"
    if not lock.is_file():
        raise RuntimeError(f"missing Cargo.lock: {lock}")
    if metadata_json:
        return json.loads(metadata_json.read_text())["packages"]
    result = subprocess.run(
        ["cargo", "metadata", "--manifest-path", str(root / "Libraries/melo/Cargo.toml"),
         "--locked", "--format-version", "1"],
        cwd=root,
        check=True,
        text=True,
        capture_output=True,
    )
    return json.loads(result.stdout)["packages"]


def gradle_dependencies(root: Path, allowlist: dict) -> list[str]:
    failures: list[str] = []
    known = allowlist.get("coordinates", {})
    aliases = allowlist.get("aliases", {})
    for path in sorted(root.glob("sdk/**/*.gradle*")):
        if not path.is_file():
            continue
        text = path.read_text(errors="replace")
        for coordinate in DEPENDENCY.findall(text):
            coordinate = coordinate.split("@", 1)[0]
            parts = coordinate.split(":")
            key = ":".join(parts[:2]) if len(parts) >= 2 else coordinate
            if key not in known:
                failures.append(f"{path.relative_to(root)}: Gradle dependency {key} is not allowlisted")
        if "implementation(compose." in text and not any(key.startswith("compose.") for key in aliases):
            failures.append(f"{path.relative_to(root)}: Compose alias dependencies are not allowlisted")
        if "implementation(kotlin(\"test\"))" in text and "kotlin:test" not in aliases:
            failures.append(f"{path.relative_to(root)}: kotlin(test) is not allowlisted")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--metadata-json", type=Path)
    parser.add_argument("--binary", type=Path, action="append", default=[])
    args = parser.parse_args()
    root = args.root.resolve()
    failures: list[str] = []

    try:
        packages = cargo_packages(root, args.metadata_json)
    except (OSError, RuntimeError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        print(f"ERROR: cannot inspect Cargo dependency licences: {error}", file=sys.stderr)
        return 1
    for package in packages:
        expression = package.get("license") or ""
        if not expression or not expression_is_allowed(expression):
            if FORBIDDEN.search(expression):
                failures.append(f"Cargo package {package.get('name')} has forbidden licence expression: {expression}")
            else:
                failures.append(f"Cargo package {package.get('name')} has no allowlisted licence: {expression or '<none>'}")

    try:
        allowlist = json.loads((root / "tools/jammer-gradle-license-allowlist.json").read_text())
        failures.extend(gradle_dependencies(root, allowlist))
        for coordinate, licence in allowlist.get("coordinates", {}).items():
            if FORBIDDEN.search(str(licence)) and not expression_is_allowed(str(licence)):
                failures.append(f"Gradle allowlist marks {coordinate} with a forbidden licence: {licence}")
    except (OSError, json.JSONDecodeError) as error:
        failures.append(f"cannot read Gradle licence allowlist: {error}")

    for binary in args.binary:
        if not binary.is_file():
            failures.append(f"native binary is missing: {binary}")
            continue
        data = binary.read_bytes()
        if re.search(rb"GNU (?:Lesser|General) Public License|GNU Affero General Public License", data, re.I):
            failures.append(f"native binary contains a GPL-family licence marker: {binary}")

    if failures:
        for failure in failures:
            print(f"ERROR: {failure}", file=sys.stderr)
        return 1
    print(f"Jammer NO-GPL check passed ({len(packages)} Cargo packages inspected)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
