# MeloPresto Code Architecture Rules

Status: Canonical code-architecture rule source. Date: June 2026. Scope: MeloPresto code, crates, platform bindings, generated artifacts, repo split boundaries, and public/private code organization.

This document consolidates the code architecture rules that were previously spread across project docs and planning notes. Other documents may explain rationale, migration steps, or business strategy, but they should cite this file when they need a normative code rule.

This is an engineering architecture document, not legal advice. Counsel should review final license text, contributor policy, trademark policy, certification language, and third-party notices before public release.

## 1. Authority And Rule IDs

- `Code_Architecture_Rules.md` is the canonical project source for code architecture rules.
- `Libraries/melo/LICENSE_ARCHITECTURE.md` remains the Rust/license rationale and implementation note for the current Rust workspace.
- `business-public/melopresto-business-model.md` is the public business capstone; the local FOSS license strategy remains the licensing/control companion until a public-safe extract is approved.
- Secondary docs should cite these rule IDs instead of restating rules in a way that can drift.
- Machine-checkable rules should become local scripts and CI checks, with the enforcement map in this file as the canonical check specification.
- Exceptions must be explicit, temporary when possible, and recorded with an owner, reason, and review date.

Rule ID prefixes:

| Prefix | Area |
|---|---|
| `ARCH` | System and layer architecture |
| `KERN` | Kernel membership and `melo-api` |
| `NAM` | MeloPresto vocabulary and musical representation |
| `DEP` | Dependency direction |
| `API` | Public API and wrapper behavior |
| `RT` | Real-time control and audio behavior |
| `LIC` | License-layer implementation |
| `PRIV` | Public/private repo and restricted-material boundaries |
| `GEN` | Generated artifacts |
| `CHECK` | Machine checks and readiness gates |
| `CONTRIB` | Contributions and third-party provenance |

## 2. Layer Taxonomy

| Layer | Default role | Default license/control |
|---|---|---|
| Kernel / deep theory | Lattice, intervals, note classes, notes, scales, modes, chords, temperament primitives, tuning math | MPL-2.0 |
| Kernel / syntonic geometry | Note-layouts, button-fields, staff geometry, sequencer geometry, tonnetz geometry, hit-test geometry that follows from the syntonic lattice. | MPL-2.0 |
| Kernel / DSP and control semantics | Platform-neutral synthesis algorithms, resonator math, modal voice behavior, the definitions of expression controls (`KERN-010`) | MPL-2.0 |
| `melo-api` | The one interface between the core and everything outside it (`KERN-003`), with its DTOs (Data Transfer Objects) | Apache-2.0 |
| Adoption surface / SDK | Schemas, validators, import/export helpers, browser prototypes, SDK examples, starter code, conformance examples, platform contracts and adapters (`KERN-007`) | Apache-2.0 for code unless decided otherwise |
| Platform bindings | WASM, UniFFI, Kotlin, Swift, Android, iOS, browser, and audio-host glue. A binding is a mechanical translation of `melo-api` and holds no decisions (`KERN-008`) | Apache-2.0 |
| App/product surface | UI, rendering, platform apps, product-specific sequencing, product-specific learning flows | Apache-2.0 for reusable glue; proprietary is allowed for product code when intended |
| Public certification | Public harness code, public report formats, public validator code | Apache-2.0 for harness/validator code unless a component is actually Kernel code; public prose/report templates follow maker/content rules |
| Private certification and confidential material | Hidden fixtures, scoring inputs, anti-gaming tests, private edge cases, private 2032 analysis, and non-public business strategy | MeloPresto Licensing trade secrets/confidential material in `melopresto-private` or local-only; no public license grant |
| Maker/content works | MeloPresto Sounds, MeloPresto Songs, lessons, prose, examples-as-data, and other copyrightable maker works | Licensed by maker; MeloPresto Foundation/MeloPresto Licensing owned works default to CC-BY-4.0 with attribution unless explicitly changed |
| Functional musical/acoustic systems | Exciters, bodies, temperaments, and similar underlying facts, methods, systems, or models | No MeloPresto copyright claim in the underlying system/fact/model; repo files still carry provenance/source-of-truth metadata |
| Marks and certification claims | MeloPresto marks, badges, logos, compatibility claims, certification claims, registry status | Trademark/certification contract only |

### 2.1 MeloPresto Sound Layering

MeloPresto Sound has three distinct layers:

1. **Kernel/internal MeloPresto Sound code.** Canonical read/write, load/save, validation, normalization, semantic interpretation, internal use, and rendering behavior belong to the MeloPresto kernel side. This code defines what a MeloPresto Sound means and defaults to MPL-2.0 when it is canonical implementation. A MeloPresto Sound states every parameter: the Kernel substitutes nothing for an omitted parameter and refuses the sound (`KERN-002`). Likewise the Kernel substitutes nothing for a temperament or a body that the sound names and its library lacks: the Kernel's sound-production component (`ModalEngine`) refuses a library that holds such a sound, and refuses to adopt such a sound, with `sound.temperament.unknown` or `sound.body.unknown` (owner decision 2026-11-19). A sound whose body is `(none)` states that it has no body.
2. **Apache MeloPresto Sound API surface.** Import/export is an external-code-facing capability. Stable DTOs, maker-facing helpers, validators, schema-facing conveniences, and examples belong in `melo-api` or another Apache adoption surface. This layer calls the kernel; it does not duplicate canonical interpretation.
3. **MeloPresto Sound catalog.** MeloPresto Sounds are maker/content works licensed by their maker unless owned by MeloPresto Foundation or MeloPresto Licensing, in which case the default public license is `CC-BY-4.0` with attribution. The 2032-sourced MeloPresto Sound preset files are marked `CC-BY-4.0` with copyright holder `Milne & Prechtl LLC`. Exciters, bodies, and temperaments are treated as underlying functional musical/acoustic systems rather than copyright-owned MeloPresto works, though repo files still carry provenance and source-of-truth metadata.

### 2.2 Note-Class Names And Display Labels

`NAM-001` Keep canonical note-class names in the Kernel. `melo-note-class` owns the closed 35-value `CanonicalNoteClassName` enum. The enum is a semantic identifier for `m5 = -17..=17`, not a localized display table. The `m5 = +10` identifier is `Ty`.

`NAM-002` Keep localized display labels in SDK/adoption data. Localized, alternative, or tradition-specific note labels belong in SDK note-label packs, which apps load as data (`KERN-014`). The `melo-notation-labels` Kernel label crate (MPL-2.0) holds the mechanism that reads and applies a pack. Pure theory crates must not depend on SDK pack data, parsing tables, or display traditions.

### 2.3 Courseware, Games, And Product Layering

MeloPresto has three relevant organizational actors for this boundary:

- **MeloPresto Foundation** owns the not-for-profit mission and standards stewardship.
- **MeloPresto Licensing LLC** is the Foundation's wholly owned for-profit subsidiary for licensing, certification, marks, and related commercial trust surfaces.
- **Plamondon Music Products LLC (PuMP)** is a third-party product/courseware producer, one of potentially many.

In MeloPresto, musical instruction is game-based. Therefore courseware and games are not separate architecture layers: a "game" such as Jammer Shujaa is courseware, product experience, or an SDK example depending on ownership and purpose. Rocksmith-style mechanics such as timing feedback, scoring, streaks, difficulty curves, unlocks, guided rehearsal loops, and lesson progression consume Kernel music semantics; they do not define Kernel music semantics.

`ARCH-012` Keep courseware/game mechanics out of the Kernel. The Kernel may define musical semantics used by courseware, such as notes, intervals, scales, tunings, MeloPresto Sound behavior, song/chart primitives, and renderer-neutral geometry. It must not own product-specific instructional flows, scoring systems, streak/multiplier policies, progression rules, or Jammer Shujaa-specific gameplay.

`ARCH-013` Route reusable instructional examples through the SDK. Reusable game/courseware sample code belongs in the Apache MeloPresto SDK or example tree. Product-specific courseware belongs in product repositories such as PuMP apps. Certification scoring, hidden fixtures, anti-gaming tests, and mark eligibility logic belong in the licensing/certification seam, not in the Kernel.

## 3. Normative Rules

### 3.1 Architecture Rules

`ARCH-001` Single canonical implementation. MeloPresto musical structure, tuning, syntonic geometry, DSP, and cross-platform performance semantics must have one canonical implementation, not separate Android, iOS, web, and app-specific reimplementations.

`ARCH-002` The kernel owns canonical MeloPresto facts. Canonical musical, geometric, tuning, modal-synth, Dynamic Tonality, 2032 behavior, and cross-platform control semantics belong in kernel crates. The `KERN` rules in section 3.11 decide what counts as such a fact.

`ARCH-003` App and platform layers own surfaces, not MeloPresto facts. UI widgets, DOM code, Android views, SwiftUI views, browser APIs, app flows, audio host wiring, file dialogs, OS preferences, payment logic, and product-specific lesson sequencing stay above the kernel.

`ARCH-004` Rust supplies renderer-neutral geometry, not rendering. Syntonic geometry may compute note-layouts, button-fields, centers, lanes, shears, overlays, and hit-test facts. Rendering stays in platform/app code.

`ARCH-005` Audio I/O stays outside DSP core. The DSP core computes audio and control behavior. Platform layers handle how bytes reach the speaker.

`ARCH-006` Motion and performance-control semantics have a stable seam. Platform code acquires motion samples and hands the app MeloPresto-defined control data (`RT-002`). Shared app code may normalize platform differences. The mapping from a gesture to a control is app policy (`KERN-011`). The Kernel owns each expression control's definition, not its implementation (`KERN-010`).

`ARCH-007` Repo boundaries are access boundaries, not encapsulation. Separation of concerns comes from crates, modules, licenses, and checks. The future repo split exists to keep confidential material out of public history.

`ARCH-008` Physical directory moves are optional. The current flat Rust crate layout is acceptable while implementation is active. Prefer documentation, metadata, `melo-api`, and checks before path churn. Move crates into visible `kernel/`, `api/`, `platform/`, and `product/` groupings only in one deliberate pass when the code is quiet.

`ARCH-014` VST3 is the primary MeloPresto software-synth boundary. MeloPresto software synthesizers and effects are implemented and shipped first and foremost as Virtual Studio Technology 3 (VST3) plug-ins, and MeloPresto applications use those synths and effects through their VST3 plug-in boundary. A direct engine integration is permitted only as an explicit platform fallback where conforming VST3 hosting is unavailable or prohibited; it must call the same canonical engine and must not become a second sonic implementation.

`ARCH-015` MeloPresto applications share a general VST3 host capability. MeloPresto applications that produce or process audio should use a reusable MeloPresto VST3 host subsystem capable of hosting conforming third-party VST3 instruments and effects, rather than building a MeloPresto Synth-only or app-specific loader. Product routing and user-interface scope may grow incrementally, but the hosting boundary itself remains general.

`ARCH-016` Dynamic Tonality extends VST3 without making it a condition of ordinary plug-in use. MeloPresto hosts provide the ordinary VST3 audio, event, parameter, state, and editor contract to every compatible plug-in. They additionally offer the MeloPresto Dynamic Tonality profile to plug-ins that advertise the relevant capabilities; plug-ins that do not implement it remain usable as ordinary VST3 instruments or effects.

### 3.2 Naming And Musical Representation Rules

`NAM-001` No 12-edo (the tuning that divides the octave into 12 equal steps) shortcuts in internal pitch math. Internal MeloPresto pitch structure uses `(period, generator)` lattice vectors, tuning cents, and frequency only at the audio boundary. Do not use MIDI numbers, semitone counts, or 12-edo formulas as internal MeloPresto pitch primitives.

`NAM-002` Cents are pitch distance, not interval identity. Cents may be computed as numeric tuning results, but interval identity remains a MeloPresto lattice-vector fact.

`NAM-003` Avoid rejected 12-edo vocabulary except as rejected examples. Do not use "semitone", "whole tone", or "tritone" in code, identifiers, comments, docs, or labels except when explicitly explaining rejected 12-edo language. Use MeloPresto interval names such as A1, d2, M2, A4, and d5.

`NAM-004` Use MeloPresto mode names as primary names. Do not use Greek diatonic mode names as primary code, comment, documentation, or label names. Use Fa-mode, Do-mode, So-mode, Re-mode, La-mode, Mi-mode, and Ti-mode. Western shorthand such as "major" or "natural minor" may appear only as secondary explanatory text.

`NAM-005` Keep generic rank-2 and syntonic/MeloPresto pedagogy separate. Generic rank-2 code may speak only in period, generator, `nPer`, `nGen`, cents, and data-driven temperament maps. Syntonic/MeloPresto-pedagogy code may speak in `P8`, `M5`, note-class names, octave offsets, Wicki-Hayden geometry, and MeloPresto's 35-class naming scope. Do not introduce compatibility aliases, migration shims, or deprecated duplicate names inside the MeloPresto Kernel unless Jim explicitly authorizes one for a named external dependency. Prefer direct breaking cleanup, update all in-repo callers, regenerate artifacts, and let tests enforce the new boundary.

### 3.3 Dependency Rules

`DEP-001` Kernel crates depend downward or sideways within the kernel only. Deep theory must not depend on syntonic geometry, song formats, gameplay, platform bindings, app UI, or API wrappers.

`DEP-002` Syntonic geometry may depend on deep theory. It must not depend on rendering libraries, browser APIs, Android APIs, app UI, song playback, or platform audio hosts.

`DEP-003` DSP core is platform-neutral. DSP code may accept frequencies, modes, scalar parameters, and normalized control state. It must not depend on browser audio nodes, `cpal` devices, Android callbacks, UI events, or managed-language state machinery.

`DEP-004` `melo-api` may depend on MPL kernel crates. This is the intended direction. The public API wrapper may call MPL kernel APIs without copying MPL implementation into Apache files. Other Apache SDK, binding, app, and platform crates use the API wrapper unless a time-limited `DEP-006` exception is recorded.

`DEP-005` MPL kernel crates must not depend on Apache wrappers. The kernel cannot depend on `melo-api`, bindings, app crates, or platform glue.

`DEP-006` Non-kernel code reaches the kernel through `melo-api`. Except for `melo-api`, kernel-internal crates, tests/examples colocated in kernel crates, and explicit time-limited exceptions, first-party non-kernel crates must not depend on kernel crates directly. SDK helpers, bindings, examples, apps, platform/audio-host glue, notation-surface crates, and data-exchange crates use `melo-api` or generated bindings. A proposed direct kernel call is evidence that the API wrapper is incomplete.

`DEP-007` Certification code is not public API by default. Public self-tests and validators may be open, but official private fixtures, scoring inputs, anti-gaming tests, and release signoff assets stay outside the public API.

`DEP-008` Real-time export keeps domain, codec, and transport ownership separate. The MPL-2.0 `melo-realtime-export` crate owns protocol-neutral events, validated musical state, and bounded scheduling without depending on another first-party crate except `dt-tuning` or `melo-defaults`. The Apache-2.0 `melo-midi` and `melo-osc` crates may depend directly on that domain crate because they are pure codecs, but they must not depend on Kernel synthesis, the public API wrapper, platform transports, device discovery, or socket ownership. Platform layers own device and network input/output. The Apache-2.0 `melo-vst3` crate is the VST3 codec and depends on no first-party crate.

### 3.4 Public API Rules

`API-001` `melo-api` is the stable maker-facing front door. It should expose stable DTOs, conversion helpers, high-level entry points, and binding-friendly shapes.

`API-002` `melo-api` calls the kernel; it does not duplicate it. The wrapper must not become a second implementation of MeloPresto Theory, syntonic geometry, tuning, modal synthesis, or motion/control semantics. `KERN-003` goes further: the wrapper translates and does not compute.

`API-006` MeloPresto Synth has one sonic implementation. Rust MeloPresto Synth (`dt-synth` plus its kernel support crates) is the single source of sonic truth. Obsolete JavaScript synthesis code must not remain in playable SDK bundles as a second engine or fallback. When old browser prototype code contains useful client-facing conveniences, decompose it: canonical sonic semantics go to the MPL kernel if missing; client helpers such as lattice-to-2032-note lookup belong in the Apache `melo-api` / binding surface.

`API-007` Tone Diamond and DTf0 table interpretation are kernel semantics. Tone Diamond data and the temperament data it interprets define the tuning of fundamentals and partials. The computation of a temperament's just-intonation pitches from the temperament file's prime map (owner decision 2026-11-14; no table is stored) and the rules for applying Tone Diamond `lambda`/`gamma` belong in the MPL Kernel (`melo-sound` or a later kernel split), not in SDK, WASM, browser, or API-wrapper code. The Apache layers may expose setters/getters and DTOs, but must delegate the sonic interpretation to the kernel.

`API-003` `melo-api` should hide internal crate churn. Browser, Android, iOS, hardware, and maker consumers should not need to track every internal Rust crate split or rename.

`API-004` Direct MPL re-exports are exceptional. Prefer DTOs and explicit conversions at the API boundary. Re-export MPL types only when the boundary benefit is greater than the coupling cost. Kernel types may appear in private `melo-api` implementation details, but not in public `melo-api` function signatures, type aliases, or re-exports. Accepted exposure (owner decision 2026-11-11): the `.melosong` interchange types defined in the Kernel crate `melo-song` appear in the public `melo-api` song surface (`SongDocumentDto`, `SongSourceV4`, `parse_song` and the `song_*` functions). Those types are the interchange format itself, and duplicating them as Apache-2.0 DTOs (Data Transfer Objects) would create two authorities for one schema.

`API-005` `melo-api` grants no marks or certification rights. No public API, wrapper, validator, crate, schema, or code license grants the right to claim MeloPresto certification, MeloPresto compatibility, marks, badges, logos, or registry status.

`API-008` The MeloPresto VST3 Dynamic Tonality profile uses conforming VST3 transport only. A MeloPresto VST3 host supplies each capable plug-in with the complete validated tuning profile at instantiation, at playback start, and atomically whenever that profile changes; it supplies each note's signed `nPer` (period coordinate) and `nGen` (generator coordinate) as advertised custom VST3 Note Expressions associated with the same unique VST3 note identifier. The custom Note Expression identifiers must remain within Steinberg's declared custom interval, and no MeloPresto app-only function call, linked-engine shortcut, hidden process-context field, or other non-VST3 side channel may be required. The exact global-profile field binding, capability discovery, ordering, atomic-commit rule, and conformance vectors belong in one versioned MeloPresto VST3 host-profile contract and must be ratified before implementation.

`API-009` Dynamic Tonality certification is behavioral and optional. Supporting ordinary VST3 does not imply Dynamic Tonality support or MeloPresto certification. A synth or effect becomes eligible for a future MeloPresto Certified claim only by advertising the applicable MeloPresto VST3 profile and passing its public behavioral conformance suite; trademark and certification rights remain governed separately under `API-005` and `LIC-005`.

### 3.5 Real-Time Rules

`RT-001` Keep real-time control paths low-latency and low-allocation. Note on/off, tuning drags, Tone Diamond movement, motion samples, and similar continuous controls belong on a real-time control lane with predictable handoff into native control state.

`RT-002` Rust should see MeloPresto-defined motion/control data. Rust should not see OS-native objects such as `SensorManager`, `SensorEvent`, `CMMotionManager`, `CMDeviceMotion`, DOM events, or browser device-motion API objects.

`RT-003` The audio path must avoid blocking and heavy allocation. DSP and audio-block processing should avoid blocking locks, heavy allocations, managed-language callback work, and platform lifecycle concerns.

### 3.6 License And Crate Classification Rules

`LIC-001` No workspace-wide license field. The Rust workspace intentionally contains mixed licenses. Each crate declares its own `license` metadata.

`LIC-002` Kernel code defaults to MPL-2.0. Deep theory, syntonic geometry, DSP/math core, canonical 2032 behavior, and canonical Dynamic Tonality behavior default to MPL-2.0. For MeloPresto Sound, this includes canonical read/write, semantic interpretation, and internal use of MeloPresto Sound definitions.

`LIC-003` Adoption code defaults to Apache-2.0. Public APIs, bindings, schemas-as-code, validators, import/export helpers, examples-as-code, and app glue default to Apache-2.0 unless explicitly changed. For MeloPresto Sound, import/export means the external-code-facing API surface, not the kernel's internal read/write path.

`LIC-004` MeloPresto recognizes five license/control categories.
1. Underlying functional musical/acoustic systems, including exciters, bodies, and temperaments, receive no MeloPresto copyright claim as systems, methods, facts, or models. Repo files that describe or package them still need provenance and source-of-truth metadata.
2. MeloPresto Sounds, MeloPresto Songs, lessons, prose, examples-as-data, and other copyrightable maker works are licensed by their maker. If MeloPresto Foundation or MeloPresto Licensing owns them, the default public license is `CC-BY-4.0` with attribution unless explicitly changed.
3. SDK/adoption-surface code defaults to `Apache-2.0`.
4. Kernel code defaults to `MPL-2.0`.
5. MeloPresto Licensing trade secrets, including private certification fixtures, scoring inputs, anti-gaming tests, confidential certification logic, business strategy, and private analysis, receive no public license grant and belong in `melopresto-private` or local-only storage.

`LIC-005` Marks are never granted by code, content, or trade-secret controls. MeloPresto marks, badges, logos, compatibility claims, certification claims, and registry status are controlled only by trademark/certification policy and contracts.

`LIC-006` Track third-party provenance before inclusion. CNMAT, Max/MSP-derived analysis, Dynamic Tonality legacy sources, inherited code, and dependency notices must be documented before public release.

Current Rust crate classification:

| Crate | Intended layer | Target license | Notes |
|---|---|---|---|
| `dt-lattice` | Deep theory kernel | MPL-2.0 | Foundational `(period, generator)` points and vectors. |
| `melo-defaults` | Kernel defaults table | MPL-2.0 | The universal defaults every certified app shares (`KERN-009`); depends on no first-party crate. |
| `melo-intervals` | Deep theory kernel | MPL-2.0 | Interval names and vectors. |
| `melo-note-class` | Deep theory kernel | MPL-2.0 | Octave-independent identity, accidental structure, and the 35 `CanonicalNoteClassName` semantic identifiers in the `31NoteClassNames` contract. |
| `melo-note` | Deep theory kernel | MPL-2.0 | Validated lattice notes. |
| `melo-scale` | Deep theory kernel | MPL-2.0 | Scale and mode structure. |
| `melo-chord` | Deep theory kernel | MPL-2.0 | Interval-stacks on a root note (`IntervalStack`, the named triads among them) and the bass degrees of chord symbols. |
| `melo-theory` | Deep theory facade | MPL-2.0 | Kernel front door for pure theory. |
| `dt-geometry` | Syntonic geometry kernel | MPL-2.0 | Renderer-neutral geometry arising from the syntonic lattice. |
| `dt-synth` | DSP/math kernel | MPL-2.0 | Platform-neutral synthesis and modal voice math. |
| `melo-notation-labels` | Label kernel | MPL-2.0 | Note-label packs and rendering. A Kernel crate because `melo-api` is built on it (owner decision 2026-11-11); localized display labels must not redefine Kernel identity. |
| `melo-song` | Song-data kernel | MPL-2.0 | Song/chart structures. A Kernel crate because `melo-api` is built on it (owner decision 2026-11-11); external code reads and writes songs through `melo-api`. |
| `melo-wasm` | Platform binding | Apache-2.0 | Web-facing bridge over canonical crates. |
| `melo-uniffi` | Platform binding | Apache-2.0 | The mechanical UniFFI binding (Android/Kotlin) over `melo-api`; holds no app code (`KERN-008`). |
| `melo-synth-bridge` | Platform binding | Apache-2.0 | Audio host glue: the MeloPresto Synth typed C ABI (`include/melo_synth_abi.h`) and the cpal desktop host reach the Kernel through `melo-api`; the cpal desktop host plays the SDK test oscillator `melo-test-oscillator`. Its parameter registry is the one Rust authority for the MeloPresto Synth plug-in's host-parameter identifiers (`KERN-013`). |
| `melo-api` | Public API wrapper | Apache-2.0 | Stable maker-facing front door; MeloPresto Sound import/export helpers and DTOs belong here or in an Apache adoption module. |
| `melo-realtime-export` | Protocol-neutral real-time Kernel domain | MPL-2.0 | Owns validated export facts, complete Dynamic Tonality snapshots, stable voice identity, and bounded scheduling; owns no protocol encoding or input/output. Depends on no first-party crate except `dt-tuning`, which owns the current tuning (`DtTuning`) that each snapshot wraps. |
| `melo-midi` | Pure real-time MIDI codec | Apache-2.0 | Encodes and decodes validated domain values; owns no devices, discovery waits, sockets, or pitch arithmetic. |
| `melo-osc` | Pure real-time OSC codec | Apache-2.0 | Encodes and decodes validated domain values; owns no sockets, discovery waits, or pitch arithmetic. |
| `melo-vst3` | Pure VST3 codec | Apache-2.0 | Lattice note-expression transport and the Dynamic Tonality tuning profile (`API-008`): VST3 identifiers, step counts and wire ranges. Depends on no first-party crate; a `melo-api` test holds its wire ranges to the Kernel's note-class range (`KERN-013`). |
| `melo-vst3-staff-profile` | SDK VST3 profile builder (`sdk/realtime-export/vst3-profile`) | Apache-2.0 | Builds the VST3 Dynamic Tonality tuning-profile transaction for a MeloPresto Staff state from the state's three tuning numbers; an SDK crate over `melo-api` and the `melo-vst3` codec (`KERN-013`). |
| `melo-realtime-session` | SDK real-time session policy (`sdk/realtime-export/session`) | Apache-2.0 | Receiver capabilities, receiver profiles, capability discovery and output-mode selection. App policy over the Kernel's real-time facts; reaches the Kernel only through `melo-api` (`KERN-002`, `KERN-006`). |
| `melo-pointer-tracker` | SDK input handling (`sdk/input/pointer-tracker`) | Apache-2.0 | Turns Kernel button-field hits into press, hold, slide and release events for a moving pointer. App input handling over the Kernel's geometry; reaches the Kernel only through `melo-api` (`KERN-006`). |
| `melo-audio-spectral` | SDK audio experiment (`sdk/audio/spectral`) | MPL-2.0 | Spectral analysis and partial relocation (TransFormSynth-derived) and its `SpectralProcessor` wrapper. An experiment, so it lives in the SDK (Software Development Kit), not the Kernel (`KERN-006`, `KERN-015`, owner decision 2026-11-14). It reaches the Kernel only through `melo-api`, whose `note_partials` says which partials a note has and where Dynamic Tonality places them. |
| `melo-test-oscillator` | SDK audio test tool (`sdk/audio/test-oscillator`) | Apache-2.0 | A small polyphonic oscillator synth (`Synth`, `OscillatorVoice`, `Waveform`) that the cpal desktop host in `melo-synth-bridge` and the example `render_wav` play to prove the path from a note event to the speaker before a MeloPresto Sound is loaded. It holds no fact of the MeloPresto Music System, so it lives in the SDK, not the Kernel (`KERN-001`, `KERN-015`); it depends on no Kernel crate. |
| `melo-musicxml-conversion` | SDK conversion workflows (`sdk/notation/musicxml-conversion`) | Apache-2.0 | MusicXML conversion workflows: a stock score's key and melody become a MeloPresto staff, conventional key regions become a Reference Pitch timeline, a converted score's notes and staff settings become fitted staff extents, a tonic-ambit and each note's lattice identity (the Melo-Ready derivation), and a conventional score is rewritten as MeloPresto-MusicXML v5. Tool code over `melo-api` (`KERN-015`, `DEP-006`); its example programs serve the Python converter `tools/musicxml_to_melo`. |
| `melo-staff-glyph-markup` | SDK notation drawing (`sdk/notation/staff-glyph-markup`) | Apache-2.0 | Writes the SVG drawing markup of the MeloPresto Staff glyphs from the outlines, fills and pen widths that `melo-api` states (owner decision 4a, 2026-11-20); the glyph export tool `tools/staff_glyph_export` and Jammer Shujaa's staff scene call it (`KERN-015`). |
| `melopresto-jammer-engine` | SDK app audio engine (`sdk/examples/melopresto-jammer-kotlin/engine`) | Apache-2.0 | The MeloPresto Jammer app's engine: the Oboe output stream, JNI entry points, the stated tuning state and the records of the notes played, the outputs to a hosted synthesizer and to a MIDI port, the performance ring and the lesson click. It makes no synthesizer's sound and holds no sound production, which `tools/check_jammer_no_sound_production.py` proves from the linked library; it reads the MeloPresto Sound library the app ships as an APK (Android application package) asset (`KERN-014`) for facts alone. App code over `melo-api`, shipped as one shared library with the `melo-uniffi` binding (`KERN-008`). |
| `melopresto-synth-aap` | SDK app native library (`sdk/apps/melopresto-synth-aap/plugin`) | Apache-2.0 | The native library of MeloPresto Synth's AAP (Audio Plugins For Android) plug-in, which ships inside MeloPresto Jammer's package in its own process: C layout mirrors of the AAP interface, the Universal MIDI Packet carriers into `melo-synth-bridge` operations, presets and state; app code over `melo-synth-bridge` and `melo-api`, which reads the MeloPresto Sound library that MeloPresto Jammer ships as an APK (Android application package) asset (`KERN-014`). |
| future `melo-pitch`, `melo-tuning`, `melo-temperament`, `melo-tone-diamond` | Kernel unless split | MPL-2.0 for canonical math | Adoption wrappers, if any, should be Apache-2.0. |
| `jims-game` | Retired placeholder | Not an active workspace crate | Removed from the active Rust workspace on 18 June 2026. Future gameplay/courseware code belongs in product repos, Apache SDK examples, or the certification seam under `ARCH-012`/`ARCH-013`. |
| `melo-sound` | MeloPresto Sound kernel/internal implementation | MPL-2.0 | Canonical MeloPresto Sound read/write, semantic interpretation, Tone Diamond/DTf0 map interpretation, mode placement, spectral alignment, and 2032/DT behavior. External import/export helpers belong in `melo-api` or another Apache adoption module; catalog data remains separate under `LIC-004`. |

### 3.7 Public/Private Repo Rules

`PRIV-001` Use two target repositories. The target shape is one public-destined private monorepo named `melopresto`, plus one confidential private vault named `melopresto-private`.

`PRIV-002` Public-destined history must not receive restricted material. Do not place `Sources/`, `2032.app/`, `Backup/`, `Junk/`, `Code, old/`, private fixtures, official scoring inputs, anti-gaming tests, business strategy, private 2032 analysis, or rights-restricted third-party material into public-destined history. `Sources/` is local-only and must stay out of both target repos unless a later rights/size review explicitly changes that decision.

`PRIV-003` Private certification consumes the standalone public testkit. Private certification assets must pin `JimPlamondon/RESPECT_testkit` at the immutable accepted commit recorded by `migration/cutover_receipt.json`; they must not reference the retired in-repository seam or copy, fork, or vendor the public harness implementation into `melopresto-private`.

`PRIV-004` Public-safe provenance may be promoted. Public-destined docs may include rights-clean summaries, provenance notes, and source references when they avoid restricted source material and private reverse-engineering detail. Source papers may be cited or linked where allowed, and summarized only within fair-use or permission boundaries.

### 3.8 Generated Artifact Rules

`GEN-001` Generated-file policy must be explicit. Generated browser artifacts, bindings, build outputs, and derived files must have a stated source-of-truth policy before public migration. Browser prototypes and examples are public-destined SDK/adoption-surface material; this does not exclude the SDK from GitHub.

Resolved SDK/browser policy: commit SDK/browser source and intentional self-contained demo deliverables needed for adoption, such as `sdk/web/melo-sim/dist/MeloPresto_Simulator.html`, when they carry generated-file labels and rebuild commands. Ordinary generated build outputs remain out of source unless they are deliberate SDK/demo deliverables or release artifacts. The source of truth remains the build inputs and generators.

`GEN-002` Prefer regenerating from source over hand-editing generated files. If an emergency generated-file edit is made, update the source generator or template as soon as practical.

`GEN-003` Build outputs are not source. `target/`, app bundles, local generated build directories, and machine-local outputs stay out of source control unless a specific release process says otherwise.

`GEN-004` Browser MeloPresto Sound generated data is not the authority. The browser may keep generated JavaScript catalog data as a labelled SDK/demo deliverable, but playback must route through `melo-wasm` -> `melo-api` -> the kernel. Do not keep JavaScript synthesis playback code as a fallback or comparison engine in public-destined SDK bundles.

### 3.9 Checks And Completion Gates

`CHECK-001` Architecture checks should cite rule IDs. Local scripts and CI checks should name the rule ID they enforce or the reason a rule remains human-reviewed.

`CHECK-002` Required split-readiness checks. Before GitHub migration or public-destined repo staging, run checks for:

- per-crate license metadata
- dependency boundaries
- architecture-rule compliance
- private/restricted path scans
- generated-artifact policy
- `cargo deny`
- `reuse lint`
- `cargo test --workspace`
- relevant browser/build checks
- provenance and third-party notices

`CHECK-003` Secondary docs must not fork the rulebook. Planning docs, README files, and implementation notes should either link to this file or clearly mark local text as rationale, examples, or migration steps.

### 3.10 Contribution Rules

`CONTRIB-001` Inbound rights must preserve outbound licensing. Use a DCO or CLA policy sufficient to preserve the intended MPL/Apache and future release posture.

`CONTRIB-002` Contributions follow the target file or crate license. MPL-covered files receive MPL-compatible contributions. Apache-covered files receive Apache-compatible contributions.

`CONTRIB-003` Avoid GPL in MPL/Apache surfaces unless deliberate. Do not import GPL code into MPL or Apache crates unless the boundary is intentional, isolated, and documented.

### 3.11 Kernel Membership Rules

The Kernel is the minimum functionality that gives future third-party apps a consistent core for implementing the MeloPresto Music System in a MeloPresto Certified manner. It consists of the core crates and `melo-api`, the one interface through which everything outside calls the core. The rules below decide what may be inside. The owner adopted them on 2026-11-13 after a study of how Linux, Windows NT and seL4 (a formally verified microkernel) separate kernel from non-kernel. In these rules "platform" means an operating system, browser, plug-in host or device, and "app" means any program built on the Kernel, first-party or third-party.

`KERN-001` Minimality. A function, constant, type or table belongs in the Kernel only if two certified apps could otherwise disagree about a fact of the MeloPresto Music System. The test is function, not convenience and not performance: code that could live outside without making that agreement impossible lives outside.

`KERN-002` Mechanism, not policy. The Kernel states what is true and what is possible. How an app uses the Kernel is policy and belongs to the app: its defaults, thresholds, tolerances, option lists, procedures, workflows and wording. A Kernel mechanism takes explicit values and never hides a chosen number in a function body.

`KERN-003` One thin interface, `melo-api`. `melo-api` is the only interface between the core and everything outside (`DEP-006`). A `melo-api` function translates between outside shapes and core calls. A `melo-api` function does not compute a musical result, hold a rule, choose a default, or name its caller. A computation found in `melo-api` moves down into the core when it is a fact and up into an app when it is policy. `melo-api` returns codes and data; apps write the sentences a person reads.

`KERN-004` Platform-specific code stays out of the core. Core crates never name or call an operating system, device, plug-in host or wire protocol, and never read or write files. A platform supplies data to the Kernel in MeloPresto-defined units (`RT-002`, `ARCH-005`).

`KERN-005` App personalities live outside. Behaviour that belongs to one app family is a personality built above `melo-api`, in a crate beside that app: a notation editor's response to a click or a typed entry, a plug-in's parameter list, an instrument app's screen flow. A personality is not Kernel behaviour, however many first-party apps share it.

`KERN-006` No Kernel interface without a user. A core or `melo-api` item that only tests call leaves the Kernel. An item with prospective value moves to the SDK (Software Development Kit); an item with none is removed. Musical geometry is the exception: the arrangement of notes on a button-field, each button's centre, tiling cell and outline, which button a point is in, and which buttons a fingertip of a stated width reaches stay in the core and in `melo-api` whether or not an app calls them today, because the consistency of that geometry across certified implementations is central to MeloPresto (owner decision 2026-11-14). The fingertip rule is the one in `Specs/MeloPresto_Jammer_Spec.md` section 5.2: a button sounds when a disk one fingertip width across overlaps the button's outline by at least the stated share of that width (`melo_wicki::whobawi_touch_hits`), so that two certified instruments sound the same notes for the same touch. Input handling built on that geometry (following a pointer, turning a hit into an action) is not geometry and is covered by this rule.

`KERN-007` The platform layer sits above `melo-api`. MeloPresto has no layer beneath the core, because hosts call the core and the core does not call hosts. Platform-specific code is organized as one contracts crate of MeloPresto-defined data types (audio blocks, touches, motion samples, screen metrics, file bytes) and one adapter crate per platform (Android, browser, desktop, plug-in host). Apps share the adapters instead of each writing platform code.

`KERN-008` Language bindings are platform layer and hold no decisions. A binding (`melo-wasm`, an Android binding, a C interface) is a mechanical translation of `melo-api` into another language. A binding adds no gain, default, embedded content, rule or procedure, and is not named for one app. Code that a single app needs beside its binding lives in that app's own crate.

`KERN-009` Universal defaults are declared once. A default that every certified app must share (for example the fingertip width an instrument uses until a player sets their own) is a named entry in one defaults table in the core, the crate `melo-defaults`, which depends on no other first-party crate. Mechanisms take explicit values; an app that wants the universal default reads the table, which `melo-api` returns whole from the function `universal_defaults_json`. The same value is never written in a second place.

`KERN-010` An expression control's definition is a fact; its implementation is the instrument's. For Arousal, the dynamics control, vibrato intensity and tremolo intensity the Kernel fixes the range, the value that changes nothing, and the intent. How a synthesizer or app turns a control value into sound may differ from one implementation to another, so curves, depths, rates and similar chosen numbers are parameters of the implementation, not Kernel constants. The Blue Axis is the exception: its landings are defined ratios and stay Kernel facts.

`KERN-011` The mapping from a device gesture to a control is app policy. Which phone movement drives which control, over what angle and with what dead zone, belongs to the instrument app. The mapping is reconsidered for the Kernel only when a second instrument app exists. The same split holds for transposition: changing the Reference Pitch by a lattice interval is a Kernel mechanism, and how a player chooses the interval is the app's.

`KERN-012` MeloPresto Score's editing behaviour is a Score personality. Hit tests on painted labels, parsers for typed entries, the option list of a change panel, the default for a new change, keyboard stepping, add-a-staff rules, save checks and host-table special cases live in the Score bridge crate. The core keeps what a notation change means: the resulting state, frames, staff lines and indicators.

`KERN-013` Wire protocols are codecs outside the core. MIDI (Musical Instrument Digital Interface), OSC (Open Sound Control) and VST3 each have their own codec crate (`DEP-008`). Core crates hold no protocol numbers, ranges or identifiers. A plug-in's own parameter identifiers live in that plug-in's crate. The one exception, under `KERN-022` (owner decision 2026-11-20), is the conventional key number of a sounding pitch: the twelve-equal key nearest it, with A4 as 69, and the offset in cents.

`KERN-014` Content is loaded, not compiled in. MeloPresto Sounds, note-label packs, pronunciation profiles and temperament files are data packages that an app loads and hands to the Kernel as bytes. The Kernel keeps the mechanisms that read and apply them, and the canonical names (section 2.2). For label packs this revises the owner decision of 2026-11-11: the `melo-notation-labels` crate stays a Kernel crate for its mechanism, and its packs become data packages.

`KERN-015` Tools, fixture generators and experiments live outside the Kernel. Conversion workflows, file rewriters, conformance-fixture generators, specimen sheets, image or audio encoders, command-line programs and single-experiment code belong under `tools/`, in example programs or in tests. The musical derivations they rely on stay in the Kernel and are reached through `melo-api`. A core crate's own tests and benchmarks are part of that crate: they measure or check the crate itself, produce nothing an app or a tool consumes, and call the crate and the core crates it depends on directly. The sound engine's speed benchmark `dt-sound/examples/partial_count_tester.rs` is one; nothing is added to `melo-api` for it, so engine internals stay out of `melo-api` (owner decision 2026-11-14).

`KERN-016` App-level changes never enter the Kernel without the owner's decision. A new core or `melo-api` function, constant, default or rule is proposed to the owner with its `KERN-001` and `KERN-002` reasoning and is merged only after the owner agrees. Correcting a fact the Kernel already owns does not need the question.

`KERN-017` A question about what a note would be takes a stated state. A function that answers what a note's frequency or partials would be takes the tuning state as an argument for that one call, makes no sound and keeps nothing. The state may be hypothetical (an animation, a display, an analysis) or a copy of a live performance's. The sound-production component computes its own notes with the same core arithmetic, so a display cannot disagree with the sound. Code that only asks such questions (a display, an animation, a notation program, an analysis) keeps no copy of the tuning state, because the state changes during performance. A component that renders audio holds the current tuning from one tuning change to the next, because it needs the tuning for every block, and it passes that tuning by reference when it asks. A successful call asks for no memory, so such a component may ask while it renders (`RT-001`). A temperament's data does not change and may be kept (`melo_api::note_frequency`, `melo_api::note_partials`; owner decisions 2026-11-14; `melo_api::transposed_reference_pitch`, `melo_api::blue_axis_bend_cents`, `melo_api::note_start_event`; owner decision 2026-11-25).

`KERN-018` Use what exists first. Before an agent (Claude or Codex) proposes a new `melo-api` function, the agent asks two questions. Can an existing function do the job if the function's inputs are read more broadly? Can an existing function do the job if the caller calls the function several times? If either answer is yes, the agent proposes no new function. Example: the layout function's rectangle became a virtual screen, and nothing was added (owner decision 2026-11-14).

`KERN-019` One fact, one function. One musical fact gets one `melo-api` function. When some callers need more detail than others, the function takes an optional input. The agent does not propose a second function. Example: `note_partials` takes a sound's settings as an optional input (owner decision 2026-11-14).

`KERN-020` Leaving an optional input out changes nothing. When a caller leaves out an optional input, the function behaves as if the input had its neutral value. Example: no Blue Axis position means the middle of the axis (owner decision 2026-11-14).

`KERN-021` Serve every kind of caller. A `melo-api` function answers the general question for every kind of caller: a live performance, an animation, a notation program, an analysis. The tool that first needed the function is one caller among them. Example: `note_partials` was rebuilt so that real-time audio code can call it (owner decision 2026-11-14).

`KERN-022` An exception names one fact. An exception to a `KERN` rule names one musical fact. No exception names a category. Example: button-field geometry is an exception to `KERN-006`; "music theory" would not be one (owner decision 2026-11-14).

## 4. Exception Format

Record architecture exceptions in this file or in a future checked `.architecture-exceptions.toml`. Each exception should include:

```text
rule_id:
owner:
path:
reason:
expiry_or_review_date:
replacement_plan:
```

No current standing exceptions are approved. Code that the 2026-11-13 Kernel boundary audit found outside the `KERN` rules is not an approved exception; the report `ProgressLedger/reports/Kernel_Rules_Remaining_Work.md` in the private `melopresto-tracking` repository lists the code changes that bring that code into line.

## 5. Rule Enforcement Map

This map is the canonical check specification for `CHECK-001` and `CHECK-002`. Keep detailed implementation code in `tools/`, not in planning docs. A future checked `.architecture-checks.toml` may mirror or be generated from this section, but it should not become a second hand-maintained source of truth.

| Rule(s) | Type | Mechanism |
|---|---|---|
| `ARCH-001` | Auto (heuristic) + Manual | Grep apps/bindings for duplicated theory, tuning, geometry, DSP, and performance-semantics logic; design review remains required. |
| `ARCH-002`, `ARCH-003`, `ARCH-004` | Manual (+ via DEP) | Code review; dependency checks enforce the structural half. |
| `ARCH-005` | Auto + Manual | `cargo metadata` crate-layer checks keep audio-host/platform crates out of kernel/DSP; `cargo deny` checks the third-party platform stack's licenses/sources/advisories; review confirms audio I/O stays outside DSP core. |
| `ARCH-006` | Auto (via `RT-002`) + Manual | Banned-symbol grep for OS-native motion objects plus motion/control seam review. |
| `ARCH-007`, `ARCH-008` | Manual | Design/process review: repo boundaries are access boundaries; physical crate moves are optional and late. |
| `ARCH-014`, `ARCH-015`, `ARCH-016` | Manual + Integration | Architecture review confirms VST3 is the primary app boundary, host code is reusable and plug-in-general, direct integration is only an explicit platform fallback, and ordinary VST3 plug-ins remain usable without Dynamic Tonality support. |
| `KERN-001`, `KERN-002`, `KERN-005`, `KERN-010`, `KERN-011`, `KERN-012` | Manual | Design review against the membership tests: would two certified apps otherwise disagree about a musical fact, and is the item a mechanism or a policy. |
| `KERN-003`, `KERN-008` | Manual (+ via `API-002`) | Review that `melo-api` and binding functions translate and do not compute, choose defaults, embed content or write user-facing sentences. |
| `KERN-004`, `KERN-013` | Manual (+ via `DEP-003`, `RT-002`) | Review core crates for file access, operating-system, device, host and protocol names; a grep check is added as the code moves land. |
| `KERN-006` | Manual | A caller map of core and `melo-api` items; an item with test callers only leaves the Kernel, musical geometry excepted. |
| `KERN-007`, `KERN-009`, `KERN-014`, `KERN-015` | Manual | Structure review: platform code in the contracts and adapter crates, one defaults table, content loaded as data, tools outside the Kernel. |
| `KERN-016` | Manual | A pull request that adds to the core or to `melo-api` cites the owner's decision. |
| `KERN-017` | Test (+ manual) | `melo-sound` and `melo-api` tests hold the stated-state frequency and partials to what the sound-production component sounds, bit for bit; the `melo-api` `stated_state` tests hold the stated Reference Pitch after a lattice interval, the Blue Axis bend and the record of a note starting to what `ModalEngine::transpose_reference_by_lattice_interval`, `ModalEngine::blue_axis_delta_cents` and `ModalEngine::realtime_note_on_2032` give, bit for bit and refusal for refusal, over a grid of states, intervals, note-classes, Blue Axis positions and every note of the 2032 table in the note-class range; `melo-api/tests/stated_state_no_allocation.rs` counts allocations for all five functions and requires none; review that a new query takes its state as an argument. |
| `KERN-018`, `KERN-019`, `KERN-020`, `KERN-021`, `KERN-022` | Manual | Design review of each proposed `melo-api` function and each proposed exception, before the proposal goes to the owner under `KERN-016`. |
| `NAM-001`, `NAM-002` | Manual | Review pitch primitives and tuning math for lattice/cents/frequency discipline. |
| `NAM-003` | Auto | Grep for `semitone`, `whole tone`, and `tritone` outside marked rejected-example prose. |
| `NAM-004` | Auto | Grep for Greek mode names used as primary identifiers, labels, comments, or docs. |
| `NAM-005` | Auto + Manual | Path-aware vocabulary checks keep syntonic/MeloPresto-pedagogy terms out of generic rank-2 zones; review confirms any exception names the external dependency Jim explicitly authorized. |
| `DEP-001`, `DEP-002`, `DEP-005`, `DEP-006` | Auto | `cargo metadata` first-party graph check; every first-party non-kernel crate except `melo-api` is forbidden from direct kernel dependencies unless a temporary exception is recorded in `.architecture-exceptions.toml`. |
| `DEP-003` | Auto | `cargo metadata` crate-layer checks keep platform/audio-host crates out of DSP/kernel crates; `deny.toml` keeps legitimate platform stacks visible to third-party policy checks without globally banning them. |
| `DEP-004` | N/A | Explicitly allowed: `melo-api` may depend on MPL kernel crates. |
| `DEP-007` | Auto (path) + Manual | Private-cert paths absent from public crates; certification boundary review. |
| `DEP-008` | Auto + Manual | `cargo metadata` permits the two pure codec crates to depend only on the protocol-neutral export domain and rejects every first-party dependency of that domain except `dt-tuning` or `melo-defaults`; review confirms transports remain outside all three crates. |
| `API-001..004` | Manual + Tests | API review; wrapper/kernel parity tests prove `melo-api` calls the kernel rather than copying it. |
| `API-005`, `LIC-005` | Manual | Trademark/certification text review. |
| `API-008` | Contract + Integration | The versioned MeloPresto VST3 host-profile contract, official VST3 validator, MeloPresto headless host, and end-to-end host tests prove complete atomic tuning-profile delivery, legal custom Note Expression identifiers, unique note association, and absence of a private side channel. |
| `API-009` | Manual + Conformance | Generic VST3 compatibility tests remain separate from optional MeloPresto Dynamic Tonality capability and certification tests. |
| `RT-001`, `RT-003` | Manual (+ lints where practical) | Review real-time control/audio paths; add allocation/blocking lints or tests when practical. |
| `RT-002` | Auto | Grep Rust kernel/control code for OS-native motion APIs such as `SensorManager`, `SensorEvent`, `CMMotionManager`, and `CMDeviceMotion`. |
| `LIC-001` | Auto | Every package `Cargo.toml` has `license =`; no `license.workspace = true`. |
| `LIC-002`, `LIC-003` | Auto | Crate `license =` matches the classification table in section 3.6. |
| `LIC-004` | Manual | Verify each non-code/non-kernel asset maps to the five license/control categories and has provenance/ownership metadata before public release. |
| `LIC-006`, `CONTRIB-001`, `CONTRIB-002` | Manual + Presence | `THIRD_PARTY_NOTICES.md`, `PROVENANCE.md`, and contribution policy are present and reviewed. |
| `CONTRIB-003` | Auto | `cargo deny` excludes GPL-family dependencies from MPL/Apache surfaces unless a documented exception exists. |
| `PRIV-002` | Auto | `tools/check_dependency_boundaries.py` path denylist and split-unit scans. |
| `PRIV-003` | Auto | `tools/check_dependency_boundaries.py` verifies the receipt-authorized immutable `JimPlamondon/RESPECT_testkit` pin and rejects the retired MeloPresto seam plus copied or forked public harness fingerprints; fixture tests run offline, and optional external-consumer inspection is read-only. |
| `PRIV-001`, `PRIV-004` | Manual | Repo structure and public-safe provenance review. |
| `GEN-001`, `GEN-002` | Manual | Document generated-file policy and source-of-truth policy. |
| `GEN-003` | Auto | `.gitignore` covers `target/`, app bundles, and build outputs; tracked-file scan confirms none are committed. |
| `CHECK-001` | Auto | Each checker reports rule IDs on failure. |
| `CHECK-002` | Auto | `tools/check_split_readiness.sh` runs the full required local check set. |
| `CHECK-003` | Manual | Secondary document review confirms docs cite this file instead of forking the rulebook. |
