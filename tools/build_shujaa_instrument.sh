#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
export MELO_SYNTH_VST3_SDK_DIR="${MELO_VST3_SDK:-${MELO_SYNTH_VST3_SDK_DIR:-$root/sdk/apps/jammer-shujaa/build/dependencies/vst3sdk}}"
[[ -d "$MELO_SYNTH_VST3_SDK_DIR" ]] || { echo 'Pinned VST3 SDK is missing. Run tools/build_shujaa_audio.sh first or set MELO_VST3_SDK.' >&2; exit 1; }
# This wrapper does not install into the user's plug-in directory or fetch dependencies.
export CARGO_NET_OFFLINE=true
bash "$root/tools/test_melo_synth_vst3.sh" --skip-rust-tests
