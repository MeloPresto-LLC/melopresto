# SPDX-License-Identifier: Apache-2.0
"""Validate the checked-in TiMS-to-MeloPresto research authority."""

from pathlib import Path
import subprocess
import sys
import unittest


class TimsCliSmokeTest(unittest.TestCase):
    def test_research_authority(self):
        root = Path(__file__).resolve().parents[2]
        checker = root / "tools" / "check_tims_to_melo_data.py"
        authority = root / "research" / "tims_to_melopresto"
        run = subprocess.run(
            [
                sys.executable,
                str(checker),
                "--root",
                str(authority),
                "--mode",
                "incremental",
            ],
            cwd=root,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
