#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
# Local gate for the two plug-in hosts: builds the VST3 host and the CLAP host
# with their fixture plug-ins and runs the host tests, among them each host as
# MTS-ESP master (ODDSound's shared tuning table). It needs the pinned VST3
# SDK, CLAP headers and MTS-ESP sources (tools/build_shujaa_audio.sh fetches
# them once), so it is not part of tools/check_split_readiness.sh.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
sdk="${MELO_VST3_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/vst3sdk}"
clap="${MELO_CLAP_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/clap}"
mts="${MELO_MTS_ESP_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/mts-esp}"
[ "$(uname -s)" = Darwin ] || { echo 'This gate currently targets the Mac.' >&2; exit 1; }
export XCODE_VERSION="${XCODE_VERSION:-15.0}"
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
vst3_build="$root/sdk/apps/jammer-shujaa/build/vst3-effects"
cmake -S "$root/sdk/audio/vst3-host" -B "$vst3_build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DXCODE_VERSION="$XCODE_VERSION" -DMELO_VST3_SDK="$sdk" -DMELO_MTS_ESP_SDK="$mts" -DMELO_HOST_EFFECT_TEST=ON >/dev/null
cmake --build "$vst3_build" --target melo_vst3_midi_test melo_vst3_mts_test melo-midi-fixture melo_vst3_effect_test again-sample-accurate --parallel 6 >/dev/null
"$vst3_build/bin/Release/melo_vst3_midi_test" "$vst3_build/VST3/Release/melo-midi-fixture.vst3"
"$vst3_build/bin/Release/melo_vst3_mts_test" "$vst3_build/VST3/Release/melo-midi-fixture.vst3"
"$vst3_build/bin/Release/melo_vst3_effect_test" "$vst3_build/VST3/Release/again-sample-accurate.vst3"
clap_build="$root/sdk/apps/jammer-shujaa/build/clap-host-tests"
cmake -S "$root/sdk/audio/clap-host" -B "$clap_build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0 -DMELO_CLAP_SDK="$clap" -DMELO_MTS_ESP_SDK="$mts" -DMELO_HOST_TESTS=ON >/dev/null
cmake --build "$clap_build" --parallel 6 >/dev/null
"$clap_build/bin/Release/melo_clap_host_test" "$clap_build/CLAP/Release/melo-clap-fixture.clap"
"$clap_build/bin/Release/melo_clap_mts_test" "$clap_build/CLAP/Release/melo-clap-fixture.clap"
echo 'realtime host checks passed'
