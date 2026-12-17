#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Regenerate aggregate notation measurements from frozen and updated records."""
import argparse
import json
from pathlib import Path
import statistics


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--before', type=Path, required=True)
    p.add_argument('--after', type=Path, required=True)
    p.add_argument('--compression', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--statistics', type=Path, required=True)
    args = p.parse_args()
    stats = {}
    for label, path in [('baseline', args.before), ('new', args.after)]:
        names = [row['canonical_melo_name'] for row in json.loads(path.read_text())['rows'] if row.get('canonical_melo_name')]
        stats[label] = {'named_tokens': len(names), 'distinct_full_names': len(set(names)),
            'total_name_characters': sum(map(len, names)), 'mean_name_characters': statistics.mean(map(len, names))}
    compression = json.loads(args.compression.read_text())
    lines = ['<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->', '<!-- SPDX-License-Identifier: Apache-2.0 -->', '',
        '# Chord naming: measured bass-degree revision', '',
        'These measurements use the same current corpus rows before and after the bass-degree change. They supersede the older compression report for current vocabulary counts; earlier research results remain in Git history. Sounding members, exact bass classes, and supplied analytical facts are unchanged.', '',
        '| Measure | Before | After |', '| --- | ---: | ---: |']
    for key in stats['baseline']:
        a, b = stats['baseline'][key], stats['new'][key]
        values = (f'{a:,}', f'{b:,}') if isinstance(a, int) else (f'{a:.6f}', f'{b:.6f}')
        lines.append(f"| {key.replace('_', ' ')} | {values[0]} | {values[1]} |")
    lines += ['', '## Current compression measures', '', '| Stratum | Works | Named tokens | Identities | Full names | Vocabulary ratio |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    for key, group in compression['groups'].items():
        x = group['raw']
        lines.append(f"| {key.replace('_', ' ')} | {x['work_count']:,} | {x['named_count']:,} | {x['distinct_melo_identities_Nj_id']:,} | {x['distinct_melo_full_names_Nj_full']:,} | {x['economy_floor_Q']:.4f} |")
    lines += ['', 'Jazz remains the inferred-shape tier and is excluded from the primary published pool. The JSON companion contains the seeded 10,000-work-bootstrap intervals and rarefaction measurements. The older paired mode-sensitivity study was not rerun for this notation change; its prior result remains historical evidence.', '',
        '## Reproduction', '', 'Generate `compression-metrics.json` with `tools.tims_to_melo.compression_metrics`, using the current canonical authority and original timed Rock analyses. Generate this report and the notation statistics with `tools/report_chord_bass_metrics.py --before <frozen-chord-tokens> --after <new-chord-tokens> --compression <metrics-json> --report <report-md> --statistics <stats-json>`. Execution receipts retain the exact inputs and commands. No restricted token data is included in this aggregate report.', '']
    args.report.write_text('\n'.join(lines))
    args.statistics.write_text(json.dumps(stats, indent=2) + '\n')


if __name__ == '__main__':
    main()
