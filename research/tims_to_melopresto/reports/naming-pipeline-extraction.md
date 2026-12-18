# Naming Pipeline Extraction

## Outcome

The naming cascade is now owned by one format-neutral Naming Pipeline, fed by a shared interpretation seam and optional evidence providers; Distant Listening Corpus (DCML), RockCorpus, and Jazz Harmony Treebank inputs all reach that pipeline without forged cross-format rows.

Source commit: `f942be2e811c28b15d581878b2514f4fc24829ce`.

Target branch: `branch/naming-pipeline-extraction`.

Interpreter: `./.venv/bin/python`, Python 3.13.14; system Python 3.9.6 was rejected because the plan requires Python 3.10 or newer.

Hooks: active through `.githooks`.

Publication: signed-off implementation commit `8c9e0e119bf84acd78ac11ed3f5896b2975a3521`; GitHub continuous integration (CI) pending with one checks job queued and one in progress at the recorded query.

## Phase-0 volatile-fact audit

All V1–V35 facts were re-confirmed against the source commit before edits; no observed drift changed the design or scope.

| ID | Expected | Observed |
| --- | --- | --- |
| V1 | `convert_dcml.py` about 1,585 lines | 1,585 lines; matched. |
| V2 | `name_harmony_row` in `convert_dcml.py` | Present as the single 290-line cascade; matched. |
| V3 | Extended-field helper in `convert_dcml.py` | Present; matched. |
| V4 | Documented-nonfunctional helper in `convert_dcml.py` | Present; matched. |
| V5 | `canonical_name_digest` in `convert_dcml.py` | Present; matched. |
| V6 | `attach_adjudications` in `convert_dcml.py` | Present; matched. |
| V7 | `respelled_interpretation` in `convert_dcml.py` | Present with bounded ±3-neighbour search; matched. |
| V8 | `recentered_interpretation` in `convert_dcml.py` | Present; matched. |
| V9 | `_write_json` and `_replace_corpus_rows` in `convert_dcml.py` | Present; matched. |
| V10 | Evidence type, note loader, evidence builder, converter, and main in `convert_dcml.py` | All present; matched. |
| V11 | Raw-row cascade signature | Exact row, rows, locator, ordinal, mode, contexts, events, evidence, note loader, and counter signature observed. |
| V12 | `dcml.py` about 382 lines with `DcmlInterpretation` | 382 lines and the expected type/tail arrangement; matched. |
| V13 | Rock forged DCML row | Exact nine-key forged row and `interpret_harmony_row` call observed. |
| V14 | Jazz forged DCML row | Same forged-key family and DCML interpretation call observed. |
| V15 | Rock/Jazz bypass cascade; dispose references it | Zero cascade references in Rock/Jazz and nine in dispose; matched. |
| V16 | Dispose imports and calls DCML cascade symbols | Observed at the expected build-run seam. |
| V17 | Parity reaches naming through dispose records | Confirmed from module behavior and documentation. |
| V18 | Rock/Jazz converters import record helpers from DCML converter | Observed. |
| V19 | Nine analysis importers plus trail and linear-span importers | All measured importers observed. |
| V20 | Listed tests import symbols that move | All measured importers observed; filename drift was absent. |
| V21 | `NAMING_TOOLS` trap and evidential-supersession literal | `dispose.py` and `convert_dcml.py` were pinned; the literal was in `convert_dcml.py`. |
| V22 | Committed DCML digest | `76066a814405af0782407caf7f1a92b5dc2256ff3f9b6811443c737b0abb7d0c`. |
| V23 | Committed parity is 63/63 | `{agreed: 63, compared: 63, agreement: 1.0, disagreements: []}`; it is only the 63-chord probe. |
| V24 | Recorded DCML invocation | Read and reproduced with only interpreter and scratch authority changed. |
| V25 | Recorded parity invocation contains a population placeholder | Confirmed; no committed corpus-wide chain-detail file exists. |
| V26 | Unified command has four subcommands and remainder dispatch | Confirmed. |
| V27 | Python versions | System 3.9.6; project virtual environment 3.13.14. |
| V28 | Rock/Jazz aggregates describe pre-extraction wiring | Confirmed and intentionally left unchanged. |
| V29 | Renotation neighbourhood | Measured as ±3 neighbours within the tonal region and preserved behind score evidence. |
| V30 | Deprecation surface | DCML, dispose, parity, and tonal evidence warn with the exact shared text; Rock and Jazz do not warn. |
| V31 | Four score-repair modules exist | All four exist with the measured callable surfaces. |
| V32 | All verification test filenames exist | Confirmed; no filename substitution was needed. |
| V33 | Corpus, authority, and trail fleet paths exist | All required external inputs were present. |
| V34 | Marker removal exists | `_jims_uniform_displacement_conflict` was removed by filtering and replaced with `_jims_displacement_resolved_by_evidence`; no other removal branch was found. |
| V35 | Undefined `counts` defect in evidence builder | Confirmed by abstract syntax tree (AST): one parameter, no local or module `counts`, and one loaded `counts`; unreached by current authorized corpus records. |

## Before/after module map

| Responsibility | Before | After | Disposition and reason |
| --- | --- | --- | --- |
| Interpretation value and normalizer tail | `dcml.py::DcmlInterpretation` and `interpret_harmony_row` | `naming_seam.py::ChordInterpretation` and `interpret_chord` | Moved to the format-neutral seam; DCML now only parses columns before delegation. |
| Ordered cascade | `convert_dcml.py::name_harmony_row` | `naming_pipeline.py::name_chord` | Moved so one neutral authority owns order, gates, counters, markers, and attempted routes. |
| Extended-field and rule-17 helpers | `convert_dcml.py` | `naming_pipeline.py` | Moved because they consume seam interpretations, not source columns. |
| Functional-route constants | `dispose.py` | `naming_pipeline.py` | Moved unchanged and imported by dispose. |
| Adopted evidence indexing | `convert_dcml.py` | `naming_pipeline.py` | Moved because the payload is repository-canonical and locator-keyed, not DCML-shaped. |
| Displacement, literature-gate, and dropped-member gates | `convert_dcml.py` | `naming_pipeline.py` | Moved because they are generic evidence gates. |
| Canonical digest, partition constants, adjudication attachment, normalizer fields, JSON write, and corpus-row replacement | `convert_dcml.py` | `canonical_records.py` | Moved with identifiers preserved verbatim. |
| Adopted score surface | `convert_dcml.py` | `convert_dcml.py::DcmlScoreEvidence` | Stayed behind the score-evidence boundary because it reads DCML columns and note-table values. |
| Symmetric score surface | Repair module called from raw cascade | `DcmlScoreEvidence.symmetric` wrapping the same repair module | Stayed behind the boundary because its input is a DCML row and score table; pipeline retains its position. |
| Score-confirmed field spelling | Repair module called from raw cascade | `DcmlScoreEvidence.field_spelling` | Stayed for the same format-shaped-input reason. |
| Alignment admission | Repair module called from raw cascade | `DcmlScoreEvidence.alignment` | Stayed because it consumes DCML span and note-table fields; the pipeline retains precedence. |
| Arpeggiation admission | Repair module called from raw cascade | `DcmlScoreEvidence.arpeggiation` | Stayed because it consumes DCML span and note-table fields; the pipeline retains precedence. |
| Recentring | `convert_dcml.py::recentered_interpretation` | Same function, behind `DcmlScoreEvidence.recenter` | BR-6a decision: it calls DCML interpretation on a raw row, so format-shaped input keeps it converter-side while the pipeline owns order. |
| Neighbour renotation | `convert_dcml.py::respelled_interpretation` | Same function, behind `DcmlScoreEvidence.respell` | BR-6a decision: it reads `globalkey`, `localkey`, and `chord_tones`, so it remains DCML-side while the immutable neighbourhood preserves ordering and location. |

## Shipped contracts

`ChordInterpretation` is immutable and preserves the exact former DCML field set; `NamingChord` adds a stable location, ordinal, front-end-supplied reinterpret callable, and optional tonal context; `ChordNeighbourhood` is an immutable ordered tuple plus a current position.

`NamingEvidence.empty()` supplies working absent providers rather than `None`; absent score or adjudication evidence skips only its own stage, then extended-field and documented-unknown gates are still traversed without inventing a `?@` name.

`NamingOutcome` carries the final interpretation, complete marker state, counter bumps, and `attempted_routes`.

Marker transport is strip-and-merge: the canonical writer removes all existing `_jims_*` keys from the row, then applies the complete post-cascade marker state, which can represent deletion as well as addition.

The unified command is `python -m tools.tims_to_jims convert [--format dcml|rock|jht] ...`; a leading `--format X` or `--format=X` is popped from the existing remainder, and DCML remains the default.

## Changed files by layer

Shared naming: `tools/tims_to_jims/naming_seam.py`, `tools/tims_to_jims/naming_pipeline.py`, and `tools/tims_to_jims/canonical_records.py` are the only three new implementation modules.

Corpus translation and orchestration: `convert_dcml.py`, `dcml.py`, `convert_rock.py`, `rock.py`, `convert_jht.py`, `jht.py`, `dispose.py`, and `__main__.py`.

Canonical-record importers: `compression_metrics.py`, `field_fold_analysis.py`, `harmonic_surface_analysis.py`, `la_based_minor_analysis.py`, `linear_span_census.py`, `mode_sensitivity.py`, `music21_baseline.py`, `residual_analysis.py`, `tonicization_field_analysis.py`, and `work_failure_audit.py`.

Tests: existing import/command tests were updated and new tests cover canonical records, format neutrality, pipeline authority, empty evidence, marker removal, and Rock/Jazz traversal.

Progress and evidence: the `TiMS_to_JiMS` event record, generated rollups, and this report.

## Rock and Jazz boundary proof

The structural commands `! rg -n 'interpret_harmony_row|DcmlInterpretation' tools/tims_to_jims/rock.py tools/tims_to_jims/jht.py`, `! rg -n '"globalkey"|"localkey"|"relativeroot"|"chord_tones"|"bass_note"|"numeral"' ...`, and `! rg -n 'naming_pipeline' tools/tims_to_jims/rock.py tools/tims_to_jims/jht.py tools/tims_to_jims/dcml.py` all returned success with no matches.

Rock and Jazz construct `TiMSChordInput`, call the shared `interpret_chord` tail, carry working reinterpret callables, and their converters construct immutable neighbourhoods and call `name_chord` with `NamingEvidence.empty()`.

No real Rock or Jazz authority was written, and committed `rock-conversion-summary.json` and `jht-conversion-summary.json` were not refreshed; the only Rock write used the validated scratch root.

Rock scratch smoke: `./.venv/bin/python -m tools.tims_to_jims convert --format rock --source-root /tmp/jims-naming-pipeline.DGBKup/rock-smoke-input --authority-root /tmp/jims-naming-pipeline.DGBKup/rock-smoke-authority --summary-output /tmp/jims-naming-pipeline.DGBKup/rock-smoke-summary.json`; input `example_dt.txt`, destination under scratch, 1 work, 1 analysis, 1 region, 4 tokens, and 4 Named results. This is plumbing evidence only and makes no corpus-level or name-correctness claim.

## Red/green receipts

| Phase | Red command and observed failure | Green command and observed result |
| --- | --- | --- |
| Seam, format detector, empty evidence, marker removal | Focused collection of `test_tims_to_jims_naming_pipeline_is_format_neutral.py`, `test_tims_to_jims_evidence_passthrough.py`, and `test_tims_to_jims_marker_removal.py`; missing `naming_seam`/`canonical_records` modules caused collection failure. | Same focused contracts passed; full suite 1,632 passed at phase end. |
| Canonical records | `test_tims_to_jims_canonical_records.py`; `canonical_name_digest` missing. | Focused canonical/import tests 55 passed; full suite 1,633 passed. |
| Pipeline authority | Evidence and authority tests; import of `name_chord` failed because it did not exist. | Empty evidence and marker removal 3 passed, authority 4 passed, full suite 1,635 passed. |
| DCML shared type | `test_dcml_uses_the_shared_interpretation_type`; `DcmlInterpretation` still existed. | DCML, Rock, Jazz, and authority focused tests 42 passed. |
| Rock/Jazz traversal | New Rock/Jazz pipeline tests failed collection because `_name_analysis` did not exist. | Rock/Jazz adapter and traversal tests 15 passed; both assert `extended_field` and `documented_unknown` in `attempted_routes`. |
| Command dispatch | CLI tests failed collection because `CONVERT_FORMATS` did not exist. | CLI tests 8 passed, covering default DCML and both format syntaxes. |
| Final focused ladder | Not a red-first phase. | The exact 15-file focused command from §9.1 passed 134 tests. |

No test was weakened, skipped, marked expected-failure, or deleted to obtain green results.

## Four pinned oracles

O1 command before and after: `./.venv/bin/python -m tools.tims_to_jims.convert_dcml --source-root ./local-corpora/distant_listening_corpus --authority-root <scratch-authority> --summary-output <scratch-summary> --tonal-event-evidence ./local-corpora/_derived/tonal-event-evidence.json --adjudications research/tims_to_jims/adjudications.json`.

O1 before: 242,867 tokens, 240,030 Named, digest `76066a814405af0782407caf7f1a92b5dc2256ff3f9b6811443c737b0abb7d0c`; O1 after: identical values and digest.

O2 commands before and after: run `tools.tims_to_jims.dispose` with source root, reconstructed `/tmp/jims-naming-pipeline.DGBKup/probe-63.json`, adjudications, scratch records/summary, and `--on-judgement continue`, then run `tools.tims_to_jims.dispose_parity <records> <canonical chord-tokens.json> --summary-output <scratch> --require-agreement 1.0`.

O2 population SHA-256: `a6a75ac1322cc52b1f18374bbf348c264073563b6f890ee5c30eab5317776d75`; before 63/63, agreement 1.0, no disagreements; after 63/63, agreement 1.0, no disagreements.

O3 command before and after: `shasum -a 256 ./local-corpora/_derived/canonical/data/trails.json` plus `stat -f '%m %z'`.

O3 before and after: SHA-256 `1274e5a1034bf6a4ec6d39d9611d1cf0c3b42d7ca6d3e7e448ec6066a7e65775`, modification time `1786454052`, size `720531`.

The trails result proves containment only—that nothing in this refactor wrote to a layer outside its scope—and explicitly does not prove that trails would rebuild identically.

O4 population provenance: reconstruction, because the committed `dispose-parity-summary.json` records only the 63-chord probe and the original corpus-wide `--chain-detail` file was never committed; the remembered 796 is not reproducible and was not targeted.

O4 seed: `20260812`; population: 800 sampled from the 240,030 Named DCML canonical tokens; fixed population path `/tmp/jims-naming-pipeline.DGBKup/probe-800-seed-20260812.json`; SHA-256 `a56c44a9853947983430918b610e8724eae9450f958937424e33128599c90746`.

O4 used the same dispose/parity commands as O2 with the 800-file; before 800/800, agreement 1.0, no disagreements; after 800/800, agreement 1.0, no disagreements. The population file was generated once before edits and was not regenerated.

## Verification ladder

Focused tests: 134 passed.

Final broad Python tests: 1,640 passed in 2.42 seconds; bytecode compilation and `git diff --check` also passed.

`tools/check_research_aggregates.py`: passed.

`tools/check_architecture_rules.py`: passed.

`tools/check_dependency_boundaries.py`: passed.

`git diff --check`: passed.

Structural falsifiers: passed, including transitive import analysis and no front-end cascade import.

Historical command-line help: unified convert, direct DCML, Rock, Jazz, dispose, parity, and tonal evidence all returned success; the four previously warning entry points retained the exact warning template, Rock/Jazz remained silent, and unified stderr remained empty.

CHECK-002: `MELO_CARGO_DENY_NETWORK=1 tools/check_split_readiness.sh` passed completely with no dependency fetch; architecture, dependency fixtures, aggregates, record, Rust tests, cargo-deny, advisories, and REUSE licensing all passed. Existing cargo-deny duplicate/wildcard warnings remained warnings.

Canonical read-only data validation: `./.venv/bin/python tools/check_tims_to_jims_data.py --mode incremental --root ./local-corpora/_derived/canonical` failed on pre-existing authority/schema debt, including three omitted-root/member findings, committed Rock/Jazz rows missing `application_base_ngen`, and legacy `torus_orbits` trail fields. Neither the validator nor authority is changed by this branch, and containment forbids refreshing Rock/Jazz here; this remains the one local red gate and is reported honestly rather than relabelled green.

Naming Core: `git diff --name-only origin/main...HEAD -- tools/chord_normalizer` is empty after publication; no file under `tools/chord_normalizer` was edited.

Dead-import/moved-symbol scan: no remaining import of moved cascade symbols from `convert_dcml`, no `DcmlInterpretation` import, and no `_mode_relative_numeral` reference; unavailable optional `ruff`/`pyflakes` modules were not fetched.

Local verification status: red only because the required read-only canonical data validator exposes the pre-existing authority/schema debt above; implementation tests, all four behavior/containment oracles, structural checks, architecture, dependencies, aggregates, diff, and CHECK-002 are green.

GitHub CI status: `pending`; one checks job was queued and one was in progress, and merge state was `UNSTABLE` at the post-creation query. Pending is not presented as green.

Android evidence: `N/A`, because this refactor has no Android surface.

Automated sensory evidence: `N/A`, because this refactor has no user interface, audio, rendering, or other sensory surface.

## Discovered pre-existing defect

V35 moved with `build_adopted_evidence` and remains deliberately unfixed: post-move AST evidence is parameters `['adjudication_payload']`, `counts_assigned=False`, `module_counts=False`, loaded `counts` at line 371, function lines 305–389.

The defect is a guaranteed `NameError` only if an unauthorized dropped-member surface reaches that branch; it is unreached today because every dropped-member surface in the corpus has an authoritative engraving or owner decree.

Named separate follow-up task: **Fix V35 undefined `counts` in `build_adopted_evidence`**. It was not fixed here because BR-8a requires byte-identity extraction evidence unclouded by a behavior change.

## Stale aggregate disposition

Rock/Jazz naming wiring has intentionally changed, while committed Rock/Jazz summaries intentionally still describe the prior wiring because BR-11 forbids canonical reconversion in this task.

The queued resolution is the Rock Corpus reconversion; no part of that campaign was absorbed, and `tools/check_research_aggregates.py` currently passes.

## End-of-execution falsification

1. Yes: the pipeline/seam structural detector still passes after late edits.

2. Yes: it walks the transitive in-package import graph, not only direct imports.

3. No surviving re-export, alias, compatibility shim, or duplicate named authority was found.

4. No front-end constructs another format’s row; both forged dictionaries are deleted.

5. Yes: Rock/Jazz tests assert actual `attempted_routes` entries for extended field and documented unknown.

6. Yes: DCML adopted evidence remains live; the byte-identical digest and nonzero evidence counters prove it.

7. Yes: empty evidence reaches the remaining gates, and the direct marker-removal test proves deletion.

8. No test was weakened, skipped, or expected-failure marked.

9. Yes: all four before/after commands, populations, hashes, counts, and results are recorded above.

10. No real Rock/Jazz authority or out-of-scope path was written; external writes stayed under `/tmp/jims-naming-pipeline.DGBKup`.

11. Yes: historical command and warning behavior matches Phase 0 exactly.

12. Yes: local gates and GitHub CI are separate fields; the local data-validator red and not-started CI are not presented as green.

13. Yes: record events and rollups are refreshed after each material event and will be updated again for PR/CI/manual state.

14. Yes for moved-symbol scans and runtime import coverage; optional static-lint modules were unavailable and were not fetched under the no-network posture.

15. Yes: V35 remains undefined and unfixed, with AST evidence, a record event, and a named follow-up task.

## Progress and publication

record events written: execution start, extraction complete, Rock/Jazz rewired, discovered pre-existing defect, verification pending, pull request created with pending CI state, and manual acceptance pending; rollups refreshed successfully after each material append.

`NextSteps.md`, `Founder_ToDo.md`, Board/governance records, and queued campaign plans were intentionally left unchanged.

Branch: `branch/naming-pipeline-extraction`.

Commit SHA(s): `8c9e0e119bf84acd78ac11ed3f5896b2975a3521` for implementation, tests, evidence report, and pre-publication record events; the publication-record commit follows.

GitHub CI state: `pending`; one checks job queued and one in progress at the recorded query.

Manual acceptance: `pending`.

Exact next action after publication: owner reviews the draft report and diff; only after explicit owner acceptance, fetch again, re-query the pull request and CI, check for a competing pull request, rerun anything invalidated, and hand-merge. Automatic merge remains forbidden.

“Tests passed” alone is insufficient: the byte-identity digest, two disposition populations, containment hash/mtime, structural import detector, architecture/dependency checks, command compatibility, CHECK-002, corpus-write boundary, V35 disclosure, CI state, and manual gate are independent acceptance evidence.
