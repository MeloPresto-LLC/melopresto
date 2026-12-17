#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Check MeloPresto public/private split-unit boundaries."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
from typing import Any


TEXT_SUFFIXES = {
    ".css",
    ".html",
    ".js",
    ".json",
    ".md",
    ".py",
    ".rs",
    ".sh",
    ".swift",
    ".toml",
    ".ts",
    ".txt",
    ".yaml",
    ".yml",
}

CHECKER_FILES = {
    "tools/check_public_tree.py",
    ".split-units.toml",
    "tools/check_architecture_rules.py",
    "tools/check_dependency_boundaries.py",
    "tools/check_split_readiness.sh",
    "Tools/check_architecture_rules.py",
    "Tools/check_dependency_boundaries.py",
    "Tools/check_split_readiness.sh",
}

PATHLIKE_DENY_PATTERNS = {
    ".env": re.compile(r"(?<![A-Za-z0-9_])\.env(?![A-Za-z0-9_])"),
    "id_rsa": re.compile(r"(?<![A-Za-z0-9_])id_rsa(?![A-Za-z0-9_])"),
    "id_ed25519": re.compile(r"(?<![A-Za-z0-9_])id_ed25519(?![A-Za-z0-9_])"),
}

# The private top-level Sources tree shares its name with the iOS project
# directory and an upstream Swift package. Match only those rooted references.
JAMMER_IOS = "sdk/examples/melopresto-jammer-kotlin/iosApp/"
IOS_SOURCE_REFERENCES = {
    JAMMER_IOS + "Project.yml": re.compile(r'"\$\(SRCROOT\)/Sources/Jammer-Bridging-Header\.h"'),
    JAMMER_IOS + "Tests/run_midi_transport_smoke.sh": re.compile(r'"\$test_dir/\.\./Sources/[\w]+\.swift"'),
    JAMMER_IOS + "LATENCY.md": re.compile(
        r"https://github\.com/AudioKit/Keyboard/blob/[0-9a-f]{40}/Sources/Keyboard/MultitouchView\.swift"
    ),
}

EXPECTED_DESTINATION_REPOSITORY = "https://github.com/JimPlamondon/RESPECT_testkit"
PIN_PATH = pathlib.Path("certification/public-harness-pin.json")
IGNORED_AUTHORITY_PREFIXES = ("Plans/", "migration/", ".git/", "target/")
LIVE_REFERENCE_PATHS = {
    ".github/workflows/checks.yml",
    ".split-units.toml",
    "CODEOWNERS",
    "Code_Architecture_Rules.md",
    "DOCUMENTATION.md",
    "sdk/README.md",
    "sdk/conformance/README.md",
}


def repo_root() -> pathlib.Path:
    here = pathlib.Path(__file__).resolve()
    for candidate in [here.parent, *here.parents]:
        if (candidate / ".split-units.toml").is_file():
            return candidate
    raise SystemExit("PRIV-002: cannot locate .split-units.toml")


def parse_value(value: str) -> Any:
    value = value.strip()
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value in {"true", "false"}:
        return value == "true"
    if value.isdigit():
        return int(value)
    return value


def parse_split_units(path: pathlib.Path) -> dict[str, Any]:
    data: dict[str, Any] = {"units": []}
    current: dict[str, Any] | None = None
    pending_key: str | None = None
    pending: list[str] = []

    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if pending_key is not None:
            if line == "]":
                target = current if current is not None else data
                target[pending_key] = pending
                pending_key = None
                pending = []
                continue
            item = line.rstrip(",").strip()
            if item:
                pending.append(parse_value(item))
            continue
        if line == "[[units]]":
            current = {}
            data["units"].append(current)
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if value == "[":
            pending_key = key
            pending = []
            continue
        target = current if current is not None else data
        target[key] = parse_value(value.rstrip(","))

    if pending_key is not None:
        raise SystemExit(f"PRIV-002: unterminated array {pending_key} in {path}")
    return data


def iter_text_files(root: pathlib.Path, prefix: pathlib.Path):
    if prefix.is_file():
        rel = prefix.relative_to(root).as_posix()
        if ".git" in prefix.parts or "target" in prefix.parts or rel in CHECKER_FILES:
            return
        if prefix.suffix in TEXT_SUFFIXES or prefix.name in {"Cargo.toml", "Makefile", "CODEOWNERS"}:
            yield prefix
        return
    for path in prefix.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if ".git" in path.parts or "target" in path.parts or rel in CHECKER_FILES:
            continue
        if path.suffix in TEXT_SUFFIXES or path.name in {"Cargo.toml", "Makefile", "CODEOWNERS"}:
            yield path


def unit_shape_errors(unit: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = {
        "name",
        "target_repo",
        "visibility",
        "description",
        "source_prefixes",
        "intended_license",
        "license_status",
        "build_commands",
    }
    missing = sorted(required - set(unit))
    if missing:
        errors.append(f"PRIV-002: split unit {unit.get('name', '<unnamed>')} missing {', '.join(missing)}")
    if unit.get("visibility") not in {"public-destined", "private-vault", "local-only"}:
        errors.append(f"PRIV-002: split unit {unit.get('name', '<unnamed>')} has invalid visibility")
    return errors


def is_private_prefix(prefix: str, denylist: list[str]) -> bool:
    normalized = prefix.rstrip("/") + "/"
    return any(normalized.startswith(item.rstrip("/") + "/") for item in denylist if item.endswith("/"))


def check_units(root: pathlib.Path, data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    denylist = [str(item) for item in data.get("private_path_denylist", [])]
    units = data.get("units", [])
    if not isinstance(units, list) or not units:
        return ["PRIV-002: .split-units.toml must define at least one [[units]]"]

    for unit in units:
        errors.extend(unit_shape_errors(unit))
        name = unit.get("name", "<unnamed>")
        visibility = unit.get("visibility", "")
        source_prefixes = [str(prefix) for prefix in unit.get("source_prefixes", [])]
        for prefix in source_prefixes:
            source_root = root / prefix
            if not source_root.exists():
                errors.append(f"PRIV-002: {name} source prefix does not exist: {prefix}")
                continue
            if visibility == "public-destined" and is_private_prefix(prefix, denylist):
                errors.append(f"PRIV-002: public-destined unit {name} lists private/local prefix {prefix}")
            if visibility != "public-destined":
                continue
            for path in iter_text_files(root, source_root):
                rel = path.relative_to(root).as_posix()
                text = path.read_text(encoding="utf-8", errors="ignore")
                for forbidden in denylist:
                    if not forbidden:
                        continue
                    pattern = PATHLIKE_DENY_PATTERNS.get(forbidden)
                    candidate = text
                    if forbidden == "Sources/" and rel in IOS_SOURCE_REFERENCES:
                        candidate = IOS_SOURCE_REFERENCES[rel].sub("", text)
                    matched = bool(pattern.search(candidate)) if pattern else forbidden in candidate
                    if matched:
                        errors.append(f"PRIV-002: {name} references {forbidden!r} in {rel}")
                lowered_parts = {part.lower() for part in path.relative_to(root).parts}
                if lowered_parts & {"private", "secret", "hidden"}:
                    errors.append(f"PRIV-002: public-destined file path looks private: {rel}")

    return errors


def load_cutover_receipt(path: pathlib.Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"PRIV-003: cannot load cutover receipt {path}: {exc}") from exc
    errors = validate_cutover_receipt(data)
    if errors:
        raise SystemExit("\n".join(errors))
    return data


def validate_cutover_receipt(receipt: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if receipt.get("schema_version") != "1.0.0":
        errors.append("PRIV-003: cutover receipt schema_version must be 1.0.0")
    destination = receipt.get("destination")
    if not isinstance(destination, dict):
        return [*errors, "PRIV-003: cutover receipt destination must be an object"]
    if destination.get("repository") != EXPECTED_DESTINATION_REPOSITORY:
        errors.append(f"PRIV-003: destination repository must be {EXPECTED_DESTINATION_REPOSITORY}")
    authority_commit = destination.get("authority_commit")
    if not isinstance(authority_commit, str) or re.fullmatch(r"[0-9a-f]{40}", authority_commit) is None:
        errors.append("PRIV-003: destination authority_commit must be a 40-character lowercase Git commit")
    fingerprints = receipt.get("authority_fingerprints")
    if not isinstance(fingerprints, dict) or not fingerprints:
        errors.append("PRIV-003: cutover receipt must define authority_fingerprints")
    else:
        for item_class, values in fingerprints.items():
            if not isinstance(item_class, str) or not isinstance(values, list) or not values:
                errors.append("PRIV-003: every authority_fingerprints class must contain hashes")
                continue
            if any(not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None for value in values):
                errors.append(f"PRIV-003: invalid authority fingerprint in class {item_class}")
    return errors


def authority_fingerprint_index(receipt: dict[str, Any]) -> dict[str, str]:
    return {
        fingerprint: item_class
        for item_class, fingerprints in receipt["authority_fingerprints"].items()
        for fingerprint in fingerprints
    }


def authority_candidate_files(root: pathlib.Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if relative.startswith(IGNORED_AUTHORITY_PREFIXES):
            continue
        yield path, relative


def scan_respect_testkit_authority(root: pathlib.Path, receipt: dict[str, Any]) -> list[str]:
    root = root.resolve()
    errors: list[str] = []
    path_classes = {
        "runtime": (
            root / "licensing-public/harness/respect_compat",
            root / "licensing-public/harness/respect_ification",
        ),
        "matrix": (root / "licensing-public/schemas/respect_compat/compatibility_matrix.json",),
        "profile": (root / "licensing-public/schemas/respect_compat/compatibility_matrix_v0_1.json",),
        "schema": (
            root / "licensing-public/schemas/respect_compat",
            root / "licensing-public/schemas/respect_ification",
        ),
        "fixture": (root / "licensing-public/fixtures/public/respect_compat",),
        "validator": (root / "tools/validate_respect_compatibility_matrix.py",),
        "bootstrap": (root / "tools/bootstrap_respect_compat_standards.py",),
    }
    for item_class, paths in path_classes.items():
        for path in paths:
            if path.is_file() or (path.is_dir() and any(candidate.is_file() for candidate in path.rglob("*"))):
                errors.append(f"DUPLICATE_AUTHORITY: {item_class} authority remains at {path.relative_to(root)}")
                break
    fingerprints = authority_fingerprint_index(receipt)
    for path, relative in authority_candidate_files(root):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in fingerprints:
            errors.append(f"DUPLICATE_AUTHORITY: {fingerprints[digest]} fingerprint remains at {relative}")
    for relative in sorted(LIVE_REFERENCE_PATHS):
        path = root / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "licensing-public" in text:
            errors.append(f"STALE_REFERENCE: old JiMS testkit seam remains in {relative}")
    return sorted(set(errors))


def external_text_files(root: pathlib.Path):
    for path in root.rglob("*"):
        if not path.is_file() or ".git" in path.parts or "target" in path.parts:
            continue
        if path.suffix in TEXT_SUFFIXES or path.name in {"Cargo.toml", "Makefile", "CODEOWNERS"}:
            yield path


def check_priv003_external(external_root: pathlib.Path, receipt: dict[str, Any]) -> list[str]:
    external_root = external_root.resolve()
    errors: list[str] = []
    destination = receipt["destination"]
    pin_path = external_root / PIN_PATH
    try:
        pin = json.loads(pin_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        errors.append(f"PRIV-003: external consumer lacks valid {PIN_PATH}")
        pin = {}
    if pin.get("repository") != destination["repository"]:
        errors.append(f"PRIV-003: external consumer must pin {destination['repository']}")
    if pin.get("commit") != destination["authority_commit"]:
        errors.append(f"PRIV-003: external consumer must pin authority commit {destination['authority_commit']}")
    fingerprints = authority_fingerprint_index(receipt)
    for path in external_text_files(external_root):
        relative = path.relative_to(external_root).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "licensing-public" in text:
            errors.append(f"PRIV-003: old jims/licensing-public reference in {relative}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in fingerprints:
            errors.append(f"PRIV-003: copied public harness {fingerprints[digest]} fingerprint in {relative}")
    return sorted(set(errors))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--external-consumer", type=pathlib.Path)
    parser.add_argument("--destination-repo", type=pathlib.Path)
    parser.add_argument("--receipt", type=pathlib.Path)
    args = parser.parse_args()
    root = repo_root()
    data = parse_split_units(root / ".split-units.toml")
    errors = check_units(root, data)
    receipt_path = args.receipt or root / "migration/cutover_receipt.json"
    receipt = load_cutover_receipt(receipt_path)
    authority_errors = scan_respect_testkit_authority(root, receipt)
    if args.destination_repo is not None:
        destination_matrix = args.destination_repo / "src/respect_compat/data/matrix/compatibility_matrix.json"
        if destination_matrix.is_file() and authority_errors:
            errors.append(
                "DUPLICATE_AUTHORITY: accepted JimPlamondon/RESPECT_testkit authority and MeloPresto authority coexist"
            )
    errors.extend(authority_errors)
    if args.external_consumer is not None:
        errors.extend(check_priv003_external(args.external_consumer, receipt))
    if errors:
        print("dependency boundary check failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print("dependency boundary check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
