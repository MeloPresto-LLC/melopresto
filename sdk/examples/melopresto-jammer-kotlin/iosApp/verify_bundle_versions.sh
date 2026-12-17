#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
bundle="${1:?Usage: verify_bundle_versions.sh /path/to/Jammer.app}"
version_of() {
  printf '%s/%s' "$(plutil -extract CFBundleShortVersionString raw "$1/Info.plist")" \
    "$(plutil -extract CFBundleVersion raw "$1/Info.plist")"
}
expected="$(version_of "$bundle")"
if [[ ! "$expected" =~ ^[0-9]+\.[0-9]+\.[0-9]+/[0-9]+$ ]]; then
  echo "Unexpected Jammer version/build: $expected" >&2
  exit 1
fi
for extension in MeloPrestoSinger MeloPrestoSynth; do
  location="$bundle/PlugIns/$extension.appex"
  if [[ ! -f "$location/Info.plist" || "$(version_of "$location")" != "$expected" ]]; then
    echo "$extension must be present and match Jammer version/build $expected" >&2
    exit 1
  fi
done
echo "Jammer, Singer and Synth match at $expected"
