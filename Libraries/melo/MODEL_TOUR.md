# A Gentle Tour of the MeloPresto Rust Core

Start here:

- `crates/melo-theory/src/lib.rs`

That file is the pure-theory front door. It re-exports the foundational musical nouns so a future app can say "give me Note, Interval, Scale, IntervalStack" without caring which small crate owns each type.

Then read these in order:

1. `crates/dt-lattice/src/lib.rs`

The foundation. `LatticeVec` is an interval. `LatticePoint` is a location on the MeloPresto lattice. The test named `interval_composition_is_vector_addition` is the first musical fact made executable.

2. `crates/melo-note-class/src/lib.rs`

A `NoteClass` is the 21-position, octave-independent identity. `CanonicalNoteClassName` gives those 21 positions stable semantic names. Localized and tradition-specific display labels live outside the Kernel.

3. `crates/melo-note/src/lib.rs`

A `Note` is a validated lattice point. The code keeps note class and octave separate, then derives the exact lattice point from them.

4. `crates/melo-intervals/src/lib.rs`

MeloPresto interval names become lattice vectors. This is where `M3 + m3 = M5` becomes ordinary code instead of a memorized rule.

5. `crates/melo-scale/src/lib.rs`

A `Scale` is a cycle of intervals that closes at `P8`.

6. `crates/melo-chord/src/lib.rs`

An `IntervalStack` is a root note with intervals stacked on it, so a major triad is modeled as root -> M3 -> m3, with the fifth emerging from the path. It holds no scale and no mode.

Then inspect the higher layers:

7. `crates/melo-notation-labels/src/lib.rs`

Note-label packs and rendering helpers, a Kernel crate (MPL-2.0) above the theory crates. It keeps localized, alternative, and tradition-specific display data out of pure theory crates.

8. `crates/dt-geometry/src/lib.rs`

Renderer-neutral geometry of MeloPresto's syntonic surfaces: button-field, staff, MeloPresto Sequencer isotone lanes, scale layers, hit-test geometry, and syntonic tonnetz overlays.

9. `crates/melo-song/src/lib.rs`

The future home of `.melosong` song and chart data.

Then inspect the audio layer:

10. `crates/dt-synth/src/lib.rs`

Platform-neutral DSP. It accepts frequencies and resonator modes already placed in Hz, so it remains free of lattice vectors, cents, note names, and 12-edo (the tuning that divides the octave into 12 equal steps) assumptions.

11. `crates/melo-sound/src/lib.rs`

MeloPresto Sound library loading, temperament/body JSON shapes, prototype spectral-alignment placement, and the `ModalEngine` that feeds `ModalVoice`.

12. `crates/melo-synth-bridge/src/lib.rs`

Platform host wiring over `melo-api`. The cpal feature is the current desktop dev/test host; it plays the SDK test oscillator `melo-test-oscillator`.

You do not need to use a command-line interface to work with this. Ask your AI coding assistant to run checks, add tests, or show a file when you want to inspect behavior.
