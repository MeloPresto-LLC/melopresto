#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Generate the canonical MeloPresto Song schema from its Rust reader types."""
import argparse
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    content = subprocess.check_output([
        'cargo', 'run', '-p', 'melo-api', '--bin', 'melo-song-schema',
        '--features', 'song-schema', '--locked', '--offline',
    ], cwd=root / 'Libraries/melo', text=True)
    destination = root / 'Specs/schemas/melosong-v4.schema.json'
    if args.check:
        if not destination.exists() or destination.read_text() != content:
            raise SystemExit('Song schema differs; run tools/generate_song_schema.py')
        print('MeloPresto Song schema matches canonical Rust types')
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content)
        print(f'Generated {destination.relative_to(root)}')


if __name__ == '__main__':
    main()
