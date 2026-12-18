<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# TiMS-to-MeloPresto Research Authority

This directory is the single canonical derived-data authority for the `TiMS_to_MeloPresto` chord-compression and transcription-ground-truth research workstream. It contains MeloPresto-authored manifests, schemas, interpretations, and reports. Raw third-party corpora remain in read-only snapshots under `./local-corpora/` unless their rights explicitly permit repository inclusion.

The naming authority is the Rust Kernel. `manifest.json` records the source revision and each populated partition’s Kernel source, executable and adapter content hashes. The Python client refuses an executable whose embedded source identity differs from the current checkout. Named MeloPresto records contain lattice notes and an explicit mode; TiMS (Traditional Music System) key labels remain source evidence. Unreadable Hooktheory source collections retain their intervals with an explicitly unknown mode and no chord name.

Run the project virtual environment’s Python with `tools/check_tims_to_melo_data.py --mode incremental` after every repository research phase. The populated restricted authority is finalized with `.venv/bin/python tools/check_tims_to_melo_data.py --root ./local-corpora/_derived/canonical --mode final`; final mode rejects an empty authority.

The five linked data families are corpus snapshots, works and published analyses, harmonic regions, note events where source evidence permits them, and chord tokens. A sixth, optional family holds fitted trails (record schema `melo-trails/v1`, written by `tools.tims_to_melo.trail_layer` and documented in `reports/trail-layer.md`); it is validated wherever it is registered in the manifest. Every derived record must retain its source citation, rights disposition, transformation version, and named consumer.

The principal committed outputs are the chord-compression report, the direct La-based-minor analysis, the La-mode residual analysis, the note-field boundary analysis, the corpus-wide tonal-event and score-evidence analyses, the mode-sensitivity summary, the deterministic-baseline report, the existing-tool inventory, and the downstream interpretation contract. Token-level authority remains in the restricted partition named by `manifest.json`.

Deterministic regeneration uses the modules under `tools.tims_to_melo`: the four corpus converters populate the restricted authority; `mode_sensitivity` produces the paired mode report; `compression_metrics`, `la_based_minor_analysis`, and `residual_analysis` consume the canonical tokens; `field_fold_analysis` audits source positions before independent folding; `score_spelling_repair` admits an exact-surface respelling only when the digital score proves every replacement position and any changed bass; `tonal_events` builds exhaustive persistent timelines and nested applied events; `tonal_event_evidence` enriches them with aligned score, cadence, form-parallel, bass, melody, and independent tonal-estimator evidence before the Distant Listening converter attaches both authoritative and evidence-supported context to every chord; and `music21_baseline` writes a committed aggregate plus a restricted per-work detail file. `trail_layer` runs last, after the authority is regenerated, and links the fitted trail artifacts to the chord tokens they cover without re-fitting anything. Each command requires explicit source and output paths so restricted data cannot accidentally default into Git.

The converter sends the next non-repeated chord’s application base and bass to the Kernel in the current naming frame. A Kernel-chosen root retains its rule origin. Explicit source functions and reviewed adjudications retain separate provenance. Reports distinguish functional names (`Named`), exact note-list names (`DocumentedUnknown`) and unnamed results; the note-list category is a successful name without an established shape root. Hooktheory is retained as a separate inferred, crowdsourced tier rather than included in published-analysis totals.

`python3 -m tools.tims_to_melo.evidence_audit` replays every displayed analytical and performed proof from the canonical store. Rebuilding names also rebuilds complete evidence and its result fields. The MusicXML, native MeloPresto Score and MEI (Music Encoding Initiative) delivery checks must pass before promoting regenerated score outputs.

The November 2026 conversion summaries cover four corpora, fitted trails and the 100-work Choral release. The [reports](reports/) retain their original measured results.

## CLI (Command-Line Interface) composition contract

The pure chord normalizer and the TiMS-to-MeloPresto corpus command are separate front doors onto different input contracts. They share naming machinery, but their standard streams are not interchangeable.

`python3 -m tools.chord_normalizer` is a JSON Lines data filter. It reads native MeloPresto chord objects from stdin or `--input` and writes exactly one result object per accepted nonblank input line to stdout or `--output`. With `--summary`, stdout remains data-only and the one-line count is written to stderr. That makes either of these forms safe for a downstream JSON Lines consumer:

```console
producer | python3 -m tools.chord_normalizer | consumer
python3 -m tools.chord_normalizer --input native.jsonl --output named.jsonl --summary
```

Native input contains MeloPresto-frame `notes_nGen`, an explicit `mode`, and, when established, `analytical_root_nGen`. A `tonic_nGen` field is TiMS source-frame evidence rather than native MeloPresto chord input. Raw TiMS records must not be piped into the pure normalizer. Corpus code translates that evidence through `chord_normalizer.adapter` before normalization; the adapter is a Python boundary, not a second shell filter.

`python3 -m tools.tims_to_melo` is a staged corpus and reporting command. Its subcommands compose through explicit files:

- `evidence` writes full evidence to `--output`, writes its public summary to `--summary-output`, and repeats that summary on stdout.
- `convert` reads a corpus plus optional evidence and adjudication files, writes works, regions, and already-named chord tokens beneath `--authority-root`, writes `--summary-output`, and repeats the summary on stdout.
- `dispose` writes requested record, judgement-request, and summary artifacts to their explicit paths and writes a run summary on stdout. Supply the same `--construction-choices` file used by `convert` when comparing selected constructions.
- `parity` reads disposition records and canonical chord tokens, then writes a human-readable comparison report on stdout; a failed requested threshold is diagnosed on stderr.

For every unified stage, stdout is a report, not a chord-record stream. In particular, `convert` stdout must not be piped into `tools.chord_normalizer`: the converter's authority files are its data products, its chord tokens are already named, and its stdout is only the conversion summary. The intended corpus handoff is the evidence file from `evidence --output` to `convert --tonal-event-evidence`; the intended native-record handoff is JSON Lines into the pure normalizer.
