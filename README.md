<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# MeloPresto Music System

The [Rust Kernel](Libraries/melo/) provides the musical model, tuning, geometry and synthesis used by the [SDK](sdk/), [browser Jammer](sdk/examples/melopresto-jammer/) and [Jammer for iOS and Android](sdk/examples/melopresto-jammer-kotlin/). See the [specifications](Specs/), [notation studies](Notations/) and [sound catalog](Sounds/library/).

[Convert a MusicXML exercise](docs/CONVERT.md), compare [three exchange formats](notation/examples/) or explore the [TiMS research](research/tims_to_melopresto/). The [MeloPresto Score application](https://github.com/MeloPresto-LLC/melopresto-score) has its own source and build instructions. See [SYNTH_COMPATIBILITY.md](SYNTH_COMPATIBILITY.md) for the synthesizers tested with MeloPresto's real-time microtonal pitch export, [COMPATIBLE_CONTROLLERS.md](COMPATIBLE_CONTROLLERS.md) for the real-time output formats that controllers send, [Support](SUPPORT.md) for where to report problems, or [the release process](docs/RELEASE.md) for branching, signed tags, release channels and the Jammer-by-Score compatibility contract.

## Build and test

Use a full checkout. The Rust workspace includes SDK and tool crates outside its own directory.

```sh
cd Libraries/melo
cargo test --workspace --locked
```

From the repository root, run `tools/check_split_readiness.sh`. The [workflow](.github/workflows/checks.yml) lists the Python packages, OPA setup and Cargo fetch commands required before running offline tests.

For Android, use JDK 17 and follow the [Jammer build instructions](sdk/examples/melopresto-jammer-kotlin/README.md). Each successful Android job publishes the debug APK and unit-test reports under Actions. Debug packages are for testing. Distribution signing and device qualification are separate.

## Reuse

See [LICENSE](LICENSE), [provenance](PROVENANCE.md), [component notices](THIRD_PARTY_NOTICES.md) and [Rust dependency notices](RUST_THIRD_PARTY_NOTICES.md). The desktop graphics packaging step retrieves four upstream notice files by pinned URL and verifies their checksums before distribution.
