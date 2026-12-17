# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The committed claim of MeloPresto Synth inside MeloPresto Jammer is tied to its measured build.

The generator's own check (probe_to_facts.py --check), run on the files as they are in the tree: the
claim states exactly the build record, the measurements name that build's APK as the one the emulator
had installed, and every generated file agrees. A claim edited by hand fails here, in CHECK-002, and at
MeloPresto Jammer's release check, which runs the same command."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "sdk/conformance/realtime-export/probe/probe_to_facts.py"


def test_the_committed_claim_is_tied_to_its_measured_build():
    run = subprocess.run([sys.executable, str(GENERATOR), "--check"], cwd=ROOT, capture_output=True, text=True)
    assert run.returncode == 0, (run.stdout + run.stderr).strip()
