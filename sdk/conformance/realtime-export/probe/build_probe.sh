#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
# Build the VST3 and CLAP pitch probes against the pinned VST3 SDK and CLAP
# headers that tools/build_shujaa_audio.sh downloads and checks.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../../../.." && pwd)"
sdk="${MELO_VST3_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/vst3sdk}"
build="${1:-${root}/sdk/apps/jammer-shujaa/build/vst3-pitch-probe}"
[ -e "${sdk}/CMakeLists.txt" ] || { echo 'VST3 SDK cache missing. Run tools/build_shujaa_audio.sh once online or set MELO_VST3_SDK.' >&2; exit 1; }
export XCODE_VERSION="${XCODE_VERSION:-15.0}"
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
clap="${MELO_CLAP_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/clap}"
[ -e "${clap}/include/clap/clap.h" ] || { echo 'CLAP header cache missing. Run tools/build_shujaa_audio.sh once online or set MELO_CLAP_SDK.' >&2; exit 1; }
# Optional: ODDSound's MTS-ESP sources (https://github.com/ODDSound/MTS-ESP, commit f214739) for the probe's "mts" mode.
mts="${MELO_MTS_ESP_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/mts-esp}"
cmake -S "$here" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0 -DXCODE_VERSION="$XCODE_VERSION" -DMELO_VST3_SDK="$sdk" -DMELO_CLAP_SDK="$clap" -DMELO_MTS_ESP_SDK="$mts" >/dev/null
cmake --build "$build" --target vst3_pitch_probe clap_pitch_probe --parallel 6
echo "$build/bin/Release/vst3_pitch_probe"
echo "$build/bin/Release/clap_pitch_probe"
