# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Behavioral contract for the split-readiness network switch."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess


REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPT = REPOSITORY / "tools" / "check_split_readiness.sh"
WORKFLOW = REPOSITORY / ".github" / "workflows" / "checks.yml"
CARGO_DENY_RUNNER = REPOSITORY / "Libraries" / "melo" / "tools" / "run_cargo_deny.sh"


def _cargo_deny_flags(network_denied: bool) -> list[str]:
    text = SCRIPT.read_text(encoding="utf-8")
    start = text.index("cargo_deny_flags=(--locked)")
    end = text.index('tools/run_cargo_deny.sh "${cargo_deny_flags[@]}"', start)
    flag_setup = text[start:end]
    environment = dict(os.environ)
    if network_denied:
        environment["MELO_CARGO_DENY_NETWORK"] = "1"
    else:
        environment.pop("MELO_CARGO_DENY_NETWORK", None)
    result = subprocess.run(
        ["bash", "-c", flag_setup + '\nprintf "%s\\n" "${cargo_deny_flags[@]}"'],
        capture_output=True,
        text=True,
        check=True,
        env=environment,
    )
    return result.stdout.splitlines()


def test_network_denial_adds_cargo_deny_offline_mode() -> None:
    assert _cargo_deny_flags(network_denied=True) == ["--locked", "--offline"]
    assert _cargo_deny_flags(network_denied=False) == ["--locked"]


def test_bootstrap_cache_does_not_replace_runtime_cargo_home(tmp_path: Path) -> None:
    install_root = tmp_path / "install"
    executable = install_root / "bin" / "cargo-deny"
    executable.parent.mkdir(parents=True)
    executable.write_text(
        '#!/usr/bin/env bash\nprintf "%s\\n" "${CARGO_HOME:-}"\n',
        encoding="utf-8",
    )
    executable.chmod(0o755)
    caller_home = tmp_path / "caller-cargo-home"
    environment = dict(os.environ)
    environment.update(
        {
            "CARGO_HOME": str(caller_home),
            "MELO_CARGO_DENY_CARGO_HOME": str(tmp_path / "bootstrap-cargo-home"),
            "MELO_CARGO_DENY_FORCE_BOOTSTRAP": "1",
            "MELO_CARGO_DENY_ROOT": str(install_root),
        }
    )
    result = subprocess.run(
        [str(CARGO_DENY_RUNNER)],
        capture_output=True,
        text=True,
        check=True,
        env=environment,
    )
    assert result.stdout.strip() == str(caller_home)


def test_ci_fetches_complete_locked_graph_before_network_denied_gate() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    fetch = workflow.index(
        "cargo fetch --locked --manifest-path Libraries/melo/Cargo.toml"
    )
    advisory = workflow.index("tools/run_cargo_deny.sh fetch db")
    gate = workflow.index("MELO_CARGO_DENY_NETWORK: \"1\"")
    assert fetch < advisory < gate
