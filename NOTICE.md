# MeloPresto Rust Workspace

Copyright 2026 Jim Plamondon

This NOTICE file is a workspace notice for the MeloPresto Rust crates under `Libraries/melo`.

We thank **Milne & Prechtl LLC** for the 2032 MeloSound presets, **UC Berkeley’s CNMAT** for `resonators~`, **Paul Kellett** for his pink-noise filter, and **William A. Sethares and Stefan Tiedje** for the Spectral Toolbox routines behind TransFormSynth. Our [component notices](THIRD_PARTY_NOTICES.md) describe how their work shaped MeloPresto.

The workspace uses several licenses:

- MPL-2.0 for canonical MeloPresto kernel crates.
- Apache-2.0 for adoption, API, binding, and app-glue crates.
- CC-BY-4.0 for the 2032-sourced MeloPresto Sound preset files whose `meta.rights` identify `Milne & Prechtl LLC` as copyright holder.
- CC-BY-4.0 for owned public documentation.

No code, content, schema, fixture, documentation, or example license grants rights to use MeloPresto names, marks, badges, logos, certification claims, compatibility claims, registry status, or official endorsement. Those rights must come from a separate trademark, certification, registry, or product agreement.

See also the [Rust dependency notices](RUST_THIRD_PARTY_NOTICES.md).

The MeloPresto Jammer Android app, which also carries MeloPresto Synth's AAP plug-in (`sdk/apps/melopresto-synth-aap/plugin`), is built against, and its package contains, the host library of AAP (Audio Plugins For Android, `atsushieno/aap-core` 0.12.2, MIT licence), which is not in this repository. Its licence text and that of the component compiled into it are in `sdk/apps/jammer-shujaa/packaging/notices/aap/`, and MeloPresto Jammer's build and the phone packaging script put them in every package; `THIRD_PARTY_NOTICES.md` records the obligation.
