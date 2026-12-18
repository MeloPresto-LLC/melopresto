#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

if [[ $# != 1 || $1 != /* || -e $1 ]]; then
    echo "Usage: bash tools/tests/run_tims_to_midi.sh /absolute/path/to/new-output-dir" >&2
    exit 2
fi
out=$1
cd "$(dirname "$0")/../.."
base=https://github.com/MeloPresto-LLC/melopresto-alpha/releases/download/alpha-2026-12-11-r2
case "$(uname -s)/$(uname -m)" in
    Darwin/arm64)
        asset=MeloPresto-Score-alpha-mac-arm64.dmg
        digest=70d42a43d91a7b930d1089b20390e425644d94b98cbaaa59d9706eaf8b998603 ;;
    Darwin/x86_64)
        asset=MeloPresto-Score-alpha-mac-x86_64.dmg
        digest=125b8eebd7da450bd082dadd188a9eb04aa306f562efad2e0b394c295061db94 ;;
    *) echo "The pinned Alpha disk image requires macOS." >&2; exit 2 ;;
esac

mkdir -p "$out"
volume="$out/score-volume"
mkdir "$volume"
curl --fail --silent --show-error --location --retry 3 "$base/$asset" -o "$out/$asset"
printf '%s  %s\n' "$digest" "$out/$asset" | shasum --algorithm 256 --check -
# macOS can hold the app volume briefly after Score exits.
detach_score() {
    local delay
    for delay in 1 2 4 8; do
        if hdiutil detach "$volume"; then
            return 0
        fi
        sleep "$delay"
    done
    hdiutil detach "$volume"
}
hdiutil attach -readonly -nobrowse -mountpoint "$volume" "$out/$asset"
trap detach_score EXIT

apps=("$volume"/*.app)
if [[ ${#apps[@]} != 1 || ! -d ${apps[0]} ]]; then
    echo "Expected exactly one application in the pinned disk image." >&2
    exit 1
fi
app=${apps[0]}
executable=$(/usr/libexec/PlistBuddy -c 'Print CFBundleExecutable' "$app/Contents/Info.plist")
bash tools/tests/prove_tims_to_midi.sh "$app/Contents/MacOS/$executable" "$out/proof"
{
    printf 'Score asset: %s\nSHA-256: %s\n' "$asset" "$digest"
    printf 'MeloPresto source commit: '
    git rev-parse HEAD
    python --version
    rustc --version
    shasum --algorithm 256 tools/tests/fixtures/tims_to_midi_c_major.musicxml \
        "$out/proof/exercise.melo.musicxml" "$out/proof/exercise.mscz" \
        "$out/proof/direct.mid" "$out/proof/reopened.mid"
} | tee "$out/provenance.txt"
