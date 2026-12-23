#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Verify actual relocated .app contents and execute its own bundled runtime."""
import argparse
import hashlib
import json
import os
import plistlib
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import zipfile


def run(*args, **kwargs):
    result = subprocess.run(args, text=True, capture_output=True, **kwargs)
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        result.check_returncode()
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--require-clean-source', action='store_true')
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    app = root / 'Relocated Game' / args.app.name
    app.parent.mkdir()
    shutil.copytree(args.app, app, symlinks=True)
    contents = app / 'Contents'
    run('codesign', '--verify', '--deep', '--strict', str(app))
    plugin = contents / 'app/resources/instruments/MeloPresto Synth.vst3'
    run('codesign', '--verify', '--deep', '--strict', str(plugin))
    assert 'arm64' in run('lipo', '-info', str(plugin / 'Contents/MacOS/MeloPresto Synth'))
    runtime = contents / 'runtime/Contents/Home'
    assert (runtime / 'lib/server/libjvm.dylib').is_file()
    assert (runtime / 'legal/java.base/LICENSE').is_file()
    notices = contents / 'app/resources/notices'
    components = json.loads((notices / 'components.json').read_text())
    if args.require_clean_source:
        assert components['working_changes'] is False, 'Source archive includes uncommitted changes'
    archive = notices / 'corresponding-source.tar.gz'
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == components['source_archive_sha256']
    with tarfile.open(archive) as source:
        names = set(source.getnames())
        assert 'melopresto/Libraries/melo/Cargo.lock' in names
        assert 'melopresto/sdk/jammer-shujaa/core/src/audio.rs' in names
        for component in components['rust_workspace_resolution']:
            assert component['included_source'] + '/Cargo.toml' in names
    graphics = json.loads((notices / 'graphics/sources.json').read_text())
    for entry in graphics['files']:
        assert hashlib.sha256((notices / 'graphics' / entry['file']).read_bytes()).hexdigest() == entry['sha256']
    assert (notices / 'vst3-sdk/root-LICENSE.txt').read_text().startswith('MIT License')
    assert (notices / 'clap/LICENSE').read_text().startswith('MIT License')
    assert (notices / 'mts-esp/LICENSE').read_text().startswith('Copyright (C) 2021 by ODDSound Ltd.')
    assert components['mts_esp_revision'] == 'f214739b8832e7f297cb9970d0c0efbf783f1462'
    natives = {}
    songs = set()
    assets = set()
    for jar in (contents / 'app').glob('*.jar'):
        with zipfile.ZipFile(jar) as source:
            for name in source.namelist():
                if name.startswith('native/aarch64/') and name.endswith('.dylib'):
                    natives[Path(name).name] = source.read(name)
                if name.startswith('songs/') and name.endswith('.melosong'):
                    songs.add(name)
                if name in ('tutorials/key-change-gesture.mp4', 'fonts/NotoSans.ttf'):
                    assets.add(name)
    assert len(songs) == 6 and len(assets) == 2
    assert set(natives) == {'libjammer_shujaa_bindings.dylib', 'libmelo_audio_output.dylib', 'libmelo_vst3_host.dylib', 'libmelo_clap_host.dylib', 'libmelo_age_range.dylib'}
    binaries = [plugin / 'Contents/MacOS/MeloPresto Synth']
    native_root = root / 'native-inspection'
    native_root.mkdir()
    for name, data in natives.items():
        path = native_root / name
        path.write_bytes(data)
        binaries.append(path)
    linkage = {}
    minimum = plistlib.loads((contents / 'Info.plist').read_bytes())['LSMinimumSystemVersion']
    version = lambda value: tuple(int(n) for n in (value.split('.') + ['0', '0'])[:3])
    for binary in binaries:
        build = run('xcrun', 'vtool', '-show-build', str(binary))
        required = re.search(r'\bminos\s+([\d.]+)', build)
        assert required and version(minimum) >= version(required.group(1)), (minimum, binary.name, build)
        linked = run('otool', '-L', str(binary))
        linkage[binary.name] = linked
        for line in linked.splitlines()[1:]:
            dependency = line.strip().split(' (')[0]
            if dependency == run('otool', '-D', str(binary)).strip().splitlines()[-1]:
                continue  # dylib's own install name is not a dependency
            assert dependency.startswith(('/usr/lib/', '/System/Library/', '@')), dependency
    (root / 'linkage.json').write_text(json.dumps(linkage, indent=2) + '\n')
    environment = {key: value for key, value in os.environ.items() if not key.startswith(('JAVA_', 'JDK_', 'SHUJAA_', 'MELO_', 'DYLD_')) and key != '_JAVA_OPTIONS'}
    output = run(str(contents / 'MacOS/Jammer Shujaa'), '--verify-package', str(root / 'fresh-data'), cwd=root, env=environment)
    (root / 'runtime.log').write_text(output)
    runtime_receipt = json.loads((root / 'fresh-data/package-runtime.json').read_text())
    assert Path(runtime_receipt['runtime']).resolve() == runtime.resolve()
    receipt = {'passed': True, 'relocated_app': str(app), 'songs': sorted(songs), 'native_libraries': sorted(natives), 'signatures_verified': True, 'scope': 'Packaged runtime, resources, native render, and fresh local persistence; physical phone acceptance is separate.'}
    (root / 'package.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
