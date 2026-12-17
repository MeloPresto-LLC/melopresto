# MeloPresto Rust License Architecture

**Status:** Draft implementation architecture.
**Date:** June 2026
**Scope:** Rust crates under `Libraries/melo`.

This document translates the internal FOSS license strategy into code-boundary rules for the MeloPresto Rust workspace. It is not legal advice. Counsel should review the final license text, contributor policy, trademark policy, certification-mark rules, and third-party dependency notices before public release.

Project-wide code architecture rules live in the project-root `Code_Architecture_Rules.md`. This document remains the Rust workspace license architecture and implementation rationale.

The key decision is a two-surface architecture:

- **MPL-2.0 kernel:** the canonical MeloPresto implementation. Improvements to these files should stay in the shared commons.
- **Apache-2.0 non-kernel surface:** stable APIs, schemas, validators, examples, bindings, and platform glue. These should be as easy as possible for makers, app developers, hardware vendors, teachers, and researchers to adopt.

Certification is separate. No software license grants the right to use MeloPresto marks, badges, registry claims, or certification phrases. Those rights come only from the relevant trademark or certification contract.

For this boundary, MeloPresto LLC (the founder-owned company that holds the MeloPresto intellectual property, per the 2026-08 owner decision) stewards the standard, the licensing, and the certification program; the earlier Foundation, JiMS Licensing LLC, and Plamondon Music Products LLC scheme is deprecated. Product and courseware makers, first- or third-party, sit alongside that boundary. Game-based instruction is courseware in MeloPresto. Rocksmith-style scoring, streaks, guided practice, progression, and lesson mechanics are product/adoption surfaces; they consume Kernel music semantics but do not belong in the Kernel.

---

## 1. Design Principle

The Rust code should make the business strategy visible:

1. **Spread first.** The public implementation surface must be easy to adopt.
2. **Certification revenue second.** Trust lives in marks, certification, tests, audits, and registries, not in copyright restrictions on ordinary use.
3. **Product revenue third.** Product code, premium courseware, hosted services, and paid content may be proprietary where that funds the ecosystem.
4. **Do not leave money on the table by accident.** Open the layers whose openness compounds adoption; protect the layers whose control funds quality and trust.

For code, this means:

- Put canonical theory, syntonic geometry, and DSP math in the MPL kernel.
- Put low-friction integration surfaces in Apache crates.
- Keep trademarks and certification claims out of both licenses.
- Keep third-party license provenance explicit.

---

## 2. What "Kernel" Means Here

The MeloPresto kernel is not a platform runtime. It is the canonical implementation of the mathematical, geometric, and signal-processing facts that make MeloPresto MeloPresto.

The kernel has three major sublayers:

| Kernel sublayer | What belongs here | Target license |
|---|---|---|
| Deep theory | Lattice points and vectors, intervals, note classes, notes, scales, modes, chords, temperament primitives, tuning math | MPL-2.0 |
| Syntonic geometry | Note-layouts, button-fields, shear transforms, staff geometry, sequencer geometry, tonnetz geometry, hit-test geometry when it follows from the syntonic lattice. | MPL-2.0 |
| DSP/math core | Platform-neutral synthesis algorithms, resonator math, modal voice behavior, allocation-free sample processing | MPL-2.0 |

The kernel must not own app widgets, browser DOM code, Android views, SwiftUI views, certification branding, payment logic, or proprietary lesson sequencing. It may compute renderer-neutral geometry and audio samples.

---

## 3. What "Non-Kernel" Means Here

The non-kernel surface is everything that helps the world use the kernel without becoming part of the canonical MeloPresto implementation itself.

| Non-kernel surface | What belongs here | Target license |
|---|---|---|
| Public API wrapper | Stable maker-facing DTOs, conversion helpers, high-level entry points, compatibility-oriented functions | Apache-2.0 |
| Data exchange | Schemas-as-code, file-format helpers, import/export structures, validators, examples-as-code | Apache-2.0 |
| Platform bindings | WASM, UniFFI, Kotlin, Swift, Android/iOS/web host glue | Apache-2.0 |
| Examples and starter code | Copyable sample apps and integration snippets | Apache-2.0 |
| Documentation prose | Human-readable explanation | CC-BY-4.0 for MeloPresto-owned prose unless otherwise stated |
| Maker/content works | MeloPresto Sounds, MeloPresto Songs, lessons, and examples-as-data | Licensed by maker; CC-BY-4.0 when owned by MeloPresto LLC |
| Functional musical/acoustic systems | Exciters, bodies, temperaments, and similar underlying systems/facts/models | No MeloPresto copyright claim in the underlying system; repo files still need provenance/source-of-truth metadata |

MeloPresto Sound uses three separate layers:

1. **Kernel/internal code:** canonical MeloPresto Sound read/write, load/save, validation, normalization, semantic interpretation, internal use, and render behavior. This belongs on the kernel side and defaults to MPL-2.0 when it is canonical implementation.
2. **Apache API surface:** import/export is external-code-facing. Stable DTOs, maker-facing helpers, validators, schema conveniences, and examples belong in `melo-api` or another Apache adoption surface.
3. **Catalog/data:** the MeloPresto Sound catalog, bodies, temperaments, indexes, examples-as-data, and future sound packs are data/content with separate provenance and release-license decisions. The 2032-sourced MeloPresto Sound preset files are marked `CC-BY-4.0` with copyright holder `Milne & Prechtl LLC`; bodies, temperaments, indexes, future packs, and other content/data classes need their own explicit decisions.

Apache crates may depend on MPL crates. That is the intended wrapper pattern: the wrapper can be Apache while the canonical implementation files remain MPL. The wrapper should not copy MPL implementation into Apache files. It should call the kernel through clean APIs.

---

## 4. Current Crate Classification

This is the target classification for the current workspace. It is now encoded in the crate `Cargo.toml` metadata for the current transition state.

| Crate | Intended layer | Target license | Notes |
|---|---|---|---|
| `dt-lattice` | Deep theory kernel | MPL-2.0 | Foundational `(period, generator)` points and vectors. |
| `melo-defaults` | Kernel defaults table | MPL-2.0 | The universal defaults every certified app shares (`KERN-009`); depends on no first-party crate. |
| `dt-tuning` | Deep theory kernel | MPL-2.0 | Rank-2 tuning: period and generator to cents and Hz, Blue Axis reference lines. |
| `melo-intervals` | Deep theory kernel | MPL-2.0 | Interval names and vectors. |
| `melo-note-class` | Deep theory kernel | MPL-2.0 | Octave-independent identity, accidental structure, and the 35 `CanonicalNoteClassName` semantic identifiers. |
| `melo-note` | Deep theory kernel | MPL-2.0 | Validated lattice notes. |
| `melo-octave` | Deep theory kernel | MPL-2.0 | Octave and period bookkeeping over the theory kernel. |
| `melo-scale` | Deep theory kernel | MPL-2.0 | Scale and mode structure. |
| `melo-chord` | Deep theory kernel | MPL-2.0 | Chord structure and interval chains. |
| `melo-theory` | Deep theory facade | MPL-2.0 | Kernel front door for pure theory. |
| `dt-geometry` | Syntonic geometry kernel | MPL-2.0 | Renderer-neutral geometry arising from the syntonic lattice. |
| `dt-layouts` | Syntonic geometry kernel | MPL-2.0 | Generic isomorphic button-field layouts, including Wicki-Hayden. |
| `melo-wicki` | Syntonic geometry kernel | MPL-2.0 | MeloPresto button-field geometry over `dt-layouts`. |
| `melo-staff` | Syntonic geometry kernel | MPL-2.0 | MeloPresto Staff frames, glyph geometry, and render model. |
| `dt-sound` | DSP/math kernel | MPL-2.0 | Generic instrument body and temperament model over the synthesis core. |
| `dt-synth` | DSP/math kernel | MPL-2.0 | Platform-neutral synthesis and modal voice math. |
| `melo-sound` | MeloPresto Sound kernel/internal implementation | MPL-2.0 | Canonical MeloPresto Sound read/write, semantic interpretation, mode placement, spectral alignment, and 2032/DT behavior. |
| `melo-realtime-export` | Real-time export kernel | MPL-2.0 | Protocol-neutral real-time export state, validation, scheduling, and compatibility reporting. |
| `melo-notation-labels` | Label kernel | MPL-2.0 | Note-label packs and rendering. A Kernel crate because `melo-api` is built on it (owner decision 2026-11-11); localized display labels must not redefine Kernel identity. |
| `melo-song` | Song-data kernel | MPL-2.0 | Song/chart structures. A Kernel crate because `melo-api` is built on it (owner decision 2026-11-11); external code reads and writes songs through `melo-api`. |
| `melo-song-assembler` | Non-kernel tooling | Apache-2.0 | Command-line assembler for local MeloPresto Song draft bundles. |
| `melo-midi` | Non-kernel protocol codec | Apache-2.0 | MIDI 1.0, MIDI 2.0, and MIDI-CI codecs for real-time export. |
| `melo-osc` | Non-kernel protocol codec | Apache-2.0 | Native and legacy-mapped OSC codecs for real-time export. |
| `melo-vst3` | Non-kernel protocol codec | Apache-2.0 | VST3 lattice note-expression transport and the Dynamic Tonality tuning profile. |
| `melo-vst3-staff-profile` | SDK VST3 profile builder (`sdk/realtime-export/vst3-profile`) | Apache-2.0 | Builds the VST3 Dynamic Tonality tuning-profile transaction for a MeloPresto Staff state from the state's three tuning numbers; an SDK crate over `melo-api` and the `melo-vst3` codec (`KERN-013`). |
| `melo-audio-spectral` | SDK audio experiment (`sdk/audio/spectral`) | Apache-2.0 | Spectral analysis and partial relocation (TransFormSynth-derived) and its `SpectralProcessor` wrapper. An experiment, so it lives in the SDK (Software Development Kit), not the Kernel (`KERN-006`, `KERN-015`, owner decision 2026-11-14). It reaches the Kernel only through `melo-api`, whose `note_partials` says which partials a note has and where Dynamic Tonality places them. |
| `melo-musicxml-conversion` | SDK conversion workflows (`sdk/notation/musicxml-conversion`) | Apache-2.0 | MusicXML conversion workflows: a stock score's key and melody become a MeloPresto staff, conventional key regions become a Reference Pitch timeline, a converted score's notes and staff settings become fitted staff extents, a tonic-ambit and each note's lattice identity (the Melo-Ready derivation), and a conventional score is rewritten as MeloPresto-MusicXML v5. Tool code over `melo-api` (`KERN-015`, `DEP-006`); its example programs serve the Python converter `tools/musicxml_to_melo`. |
| `melo-wasm` | Platform binding | Apache-2.0 | Web-facing bridge over canonical crates. |
| `melo-uniffi` | Platform binding | Apache-2.0 | The mechanical UniFFI binding (Android/Kotlin) over the stable API surface; holds no app code (`KERN-008`). |
| `melopresto-jammer-engine` | SDK app audio engine (`sdk/examples/melopresto-jammer-kotlin/engine`) | Apache-2.0 | The MeloPresto Jammer app's Oboe audio output, JNI entry points, reader of the MeloPresto Sound library the app ships as an APK (Android application package) asset (`KERN-014`) and performance ring; app code over `melo-api`, shipped as one shared library with the `melo-uniffi` binding (`KERN-008`). |
| `melopresto-synth-aap` | SDK app native library (`sdk/apps/melopresto-synth-aap/plugin`) | Apache-2.0 | The native library of MeloPresto Synth's AAP (Audio Plugins For Android) plug-in, which ships inside MeloPresto Jammer's package in its own process: C layout mirrors of the AAP interface, the Universal MIDI Packet carriers into `melo-synth-bridge` operations, presets and state; app code over `melo-synth-bridge` and `melo-api`, which reads the MeloPresto Sound library that MeloPresto Jammer ships as an APK (Android application package) asset (`KERN-014`). |
| `melo-synth-bridge` | Platform binding | Apache-2.0 | Audio host glue: the MeloPresto Synth typed C ABI (`include/melo_synth_abi.h`, module `melo_synth`) reaches the Kernel through `melo-api` for plug-in shells. |
| `melo-musescore-bridge` | Platform binding | Apache-2.0 | C ABI binding over `melo-api` for the MuseScore fork; the GPL/Apache license seam. |
| `melo-api` | Public API wrapper | Apache-2.0 | Stable maker-facing DTO/wrapper surface; MeloPresto Sound import/export helpers belong here or in an Apache adoption module. |
| `jims-game` | Retired placeholder | Not an active workspace crate | Removed from the active Rust workspace on 18 June 2026. Future game/courseware code belongs in the Apache SDK (`sdk/jammer-shujaa`), a product/courseware repo, or the certification suite. |

Do not add a single workspace-wide `license` field. The workspace intentionally contains mixed licenses; each crate should declare its own license.

### 4.1 Plug-in shells under `hosts/`

`Libraries/melo/hosts/vst3/` holds the MeloPresto Synth VST3 instrument shell (C++, Apache-2.0, Jim Plamondon 2026) and the C ABI reference harness. The shell contains no musical code: it links the `melo-synth-bridge` static library and speaks only VST3. Its third-party input is the Steinberg VST 3 SDK, pinned and audited on 2026-08-19 for the MeloPresto Synth VST3 workstream:

| Item | Value |
|---|---|
| SDK | `steinbergmedia/vst3sdk` tag `v3.8.1_build_84`, superproject commit `3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96` (tagged 2026-08-11) |
| Submodules used | `base` `fcf9da0bd27a16f7f03773a3a39822f28f5c8477`, `cmake` `054c9143cbb8d47fc4694e473f2ee3b4d951a8f5`, `pluginterfaces` `4f547e8e102b47de4a8b8aaf343c73b700786372`, `public.sdk` `586dc5e6c8012c3e4b01c79389375cbe96bdb1da` |
| Excluded | `vstgui4` (not needed: MeloPresto Synth has no custom editor), `doc`, `tutorials` |
| Content digest | SHA-256 over the sorted per-file digests of `base`, `cmake`, `pluginterfaces`, `public.sdk` (excluding `.git`): `a7455dac817bb467035468fe91ed277c42fc623f6869c2d376ab2ec770c4a529` |
| Licence | MIT in every folder used (`LICENSE.txt` at the root and in `base/`, `cmake/`, `pluginterfaces/`, `public.sdk/` are the identical MIT text, © 2026 Steinberg Media Technologies GmbH). The SDK README states that GPLv3 and the proprietary Steinberg VST 3 licence are no longer offered — the dual-licence terms applied to releases up to 3.7.x (the MuseScore host's own `v3.7.12_build_20` pin is still dual-licensed GPLv3 / Steinberg VST 3). |
| Consequence for MeloPresto Synth | The bundle is Apache-2.0 (MeloPresto shell and bridge) + MIT (SDK) + MPL-2.0 (Kernel crates statically linked, file-level copyleft satisfied by source availability). No GPL-family code enters the bundle. `cargo deny` already allows MIT; the SDK is C++ and outside Cargo, so this table and `THIRD_PARTY_NOTICES.md` carry its notice. |
| Trademarks | The product name is `MeloPresto Synth`; the strings "VST", "VSTi" and the Steinberg marks are not used in the product name or bundle identity (the SDK's trademark rules bind only if the marks are used). |
| Validator | `public.sdk/samples/vst-hosting/validator` from the same pin, built locally (`VST 3.8.1 Plug-in Validator`). |

The SDK is never vendored into this repository: `tools/test_melo_synth_vst3.sh` clones the pinned commit into the ignored `Libraries/melo/target/melo-synth-vst3/sdk` (or uses `MELO_SYNTH_VST3_SDK_DIR`) and verifies the commit hash before building.

---

## 5. Public API Wrapper

The Apache wrapper now exists as an initial scaffold. Continue expanding it only where the surface is stable enough that it will not collide with active implementation changes.

The wrapper crate should be named:

```text
melo-api
```

Its job:

- Give makers and apps one stable Rust entry point.
- Provide DTOs suitable for generated bindings and long-lived schemas.
- Call the MPL kernel rather than duplicating kernel algorithms.
- Hide internal crate churn from browser, Android, iOS, and hardware consumers.
- Make the recommended integration path obvious.

Its job is not:

- To become a second implementation of MeloPresto theory or syntonic geometry.
- To re-export every internal MPL type wholesale.
- To become a dumping ground for platform-specific widgets or app behavior.
- To grant any certification, compatibility, or trademark rights.

Prefer DTOs and explicit conversion functions at the wrapper boundary:

```text
LatticePointDto { period_index, generator_index }
NoteClassDto { m5, label, accidental_kind }
ButtonFieldSpecDto { layout, spacing, row_offset, shape }
ButtonDto { note, center, label, in_scope }
```

This keeps the Apache surface stable even when internal MPL types improve. Direct re-exports of MPL types are allowed only when the boundary benefit is greater than the coupling cost.

For MeloPresto Sound, the current Apache surface is deliberately thin and provisional: `melo-api` exposes DTOs, catalog access, import/export, validation diagnostics, and a modal-engine wrapper that calls `melo-sound`. Public `melo-api` signatures should not expose MPL kernel types; kernel types may appear only in private wrapper implementation details. The one accepted exposure is the `.melosong` interchange types of the Kernel crate `melo-song` (`API-004`, owner decision 2026-11-11). `melo-wasm` depends on `melo-api` only and exposes the browser-facing MeloPresto Sound catalog/import/export/validation/render surface through that wrapper. The browser prototype uses this WASM/API/kernel path for its primary modal playback proof, with the older JavaScript modal synth retained only as a fallback/comparison path during the transition. The SDK/adoption surface now lives under `sdk/` (`sdk/web/melo-sound/`, `sdk/web/ui/`, `sdk/web/melo-sim/`) -- SDK/adoption material for GitHub, not Kernel material. Generated SDK deliverables may be committed when they are intentional double-click demos or release artifacts, but their source generators remain the authority.

For motion sensing and other real-time performance-input boundaries, see `MotionSensing.md` in this folder. For the canonical rule IDs, see `../../Code_Architecture_Rules.md`.

---

## 6. Dependency Rules

Use these rules when adding or moving code:

1. **Kernel crates may depend downward or sideways only within the kernel.** Deep theory should not depend on syntonic geometry, song, game, platform bindings, or API wrappers.
2. **Syntonic geometry may depend on deep theory.** It should not depend on app UI, drawing libraries, browser APIs, Android APIs, or song playback.
3. **DSP core should remain platform-neutral.** It may accept frequencies, resonator modes, and scalar parameters, but not browser audio nodes, cpal devices, Android callbacks, or UI events.
4. **Apache wrappers may depend on MPL kernel crates.** This is the intended direction.
5. **MPL crates should not depend on Apache wrapper crates.** That would invert the boundary and make the kernel depend on its integration surface.
6. **Product apps should import the public API where practical.** Direct kernel imports are appropriate for kernel development, tests, and specialized internal work, but ordinary app code should exercise the wrapper.
7. **Certification code is not part of the public API by default.** Public self-tests and public harness/validator code can be Apache; official fixtures, scoring inputs, anti-gaming tests, and confidential certification logic are JiMS Licensing trade secrets and must remain private. Public business and reference-design prose may live in `business-public/`, but that does not make private certification inputs or private licensing strategy public.

---

## 7. Filesystem Layout

The current flat workspace is acceptable during active development:

```text
Libraries/melo/crates/dt-lattice
Libraries/melo/crates/melo-defaults
Libraries/melo/crates/dt-tuning
Libraries/melo/crates/melo-intervals
Libraries/melo/crates/melo-note-class
Libraries/melo/crates/melo-note
Libraries/melo/crates/melo-octave
Libraries/melo/crates/melo-scale
Libraries/melo/crates/melo-chord
Libraries/melo/crates/melo-theory
Libraries/melo/crates/dt-geometry
Libraries/melo/crates/dt-layouts
Libraries/melo/crates/melo-wicki
Libraries/melo/crates/melo-staff
Libraries/melo/crates/dt-sound
Libraries/melo/crates/dt-synth
Libraries/melo/crates/melo-sound
Libraries/melo/crates/melo-realtime-export
Libraries/melo/crates/melo-notation-labels
Libraries/melo/crates/melo-song
Libraries/melo/crates/melo-song-assembler
Libraries/melo/crates/melo-midi
Libraries/melo/crates/melo-osc
Libraries/melo/crates/melo-vst3
Libraries/melo/crates/melo-wasm
Libraries/melo/crates/melo-uniffi
Libraries/melo/crates/melo-synth-bridge
Libraries/melo/crates/melo-musescore-bridge
Libraries/melo/crates/melo-api
```

Do not reorganize crate directories while unrelated active implementation work is in flight. Documentation and crate metadata can carry the boundary for now.

After the code settles, this optional layout would make the boundary visible in the filesystem:

```text
Libraries/melo/crates/dt-lattice
Libraries/melo/crates/melo-defaults
Libraries/melo/crates/melo-intervals
Libraries/melo/crates/melo-note-class
Libraries/melo/crates/melo-note
Libraries/melo/crates/melo-scale
Libraries/melo/crates/melo-chord
Libraries/melo/crates/melo-theory
Libraries/melo/crates/dt-geometry
Libraries/melo/crates/dt-synth
Libraries/melo/crates/melo-song
Libraries/melo/crates/melo-notation-labels

Libraries/melo/crates/melo-api

Libraries/melo/crates/melo-wasm
Libraries/melo/crates/melo-synth-bridge

Libraries/melo/examples/courseware/
```

This move is optional. It clarifies the architecture, but it creates Cargo path churn. The safer sequence is: document first, add license metadata second, add the API wrapper third, and move folders only when the code is quiet.

---

## 8. Implementation Steps

These steps are intentionally ordered so the project can make progress without colliding with active implementation work.

### Step 1. Freeze the boundary in docs

- Keep `../../Code_Architecture_Rules.md` as the code architecture rule source.
- Keep this document as the Rust workspace license architecture and rationale.
- Keep `business-public/melopresto-business-model.md` as the public business capstone and the local FOSS license strategy as the licensing/control companion until a public-safe extract is approved.
- Keep links between the Rust README, `Libraries.md`, this document, and `../../Code_Architecture_Rules.md` current.
- Mark the current flat crate layout as transitional, not wrong.

### Step 2. Add license files and notices

- Canonical license text now lives under `Libraries/melo/LICENSES/`:
  - `MPL-2.0.txt`
  - `Apache-2.0.txt`
  - `CC-BY-4.0.txt`
- `Libraries/melo/NOTICE.md` exists.
- `Libraries/melo/.reuse/dep5` provides REUSE coverage for the current workspace; `tools/run_reuse_lint.sh` bootstraps the REUSE command outside the Drive tree and passes against a source-only lint copy.
- Remaining release work: complete `THIRD_PARTY_NOTICES.md`, including CNMAT, Max/MSP-derived analysis, Dynamic Tonality legacy sources, and all Rust dependencies that require notice; keep the project-level `TRADEMARKS.md` linked and reviewed; optionally convert `.reuse/dep5` to `REUSE.toml` after the Python/REUSE toolchain settles.

### Step 3. Add per-crate license metadata

- Per-crate `license =` metadata is present for the current workspace.
- Keep `license = "MPL-2.0"` on kernel crates.
- Keep `license = "Apache-2.0"` on wrapper, binding, schema, and example crates.
- Do not add `license.workspace = true`.
- Add short crate-level docs naming each crate's layer.

### Step 4. Resolve mixed-role crates

- Keep `jims-game` retired from the active workspace. It is not a canonical gameplay Kernel. Reusable instructional examples belong in the Apache SDK; product-specific courseware belongs in product repos such as PuMP apps; certification scoring and hidden tests belong in the certification seam.
- Keep canonical MeloPresto Sound read/write and semantic interpretation in `melo-sound`; put external import/export helpers in `melo-api` or another Apache adoption module.
- Keep any remaining temporary mixed-role crate under the more protective license until split.

### Step 5. Expand `melo-api`

- The Apache-2.0 `melo-api` crate exists.
- Keep the surface narrow: lattice DTOs, note labels, note-layout/button-field DTOs, and any browser/Android prototype calls that are already stable.
- Add tests proving that wrapper outputs match kernel outputs.
- Document that `melo-api` grants no mark or certification rights.

### Step 6. Migrate consumers toward the wrapper

- Move `melo-wasm` to call `melo-api` where practical.
- Move browser prototype glue to the `melo-api`-backed WASM surface.
- Use direct MPL kernel imports only for kernel development, tests, and internal implementation work.

### Step 7. Add boundary checks

- Add a lightweight script or CI check that verifies every crate has a license.
- Check that MPL kernel crates do not depend on Apache wrapper/platform crates.
- Check that public bindings depend on `melo-api` unless an exception is listed.
- Track third-party licenses before adding new dependencies to kernel crates.

### Step 8. Consider directory reorganization

- After active crate work settles, decide whether the visible directory layout is worth the path churn.
- If yes, move crates into `kernel/`, `api/`, `platform/`, and `product/` groupings in one deliberate pass.
- Update all path dependencies, docs, and build commands in the same pass.

### Step 9. Counsel review before public release

- Review MPL/Apache interaction.
- Review contributor policy.
- Review trademark and certification language.
- Review app-store EULAs for consistency with FOSS source licenses.
- Review third-party notices and inherited-source provenance.

---

## 9. Practical Rule Of Thumb

When adding a new Rust crate or module, ask:

1. Is this a canonical musical, geometric, or DSP fact? Put it in the MPL kernel.
2. Is this an adoption surface, schema, binding, validator, browser prototype, or SDK example? Put it in the Apache non-kernel surface.
3. Is this a certification trust asset? Keep it outside public FOSS by default.
4. Is this a product feature that funds development? It may be proprietary.
5. Is this a trademark, badge, or compatibility claim? It is not granted by code.

The desired outcome is simple: MeloPresto should be easy to implement, hard to fragment at the kernel, trustworthy to certify, and still capable of funding serious work.
