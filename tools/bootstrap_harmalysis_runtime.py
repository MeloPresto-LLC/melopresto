#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Install the unchanged legacy source parser without replacing modern Lark."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=Path(os.environ.get('MELO_HARMALYSIS_RUNTIME',
        str(Path(sys.prefix) / 'melo-tool-runtimes/harmalysis-0.9.1'))))
    args = parser.parse_args()
    runtime = args.runtime.resolve()
    requirements = Path(__file__).resolve().parent / 'musicxml_to_melo/harmalysis-requirements.txt'
    if runtime.exists() and any(runtime.iterdir()):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from tools.musicxml_to_melo.harmalysis_source import runtime_identity
        runtime_identity(runtime)
        print(f'Pinned Harmalysis runtime already present: {runtime}')
        return
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--target', str(runtime), '-r', str(requirements)], check=True)
    print(f'Pinned Harmalysis runtime installed: {runtime}')


if __name__ == '__main__':
    main()
