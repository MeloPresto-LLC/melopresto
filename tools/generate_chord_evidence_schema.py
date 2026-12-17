#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Generate the canonical chord-evidence schema from its Rust reader types.

The schema is written by the `melo-api` test
`chord_evidence_schema_file_matches_the_reader_types`, which compares
`Specs/schemas/chord-evidence-v1.schema.json` with the JSON Schema of the
reader types and, with MELO_WRITE_CHORD_EVIDENCE_SCHEMA set, rewrites it.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess

TEST = 'chord_evidence_schema_file_matches_the_reader_types'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    environment = dict(os.environ)
    if not args.check:
        environment['MELO_WRITE_CHORD_EVIDENCE_SCHEMA'] = '1'
    run = subprocess.run([
        'cargo', 'test', '-p', 'melo-api', '--features', 'song-schema', '--lib',
        '--locked', '--offline', TEST,
    ], cwd=root / 'Libraries/melo', env=environment, text=True, capture_output=True)
    passed = re.search(r'test result: ok\. 1 passed', run.stdout)
    destination = root / 'Specs/schemas/chord-evidence-v1.schema.json'
    if run.returncode != 0 or not passed:
        print(run.stdout[-2000:])
        print(run.stderr[-2000:])
        if args.check:
            raise SystemExit('Chord evidence schema differs; run tools/generate_chord_evidence_schema.py')
        raise SystemExit('Chord evidence schema generation failed')
    if args.check:
        print('MeloPresto Chord evidence schema matches canonical Rust types')
    else:
        print(f'Generated {destination.relative_to(root)}')


if __name__ == '__main__':
    main()
