#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

set -u

device_smoke=0
if [ "${1:-}" = "--device-smoke" ]; then
  device_smoke=1
elif [ "${1:-}" != "" ]; then
  printf 'usage: %s [--device-smoke]\n' "$0" >&2
  exit 2
fi

script_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
repo_root="$(CDPATH= cd -- "${script_dir}/.." && pwd)"
mobile_dir="${repo_root}/sdk/examples/melopresto-jammer-kotlin"
default_java_home="/Applications/Dev/Android Studio.app/Contents/jbr/Contents/Home"
crash_pattern='FATAL EXCEPTION|AndroidRuntime|UnsatisfiedLinkError|No implementation found|SIGSEGV|SIGABRT|RegisterNatives failed'

rows=()
missing_tools=0
failures=0

add_row() {
  rows+=("$1|$2|$3")
}

print_summary() {
  printf '\nMeloPresto Jammer Android verifier evidence\n'
  printf '%-24s | %-10s | %s\n' "Check" "Result" "Evidence"
  printf '%-24s-+-%-10s-+-%s\n' "------------------------" "----------" "----------------------------------------"
  for row in "${rows[@]}"; do
    IFS='|' read -r name result evidence <<<"$row"
    printf '%-24s | %-10s | %s\n' "$name" "$result" "$evidence"
  done
}

mark_missing() {
  add_row "$1" "MISSING" "$2"
  missing_tools=1
}

mark_fail() {
  add_row "$1" "FAIL" "$2"
  failures=1
}

mark_pass() {
  add_row "$1" "PASS" "$2"
}

find_android_sdk() {
  if [ -f "${mobile_dir}/local.properties" ]; then
    awk -F= '/^sdk.dir=/ {print $2; exit}' "${mobile_dir}/local.properties"
  elif [ -n "${ANDROID_HOME:-}" ]; then
    printf '%s\n' "${ANDROID_HOME}"
  elif [ -n "${ANDROID_SDK_ROOT:-}" ]; then
    printf '%s\n' "${ANDROID_SDK_ROOT}"
  fi
}

if [ -x "${JAVA_HOME:-}/bin/java" ]; then
  java_home="${JAVA_HOME}"
elif [ -x "${default_java_home}/bin/java" ]; then
  java_home="${default_java_home}"
else
  java_home=""
fi

if [ -n "${java_home}" ]; then
  java_version="$("${java_home}/bin/java" -version 2>&1 | head -1)"
  mark_pass "JDK" "JAVA_HOME=${java_home}; ${java_version}"
else
  mark_missing "JDK" "Set JAVA_HOME or install Android Studio JBR at ${default_java_home}"
fi

android_sdk="$(find_android_sdk || true)"
if [ -n "${android_sdk}" ] && [ -d "${android_sdk}" ]; then
  mark_pass "Android SDK" "${android_sdk}"
else
  mark_missing "Android SDK" "Set sdk.dir in ${mobile_dir}/local.properties or ANDROID_HOME"
fi

if [ -n "${android_sdk}" ] && [ -d "${android_sdk}/ndk" ]; then
  ndk_dir="$(find "${android_sdk}/ndk" -mindepth 1 -maxdepth 1 -type d | sort | tail -1)"
else
  ndk_dir=""
fi
if [ -n "${ndk_dir}" ] && [ -d "${ndk_dir}" ]; then
  mark_pass "Android NDK" "${ndk_dir}"
else
  mark_missing "Android NDK" "Install an NDK under ${android_sdk:-<unknown-sdk>}/ndk"
fi

if command -v cargo-ndk >/dev/null 2>&1; then
  mark_pass "cargo-ndk" "$(command -v cargo-ndk)"
else
  mark_missing "cargo-ndk" "Install cargo-ndk so Gradle can build melopresto-jammer-engine for Android"
fi

if [ -x "${mobile_dir}/gradlew" ]; then
  mark_pass "Gradle wrapper" "${mobile_dir}/gradlew"
else
  mark_missing "Gradle wrapper" "Missing executable gradlew in ${mobile_dir}"
fi

if [ "${missing_tools}" -ne 0 ]; then
  add_row "Build" "BLOCKED" "Missing required tool(s); no build attempted"
  print_summary
  exit 0
fi

export JAVA_HOME="${java_home}"
if (cd "${mobile_dir}" && ./gradlew clean assembleDebug testDebugUnitTest --offline --no-daemon); then
  mark_pass "Gradle build/test" "./gradlew clean assembleDebug testDebugUnitTest --offline --no-daemon"
else
  mark_fail "Gradle build/test" "Gradle command failed"
  print_summary
  exit 1
fi

apk="${mobile_dir}/app/build/outputs/apk/debug/app-debug.apk"
if [ -f "${apk}" ]; then
  mark_pass "Debug APK" "${apk}"
else
  mark_fail "Debug APK" "Expected APK missing at ${apk}"
  print_summary
  exit 1
fi

if command -v unzip >/dev/null 2>&1; then
  apk_listing="$(unzip -Z1 "${apk}" 2>/dev/null)"
else
  apk_listing=""
fi
required_libs="lib/armeabi-v7a/libmelopresto_jammer_engine.so lib/arm64-v8a/libmelopresto_jammer_engine.so lib/armeabi-v7a/libmelopresto_synth_aap.so lib/arm64-v8a/libmelopresto_synth_aap.so lib/armeabi-v7a/libc++_shared.so lib/arm64-v8a/libc++_shared.so"
missing_libs=""
for lib in ${required_libs}; do
  if ! printf '%s\n' "${apk_listing}" | grep -qx "${lib}"; then
    missing_libs="${missing_libs} ${lib}"
  fi
done
if [ -z "${missing_libs}" ]; then
  mark_pass "APK native libs" "${required_libs}"
else
  mark_fail "APK native libs" "Missing:${missing_libs}"
  print_summary
  exit 1
fi

if printf '%s\n' "${apk_listing}" | grep -qx "lib/.*/libmelo_uniffi.so"; then
  mark_fail "APK single shared library" "libmelo_uniffi.so must not be packaged; the engine ships as one library, libmelopresto_jammer_engine.so"
  print_summary
  exit 1
else
  mark_pass "APK single shared library" "no libmelo_uniffi.so packaged"
fi

# MeloPresto Jammer's own engine library holds no sound production: of the package's native
# libraries only MeloPresto Synth's plug-in library, loaded in process :synth, does.
if python3 "${repo_root}/tools/check_jammer_no_sound_production.py" apk "${apk}"; then
  mark_pass "APK sound production" "only libmelopresto_synth_aap.so holds sound production"
else
  mark_fail "APK sound production" "a native library other than libmelopresto_synth_aap.so holds sound production"
  print_summary
  exit 1
fi

# MeloPresto Synth ships in this package: its native library (above), the aap_metadata resource its
# AAP service names, and the AAP library's licence texts.
missing_synth=""
for notice in assets/notices/aap/aap-core-LICENSE.txt assets/notices/aap/cmidi2-LICENSE.txt assets/notices/aap/sources.json; do
  if ! printf '%s\n' "${apk_listing}" | grep -qx "${notice}"; then
    missing_synth="${missing_synth} ${notice}"
  fi
done
aapt2_tool="$(ls -d "${android_sdk}"/build-tools/*/aapt2 2>/dev/null | sort | tail -n 1)"
if [ -z "${aapt2_tool}" ] || ! "${aapt2_tool}" dump resources "${apk}" 2>/dev/null | grep -Eq 'resource 0x[0-9a-f]+ xml/aap_metadata$'; then
  missing_synth="${missing_synth} xml/aap_metadata"
fi
if [ -z "${missing_synth}" ]; then
  mark_pass "APK MeloPresto Synth" "libmelopresto_synth_aap.so for both ABIs, xml/aap_metadata, assets/notices/aap"
else
  mark_fail "APK MeloPresto Synth" "Missing:${missing_synth}"
  print_summary
  exit 1
fi

packaged_lessons="$(printf '%s\n' "${apk_listing}" | grep -E '\.melosong$' || true)"
if [ -z "${packaged_lessons}" ]; then
  mark_pass "External lesson payloads" "No .melosong lesson payload is embedded in the APK"
else
  mark_fail "External lesson payloads" "APK contains lesson payload(s): ${packaged_lessons}"
  print_summary
  exit 1
fi

adb_bin=""
if [ -n "${android_sdk}" ] && [ -x "${android_sdk}/platform-tools/adb" ]; then
  adb_bin="${android_sdk}/platform-tools/adb"
elif command -v adb >/dev/null 2>&1; then
  adb_bin="$(command -v adb)"
fi

if [ -z "${adb_bin}" ]; then
  if [ "${device_smoke}" -eq 1 ]; then
    mark_fail "ADB" "ADB required for --device-smoke but not found"
    print_summary
    exit 1
  fi
  add_row "ADB/device smoke" "SKIP" "ADB not found; default mode does not require a device"
  print_summary
  exit 0
fi

serial="$("${adb_bin}" devices | awk 'NR > 1 && $2 == "device" {print $1; exit}')"
if [ "${device_smoke}" -ne 1 ]; then
  if [ -n "${serial}" ]; then
    add_row "ADB/device smoke" "SKIP" "Device ${serial} present; rerun with --device-smoke to install and launch"
  else
    add_row "ADB/device smoke" "SKIP" "No device required in default mode"
  fi
  print_summary
  exit 0
fi

if [ -z "${serial}" ]; then
  mark_fail "ADB device" "No online Android device or emulator found for --device-smoke"
  print_summary
  exit 1
fi

if ! "${adb_bin}" -s "${serial}" install -r "${apk}"; then
  mark_fail "Device install" "adb install failed on ${serial}"
  print_summary
  exit 1
fi
"${adb_bin}" -s "${serial}" logcat -c
if ! "${adb_bin}" -s "${serial}" shell am start -n com.melopresto.jammer/org.melopresto.jammer.MainActivity --ez org.melopresto.jammer.AUDIO_SMOKE true --ez org.melopresto.jammer.DEBUG_AGE_GATE_PASSED true >/dev/null; then
  mark_fail "Device launch" "adb am start failed on ${serial}"
  print_summary
  exit 1
fi
sleep 3
logcat="$("${adb_bin}" -s "${serial}" logcat -d)"
if printf '%s\n' "${logcat}" | grep -Eq "${crash_pattern}"; then
  mark_fail "Device crash scan" "fatal/native crash marker found"
  print_summary
  exit 1
fi
# The engine makes no synthesizer's sound; the smoke check is that its library loaded, its entry
# points registered and its output stream started.
if printf '%s\n' "${logcat}" | grep -q 'JammerAudioSmoke engine_started=true'; then
  mark_pass "Device smoke" "JammerAudioSmoke engine_started=true on ${serial}"
else
  mark_fail "Device smoke" "Missing JammerAudioSmoke engine_started=true on ${serial}"
  print_summary
  exit 1
fi

print_summary
