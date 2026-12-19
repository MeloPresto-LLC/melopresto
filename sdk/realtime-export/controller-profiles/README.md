<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# MeloPresto controller output profiles

These files are the other side of the coin from [`sdk/realtime-export/profiles/`](../profiles/README.md): instead of what a synthesizer accepts, each file here records what one controller (a hardware or software instrument a performer plays) sends in real time. They are maintained and shipped by the MeloPresto project and are not executable adapters.

Every file states the format `melo-controller-profile/v1`; see [`schema.json`](schema.json). Each fact is a `(domain, key, value)` triple, exactly as in a receiver profile, so that a controller's output fact and a synthesizer's input fact can be matched by shared `domain`/`key` pairs (see "Matching controllers to synths" in [`COMPATIBLE_CONTROLLERS.md`](../../../COMPATIBLE_CONTROLLERS.md)). A controller-specific `identity` domain, absent from the receiver schema, describes lattice, grid, or per-string/per-pad note-identity encodings that have no equivalent on the receiving side.

Each fact also carries an `evidence_status`: `spec-documented` (the maker's own documentation or source code), `third-party-documented` (a credible source other than the maker, named explicitly), `bench-measured` (actually sent and observed by this repository's own conformance records), or `not-documented` (checked and not found; the fact is omitted from the file and the gap is explained in `caveats` instead). A `source` is required for every status except `not-documented`.

[`standards.json`](standards.json) is a short, cited reference to the real-time pitch and expression standards these profiles draw on: MIDI 1.0, MPE, MIDI 2.0 (UMP), OSC, MTS, MTS-ESP, and CLAP.

[`../../../tools/generate_compatible_controllers.py`](../../../tools/generate_compatible_controllers.py) renders every profile here into the root [`COMPATIBLE_CONTROLLERS.md`](../../../COMPATIBLE_CONTROLLERS.md); regenerate it after changing a profile, and see that tool's module docstring and `--check` flag for how CI enforces that the committed table matches these records.
