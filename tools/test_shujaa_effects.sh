#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
sdk="${MELO_VST3_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/vst3sdk}"
mts="${MELO_MTS_ESP_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/mts-esp}"
# The ordinary host builder verifies the SDK and every submodule revision.
MELO_VST3_SDK="$sdk" MELO_MTS_ESP_SDK="$mts" bash "$root/tools/build_shujaa_audio.sh" --offline
build="$root/sdk/apps/jammer-shujaa/build/vst3-effects"
if [ "$(uname -s)" != Darwin ]; then
  echo 'This acceptance command currently targets the Mac release.' >&2
  exit 1
fi
export XCODE_VERSION="${XCODE_VERSION:-15.0}"
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
cmake -S "$root/sdk/audio/vst3-host" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DXCODE_VERSION="$XCODE_VERSION" -DMELO_VST3_SDK="$sdk" -DMELO_MTS_ESP_SDK="$mts" -DMELO_HOST_EFFECT_TEST=ON
cmake --build "$build" --target melo_vst3_effect_test again-sample-accurate melo-latency-fixture --parallel 4
export MELO_TEST_HOST="$build/lib/Release/libmelo_vst3_host.dylib"
export MELO_TEST_EFFECT="$build/VST3/Release/again-sample-accurate.vst3"
export MELO_TEST_LATENCY="$build/VST3/Release/melo-latency-fixture.vst3"
export MELO_TEST_INSTRUMENT="${MELO_TEST_INSTRUMENT:-$HOME/Library/Audio/Plug-Ins/VST3/MeloPresto Synth.vst3}"
"$build/bin/Release/melo_vst3_effect_test" "$MELO_TEST_EFFECT"
cargo test --manifest-path "$root/Libraries/melo/Cargo.toml" -p melo-audio-output --locked --offline real_effect_chain -- --ignored --nocapture
