#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Explicit migration: capture supported prior constructions as named inputs.

Run only for a deliberate retention decision. Ordinary conversion takes the
resulting --construction-choices file and never consults these older names.
This operation never promotes a retained construction into a source function.
"""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
from collections import Counter
from tools.tims_to_melo import stream_rows
from tools.tims_to_melo.canonical_records import _normalizer_fields
from tools.tims_to_melo.chord_evidence import (
    AnalysisSpan, ObservedNote, construction_choice, input_from_record, process_evidence,
)


def capture(previous, current, output, choices_path, report_path):
    previous_choices = {}
    for row in stream_rows.rows(previous):
        name = row.get('canonical_melo_name')
        if name:
            choice = construction_choice(name, 'retained_prior_construction: explicitly captured during approved evidence migration; not a published functional claim')
            if choice:
                previous_choices[row['token_id']] = choice
    choices = json.loads(choices_path.read_text())['choices'] if choices_path.exists() else {}
    counts = Counter()
    unsupported = []
    def migrated():
        for row in stream_rows.rows(current):
            evidence = row.get('chord_evidence')
            choice = previous_choices.get(row['token_id'])
            if row['normalizer_result'] == 'DocumentedUnknown' and evidence and choice:
                if choice['shape_root'] not in row['candidates']:
                    unsupported.append({'token_id': row['token_id'], 'previous_choice': choice, 'candidates': row['candidates']})
                else:
                    choices[row['token_id']] = choice
                    old = evidence['analysis']
                    span = AnalysisSpan(old['id'], F(old['offset']), F(old['offset']) + F(old['duration']),
                        input_from_record(old['native_input']), old['source'], construction_choice=choice)
                    notes = [] if evidence['observation_status'] != 'unavailable' else None
                    if notes is not None:
                        for event in evidence['performed']:
                            for i, point in enumerate(event['evidence']['observation']['notes']):
                                start = F(event['offset'])
                                notes.append(ObservedNote(f"{event['id']}:{i}", start, start + F(event['duration']),
                                    point['n_gen'], point['n_per'], point['height']))
                    updated = process_evidence(span, notes)
                    updated['analysis'].update({k:v for k,v in old.items() if k not in updated['analysis']})
                    row['chord_evidence'] = updated
                    row['construction_choice'] = choice
                    row.update(_normalizer_fields(updated['analysis']['result']))
                    counts['explicit_retained_constructions'] += 1
            if row.get('construction_choice') is None and row.get('canonical_melo_name'):
                row['construction_choice'] = construction_choice(row['canonical_melo_name'], 'existing_canonical_construction')
            counts['rows'] += 1
            yield row
    stream_rows.write(output, migrated())
    choices_path.write_text(json.dumps({'schema':'melo.construction-choices.v1', 'choices':choices}, sort_keys=True,indent=2)+'\n')
    report_path.write_text(json.dumps({'counts':dict(counts), 'unsupported_prior_choices':unsupported},indent=2)+'\n')
    print(dict(counts), 'unsupported',len(unsupported),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ['previous','current','output','choices','report']:
        p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args()
    capture(a.previous,a.current,a.output,a.choices,a.report)
if __name__=='__main__':main()
