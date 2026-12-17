# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The shared naming seam and pipeline carry no source-format knowledge."""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path


PACKAGE = Path(__file__).resolve().parents[1] / "tims_to_melo"
SHARED = ("naming_seam.py", "naming_pipeline.py")
FRONT_END_MODULES = {
    "tools.tims_to_melo.convert_dcml",
    "tools.tims_to_melo.convert_rock",
    "tools.tims_to_melo.convert_jht",
    "tools.tims_to_melo.dcml",
    "tools.tims_to_melo.rock",
    "tools.tims_to_melo.jht",
}
FORMAT_FIELDS = {
    "globalkey",
    "localkey",
    "relativeroot",
    "chord_tones",
    "bass_note",
    "quarterbeats",
    "duration_qb",
}


def _imports(tree: ast.AST) -> set[str]:
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    return imported


def _reachable_modules(start: str) -> set[str]:
    pending = [start]
    reached: set[str] = set()
    while pending:
        module = pending.pop()
        if module in reached:
            continue
        reached.add(module)
        spec = importlib.util.find_spec(module)
        assert spec is not None and spec.origin is not None, module
        path = Path(spec.origin)
        if path.parent != PACKAGE:
            continue
        pending.extend(
            imported
            for imported in _imports(ast.parse(path.read_text(encoding="utf-8")))
            if imported.startswith("tools.tims_to_melo.")
        )
    return reached


def test_shared_modules_have_no_format_fields_or_front_end_imports() -> None:
    for filename in SHARED:
        path = PACKAGE / filename
        tree = ast.parse(path.read_text(encoding="utf-8"))
        literals = {
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        }
        assert not FORMAT_FIELDS.intersection(literals), filename
        module = f"tools.tims_to_melo.{path.stem}"
        assert not FRONT_END_MODULES.intersection(_reachable_modules(module)), filename
