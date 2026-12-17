#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Install isolated pinned dependencies for unchanged AugmentedNet inference."""
import argparse
import os
from pathlib import Path
import subprocess
import sys


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',type=Path,default=Path(os.environ.get('MELO_AUGMENTEDNET_RUNTIME',
        str(Path(sys.prefix)/'melo-tool-runtimes/augmentednet-tf-2.20'))))
    args=parser.parse_args()
    if args.runtime.exists() and any(args.runtime.iterdir()):
        import importlib.metadata
        versions={(d.metadata['Name'].lower().replace('_','-'),d.version) for d in importlib.metadata.distributions(path=[str(args.runtime)])}
        expected={'tensorflow':'2.20.0','tf-keras':'2.20.1','pandas':'2.2.3','numpy':'2.2.6','music21':'9.9.1','mlflow-skinny':'3.16.1','protobuf':'6.33.6'}
        if any((n,v) not in versions for n,v in expected.items()):raise ValueError('Existing runtime differs from pinned inference dependencies')
        print(f'Pinned AugmentedNet runtime already present: {args.runtime}')
        return
    requirements=Path(__file__).resolve().parent/'musicxml_to_melo/augmentednet-requirements.txt'
    subprocess.run([sys.executable,'-m','pip','install','--target',str(args.runtime),'-r',str(requirements)],check=True)
    print(f'Pinned AugmentedNet runtime installed: {args.runtime}')


if __name__=='__main__':main()
