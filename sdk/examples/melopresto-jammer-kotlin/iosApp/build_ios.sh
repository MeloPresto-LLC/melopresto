#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

app_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
project_dir="$(cd "$app_dir/.." && pwd)"
sdk_kind="${1:-simulator}"
usage() {
  echo "Usage: $0 [simulator|device] [Debug|Release]" >&2
  echo "       $0 archive /absolute/path.xcarchive" >&2
  exit 2
}
case "$sdk_kind" in
  simulator) destination='generic/platform=iOS Simulator' ;;
  device) destination='generic/platform=iOS' ;;
  archive)
    [[ $# -eq 2 && "$2" == /*.xcarchive ]] || usage
    archive_path="$2"
    [[ ! -e "$archive_path" && ! -L "$archive_path" ]] || {
      echo "Archive path already exists: $archive_path" >&2; exit 2;
    }
    [[ "${MELO_IOS_DEVELOPMENT_TEAM:-}" =~ ^[A-Z0-9]{10}$ ]] || {
      echo "Set MELO_IOS_DEVELOPMENT_TEAM to the verified Apple distribution Team ID." >&2
      exit 2
    }
    for flag in MELO_PRIVATE_SCORE_DEVELOPMENT MELO_JAMMER_PAIRING_DEVELOPMENT MELO_PRIVATE_VOLUME_SHIFT; do
      if [[ -n "${!flag:-}" ]]; then
        echo "Unset $flag before making a store archive." >&2
        exit 2
      fi
    done
    destination='generic/platform=iOS'
    ;;
  *) usage ;;
esac
if [[ "$sdk_kind" != archive ]]; then
  configuration="${2:-Debug}"
  [[ "$configuration" == Debug || "$configuration" == Release ]] || usage
fi

export JAVA_HOME="${JAVA_HOME:-/Applications/Dev/Android Studio.app/Contents/jbr/Contents/Home}"
export PATH="$JAVA_HOME/bin:$PATH"
export ANDROID_HOME="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}}"
if [[ ! -d "$ANDROID_HOME" ]]; then
  echo "Android SDK not found at $ANDROID_HOME; set ANDROID_HOME to the installed SDK" >&2
  exit 1
fi

for required_tool in cargo xcodegen xcodebuild; do
  command -v "$required_tool" >/dev/null || { echo "Missing $required_tool" >&2; exit 1; }
done

cd "$project_dir"
./gradlew :app:writeMeloSoundLibraryAsset :app:writeMeloReceiverProfilesAsset :app:copyAapNotices :app:copyMeloSingerNotices
cd "$app_dir"
xcodegen generate --spec Project.yml
if [[ "$sdk_kind" == archive ]]; then
  # Explicit Release and dedicated DerivedData. Do not grant provisioning
  # updates, upload anything, or silently fall back to unsigned output.
  xcodebuild -project MeloPrestoJammer.xcodeproj -scheme MeloPrestoJammer \
    -configuration Release -destination "$destination" \
    -derivedDataPath "$app_dir/DerivedDataAppStore" -archivePath "$archive_path" \
    "DEVELOPMENT_TEAM=$MELO_IOS_DEVELOPMENT_TEAM" \
    'SWIFT_ACTIVE_COMPILATION_CONDITIONS=MELO_APP_STORE' archive
  "$app_dir/verify_bundle_versions.sh" "$archive_path/Products/Applications/MeloPresto Jammer.app"
else
  xcodebuild -project MeloPrestoJammer.xcodeproj -scheme MeloPrestoJammer \
    -configuration "$configuration" -destination "$destination" -derivedDataPath "$app_dir/DerivedData/$configuration" \
    ARCHS=arm64 ONLY_ACTIVE_ARCH=YES CODE_SIGNING_ALLOWED=NO build
fi
