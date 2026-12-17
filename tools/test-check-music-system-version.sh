#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fixture="$(mktemp -d)"
trap 'rm -rf "$fixture"' EXIT

mkdir -p "$fixture/tools" "$fixture/sdk/examples/melopresto-jammer-kotlin/iosApp" "$fixture/other"
cp "$script_dir/check-music-system-version" "$fixture/tools/check-music-system-version"
chmod +x "$fixture/tools/check-music-system-version"
printf '1.0\n' > "$fixture/MUSIC_SYSTEM_VERSION"
printf 'MARKETING_VERSION = 1.0.0\n' > "$fixture/sdk/examples/melopresto-jammer-kotlin/iosApp/ReleaseVersion.xcconfig"
printf '1.0.9\n' > "$fixture/other/MELOPRESTO_VERSION"

"$fixture/tools/check-music-system-version" --other-repo "$fixture/other"

printf '1.1.0\n' > "$fixture/other/MELOPRESTO_VERSION"
if "$fixture/tools/check-music-system-version" --other-repo "$fixture/other"; then
  echo "expected major.minor mismatch to fail" >&2
  exit 1
fi

printf '1.0.7\n' > "$fixture/other/MELOPRESTO_VERSION"
"$fixture/tools/check-music-system-version" --other-repo "$fixture/other"

echo "check-music-system-version tests passed"
