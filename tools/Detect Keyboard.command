#!/bin/bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
# Double-click to detect this Mac's built-in keyboard. Writes JSON to a result file
# and copies it to the clipboard.
cd "$(dirname "$0")" || exit 1
RESULT="melo_keyboard_probe_result.json"
echo "Detecting your built-in keyboard..."
OUT="$(swift melo_keyboard_probe.swift 2>&1)"
printf '%s\n' "$OUT" > "$RESULT"
if printf '%s' "$OUT" | grep -q '"physical"'; then
  printf '%s' "$OUT" | pbcopy
  echo "$OUT"; echo
  echo "Saved to $RESULT and copied to clipboard."
else
  echo "Probe did not produce JSON (details saved to $RESULT):"; echo "$OUT"
fi
echo; read -n 1 -s -r -p "Press any key to close this window."; echo
