#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
# Sequential, fail-closed integrated verifier. Prerequisites must already be cached.
set -euo pipefail
[[ "${1:-}" == --automated && $# == 1 ]] || { echo 'Usage: tools/check_jammer_shujaa.sh --automated' >&2; exit 2; }
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo 'The delivery verifier requires an Apple Silicon Mac.' >&2; exit 1; }
: "${JAVA_HOME:?Set JAVA_HOME to the Java 17 build kit}"
python="${SHUJAA_PYTHON:-python3}"
"$python" -c 'import numpy; import mido'
out="${SHUJAA_CHECK_OUTPUT:-$root/sdk/apps/jammer-shujaa/build/verification/$(date -u +%Y%m%dT%H%M%SZ)}"
[[ ! -e "$out" ]] || { echo "Evidence directory already exists: $out" >&2; exit 1; }
mkdir -p "$out"
out="$(cd "$out" && pwd)"
run() {
  local label="$1"; shift
  echo "RUN $label"
  if "$@" > "$out/$label.log" 2>&1; then
    printf '%s\tPASS\n' "$label" >> "$out/checks.tsv"
  else
    printf '%s\tFAIL\n' "$label" >> "$out/checks.tsv"
    tail -60 "$out/$label.log" >&2
    exit 1
  fi
}
run rust cargo test --manifest-path Libraries/melo/Cargo.toml -p melo-song -p jammer-shujaa-core -p melo-audio-output --locked --offline
run game-bindings "$python" tools/generate_shujaa_bindings.py --check
run phone-bindings "$python" tools/generate_jammer_bindings.py --check
run bundled-instrument bash tools/build_shujaa_instrument.sh
export MELO_TEST_VST3="$root/Libraries/melo/target/melo-synth-vst3/build/VST3/Release/MeloPresto Synth.vst3"
export MELO_TEST_INSTRUMENT="$MELO_TEST_VST3"
# MeloPresto Synth supports initial note tuning and held-note tuning expressions. The
# complete optional profile protocol is independently covered by its fixture.
export SHUJAA_EXPECT_FULL_PROFILE=0
export SHUJAA_AUDIO_EVIDENCE="$out"
run desktop sdk/examples/melopresto-jammer-kotlin/gradlew -p sdk/apps/jammer-shujaa :desktop:desktopTest :connection:jvmTest :desktop:boundedRecordingIndexTest :desktop:boundedBackingImportTest :desktop:createDistributable :desktop:packageDmg --offline --no-daemon
run effects bash tools/test_shujaa_effects.sh
run digital-audio "$python" tools/check_shujaa_audio.py "$out/delayed-vst3.f32" --output "$out/digital-audio.json"
run package "$python" tools/check_shujaa_package.py "$root/sdk/apps/jammer-shujaa/desktop/build/compose/binaries/main/app/Jammer Shujaa.app" --output "$out/packaged"
run packaged-audio "$python" tools/check_shujaa_audio.py "$out/packaged/fresh-data/delayed-vst3.f32" --output "$out/packaged/digital-audio.json"
# Only the four explicitly hardware-dependent transport tests, with no other
# builds running. This may produce a quiet test tone on the selected Mac output.
run mac-output cargo test --manifest-path Libraries/melo/Cargo.toml -p melo-audio-output --locked --offline macos::tests:: -- --ignored --test-threads=1 --nocapture
run android env JAVA_HOME="${SHUJAA_ANDROID_JAVA_HOME:-/Applications/Dev/Android Studio.app/Contents/jbr/Contents/Home}" sdk/examples/melopresto-jammer-kotlin/gradlew -p sdk/examples/melopresto-jammer-kotlin assembleDebug assembleRelease testDebugUnitTest testReleaseUnitTest --offline --no-daemon
run diff git diff --check
printf 'AUTOMATED_PASS\nPhysical-phone and manual sensory acceptance remain separate.\n' > "$out/result.txt"
echo "PASS: $out"
