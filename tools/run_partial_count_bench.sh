#!/opt/homebrew/bin/bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
#
# Build and run the PartialCountTester example on Android devices reachable by adb.

set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
workspace="$repo_root/Libraries/melo"
adb_bin="${ADB:-$HOME/Library/Android/sdk/platform-tools/adb}"
api_level="${ANDROID_API_LEVEL:-27}"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
out_dir="${PARTIAL_COUNT_OUT_DIR:-$repo_root/../../Plans/Results_PartialCountTester/raw_$timestamp}"
remote_dir="/data/local/tmp/partial_count_tester"
example="partial_count_tester"

mkdir -p "$out_dir"

if [[ ! -x "$adb_bin" ]]; then
  printf 'adb not found or not executable: %s\n' "$adb_bin" >&2
  exit 1
fi

cd "$workspace"
printf 'building host smoke verifier\n'
cargo run -p dt-sound --example "$example" -- --selftest --quick --csv "$out_dir/host_quick.csv"

printf 'building Android release binaries for API %s\n' "$api_level"
cargo ndk -t arm64-v8a -t armeabi-v7a --platform "$api_level" build --release -p dt-sound --example "$example"

mapfile -t devices < <("$adb_bin" devices -l | awk 'NR > 1 && $2 == "device" {print $1}')
if [[ "${#devices[@]}" -eq 0 ]]; then
  printf 'PENDING_PHYSICAL_DEVICE: no adb device attached\n' | tee "$out_dir/PENDING_PHYSICAL_DEVICE.txt"
  printf 'Resume with: PARTIAL_COUNT_OUT_DIR=%q bash tools/run_partial_count_bench.sh\n' "$out_dir" | tee -a "$out_dir/PENDING_PHYSICAL_DEVICE.txt"
  exit 0
fi

binary_for_abi() {
  case "$1" in
    arm64-v8a) printf '%s/target/aarch64-linux-android/release/examples/%s\n' "$workspace" "$example" ;;
    armeabi-v7a) printf '%s/target/armv7-linux-androideabi/release/examples/%s\n' "$workspace" "$example" ;;
    *) return 1 ;;
  esac
}

capacity_masks() {
  local serial="$1"
  local pairs
  pairs="$("$adb_bin" -s "$serial" shell 'for c in /sys/devices/system/cpu/cpu[0-9]*; do id=${c##*cpu}; cap_file=$c/cpu_capacity; if [ -r "$cap_file" ]; then printf "%s %s\n" "$id" "$(cat "$cap_file")"; fi; done' 2>/dev/null | tr -d '\r')" || return 0
  [[ -n "$pairs" ]] || return 0
  local min_cpu max_cpu
  min_cpu="$(printf '%s\n' "$pairs" | awk '
    NF == 2 {
      if (min == "" || $2 < min) { min = $2; min_cpu = $1 }
    }
    END {
      if (min_cpu != "") print min_cpu;
    }')"
  max_cpu="$(printf '%s\n' "$pairs" | awk '
    NF == 2 {
      if (max == "" || $2 > max) { max = $2; max_cpu = $1 }
    }
    END {
      if (max_cpu != "") print max_cpu;
    }')"
  if [[ -n "$min_cpu" ]]; then
    printf 'little %x\n' "$((1 << min_cpu))"
  fi
  if [[ -n "$max_cpu" && "$max_cpu" != "$min_cpu" ]]; then
    printf 'big %x\n' "$((1 << max_cpu))"
  fi
}

run_with_optional_taskset() {
  local serial="$1"
  local label="$2"
  local mask="$3"
  local remote_bin="$4"
  local remote_csv="$5"
  if [[ -n "$mask" ]]; then
    if "$adb_bin" -s "$serial" shell "cd '$remote_dir' && taskset '$mask' ./$(basename "$remote_bin") --selftest --quick"; then
      "$adb_bin" -s "$serial" shell "cd '$remote_dir' && taskset '$mask' ./$(basename "$remote_bin") --full --csv '$remote_csv'"
    else
      printf 'taskset selftest failed for %s mask %s; retrying selftest and full run unpinned\n' "$label" "$mask"
      "$adb_bin" -s "$serial" shell "cd '$remote_dir' && ./$(basename "$remote_bin") --selftest --quick"
      "$adb_bin" -s "$serial" shell "cd '$remote_dir' && ./$(basename "$remote_bin") --full --csv '$remote_csv'"
    fi
  else
    "$adb_bin" -s "$serial" shell "cd '$remote_dir' && ./$(basename "$remote_bin") --selftest --quick"
    "$adb_bin" -s "$serial" shell "cd '$remote_dir' && ./$(basename "$remote_bin") --full --csv '$remote_csv'"
  fi
}

for serial in "${devices[@]}"; do
  device_dir="$out_dir/$serial"
  mkdir -p "$device_dir"
  {
    printf 'adb devices -l\n'
    "$adb_bin" devices -l
    printf '\ngetprop\n'
    "$adb_bin" -s "$serial" shell 'getprop ro.product.model; getprop ro.product.board; getprop ro.product.cpu.abi; getprop ro.build.version.sdk' | tr -d '\r'
    printf '\n/proc/cpuinfo summary\n'
    "$adb_bin" -s "$serial" shell 'grep -E "Hardware|Processor|model name|CPU part|BogoMIPS" /proc/cpuinfo | head -80' | tr -d '\r' || true
    printf '\ncpu capacities\n'
    "$adb_bin" -s "$serial" shell 'for c in /sys/devices/system/cpu/cpu[0-9]*; do id=${c##*cpu}; cap_file=$c/cpu_capacity; if [ -r "$cap_file" ]; then printf "%s %s\n" "$id" "$(cat "$cap_file")"; fi; done' | tr -d '\r' || true
  } > "$device_dir/device_environment.txt"

  abi="$("$adb_bin" -s "$serial" shell getprop ro.product.cpu.abi | tr -d '\r')"
  if [[ "$abi" == "armeabi-v7a" ]]; then
    bench_bin="$(binary_for_abi armeabi-v7a)"
  else
    bench_bin="$(binary_for_abi arm64-v8a)"
  fi
  remote_bin="$remote_dir/$example"
  "$adb_bin" -s "$serial" shell "mkdir -p '$remote_dir'"
  "$adb_bin" -s "$serial" push "$bench_bin" "$remote_bin" > "$device_dir/adb_push.txt"
  "$adb_bin" -s "$serial" shell "chmod 755 '$remote_bin'"

  masks_file="$device_dir/taskset_masks.txt"
  capacity_masks "$serial" > "$masks_file" || true
  if [[ ! -s "$masks_file" ]]; then
    printf 'unpinned \n' > "$masks_file"
  fi

  mapfile -t mask_lines < "$masks_file"
  for mask_line in "${mask_lines[@]}"; do
    read -r label mask <<< "$mask_line"
    [[ -n "$label" ]] || continue
    remote_csv="$remote_dir/${label}_full.csv"
    transcript="$device_dir/${label}_transcript.txt"
    {
      printf 'serial=%s label=%s mask=%s\n' "$serial" "$label" "${mask:-none}"
      run_with_optional_taskset "$serial" "$label" "${mask:-}" "$remote_bin" "$remote_csv"
    } 2>&1 | tee "$transcript"
    "$adb_bin" -s "$serial" pull "$remote_csv" "$device_dir/${label}_full.csv" > "$device_dir/${label}_pull.txt" || true
  done
done

printf 'PartialCountTester outputs: %s\n' "$out_dir"
