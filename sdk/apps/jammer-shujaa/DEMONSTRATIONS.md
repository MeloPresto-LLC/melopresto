<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
# Bundled demonstration exercises

The three existing public-domain starters remain unchanged. Three additional original exercises are authored in `sdk/jammer-shujaa/core/src/demos.rs` under Apache-2.0. They contain no imported composition or recording. Their provenance records the exact authoring-source hash and Kernel construction of named note classes, octaves and staff notation. They are demonstration material, not a finished choral course or evidence of educational outcomes.

| Exercise | Authored content | One-phone levels |
|---|---|---|
| Re Mode · Three Voices | Five sustained three-note sonorities in Re mode, with upper, middle and lower roles. | Easy selects the upper voice; Medium adds the middle; Hard selects all three. |
| Do Mode · Four Choral Parts | Five four-part sonorities with Soprano, Alto, Tenor and Bass. The Kernel resolves conventional G as Do mode with Re0 at 440 Hz; structural names remain MeloPresto names. | Easy selects Soprano; Medium adds Alto; Hard selects all four. Practice can select any individual part while retaining the rest as accompaniment. |
| Re Mode · Generator Shift | Eight notes in two phrases, with a required manual change at 8.5 seconds from a 700-cent to a 720-cent generator. A rest surrounds the change; the phone shows both prepared states. | Easy selects the first note of each phrase; Medium adds alternate notes; Hard selects all notes. |

Each exercise has two authored sections and three nested levels. Unselected notes remain in the canonical document and accompaniment. No Expert/two-phone arrangement is provided. All three use the same proper button field, structural identities, state validation, scoring and saved replay path as imported songs.

Run `cargo run --manifest-path Libraries/melo/Cargo.toml -p jammer-shujaa-bindings --bin shujaa_demo_catalog --locked --offline -- --write .` from the repository root to regenerate the original exercise files, desktop copies and catalog. Replace `--write` with `--check` for byte-for-byte verification. The three earlier starters are copied from their canonical source without modification. The desktop imports all six by content hash on launch, adding new exercises on upgrade while preserving existing user songs.

Automated checks validate every arrangement at 50, 75 and 100 percent speed, exact scoring/replay, part selection, retained accompaniment, manual state preparation and guide/bar alignment. Choral voicings were corrected during authoring to fit the Kernel's documented two/three-tonic-instance staff contract; out-of-contract drafts failed validation rather than widening that contract silently. Physical-phone performance and listening remain part of owner acceptance.
