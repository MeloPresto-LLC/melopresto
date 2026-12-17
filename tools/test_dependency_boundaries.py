# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path


def load_checker():
    module_path = Path(__file__).with_name("check_dependency_boundaries.py")
    spec = importlib.util.spec_from_file_location("check_dependency_boundaries", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def receipt_for(content: bytes = b"standalone public harness\n") -> dict:
    return {
        "schema_version": "1.0.0",
        "destination": {
            "repository": "https://github.com/JimPlamondon/RESPECT_testkit",
            "authority_commit": "ba470d447f06cbd50fb9fcce49fa9609fd7b9cba",
        },
        "authority_fingerprints": {
            "runtime": [hashlib.sha256(content).hexdigest()],
        },
    }


def write_external_pin(root: Path, repository: str, commit: str) -> None:
    path = root / "certification" / "public-harness-pin.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({"repository": repository, "commit": commit}) + "\n",
        encoding="utf-8",
    )


def test_priv003_accepts_exact_standalone_pin(tmp_path: Path) -> None:
    checker = load_checker()
    receipt = receipt_for()
    write_external_pin(
        tmp_path,
        receipt["destination"]["repository"],
        receipt["destination"]["authority_commit"],
    )

    assert checker.check_priv003_external(tmp_path, receipt) == []


def test_priv003_rejects_old_jims_licensing_public_pin(tmp_path: Path) -> None:
    checker = load_checker()
    receipt = receipt_for()
    (tmp_path / "PROVENANCE.md").write_text(
        "Consume jims/licensing-public at an immutable revision.\n",
        encoding="utf-8",
    )

    errors = checker.check_priv003_external(tmp_path, receipt)

    assert any("PRIV-003" in error and "jims/licensing-public" in error for error in errors)


def test_priv003_rejects_copied_public_harness_fingerprint(tmp_path: Path) -> None:
    checker = load_checker()
    content = b"standalone public harness\n"
    receipt = receipt_for(content)
    write_external_pin(
        tmp_path,
        receipt["destination"]["repository"],
        receipt["destination"]["authority_commit"],
    )
    copied = tmp_path / "certification" / "forked_harness.py"
    copied.write_bytes(content)

    errors = checker.check_priv003_external(tmp_path, receipt)

    assert any("PRIV-003" in error and "copied public harness" in error for error in errors)


def test_cutover_scan_rejects_every_authority_class(tmp_path: Path) -> None:
    checker = load_checker()
    receipt = receipt_for()
    for item_class, relative in {
        "runtime": "licensing-public/harness/respect_compat/engine.py",
        "matrix": "licensing-public/schemas/respect_compat/compatibility_matrix.json",
        "profile": "licensing-public/schemas/respect_compat/compatibility_matrix_v0_1.json",
        "schema": "licensing-public/schemas/respect_compat/compatibility_matrix.schema.json",
        "fixture": "licensing-public/fixtures/public/respect_compat/reference/icon.png",
        "validator": "tools/validate_respect_compatibility_matrix.py",
        "bootstrap": "tools/bootstrap_respect_compat_standards.py",
    }.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(item_class, encoding="utf-8")

    errors = checker.scan_respect_testkit_authority(tmp_path, receipt)

    for item_class in ("runtime", "matrix", "profile", "schema", "fixture", "validator", "bootstrap"):
        assert any(item_class in error for error in errors)


def test_cutover_scan_allows_historical_records_and_receipt(tmp_path: Path) -> None:
    checker = load_checker()
    receipt = receipt_for()
    historical = tmp_path / "Plans" / "historical.md"
    historical.parent.mkdir(parents=True)
    historical.write_text("Frozen source: licensing-public/harness/respect_compat/engine.py\n", encoding="utf-8")
    receipt_path = tmp_path / "migration" / "cutover_receipt.json"
    receipt_path.parent.mkdir()
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    destination_link = tmp_path / "README.md"
    destination_link.write_text("See https://github.com/JimPlamondon/RESPECT_testkit\n", encoding="utf-8")

    assert checker.scan_respect_testkit_authority(tmp_path, receipt) == []


def test_priv002_distinguishes_jammer_ios_sources_from_private_tree(tmp_path: Path) -> None:
    checker = load_checker()
    data = checker.parse_split_units(Path(__file__).resolve().parents[1] / ".split-units.toml")
    examples = "sdk/examples/melopresto-jammer"
    prefixes = [p for unit in data["units"] for p in unit["source_prefixes"]]
    assert prefixes.count(examples + "/") == prefixes.count(examples + "-kotlin/") == 1
    data["units"] = [u for u in data["units"] if examples + "-kotlin/" in u["source_prefixes"]]
    ios = tmp_path / (examples + "-kotlin") / "iosApp"
    (ios / "Tests").mkdir(parents=True)
    sources = "Sources" + "/"
    (ios / "Project.yml").write_text(f'header: "$(SRCROOT)/{sources}Jammer-Bridging-Header.h"')
    (ios / "Tests/run_midi_transport_smoke.sh").write_text(f'"$test_dir/../{sources}ScoreLinkStrings.swift"')
    (ios / "LATENCY.md").write_text(
        f"https://github.com/AudioKit/Keyboard/blob/{'a' * 40}/{sources}Keyboard/MultitouchView.swift"
    )
    assert checker.check_units(tmp_path, data) == []
    for path in ios.rglob("*"):
        if path.is_file():
            with path.open("a") as stream:
                stream.write(f'\n"../../{sources}private.swift"')
    errors = checker.check_units(tmp_path, data)
    assert len(errors) == 3 and all(sources in error for error in errors)
