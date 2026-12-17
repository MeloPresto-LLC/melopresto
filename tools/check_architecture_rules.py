#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Enforce first-party MeloPresto architecture rules.

Each violation cites a rule ID from Code_Architecture_Rules.md.
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
from datetime import date


# DT core (MPL-2.0): generic Dynamic Tonality crates. NAM-005 forbids any
# melo-* (formerly jims-*) dependency, so DT_CORE crates may depend only on DT_CORE crates.
DT_CORE = {
    "dt-lattice",
    "dt-tuning",
    "dt-sound",
    "dt-synth",
    "dt-geometry",
    "dt-layouts",
}
# MeloPresto syntonic kernel layers (MPL-2.0). Each may depend on DT_CORE plus its
# own and lower MeloPresto layers.
MELO_THEORY = {
    "melo-octave",
    "melo-intervals",
    "melo-note-class",
    "melo-note",
    "melo-scale",
    "melo-chord",
    "melo-theory",
}
MELO_GEOMETRY = {"melo-staff", "melo-wicki"}
MELO_DSP = {"melo-sound"}
REALTIME_DOMAIN = {"melo-realtime-export"}
# Kernel note-label and song-data crates (MPL-2.0; owner decision 2026-11-11).
# melo-api is built on them, so they are Kernel crates, not external callers.
# Each may depend on DT_CORE and MELO_THEORY only.
MELO_DATA = {"melo-notation-labels", "melo-song"}
# The universal-defaults table (MPL-2.0; KERN-009, owner decision 2026-11-17).
# It depends on no first-party crate, and every MeloPresto Kernel layer may read it.
DEFAULTS = {"melo-defaults"}
KERNEL = DT_CORE | MELO_THEORY | MELO_GEOMETRY | MELO_DSP | REALTIME_DOMAIN | MELO_DATA | DEFAULTS
API = {"melo-api"}
BINDINGS = {"melo-wasm", "melo-synth-bridge"}
CODECS = {"melo-midi", "melo-osc", "melo-vst3"}
APPS = set()
APACHE_SURFACES = API | BINDINGS | CODECS

EXPECTED_LICENSE = {
    **{crate: "MPL-2.0" for crate in KERNEL},
    **{crate: "Apache-2.0" for crate in APACHE_SURFACES},
}

PLATFORM_DEPS = {
    "cpal",
    "wasm-bindgen",
    "web-sys",
    "js-sys",
    "jni",
    "ndk",
    "oboe",
    "winit",
}


def repo_root() -> pathlib.Path:
    here = pathlib.Path(__file__).resolve()
    for candidate in [here.parent, *here.parents]:
        if (candidate / "Code_Architecture_Rules.md").is_file() and (
            candidate / "Libraries/melo/Cargo.toml"
        ).is_file():
            return candidate
    raise SystemExit("CHECK-001: cannot locate MeloPresto repo root")


def rust_workspace(root: pathlib.Path) -> pathlib.Path:
    return root / "Libraries" / "melo"


def run_json(args: list[str], cwd: pathlib.Path) -> dict:
    out = subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=True)
    return json.loads(out.stdout)


def parse_exceptions(root: pathlib.Path) -> list[dict[str, str]]:
    path = root / ".architecture-exceptions.toml"
    if not path.is_file():
        return []
    exceptions: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line == "[[exception]]":
            if current:
                exceptions.append(current)
            current = {}
            continue
        if current is None or "=" not in line:
            continue
        key, value = line.split("=", 1)
        current[key.strip()] = value.strip().strip('"')
    if current:
        exceptions.append(current)
    return exceptions


def exception_applies(
    exceptions: list[dict[str, str]], rule_id: str, crate_path: pathlib.Path, root: pathlib.Path
) -> bool:
    rel = crate_path.relative_to(root).as_posix()
    today = date.today().isoformat()
    for exc in exceptions:
        if exc.get("rule_id") != rule_id:
            continue
        exc_path = exc.get("path", "").rstrip("/")
        expiry = exc.get("expiry_or_review_date", "")
        if expiry and expiry < today:
            continue
        if rel == exc_path or rel.startswith(f"{exc_path}/"):
            return True
    return False


def first_party_graph(meta: dict) -> tuple[dict[str, pathlib.Path], dict[str, set[str]], dict[str, str]]:
    names = {pkg["name"] for pkg in meta["packages"]}
    paths = {
        pkg["name"]: pathlib.Path(pkg["manifest_path"]).parent.resolve()
        for pkg in meta["packages"]
    }
    licenses = {pkg["name"]: pkg.get("license") or "" for pkg in meta["packages"]}
    deps: dict[str, set[str]] = {}
    for pkg in meta["packages"]:
        deps[pkg["name"]] = {dep["name"] for dep in pkg.get("dependencies", []) if dep["name"] in names}
    return paths, deps, licenses


def check_graph(root: pathlib.Path, exceptions: list[dict[str, str]]) -> list[str]:
    meta = run_json(["cargo", "metadata", "--no-deps", "--format-version=1"], rust_workspace(root))
    paths, deps, licenses = first_party_graph(meta)
    errors: list[str] = []

    for crate, expected in EXPECTED_LICENSE.items():
        if crate not in licenses:
            continue
        actual = licenses[crate]
        if actual != expected and not exception_applies(exceptions, "LIC-002", paths[crate], root):
            errors.append(f"LIC-002/LIC-003: {crate} license is {actual!r}, expected {expected!r}")

    for crate, crate_deps in deps.items():
        crate_path = paths[crate]
        for dep in crate_deps:
            if crate in DT_CORE and dep not in DT_CORE:
                errors.append(
                    f"DEP-001/NAM-005: dt-* core crate {crate} depends on non-core crate {dep}"
                )
            if crate in DEFAULTS:
                errors.append(f"KERN-009: the defaults table {crate} depends on first-party crate {dep}")
            if crate in MELO_THEORY and dep not in (DT_CORE | MELO_THEORY | DEFAULTS):
                errors.append(f"DEP-001: theory crate {crate} depends on {dep}")
            if crate in MELO_GEOMETRY and dep not in (DT_CORE | MELO_THEORY | MELO_GEOMETRY | DEFAULTS):
                errors.append(f"DEP-002: geometry crate {crate} depends on {dep}")
            if crate in MELO_DSP and dep not in (DT_CORE | MELO_THEORY | MELO_DSP | DEFAULTS):
                errors.append(f"DEP-003: DSP crate {crate} depends on first-party crate {dep}")
            if crate in MELO_DATA and dep not in (DT_CORE | MELO_THEORY | DEFAULTS):
                errors.append(f"DEP-001: Kernel data crate {crate} depends on {dep}")
            if crate in REALTIME_DOMAIN and dep not in ({"dt-tuning"} | DEFAULTS):
                errors.append(
                    f"DEP-008: protocol-neutral real-time domain {crate} depends on {dep}"
                )
            if crate in CODECS and dep not in REALTIME_DOMAIN:
                errors.append(
                    f"DEP-008: pure codec {crate} depends on disallowed first-party crate {dep}"
                )
            if crate in KERNEL and dep in (API | BINDINGS | CODECS | APPS):
                errors.append(f"DEP-005: kernel crate {crate} depends on non-kernel crate {dep}")
        if crate not in (KERNEL | API | CODECS):
            direct_kernel = crate_deps & KERNEL
            if direct_kernel and not exception_applies(exceptions, "DEP-006", crate_path, root):
                errors.append(
                    f"DEP-006/API-001: {crate} must use melo-api for kernel access; "
                    f"direct kernel dependencies: {', '.join(sorted(direct_kernel))}"
                )

    return errors


def check_api_kernel_reexports(root: pathlib.Path, exceptions: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    api_path = rust_workspace(root) / "crates" / "melo-api"
    if exception_applies(exceptions, "API-004", api_path, root):
        return errors
    patterns = [
        (
            re.compile(r"\bpub\s+use\s+melo_sound::"),
            "publicly re-export MPL Kernel types",
        ),
        (
            re.compile(r"\bpub\s+type\s+\w+\s*=\s*melo_sound::"),
            "publicly alias MPL Kernel types",
        ),
        (
            re.compile(
                r"\bpub\s+fn\s+\w+[^{;]*\b(?:melo_sound::|Dtf0JiMap|Dtf0Output\b|KernelModalEngine)\b",
                re.S,
            ),
            "expose MPL Kernel types in public function signatures",
        ),
    ]
    for path in (api_path / "src").rglob("*.rs"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern, label in patterns:
            match = pattern.search(text)
            if match:
                errors.append(
                    f"API-004: melo-api must not {label} "
                    f"({path.relative_to(root)}:{text[:match.start()].count(chr(10)) + 1})"
                )
    return errors


def check_browser_melo_sound_api_path(root: pathlib.Path, exceptions: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    prototype = root / "sdk" / "web" / "melo-sound" / "build_prototype.py"
    library = root / "sdk" / "web" / "melo-sound" / "build_library.py"
    if exception_applies(exceptions, "GEN-004", prototype, root):
        return errors
    prototype_text = prototype.read_text(encoding="utf-8", errors="ignore")
    library_text = library.read_text(encoding="utf-8", errors="ignore")
    required = {
        "build_wasm.py": "prototype rebuild must run the reproducible melo-wasm build",
        "W.WasmModalEngine": "prototype playback must instantiate the melo-wasm API modal engine",
        "melo-wasm/melo-api": "prototype catalog overlay must identify the API-backed source",
        "MELO_API": "prototype must expose API-backed import/export/validation helpers",
    }
    for token, message in required.items():
        if token not in prototype_text:
            errors.append(f"GEN-004: {message}")
    if (
        "browser fallback/comparison data" not in library_text
        or "JS modal engine fallback" not in library_text
    ):
        errors.append("GEN-004: browser JS library generator must be labelled fallback/comparison data")
    return errors


def package_dependency_names(manifest: pathlib.Path) -> set[str]:
    names: set[str] = set()
    in_dep_block = False
    for raw in manifest.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            in_dep_block = line in {
                "[dependencies]",
                "[dev-dependencies]",
                "[build-dependencies]",
                "[target.'cfg(target_arch = \"wasm32\")'.dependencies]",
            } or line.endswith(".dependencies]")
            continue
        if in_dep_block and "=" in line:
            names.add(line.split("=", 1)[0].strip().strip('"'))
    return names


def check_manifests(root: pathlib.Path) -> list[str]:
    errors: list[str] = []
    workspace_toml = rust_workspace(root) / "Cargo.toml"
    text = workspace_toml.read_text(encoding="utf-8")
    if re.search(r"(?m)^license\s*=", text) or "license.workspace = true" in text:
        errors.append("LIC-001: workspace Cargo.toml must not define a workspace-wide license")

    for manifest in rust_workspace(root).glob("crates/*/Cargo.toml"):
        manifest_text = manifest.read_text(encoding="utf-8")
        crate = manifest.parent.name
        if "[package]" in manifest_text and not re.search(r"(?m)^license\s*=", manifest_text):
            errors.append(f"LIC-001: missing package license in {manifest}")
        if "license.workspace = true" in manifest_text:
            errors.append(f"LIC-001: license.workspace is forbidden in {manifest}")
        deps = package_dependency_names(manifest)
        if crate in KERNEL:
            bad = deps & PLATFORM_DEPS
            if bad:
                errors.append(
                    f"DEP-003/ARCH-005: kernel crate {crate} depends on platform crate(s): "
                    f"{', '.join(sorted(bad))}"
                )
    return errors


def check_source_terms(root: pathlib.Path) -> list[str]:
    errors: list[str] = []
    patterns = {
        "NAM-003": re.compile(r"\b(semitone|whole tone|tritone)\b", re.IGNORECASE),
        "NAM-004": re.compile(
            r"\b(Ionian|Dorian|Phrygian|Lydian|Mixolydian|Aeolian|Locrian)\b"
        ),
        "RT-002": re.compile(r"\b(SensorManager|SensorEvent|CMMotionManager|CMDeviceMotion)\b"),
    }
    for path in (rust_workspace(root) / "crates").rglob("*.rs"):
        if "target" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for rule, pattern in patterns.items():
            if pattern.search(text):
                errors.append(f"{rule}: rejected term or platform object in {path.relative_to(root)}")
    return errors


def check_exception_health(root: pathlib.Path, exceptions: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    today = date.today().isoformat()
    required = {"rule_id", "owner", "path", "reason", "expiry_or_review_date", "replacement_plan"}
    for idx, exc in enumerate(exceptions, start=1):
        missing = sorted(required - set(exc))
        if missing:
            errors.append(f"CHECK-001: exception {idx} is missing fields: {', '.join(missing)}")
        expiry = exc.get("expiry_or_review_date", "")
        if expiry and expiry < today:
            errors.append(f"CHECK-001: exception {idx} for {exc.get('path', '<unknown>')} expired on {expiry}")
        exc_path = exc.get("path", "")
        if exc_path and not (root / exc_path).exists():
            errors.append(f"CHECK-001: exception {idx} path does not exist: {exc_path}")
    return errors


def check_nam_005(root: pathlib.Path) -> list[str]:
    """NAM-005: dt-* crates must contain no syntonic/MeloPresto-pedagogy vocabulary,
    and no melo-* dependency. Path-aware (globs the dt-* crate directories)."""
    import re

    errors: list[str] = []
    dt_crate_root = root / "Libraries/melo/crates"
    dt_src = list(dt_crate_root.glob("dt-*/src/**/*.rs"))
    dt_src += list(dt_crate_root.glob("dt-*/tests/**/*.rs"))
    dt_src += list(dt_crate_root.glob("dt-*/examples/**/*.rs"))
    dt_src += list(dt_crate_root.glob("dt-*/benches/**/*.rs"))
    dt_toml = list(dt_crate_root.glob("dt-*/Cargo.toml"))
    if not dt_src and not dt_toml:
        errors.append("NAM-005: no dt-* crates found - check crate paths")
        return errors

    BANNED = re.compile(
        r"\b("
        r"syntonic|OctaveNumber|syntonic_octave_offset|octave"
        r"|WickiHayden|WickiButtonField"
        r"|MINOR_SECOND|MAJOR_SECOND|MINOR_THIRD|MAJOR_THIRD"
        r"|MINOR_FOURTH|MAJOR_FOURTH|MINOR_FIFTH|MAJOR_FIFTH"
        r"|MINOR_SIXTH|MAJOR_SIXTH|MINOR_SEVENTH|MAJOR_SEVENTH"
        r"|AUGMENTED_UNISON|DIMINISHED_SECOND|AUGMENTED_SECOND|DIMINISHED_THIRD"
        r"|DIMINISHED_FIFTH|P1\b|P8\b|M5\b|M2\b"
        r"|IntervalName|NoteClass|CanonicalNoteClassName|AccidentalKind"
        r"|melo_[a-z_]+|melosound_dtf0"
        r")\b"
    )
    # In dt-layouts only, the bare layout-instance name "Wicki" is permitted.
    WICKI = re.compile(r"\bWicki\b")

    for rs_file in dt_src:
        parts = rs_file.parts
        crate_name = parts[parts.index("crates") + 1]
        for i, line in enumerate(rs_file.read_text().splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("//"):
                continue
            m = BANNED.search(line)
            if m:
                errors.append(
                    f"NAM-005: {rs_file}:{i}: banned term '{m.group()}' in dt-* source"
                )
            if crate_name != "dt-layouts" and WICKI.search(line):
                errors.append(
                    f"NAM-005: {rs_file}:{i}: 'Wicki' only permitted in dt-layouts, not '{crate_name}'"
                )

    for toml_file in dt_toml:
        for dep in re.finditer(r"^([^=\n\[]+?)\s*=", toml_file.read_text(), re.MULTILINE):
            name = dep.group(1).strip().strip('"')
            if name.startswith("melo-"):
                errors.append(
                    f"NAM-005: {toml_file}: dt-* crate depends on melo-* crate '{name}'"
                )
    return errors


def main() -> int:
    root = repo_root()
    exceptions = parse_exceptions(root)
    errors: list[str] = []
    errors.extend(check_exception_health(root, exceptions))
    errors.extend(check_manifests(root))
    errors.extend(check_graph(root, exceptions))
    errors.extend(check_api_kernel_reexports(root, exceptions))
    errors.extend(check_browser_melo_sound_api_path(root, exceptions))
    errors.extend(check_source_terms(root))
    errors.extend(check_nam_005(root))

    if errors:
        print("architecture rule check failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print("architecture rule check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
