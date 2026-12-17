#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Check the real phone field stays fixed across a game-state change."""
import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

def bounds(path):
    root=ET.fromstring(Path(path).read_text())
    nodes=[n for n in root.iter('node') if n.get('content-desc')=='MeloPresto button field; Re0 at center']
    assert len(nodes)==1,'Expected one real Re0-centered instrument surface'
    return tuple(map(int,re.findall(r'\d+',nodes[0].get('bounds'))))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before');parser.add_argument('after')
    parser.add_argument('--result',type=Path)
    args=parser.parse_args()
    before,after=bounds(args.before),bounds(args.after)
    assert before==after,f'Connection status moved the instrument: {before} -> {after}'
    if args.result:
        result=json.loads(args.result.read_text())
        captures=result['replay']['capture_metadata']['captures']
        ons=[c for c in captures if c['on']]
        assert ons and any(c['performance_us']>=0 for c in ons),'No scored-period center presses'
        assert all((c['n_per'],c['n_gen'])==(0,0) for c in ons),'A center press selected a neighboring note'
        print(f'Verified {len(ons)} actual center presses selected only structural Re0')
    print(f'Phone button field remained fixed: {before}')

if __name__=='__main__':main()
