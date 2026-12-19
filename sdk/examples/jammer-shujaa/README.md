<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon --> <!-- SPDX-License-Identifier: Apache-2.0 -->

# Jammer Shujaa

This SDK example runs the Jammer Shujaa browser rhythm-game prototype as an Apache-2.0 client of the MeloPresto Kernel through `melo-api` and `melo-wasm`.

Serve it from the repo root:

```sh
python3 -m http.server 8766
```

Then open:

```text
http://127.0.0.1:8766/sdk/examples/jammer-shujaa/index.html
```

Do not open `index.html` directly as a `file://` URL. Chrome blocks local file pages from loading the shared `.wasm` file, so the app shows a localhost error instead of adding a fallback path.

Wrapper services consumed: note names with subscript octave numbers through `note_name_display_label`, note-class labels through `note_class_display_label`, octave numbers through `octave_number`, diatonic styling through `is_diatonic`, button-field layout and button outlines through `whobawi_pane_layout_json`, the note at each layout position through `wicki_layout_lattice_point_json` (which computer key sits at which position is this page's own table), DTf0 note lookup through `dtf0_note_for_period_generator`, and playback through `WasmModalEngine` with `melo_sim_worklet.js`.

The live Phase 0 keyboard proof located Do0 at `(nPer=1,nGen=-2)` by calling `octave_number(candidate_nPer, -2)` until octave `0` was returned. The raw kernel mapping returned `KeyT=(nPer=2,nGen=-3)` and `KeyY=(nPer=1,nGen=-1)`, so `KeyY - KeyT = (nPer=-1,nGen=2)`, matching Do0 to Re0 because Re0 is `(nPer=0,nGen=0)` and Do0 is `(nPer=1,nGen=-2)`.

The shipped key offset is `(delta_nPer=-1,delta_nGen=1)`, applied once to the live kernel key map so `KeyT` becomes Do0. The live-verified Shujaa gap set is `Digit1` and `KeyQ`; those keys are displayed as unmapped and do not play.

The three shared starter songs now use canonical version-3 `.melosong` documents. The browser passes each complete document through the same Rust `song_validate_json` reader as native applications, then reads structural coordinates directly and derives display labels through Kernel functions. Authored arrangement identifiers select targets; no missing difficulty silently falls back to another arrangement. The exact song tuning snapshot sets the instrument's reference pitch and Tone Diamond.

This browser reference retains its existing local demonstration scoring and limited staff. It supports a single musical state and tempo at its fixed diatonic tuning, without recorded backing; unsupported content fails visibly. The native Mac game owns the production phone connection, full staff, shared Rust game rules and performance records. Existing browser demonstration policy is not a second authority for those production rules. The playable keyboard voice and backing notes use the Rust modal engine; the count-in click remains the reference example's short noise buffer.

The imported source was the original standalone Jammer Shujaa prototype HTML file, SHA-256 `fa6cee9a3fb69003994f0ee71f03f4b00738ce18a59e66fdc54a8f1a1f0723f8`. It remains outside the repository; this example is the repo-local migrated copy.
