#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Regenerate MeloPresto Jammer Kotlin bindings from the locked Rust library.

Requires the UniFFI binding generator matching Cargo.lock (currently 0.31.2).
Normalizes trailing whitespace emitted by the generator for clean Git diffs.
The installed Android package identity remains unchanged during this migration.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='verify without writing')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    workspace = root / 'Libraries/melo'
    version = subprocess.check_output(['uniffi-bindgen', '--version'], text=True).strip()
    if version != 'uniffi-bindgen 0.31.2':
        raise SystemExit('Expected uniffi-bindgen 0.31.2; found ' + version)
    subprocess.run(['cargo', 'build', '-p', 'melo-uniffi', '--locked', '--offline'], cwd=workspace, check=True)
    library = workspace / 'target/debug/libmelo_uniffi.dylib'
    if not library.exists():
        raise SystemExit('This generation recipe requires the native macOS library: ' + str(library))
    relative = Path('org/melopresto/jammer/uniffi/melo_uniffi.kt')
    destination = root / 'sdk/examples/melopresto-jammer-kotlin/app/src/androidMain/kotlin' / relative
    with tempfile.TemporaryDirectory(prefix='melopresto-uniffi-') as temporary:
        subprocess.run(['uniffi-bindgen', 'generate', '--library', str(library), '--language', 'kotlin', '--config', str(root / 'sdk/examples/melopresto-jammer-kotlin/uniffi.toml'), '--out-dir', temporary, '--no-format'], cwd=workspace, check=True)
        generated = Path(temporary) / relative
        content = '\n'.join(line.rstrip() for line in generated.read_text().splitlines()) + '\n'
    if args.check:
        if destination.read_text() != content:
            raise SystemExit('Kotlin bindings differ; rerun tools/generate_jammer_bindings.py')
        print('Generated Kotlin bindings match the Rust authority')
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content)
        print('Regenerated ' + str(destination.relative_to(root)))


if __name__ == '__main__':
    main()
