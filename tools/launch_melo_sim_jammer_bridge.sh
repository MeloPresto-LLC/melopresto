#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

set -euo pipefail

PORT="${MELOSIM_JAMMER_PORT:-8787}"
PACKAGE="com.melopresto.jammer"
ACTIVITY="${PACKAGE}/org.melopresto.jammer.MainActivity"
BRIDGE_EXTRA="org.melopresto.jammer.DEBUG_PARAM_BRIDGE"
BRIDGE_PORT_EXTRA="org.melopresto.jammer.DEBUG_PARAM_BRIDGE_PORT"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MELOSIM_HTML="${REPO_ROOT}/sdk/web/melo-sim/dist/MeloPresto_Simulator.html"

if [[ -x "${ANDROID_HOME:-}/platform-tools/adb" ]]; then
  ADB="${ANDROID_HOME}/platform-tools/adb"
elif [[ -x "${ANDROID_SDK_ROOT:-}/platform-tools/adb" ]]; then
  ADB="${ANDROID_SDK_ROOT}/platform-tools/adb"
elif [[ -x "$HOME/Library/Android/sdk/platform-tools/adb" ]]; then
  ADB="$HOME/Library/Android/sdk/platform-tools/adb"
else
  ADB="adb"
fi

if ! [[ "${PORT}" =~ ^[0-9]+$ ]] || (( PORT < 1 || PORT > 65535 )); then
  echo "Invalid MELOSIM_JAMMER_PORT: ${PORT}" >&2
  exit 2
fi

pick_device() {
  if [[ -n "${ANDROID_SERIAL:-}" ]]; then
    echo "${ANDROID_SERIAL}"
    return
  fi
  "${ADB}" devices | awk 'NR > 1 && $2 == "device" { print $1 }' | head -n 1
}

SERIAL="$(pick_device)"
if [[ -z "${SERIAL}" ]]; then
  echo "No attached Android device found. Connect the Z Fold over USB and enable USB debugging." >&2
  exit 1
fi

echo "Using Android device: ${SERIAL}"
echo "Forwarding localhost:${PORT} -> MeloPresto Jammer:${PORT}"
"${ADB}" -s "${SERIAL}" forward --remove "tcp:${PORT}" >/dev/null 2>&1 || true
"${ADB}" -s "${SERIAL}" forward "tcp:${PORT}" "tcp:${PORT}" >/dev/null

echo "Cold-starting MeloPresto Jammer with MeloPresto Simulator debug bridge enabled"
"${ADB}" -s "${SERIAL}" shell am force-stop "${PACKAGE}" >/dev/null
"${ADB}" -s "${SERIAL}" shell am start \
  -n "${ACTIVITY}" \
  --ez "${BRIDGE_EXTRA}" true \
  --ez org.melopresto.jammer.DEBUG_AGE_GATE_PASSED true \
  --ei "${BRIDGE_PORT_EXTRA}" "${PORT}" >/dev/null

bridge_snapshot_ready() {
  local response
  response="$(
    curl --max-time 1 -i -N \
      -H "Connection: Upgrade" \
      -H "Upgrade: websocket" \
      -H "Sec-WebSocket-Version: 13" \
      -H "Sec-WebSocket-Key: $(openssl rand -base64 16)" \
      "http://127.0.0.1:${PORT}/" 2>/dev/null || true
  )"
  [[ "${response}" == *"101 Web Socket Protocol Handshake"* && "${response}" == *"\"type\":\"snapshot\""* ]]
}

echo "Waiting for forwarded WebSocket bridge..."
for _ in {1..40}; do
  if bridge_snapshot_ready; then
    echo "MeloPresto Simulator MeloPresto Jammer bridge is ready at ws://localhost:${PORT}"
    if [[ "${MELOSIM_OPEN:-1}" != "0" ]]; then
      open "${MELOSIM_HTML}" >/dev/null 2>&1 || true
    fi
    echo "${MELOSIM_HTML}"
    exit 0
  fi
  sleep 0.2
done

echo "Bridge did not become reachable at localhost:${PORT}." >&2
echo "Check that the installed MeloPresto Jammer build is a debug build with the MeloPresto Simulator bridge enabled." >&2
exit 1
