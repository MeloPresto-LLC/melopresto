#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Stage notices and covered source for the Mac/phone delivery."""
import argparse
import base64
import urllib.request
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent


def command(*args):
    return subprocess.check_output(args, cwd=ROOT)


def sha(path):
    result = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(65536), b''):
            result.update(block)
    return result.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jvm-inventory', type=Path, required=True, nargs='+')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    metadata = json.loads(command('cargo', 'metadata', '--manifest-path', 'Libraries/melo/Cargo.toml', '--locked', '--offline', '--format-version', '1'))
    records = []
    archive = output / 'corresponding-source.tar.gz'
    temporary = output / '.corresponding-source.tar.gz'
    with tarfile.open(temporary, 'w:gz', dereference=False) as bundle:
        # Kernel and SDK source are supplied together with build files and assets.
        prefixes = ['Libraries/melo', 'sdk', 'tools', 'Songs', 'LICENSES', 'Code_Architecture_Rules.md', 'Nomenclature.md']
        files = command('git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--', *prefixes).split(b'\0')
        for relative in sorted(set(files)):
            if not relative:
                continue
            path = ROOT / os.fsdecode(relative)
            if path.is_file() or path.is_symlink():
                bundle.add(path, 'melopresto/' + os.fsdecode(relative), recursive=False)
        for package in metadata['packages']:
            record = {key: package.get(key) for key in ['name', 'version', 'license', 'repository', 'source']}
            if package['source'] is not None:
                directory = Path(package['manifest_path']).parent
                prefix = 'rust-dependencies/' + package['name'] + '-' + package['version']
                bundle.add(directory, prefix)
                record['included_source'] = prefix
            else:
                record['included_source'] = 'melopresto/' + str(Path(package['manifest_path']).parent.relative_to(ROOT))
            records.append(record)
    temporary.replace(archive)
    shutil.copytree(ROOT / 'LICENSES', output / 'melopresto-licenses', dirs_exist_ok=True)
    graphics = ROOT / 'sdk/apps/jammer-shujaa/packaging/notices/graphics'
    graphics_manifest = json.loads((graphics / 'sources.json').read_text())
    # Some upstream notices contain personal addresses. Fetch those into the
    # package only, checking the original bytes against the pinned digest.
    shutil.copytree(graphics, output / 'graphics', dirs_exist_ok=True)
    for entry in graphics_manifest['files']:
        notice = output / 'graphics' / entry['file']
        if not notice.exists():
            with urllib.request.urlopen(entry['url'], timeout=60) as response:
                data = base64.b64decode(response.read())
            if hashlib.sha256(data).hexdigest() != entry['sha256']:
                raise ValueError(f"Unexpected notice digest for {notice.name}")
            notice.write_bytes(data)
        if sha(notice) != entry['sha256']:
            raise ValueError(f"Unexpected notice digest for {notice.name}")
    sdk = Path(os.environ.get('MELO_VST3_SDK', ROOT / 'sdk/apps/jammer-shujaa/build/dependencies/vst3sdk'))
    sdk_output = output / 'vst3-sdk'
    sdk_output.mkdir(exist_ok=True)
    for directory in ['', 'base', 'cmake', 'pluginterfaces', 'public.sdk']:
        data = (sdk / directory / 'LICENSE.txt').read_bytes()
        assert data.startswith(b'MIT License')
        (sdk_output / ((directory or 'root') + '-LICENSE.txt')).write_bytes(data)
    # The CLAP host is compiled against the CLAP headers (MIT).
    clap = Path(os.environ.get('MELO_CLAP_SDK', ROOT / 'sdk/apps/jammer-shujaa/build/dependencies/clap'))
    clap_licence = (clap / 'LICENSE').read_bytes()
    assert clap_licence.startswith(b'MIT License')
    (output / 'clap').mkdir(exist_ok=True)
    (output / 'clap' / 'LICENSE').write_bytes(clap_licence)
    # Both hosts compile ODDSound's MTS-ESP master source, whose licence
    # permits use, copying, modification and distribution for any purpose.
    mts = Path(os.environ.get('MELO_MTS_ESP_SDK', ROOT / 'sdk/apps/jammer-shujaa/build/dependencies/mts-esp'))
    mts_licence = (mts / 'LICENSE').read_bytes()
    assert mts_licence.startswith(b'Copyright (C) 2021 by ODDSound Ltd.')
    (output / 'mts-esp').mkdir(exist_ok=True)
    (output / 'mts-esp' / 'LICENSE').write_bytes(mts_licence)
    jvm = []
    for item in [entry for inventory in args.jvm_inventory for entry in json.loads(inventory.read_text())]:
        path = Path(item.pop('file'))
        item['sha256'] = sha(path)
        item['artifact'] = path.name
        destination = output / 'jvm' / (item['group'] + '-' + item['name'] + '-' + item['version'])
        destination.mkdir(parents=True, exist_ok=True)
        # Published POM metadata identifies each artifact's license and source.
        version_directory = path.parent.parent
        poms = list(version_directory.glob('*/*.pom'))
        for pom in poms:
            shutil.copy2(pom, destination / pom.name)
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as zipped:
                for name in zipped.namelist():
                    if name.endswith('/') or name.endswith('.class'):
                        continue
                    if any(word in Path(name).name.lower() for word in ['license', 'notice', 'copyright']):
                        target = destination / name.replace('/', '__')
                        target.write_bytes(zipped.read(name))
        item['notice_directory'] = str(destination.relative_to(output))
        jvm.append(item)
    result = {'source_commit': command('git', 'rev-parse', 'HEAD').decode().strip(), 'working_changes': bool(command('git', 'status', '--porcelain')), 'source_archive_sha256': sha(archive), 'rust_workspace_resolution': records, 'jvm_runtime': jvm, 'vst3_sdk_revision': command('git', '-C', str(sdk), 'rev-parse', 'HEAD').decode().strip(), 'mts_esp_revision': command('git', '-C', str(mts), 'rev-parse', 'HEAD').decode().strip()}
    (output / 'components.json').write_text(json.dumps(result, indent=2) + '\n')
    java_home = os.environ.get('JAVA_HOME')
    if java_home:
        shutil.copy2(Path(java_home) / 'release', output / 'temurin-build-runtime-release.txt')
    shutil.copy2(ROOT / 'sdk/apps/jammer-shujaa/packaging/NOTICE.txt', output / 'NOTICE.txt')
    print(json.dumps({'passed': True, 'rust_source_packages': len(records), 'jvm_artifacts': len(jvm), 'source_bytes': archive.stat().st_size, 'output': str(output)}))


if __name__ == '__main__':
    main()
