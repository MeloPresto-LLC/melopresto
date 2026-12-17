#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
# Private, installable release-variant APK using the existing development key.
set -euo pipefail
[[ "${1:-}" == --output && $# == 2 ]] || { echo 'Usage: tools/package_shujaa_phone.sh --output NEW_DIRECTORY' >&2; exit 2; }
root="$(cd "$(dirname "$0")/.." && pwd)"
output="$2"
[[ ! -e "$output" ]] || { echo 'Output directory already exists' >&2; exit 1; }
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK directory}"
build_tools="${SHUJAA_ANDROID_BUILD_TOOLS:-$ANDROID_HOME/build-tools/36.0.0}"
key="$HOME/.android/debug.keystore"
[[ -f "$key" ]] || { echo 'The existing private development signing key is missing' >&2; exit 1; }
source="$root/sdk/examples/melopresto-jammer-kotlin/app/build/outputs/apk/shujaaRelease/app-shujaaRelease-unsigned.apk"
[[ -f "$source" ]] || { echo 'Run :app:assembleShujaaRelease before packaging the phone' >&2; exit 1; }
# The APK must hold MeloPresto Synth's parts as measured (the same check assembleShujaaRelease runs).
metadata="$root/sdk/examples/melopresto-jammer-kotlin/synth-plugin/build/generated/aapRes/xml/aap_metadata.xml"
"${SHUJAA_PYTHON:-python3}" "$root/sdk/conformance/realtime-export/probe/probe_to_facts.py" check-synth-package --package "$source" --metadata-source "$metadata" \
  || { echo 'Refused: this release APK does not hold MeloPresto Synth as measured; nothing was signed' >&2; exit 1; }
mkdir -p "$output"
apk="$output/Jammer-Shujaa-private-release.apk"
"$build_tools/apksigner" sign --ks "$key" --ks-key-alias androiddebugkey --ks-pass pass:android --key-pass pass:android --out "$apk" "$source"
"$build_tools/apksigner" verify --verbose --print-certs "$apk" > "$output/signature.txt"
"$build_tools/zipalign" -c -P 16 -v 4 "$apk" > "$output/alignment.txt"
"${SHUJAA_PYTHON:-python3}" "$root/tools/stage_shujaa_notices.py" --jvm-inventory "$root/sdk/apps/jammer-shujaa/desktop/build/runtime-inventory.json" "$root/sdk/examples/melopresto-jammer-kotlin/app/build/shujaa-runtime-inventory.json" --output "$output/notices"
ndk="${ANDROID_NDK_HOME:-$ANDROID_HOME/ndk/28.2.13676358}"
"${SHUJAA_PYTHON:-python3}" "$root/tools/stage_jammer_aap_notices.py" --output "$output/notices"
cp "$ndk/NOTICE" "$output/notices/Android-NDK-NOTICE.txt"
cp "$ndk/NOTICE.toolchain" "$output/notices/Android-NDK-toolchain-NOTICE.txt"
shasum -a 256 "$apk" > "$output/SHA256.txt"
cat > "$output/INSTALL.txt" <<'EOF'
Jammer Shujaa — private one-phone Android build

This is the release variant with the normal MIDI 2 phone connection. It does
not include the debug WebSocket/parameter bridge. It is signed with the local
Android development certificate, not a public production signing identity.
The research MIDI identity 0x007D is authorized for this private delivery only.

Install Jammer-Shujaa-private-release.apk on Android 10 or later with an ARMv7 or
ARM64 processor. Allow installation from your chosen file-transfer application
when Android asks. The Mac and phone must be on the same local network. In the
Mac game choose a song and Prepare phone; in Jammer Shujaa use Connect,
discovery or the address displayed by the Mac. Only one phone is in scope.

Keep the supplied notices and corresponding source with any redistributed
copy. Physical touch, Wi-Fi, and sound acceptance remain a separate check.
EOF
echo "Packaged $apk"
