<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon --> <!-- SPDX-License-Identifier: Apache-2.0 -->

# MeloPresto SDK — Examples

Minimal, self-contained examples showing how to consume the SDK through `melo-api` / `melo-wasm` (import/export/validate MeloPresto Sound JSON, drive the modal engine, render audio).

This directory is a home for those examples. Add each example in its own subfolder with a short README and a single runnable entry point. Examples are Apache-2.0 SDK/adoption code and must consume the Kernel only through `melo-api` / `melo-wasm` — never reach into Kernel crates directly.

## Examples

- `melopresto-jammer/` — MeloPresto™ Jammer sample with wrapper-routed jammer button-field layout, fingertip touch hits, labels, DTf0 lookup, and Pipes MeloPresto DT_Synth playback.
- `jammer-shujaa/` — Jammer Shujaa rhythm-game sample with wrapper-routed labels, pane geometry, keyboard mapping, DTf0 lookup, and Harpsichord MeloPresto DT_Synth playback.
