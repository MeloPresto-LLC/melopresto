# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Send unmodified melody key numbers to the shared musical analysis."""
import json
from pathlib import Path
import subprocess


def estimate_ambit(keys, tonic):
    workspace = Path(__file__).resolve().parents[2] / "Libraries/melo"
    result = subprocess.run(
        ["cargo", "run", "--quiet", "--locked", "--offline", "-p", "melo-api",
         "--example", "tonic_ambit"],
        cwd=workspace, input=json.dumps([tonic, keys]), text=True,
        capture_output=True, check=True,
    )
    return json.loads(result.stdout)
