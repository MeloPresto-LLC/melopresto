#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
# Build the reusable VST3 host and the CLAP host; --offline requires the already
# populated VST3 SDK cache, CLAP header cache and MTS-ESP source cache.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
build="${root}/sdk/apps/jammer-shujaa/build/vst3-host"
sdk="${MELO_VST3_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/vst3sdk}"
pin=3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96
if [ ! -e "${sdk}/.git" ]; then
  if [ "${1:-}" = --offline ]; then
    echo 'VST3 SDK cache missing. Run tools/build_shujaa_audio.sh once online or set MELO_VST3_SDK.' >&2
    exit 1
  fi
  mkdir -p "$(dirname "$sdk")"
  git clone --branch v3.8.1_build_84 --depth 1 https://github.com/steinbergmedia/vst3sdk.git "$sdk"
  git -C "$sdk" submodule update --init --depth 1 base cmake pluginterfaces public.sdk
fi
[ "$(git -C "$sdk" rev-parse HEAD)" = "$pin" ] || { echo 'Unexpected VST3 SDK commit' >&2; exit 1; }
for entry in 'base fcf9da0bd27a16f7f03773a3a39822f28f5c8477' 'cmake 054c9143cbb8d47fc4694e473f2ee3b4d951a8f5' 'pluginterfaces 4f547e8e102b47de4a8b8aaf343c73b700786372' 'public.sdk 586dc5e6c8012c3e4b01c79389375cbe96bdb1da'; do
  sub="${entry%% *}"; expected="${entry#* }"
  [ "$(git -C "$sdk/$sub" rev-parse HEAD)" = "$expected" ] || { echo "Unexpected VST3 SDK submodule $sub" >&2; exit 1; }
done
# ODDSound's MTS-ESP sources: both hosts compile the master source, so that a
# host can be the master of ODDSound's shared tuning table. MELO_MTS_ESP_SDK
# names a copy already on disk.
mts="${MELO_MTS_ESP_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/mts-esp}"
mts_pin=f214739b8832e7f297cb9970d0c0efbf783f1462
if [ ! -e "${mts}/.git" ]; then
  if [ "${1:-}" = --offline ]; then
    echo 'MTS-ESP source cache missing. Run tools/build_shujaa_audio.sh once online or set MELO_MTS_ESP_SDK.' >&2
    exit 1
  fi
  mkdir -p "$(dirname "$mts")"
  git clone https://github.com/ODDSound/MTS-ESP.git "$mts"
  git -C "$mts" checkout --detach "$mts_pin"
fi
[ "$(git -C "$mts" rev-parse HEAD)" = "$mts_pin" ] || { echo 'Unexpected MTS-ESP source commit' >&2; exit 1; }
if [ "$(uname -s)" = Darwin ]; then
  export XCODE_VERSION="${XCODE_VERSION:-15.0}"
  export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
fi
cmake -S "${root}/sdk/audio/vst3-host" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0 -DXCODE_VERSION="${XCODE_VERSION:-}" -DMELO_VST3_SDK="$sdk" -DMELO_MTS_ESP_SDK="$mts"
cmake --build "$build" --parallel 6
# The CLAP (CLever Audio Plug-in) host shares the VST3 host's interface and is
# placed beside it, where the renderer looks for it.
clap="${MELO_CLAP_SDK:-${root}/sdk/apps/jammer-shujaa/build/dependencies/clap}"
clap_pin=a47f6badb49d948fd009998f28309cdab78979c9
if [ ! -e "${clap}/.git" ]; then
  if [ "${1:-}" = --offline ]; then
    echo 'CLAP header cache missing. Run tools/build_shujaa_audio.sh once online or set MELO_CLAP_SDK.' >&2
    exit 1
  fi
  mkdir -p "$(dirname "$clap")"
  git clone https://github.com/free-audio/clap.git "$clap"
  git -C "$clap" checkout --detach "$clap_pin"
fi
[ "$(git -C "$clap" rev-parse HEAD)" = "$clap_pin" ] || { echo 'Unexpected CLAP header commit' >&2; exit 1; }
clap_build="${root}/sdk/apps/jammer-shujaa/build/clap-host"
cmake -S "${root}/sdk/audio/clap-host" -B "$clap_build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0 -DMELO_CLAP_SDK="$clap" -DMELO_MTS_ESP_SDK="$mts" -DMELO_HOST_TESTS="${MELO_HOST_TESTS:-OFF}"
cmake --build "$clap_build" --parallel 6
host_library="$(find "$clap_build/lib/Release" -maxdepth 1 -name '*melo_clap_host*' | head -1)"
cp "$host_library" "$build/lib/Release/"
