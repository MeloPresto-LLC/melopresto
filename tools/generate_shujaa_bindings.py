#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Generate the desktop bridge from Rust; requires locked UniFFI 0.31.2 on Mac."""
import argparse
from pathlib import Path
import subprocess
import tempfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parent.parent
    workspace=root/'Libraries/melo'
    version=subprocess.check_output(['uniffi-bindgen','--version'],text=True).strip()
    if version!='uniffi-bindgen 0.31.2':
        raise SystemExit('Expected UniFFI 0.31.2; found '+version)
    subprocess.run(['cargo','build','-p','jammer-shujaa-bindings','--locked','--offline'],cwd=workspace,check=True)
    library=workspace/'target/debug/libjammer_shujaa_bindings.dylib'
    relative=Path('org/melopresto/shujaa/bindings/jammer_shujaa_bindings.kt')
    destination=root/'sdk/apps/jammer-shujaa/desktop/src/desktopMain/kotlin'/relative
    with tempfile.TemporaryDirectory(prefix='shujaa-uniffi-') as temporary:
        subprocess.run(['uniffi-bindgen','generate','--library',str(library),'--language','kotlin','--config',str(root/'sdk/jammer-shujaa/bindings/uniffi.toml'),'--out-dir',temporary,'--no-format'],cwd=workspace,check=True)
        content='\n'.join(line.rstrip() for line in (Path(temporary)/relative).read_text().splitlines()).rstrip()+'\n'
    if args.check:
        if not destination.exists() or destination.read_text()!=content:
            raise SystemExit('Game bindings differ; run tools/generate_shujaa_bindings.py')
        print('Game Kotlin bindings match Rust authority')
    else:
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_text(content)
        print('Generated '+str(destination.relative_to(root)))

if __name__=='__main__':
    main()
