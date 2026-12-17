#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Render/save/round-trip the staged native scores through the updated Score app."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import subprocess


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--result-root', type=Path, required=True)
    p.add_argument('--score', type=Path, required=True)
    args = p.parse_args()
    root = args.result_root.resolve()
    manifest = json.loads((root / 'ARTIFACT_MANIFEST.json').read_text())
    entries = [item for item in manifest['artifacts'] if item['disposition'] == 'staged' and Path(item['path']).suffix in {'.mscz', '.meloscore'}]
    job_root = root / 'render-jobs'
    job_root.mkdir(exist_ok=True)

    def batch(number, entries):
        jobs = []
        outputs = []
        for item in entries:
            relative = Path(item['path'])
            directory = root / 'rendered' / relative.parent
            directory.mkdir(parents=True, exist_ok=True)
            files = [directory / relative.name, directory / relative.with_suffix('.pdf').name,
                     directory / (relative.stem + '.roundtrip.musicxml')]
            jobs.append({'in': item['staged_path'], 'out': list(map(str, files))})
            outputs.append({'source': item['path'], 'native': str(files[0]), 'pdf': str(files[1]), 'roundtrip': str(files[2])})
        jobfile = job_root / f'batch-{number:03}.json'
        jobfile.write_text(json.dumps(jobs, indent=2) + '\n')
        log = job_root / f'batch-{number:03}.log'
        with log.open('w') as output:
            result = subprocess.run([str(args.score), '-j', str(jobfile)], stdout=output,
                stderr=subprocess.STDOUT, timeout=900, env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'})
        missing = [name for item in outputs for name in [item['native'], item['pdf'], item['roundtrip']]
                   if not Path(name).is_file() or not Path(name).stat().st_size]
        receipt = {'batch': number, 'returncode': result.returncode, 'missing': missing, 'outputs': outputs, 'log': str(log)}
        (job_root / f'batch-{number:03}-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        return receipt

    receipts = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(batch, number, entries[start:start + 25]) for number, start in enumerate(range(0, len(entries), 25))]
        for job in as_completed(jobs):
            receipt = job.result()
            receipts.append(receipt)
            print(f"Batch {receipt['batch']}: {len(receipt['outputs'])} scores, exit {receipt['returncode']}, missing {len(receipt['missing'])}", flush=True)
    report = {'scores': len(entries), 'batches': sorted(receipts, key=lambda row: row['batch'])}
    (root / 'evidence/native-render-report.json').write_text(json.dumps(report, indent=2) + '\n')
    if any(row['returncode'] or row['missing'] for row in receipts):
        raise SystemExit('one or more Score render batches failed; see receipts')


if __name__ == '__main__':
    main()
