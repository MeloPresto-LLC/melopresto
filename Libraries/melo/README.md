# MeloPresto Rust Workspace

This is the first small Rust implementation of the layered MeloPresto core.

For canonical code architecture rules, see `../../Code_Architecture_Rules.md`. For the Rust workspace MPL kernel / Apache non-kernel rationale, see `LICENSE_ARCHITECTURE.md`.

The friendliest low-friction integration front door is:

- `crates/melo-api/src/lib.rs`

The friendliest pure-theory front door remains:

- `crates/melo-theory/src/lib.rs`

`melo-theory` re-exports the foundational musical building blocks:

- `dt-lattice` — `(period, generator)` points and vectors
- `melo-note-class` — 35 in-scope note classes and their canonical names
- `melo-intervals` — MeloPresto interval names as lattice vectors
- `melo-note` — a note as a validated lattice point
- `melo-scale` — cyclic interval sequences that close at `P8`
- `melo-chord` — interval-stacks: a root note plus intervals stacked on it

Higher layers are separated by responsibility:

- `melo-api` — stable maker-facing DTO and wrapper surface over the kernel
- `melo-notation-labels` — Kernel note-label packs and rendering
- `melo-defaults` — the universal defaults every certified app shares (`KERN-009`)
- `dt-geometry` — renderer-neutral geometry of MeloPresto's syntonic surfaces
- `melo-song` — `.melosong` song and chart model
- `dt-synth` — platform-neutral DSP, oscillator voices, modal voices, and prototype polyphony
- `melo-sound` — transitional MeloPresto Sound loading plus canonical modal/DT/2032 behavior; split or final boundary decision still pending
- `melo-synth-bridge` — platform audio host shims over `melo-api`
- `melo-wasm` — web bindings over `melo-api`

The design goal is not cleverness. The goal is for the code to read like the MeloPresto documentation, and for tests to pin down the musical facts.

The former `jims-game` placeholder was removed from the active workspace; game-based instruction is courseware/product code, SDK example code, or certification-seam logic rather than Kernel code.
