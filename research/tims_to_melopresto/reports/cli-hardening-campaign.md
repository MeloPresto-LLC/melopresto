# Chord CLI Hardening Campaign

## Status

This is the execution record for `CLI_Incremental_Debug_Refactor_FINAL.md`; it records measured behavior and does not make the source corpus or scratch output authoritative.

Workstream: `JiMS_Chord_CLI_Hardening_20260818`.

Final manual acceptance: pending.

Six-round continuation: I-19 through I-24 merged and re-verified from fresh merged main; manual acceptance pending.

## Increment matrix

| Increment | Result | Production behavior | Continuous Integration |
| --- | --- | --- | --- |
| I-01 — Campaign baseline and differential harness | Merged | No production change; additive independent oracles only | Two exact-head checks passed |
| I-02 — Normalizer module front door | Merged | Adds supported module invocation; direct-script and stream behavior preserved | Two exact-head checks passed |
| I-03 — True streaming summary | Merged | Counts results while streaming; output and summary bytes preserved | PR check passed; duplicate non-required push run remained infrastructure-pending at merge |
| I-04 — Typed non-object JSON handling | Merged | Emits deterministic typed failures and continues the stream | Two exact-head checks passed |
| I-05 — File and pipe safety | Merged | Refuses destructive path aliasing and reports stream-boundary failures without tracebacks | Exact-head push check passed; duplicate PR run remained infrastructure-pending at merge |
| I-06 — Converter format discovery | Merged | Unified help lists all registered formats and preserves format-specific delegation | Two exact-head checks passed |
| I-07 — Unified dispatch diagnostics | Merged | Predictable selector order, errors, exit codes, stderr, and supported program names | Two exact-head checks passed |
| I-08 — Cross-tool composition contract | Merged | Documents and tests JSONL data, report, file-handoff, and TiMS-adapter boundaries | Two exact-head checks passed; one transient `ETXTBSY` failure passed on rerun |
| I-09 — Measured maintainability refactor | Merged | Separates pure-normalizer stream execution and ownership policies without behavior changes | Two exact-head checks passed |
| I-10 — Campaign hardening and closure | Merged | Makes every legacy converter module name its exact unified replacement | Two exact-head checks passed after the owner corrected repository billing |
| I-11 — Midstream operating-system write failures | Merged | Converts disk-full and equivalent stream write failures into deterministic exit-1 diagnostics | Two exact-head checks passed after one unrelated transient `ETXTBSY` failure passed on targeted rerun |
| I-12 — Unambiguous converter format selection | Merged | Rejects repeated selectors and undocumented selector abbreviations instead of silently choosing a corpus parser | Two exact-head checks passed |
| I-13 — Invalid UTF-8 input containment | Merged | Converts undecodable normalizer input bytes into a deterministic exit-1 diagnostic | Two exact-head checks passed |
| I-14 — Closed-stream state containment | Merged | Converts Python closed-stream failures into deterministic exit-1 behavior without hiding unrelated defects | Two exact-head checks passed |
| I-15 — Strict JSON numeric constants | Merged | Rejects non-standard `NaN` and infinity constants as typed record failures and continues the stream | Two exact-head checks passed |
| I-16 — Duplicate JSON object keys | Merged | Rejects ambiguous repeated object keys at every depth and continues the stream | Two exact-head checks passed |
| I-17 — Incompatible stdout encoding | Merged | Converts Unicode output-encoding failures into deterministic exit-1 diagnostics | Two exact-head checks passed |
| I-18 — Summary/authority output separation | Merged | Refuses summary paths that would overwrite a canonical authority partition | Two exact-head checks passed |
| I-19 — Network-denial gate semantics | Merged | Makes the network-denial switch actually add Cargo Deny's offline mode and prepares complete cold-runner inputs | Two exact-head checks passed |
| I-20 — Summary/source output separation | Merged | Refuses summary paths that would overwrite converter source data | Two exact-head checks passed |
| I-21 — Authority/source output separation | Merged | Refuses authority destinations that would overwrite or contaminate converter source data | Two exact-head checks passed |
| I-22 — Converter report broken pipes | Merged | Converts closed report consumers into silent exit-1 behavior | Two exact-head checks passed |
| I-23 — Invalid converter source UTF-8 | Merged | Converts undecodable converter source bytes into a deterministic format-qualified exit-1 diagnostic | Two exact-head checks passed |
| I-24 — Invalid converter source JSON | Merged | Converts malformed converter source JSON into a deterministic format-qualified exit-1 diagnostic | Two exact-head checks passed |

## Exact delivery record

| Increment | Exact reviewed head | Squash-merge commit |
| --- | --- | --- |
| I-01 | `39254fe4cfe969c3f60e2210ce8d451fb36cede4` | `92038d4123d4f0b7daf9e5fcbb2f7fe823269908` |
| I-02 | `eccfefc0251fb1aff8198e5172861840d1460928` | `026dd1cde5737d35022eac6c4a87e7a3c57c1780` |
| I-03 | `7ff0c597deeebafd3d387d681a9e39789b061ed6` | `8ec25f28013fd5cb667d96e4e3e0adf8e000fd8c` |
| I-04 | `4f005d12ac07626fb9c700a8d73fe3e272a7d4e9` | `9701bb7950e95b4aed7127dfe76179bbaa61fb90` |
| I-05 | `6c361efd48f9c0ccd0d5b5668cd776ca73066950` | `0e5928f0ddf606f1d5e7dd0ccf5aea9d6aa6ce98` |
| I-06 | `3fc0f5431becba49aaaf1a3ea9701e41a33c1fa2` | `db8ff741e0f7bfcd934357ea038edd0854ed86a6` |
| I-07 | `df5d203e4ad1e087f44d33709a825513468a70a4` | `81ee6329d44068461af1d9d5409a0d0db7e09243` |
| I-08 | `5b90c15d6cef3f1176136e4856bfd652fe6047e8` | `8c7cf084d15146fb5d5d1d7f50342bfbffa3cff9` |
| I-09 | `740c3341339b3eb5b06c0df93c16cd58bcab1f3c` | `18416cfb775c15bc2e40db5b8ca4039a97b52c02` |
| I-10 | `64b0ac428c0867b9c064e6ec50b56bd1840b433c` | `b77e1cb6324397432b8f9c582e900c550c2a3483` |
| I-11 | `1b7677e73a716dce1a4f73e71b18e3356ff2aa2f` | `785873b334e43a3b81824316d928570218a964f0` |
| I-12 | `651133501c8ccfef68dcc559fc87ad11f094d51f` | `b6fe5b820a4af3e061125ab2b6cdecdc42e70883` |
| I-13 | `f9e3c81e996c99e34dcc4bc08962bb2d223ab2c1` | `515c1588cef0adea1ea6d517351edbb843c17a97` |
| I-14 | `488065f7304817a522570fb7d0a91c233d4904af` | `30c312bc37c6472eb4c61eafcf82677d60205182` |
| I-15 | `b11dcf5c5d03e0501aa53863f4f9ed94525cb92c` | `72cd5873dbf6a24c8eb5ff35e681c15270ba8465` |
| I-16 | `7fcf3257b18e945d7ed29157e75bba960fc8bd98` | `57583298a80c4a42c604b19aa33f37d0cfab7446` |
| I-17 | `5dff8ba0573d3548b6df64fe7e0f63d4ea8106b7` | `5632f06c8973f974d66926df5405e5d579d48186` |
| I-18 | `2f56234db53f7833d371cc7d692835688d0b03e5` | `00fa23241138a2f40ef92357db3c9f063e4c42be` |
| I-19 | `74b0e7742d97b58aa73a0f6b56630cfc994339ca` | `a102149c8420e3cf84acce702126ee89af9c6ea7` |
| I-20 | `0804ac0dbcd7803af86409a6bde2d1d870084702` | `79a8c88fcd38521c47d5c207c9f9ffa9c23490cf` |
| I-21 | `94e0c0dc17f14525d297cfe5c02dbda16b382d28` | `d3d72042683bdb13a6c9c35aec3ac740e9a4b7ba` |
| I-22 | `4a32145fa3f867f8170c6eb2f10c609d3a3bfca2` | `31e9e0f1b131a7a938d2e8eec6ba7e05f75bf093` |
| I-23 | `c51de68f457557ccedd6aeee58d8a6589527eba0` | `e80b3b89241f527c357b3a9b1df16e9b8f74c409` |
| I-24 | `c43a71363fd660cf900bdac31a296b7987166327` | `31abb2eb62676116442608090af83b07c8232089` |

## I-01 — Baseline observations

Source commit: `47ba92ecb9fb7f8382b1e46a70600e137ba128bf`.

Project interpreter: `./.venv/bin/python`, Python 3.13.14.

Focused pre-change controls: 47 passed in 0.22 seconds.

Added campaign baseline: four tests pin exact pure-normalizer JSON Lines output, exact summary output, the absence of TiMS-to-JiMS imports from the pure normalizer, and the ordered unified subcommand/format registries.

The full scratch Distant Listening Corpus conversion produced 242,867 chord records, 240,030 `Named` results, and canonical-name digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`.

The live read-only authority still has 242,867 Distant Listening Corpus records and digest `76066a814405af0782407caf7f1a92b5dc2256ff3f9b6811443c737b0abb7d0c`; 31 canonical names differ from a fresh conversion at the source commit.

That 31-name divergence predates this campaign and is not repaired or promoted here; every later semantic differential uses the fresh-conversion digest and exact scratch bytes at the applicable pre-change commit, while containment hashes protect the live authority.

On a generated 100,000-record stream, normal operation used 20,725,760 bytes maximum resident memory and summary mode used 97,042,432 bytes; elapsed time was 15.87 and 15.75 seconds respectively.

The approximately 76-megabyte summary-mode increase confirms linear result retention as the I-03 performance oracle without changing any output bytes.

Focused campaign and existing controls: 51 passed.

Broad Python suite: 1,824 passed and two pre-existing real-time-export member-count checks failed because their fixtures and prose still claim 22 members while the current Cargo workspace has 24; this campaign did not change those files or counts.

Research aggregates, architecture rules, dependency boundaries, bytecode compilation, diff whitespace, and no-network CHECK-002 split readiness passed; existing Cargo duplicate/wildcard warnings and the REUSE `.reuse/dep5` deprecation warning remained warnings.

## Oracle policy

For behavior-preserving changes, the normalizer stream and summary bytes, fresh full-corpus output bytes, fresh canonical-name digest, registry routes, format-neutral import boundary, parity results, and live-authority containment hashes must remain unchanged.

The stale live-authority versus fresh-conversion divergence is reported separately and must never be mistaken for a branch-caused delta.

## I-02 — Normalizer module front door

Red: two subprocess tests failed because Python reported that `tools.chord_normalizer.__main__` did not exist.

Cause: the package exposed `cli.main` and supported direct-script execution but had no module entry point.

Correction: add a minimal `__main__.py` delegating to `cli.main`, allow the front door to supply its truthful program name, and retain the historical direct-script route.

Green: 42 direct controls passed; 1,112 normalizer, unified-CLI, format-neutrality, and canonical-record tests passed.

The post-change full scratch conversion reproduced the I-01 digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860` and byte-identical `chord-tokens.json`, `works.json`, `regions.json`, and summary files.

No musical name, record, route, result taxonomy, or live authority changed.

## I-03 — True streaming summary

Red: a causal test yielded the same mutable record object twice with different result states; the old implementation retained both references and incorrectly summarized only the final state twice.

Cause: `main` appended every record to `written` and called `summarize` only after the input iterator ended, contradicting the documented streaming contract.

Correction: count each result kind and fold total before requesting the next record, using one shared counting function and retaining no record objects.

Green: exact normalizer stdout and summary bytes remained unchanged, including empty-summary behavior and the public `summarize` helper.

On the same generated 100,000-record input, summary-mode maximum resident memory fell from 97,042,432 to 20,561,920 bytes, a 78.8 percent reduction, while elapsed time moved from 15.75 to 15.56 seconds.

The post-change full scratch conversion again reproduced digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860` and byte-identical chord, work, region, and summary files.

## I-04 — Typed non-object JSON handling

Red: a stream beginning with a valid JSON array terminated with a `ValueError` traceback before emitting a record or reaching the following valid chord.

Cause: JSON decoding accepts arrays and scalar values, but `normalize_record` requires a mapping and attempted `dict(record)` without a type boundary.

Correction: classify each non-object JSON kind at the ingestion boundary, emit the complete typed `Unparseable` fields with a deterministic line diagnosis, and continue iteration.

Green: arrays, strings, numbers, booleans, and null each emit one typed record, then the following valid object still emits `Do5`; malformed-JSON and accepted-object baseline bytes are unchanged.

The post-change full scratch conversion reproduced digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860` and byte-identical chord, work, region, and summary files.

## I-05 — File and pipe safety

Red: using the same file for `--input` and `--output` returned success after truncating the corpus to zero bytes; an invalid output destination emitted an implementation traceback; and an early downstream pipe close emitted `BrokenPipeError` tracebacks and exited 120.

Cause: input and output paths were opened without an identity check, operating-system open failures escaped the CLI boundary, and the write loop did not own its broken-pipe termination behavior.

Correction: reject input/output paths that identify the same underlying file before either is opened, manage owned streams as one cleanup scope, convert open failures to command-line diagnostics with exit 2, and stop an early closed pipe silently with exit 1.

Green: exact-path, symbolic-link, and hard-link aliases preserve the original input bytes; invalid destinations have no traceback; early consumer closure is silent and nonzero; Unicode and partial final JSON lines retain the established typed behavior. The focused chord and conversion suite passed 1,730 tests. The broad Python suite passed 1,835 tests, with only the two pre-existing real-time-export 22-versus-24 workspace-member failures.

The post-change full scratch conversion again produced 242,867 records and 240,030 `Named` results. Its canonical-name digest remained `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`; chord-token, work, region, and summary files were byte-identical to the campaign baseline.

## I-06 — Converter format discovery

Red: bare `convert --help` delegated immediately to the default DCML parser, exited there, and omitted the rock, JHT, and Hooktheory formats registered at the unified front door.

Cause: the format selector was handled only as a dispatch prefix; the unified command had no help boundary of its own for conversion-format discovery.

Correction: handle only bare convert help at the unified boundary, derive its format list from `CONVERT_FORMATS`, state the DCML default, and direct users to `--format FORMAT --help` for converter-specific options. Selected-format help and all other converter arguments remain delegated unchanged.

Green: the help test discovers every live registry key, including a temporary future registry probe; all four selected help routes still receive exactly `--help`. The focused chord and conversion suite passed 1,732 tests. The broad Python suite passed 1,837 tests, with only the two pre-existing real-time-export 22-versus-24 workspace-member failures.

The post-change full scratch conversion again produced 242,867 records and 240,030 `Named` results, the baseline canonical-name digest, and byte-identical chord-token, work, region, and summary files.

## I-07 — Unified dispatch and diagnostic consistency

Red: missing, unknown, and empty format selectors exited 1 with a bare `SystemExit` string and no usage; a selector after another converter option was not recognized and silently selected DCML; every delegated help page identified itself only as `__main__.py`.

Cause: conversion dispatch manually inspected only the first token, while delegated argparse parsers inherited the module runner's process name instead of the supported unified command.

Correction: use one registry-derived argparse boundary to extract `--format` in standard option order, leave every other argument ordered and untouched, and delegate under a temporary truthful program name that is restored even when argparse exits. The boundary now owns selector choices and standard exit-2 diagnostics.

Green: missing, unknown, and empty-equals selectors emit unified usage and an error on stderr with exit 2; leading, equals, and later selector forms dispatch identically; every stage and selected format help page names its supported unified command. The focused chord and conversion suite passed 1,735 tests. The broad Python suite passed 1,840 tests, with only the two pre-existing real-time-export 22-versus-24 workspace-member failures.

The full scratch Distant Listening conversion was run through the unified `convert` route and again produced 242,867 records, 240,030 `Named` results, the baseline canonical-name digest, and byte-identical chord-token, work, region, and summary files.

## I-08 — Cross-tool composition contract

Red: native JSONL pipe and file handoffs, stderr summary separation, TiMS-field refusal with stream continuation, and unified delegate-channel preservation all passed; the operator-facing research README had no composition contract and did not warn that unified-stage stdout is a report rather than a chord stream.

Cause: each CLI documented its own arguments, while the research authority documentation described regeneration without stating how the two standard-stream and file contracts meet—or intentionally do not meet.

Correction: add characterization tests for pipe/file channels and the TiMS/native boundary, then document the pure normalizer as a JSONL data filter, the unified stages as explicit-file producers with stdout reports, the evidence-file handoff into conversion, and the non-CLI Python adapter boundary. No production code changed.

Green: file-mode normalizer output remains byte-identical while its summary stays on stderr; raw `tonic_nGen` evidence yields a typed refusal and does not block the following native chord; the unified front door preserves delegate stdout, stderr, and status unchanged; the documentation contract is executable. The focused chord and conversion suite passed 1,739 tests. The broad Python suite passed 1,844 tests, with only the two pre-existing real-time-export 22-versus-24 workspace-member failures.

The full scratch unified conversion again produced 242,867 records, 240,030 `Named` results, the baseline canonical-name digest, and byte-identical chord-token, work, region, and summary files.

## I-09 — Measured maintainability refactor

Selection: an Abstract Syntax Tree decision-count scan measured the pure normalizer's `main` at 51 lines and estimated cyclomatic complexity 13, compared with 30 lines and complexity 4 for the unified front door. The selected function mixed argument parsing, destructive-path protection, stream acquisition and ownership, record emission, serialization, summary accounting, and broken-pipe cleanup.

Characterization: a direct in-memory test locked exact normalizer data bytes, stderr summary bytes, custom program-name operation, and exit status before production code changed. That test passed before and after refactoring.

Correction: extract three non-musical seams for record emission, owned-or-standard text stream acquisition, and broken-pipe cleanup. `main` now coordinates those policies; naming, normalization, result fields, serialization options, path checks, and exit behavior are unchanged.

Green: the selected `main` fell from estimated complexity 13 to 5 and from 51 to 40 lines; each extracted seam measures 4 or below, and the module's highest remaining function measures 6. The complete focused chord and conversion suite passed 1,740 tests. The broad Python suite passed 1,842 tests, with only the same two pre-existing real-time-export 22-versus-24 workspace-member failures.

The full scratch unified conversion again produced 242,867 records and 240,030 `Named` results. Canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860` and the chord-token, work, region, and summary hashes were byte-identical to the campaign baseline. Architecture, dependency, research-aggregate, compilation, diff, and no-network CHECK-002 gates passed.

## I-10 — Campaign hardening and closure

Red: a clean-worktree help/exit matrix and stale-interface scan found that direct DCML module help emitted the documented deprecation warning, but the equally runnable Rock, JHT, and Hooktheory converter modules emitted no migration diagnostic. This contradicted the unified front-door documentation and the existing plural legacy-entry-point contract.

Cause: the three later format modules retained bare `main` startup blocks when the DCML, evidence, disposition, and parity modules gained the shared deprecation helper.

Correction: extend the existing four-format legacy-entry-point test and invoke the same shared helper from Rock, JHT, and Hooktheory startup blocks, naming `convert --format rock`, `convert --format jht`, and `convert --format hooktheory` respectively. Converter functions, arguments, stdout, authority writes, and naming paths are unchanged.

Green: all fourteen module, unified-dispatch, format-help, and legacy-route tests pass; the complete focused chord and conversion suite passes 1,740 tests. The broad Python suite passes 1,842 tests, with only the same two pre-existing real-time-export 22-versus-24 workspace-member failures.

The full scratch unified conversion again produced 242,867 records and 240,030 `Named` results. Canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860` and the chord-token, work, region, and summary hashes were byte-identical to the campaign baseline. Architecture, dependency, research-aggregate, compilation, diff, and no-network CHECK-002 gates passed.

## Ten-increment verification checkpoint

The ten-increment checkpoint ran in a fresh clean worktree based exactly on merged main commit `b77e1cb6324397432b8f9c582e900c550c2a3483`.

The complete focused chord-normalizer and TiMS-to-JiMS CLI suite passed 1,740 tests. The broad Python suite passed 1,842 tests and retained exactly two unrelated pre-existing failures: real-time-export fixtures and prose claim 22 Cargo workspace members while the current workspace contains 24.

The final help and exit matrix covered the normalizer module and direct script, the empty and help forms of the unified command, evidence, dispose, parity, convert help and invalid selection, all four unified format-help routes, and all four legacy direct converter routes. Every exit status and captured channel matched its contract; each legacy route names its exact supported unified replacement.

A final full Distant Listening Corpus conversion through the supported unified route produced 242,867 records, 240,030 `Named` results, and canonical-name digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`. The final artifact hashes are:

| Artifact | SHA-256 |
| --- | --- |
| Chord tokens | `691cdc9573cf90b6b3b86a90d0034b8f7adc1b7815196a5b60116dd256cfb3ad` |
| Works | `ac7da813b5bddca8b7aac66ee5196b314375b13710ebeec4c4a0e820ab773799` |
| Regions | `b0a97498e18ef845ea438e572c24ef4d004c6c581d726b9b1bb8c9184c50000f` |
| Summary | `41231fc8c5c17186d3d9ca0d5d66735365582c1c3287c91b2ce87e309b3c6659` |

On the same generated 100,000-record workload used at baseline, final normal operation took 16.21 seconds with 20,561,920 bytes maximum resident memory; summary mode took 16.30 seconds with 20,578,304 bytes. The 16,384-byte difference confirms bounded streaming. Baseline summary mode used 97,042,432 bytes.

The committed disposition oracle remains 63/63 with agreement 1.0 and no disagreements, and the format-neutral naming-boundary and parity suites passed. The separately recorded fixed 800-token population also remained 800/800 before and after the naming-pipeline extraction; its original population file was intentionally scratch-only and was not silently reconstructed during this campaign.

The live authority remained read-only. Its Distant Listening partition still contains 242,867 rows and 240,030 `Named` results with pre-existing digest `76066a814405af0782407caf7f1a92b5dc2256ff3f9b6811443c737b0abb7d0c`. Containment hashes remained exact:

| Live authority artifact | SHA-256 |
| --- | --- |
| Manifest | `df960987214a5b7c4da733d25b5907820247e8c337ae31cbee5819863185f350` |
| Sources | `cde07dd83ae301d93ad24df3e4ee11586d016aa22a45d6da3147fc9f41f110e0` |
| Note events | `947c9db9fe0740c10a3660dcd92de9be1714468734c50c77c668e76a0e7114c6` |
| Trails | `1274e5a1034bf6a4ec6d39d9611d1cf0c3b42d7ca6d3e7e448ec6066a7e65775` |

The trails file also retained modification time `1786454052` and size 720,531 bytes. These values prove containment, not rebuild equivalence. The 31-name live-versus-fresh divergence predates this campaign and remains outside its scope.

Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and the final full no-network CHECK-002 split-readiness gate all passed. GitHub reruns [32104013883] and [32104029974] passed against I-10's exact reviewed head after repository billing was corrected.

Across all ten increments, canonical chord names, canonical records, result taxonomies, and authority files did not change. Approved behavior changes were confined to non-musical command-line interfaces, failure handling, documentation, tests, and the memory implementation of an exact-byte summary contract.

Known remaining risks are the two unrelated 22-versus-24 real-time-export test failures, the intentionally uncorrected 31-name live-authority divergence, the unavailable historical 796-token parity population, and existing Cargo dependency and REUSE deprecation warnings. None was introduced by this campaign.

Final manual acceptance remains pending.

## I-19 — Network-denial gate semantics

Red: the CHECK-002 split-readiness gate's `MELO_CARGO_DENY_NETWORK=1` invocation built Cargo Deny arguments containing only `--locked`, attempted to refresh the RustSec advisory database, and failed when network name resolution was unavailable. With the network-denial variable absent, the script paradoxically added `--offline`.

Cause: the shell condition guarding `--offline` used “not equal to 1,” exactly reversing the documented and repository-mandated meaning of the network-denial switch.

Correction: make the condition add `--offline` when network denial equals 1, add an executable contract test that evaluates the script's actual flag-construction block for both enabled and absent states, prefetch the complete locked workspace graph and RustSec advisory database on continuous-integration runners, and scope the bootstrap helper's temporary Cargo home to Cargo Deny installation so the audit runs against the prepared caller cache.

Green: all three causal contract tests pass, and the complete `MELO_CARGO_DENY_NETWORK=1` CHECK-002 gate finishes successfully with Cargo Deny operating offline. Exact-head workflows [32136108110] and [32136123955] reproduced the fresh-runner cache failure; workflows [32136795037] and [32136798805] rejected a root-level fetch workaround; workflow [32136949023] then proved that even a correctly targeted fetch was invisible to Cargo Deny because the bootstrap helper replaced the caller's Cargo home; workflows [32137596906] and [32137601015] proved that host tests alone do not fetch the cross-platform packages needed by offline metadata resolution; workflows [32138189344] and [32138194137] proved that the RustSec advisory database also requires an explicit online preparation step. The helper test fails by observing cache replacement and passes when the temporary home is limited to installation; the workflow-ordering test fails unless both the complete manifest-targeted graph and advisory database are fetched before network denial. The complete focused chord and conversion suite passes 1,756 tests. The broad Python suite passes 1,861 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, and research aggregates pass.

Delivery: Merged as `a102149c8420e3cf84acce702126ee89af9c6ea7` after workflows [32138795444] and [32138802571] passed at exact reviewed head `74b0e7742d97b58aa73a0f6b56630cfc994339ca`.

## I-20 — Summary/source output separation

Red: each of the Distant Listening Corpus, RockCorpus, Jazz Harmony Treebank, and HookTheory converter front doors accepted `--summary-output` pointing to source data. All four returned success after replacing the source-file sentinel with summary JSON.

Cause: I-18 compared the summary destination only with authority partitions. Directory-based sources had no containment guard, and file-based sources had no exact or filesystem-alias comparison, so successful summary replacement could mutate the corpus after conversion.

Correction: add one shared preflight check covering exact paths and existing filesystem aliases; for directory-based converters, also reject every destination within the source root. Invoke it from all four converter parsers before conversion or writing begins. Separate sources, authority partitions, summary destinations, conversion records, and naming behavior are unchanged.

Green: all four causal converter tests preserve the source sentinel, exit 2, emit the same deterministic refusal, and produce no report output. The complete focused chord and conversion suite passes 1,760 tests. The broad Python suite passes 1,865 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and the network-denied CHECK-002 gate pass.

Delivery: Merged as `79a8c88fcd38521c47d5c207c9f9ffa9c23490cf` after both exact-head checks passed at reviewed head `0804ac0dbcd7803af86409a6bde2d1d870084702`.

## I-21 — Authority/source output separation

Red: each of the Distant Listening Corpus, RockCorpus, Jazz Harmony Treebank, and HookTheory converter front doors accepted authority output that overlapped source data. All four returned success after the authority writer replaced the source sentinel.

Cause: converter preflight separated summaries from source data and authority partitions, but never separated authority partitions from source data. Directory-based sources allowed an authority root at or beneath the corpus root, while file-based sources allowed the input file to alias any canonical partition destination.

Correction: add one shared authority/source preflight check. Reject authority roots equal to or nested within directory sources, and reject exact or existing filesystem aliases between file sources and any canonical partition. Invoke it from all four parsers before conversion or writes. Separate source, authority, and summary paths and all conversion behavior remain unchanged.

Green: all four causal converter tests preserve the source sentinel, exit 2, emit the same deterministic refusal, and produce no report output. The complete focused chord and conversion suite passes 1,764 tests. The broad Python suite passes 1,869 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and the network-denied CHECK-002 gate pass.

Delivery: Merged as `d3d72042683bdb13a6c9c35aec3ac740e9a4b7ba` after both exact-head checks passed at reviewed head `94e0c0dc17f14525d297cfe5c02dbda16b382d28`.

## I-22 — Converter report broken pipes

Red: after successful conversion and summary persistence, each of the four format delegates exposed `BrokenPipeError` when its standard-output report consumer had closed. Direct invocation surfaced the implementation exception instead of returning a command status.

Cause: every converter printed its JSON report directly after writing artifacts, with no shared standard-stream boundary. The pure normalizer already contained this condition, but the TiMS-to-JiMS converter delegates did not share that protection.

Correction: add one shared report emitter that preserves the exact successful JSON text and return code, catches only `BrokenPipeError`, and returns 1 silently for a closed downstream consumer. Route all four converter reports through it. Summary and authority writes, report bytes on open streams, conversion semantics, and naming remain unchanged.

Green: all four causal converter tests return 1 without exposing the injected exception. The complete focused chord and conversion suite passes 1,768 tests. The broad Python suite passes 1,873 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and the network-denied CHECK-002 gate pass.

Delivery: Merged as `31e9e0f1b131a7a938d2e8eec6ba7e05f75bf093` after both exact-head checks passed at reviewed head `4a32145fa3f867f8170c6eb2f10c609d3a3bfca2`.

## I-23 — Invalid converter source UTF-8

Red: a Jazz Harmony Treebank source containing invalid UTF-8 bytes made the supported unified converter front door expose a Python `UnicodeDecodeError` traceback instead of a command-line diagnostic.

Cause: the unified dispatcher preserved converter program names but allowed decoding exceptions from its format delegates to escape across the command-line boundary. The pure normalizer already contained invalid input encoding, but the converter front door did not.

Correction: contain only `UnicodeDecodeError` at the unified dispatch boundary, emit one deterministic format-qualified diagnostic, return 1, and preserve exact existing behavior for valid input and unrelated exceptions.

Green: the real subprocess regression returns 1, writes no standard output, emits exactly the supported program name and invalid-UTF-8 diagnostic, and exposes no traceback. The complete focused chord and conversion suite passes 1,769 tests. The broad Python suite passes 1,874 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and the network-denied CHECK-002 gate pass.

Delivery: Merged as `e80b3b89241f527c357b3a9b1df16e9b8f74c409` after workflows [32144843595] and [32144864133] passed at exact reviewed head `c51de68f457557ccedd6aeee58d8a6589527eba0`.

## I-24 — Invalid converter source JSON

Red: a validly encoded Jazz Harmony Treebank source containing malformed JSON made the supported unified converter front door expose a 33-line Python `JSONDecodeError` traceback instead of a command-line diagnostic.

Cause: the unified dispatcher contained invalid byte encoding after I-23 but still allowed the standard JSON parser's syntax exception to escape across the command-line boundary.

Correction: contain only `JSONDecodeError` at the unified dispatch boundary, emit one deterministic format-qualified diagnostic, return 1, and preserve schema errors, unrelated exceptions, valid conversion behavior, and canonical naming.

Green: the real subprocess regression returns 1, writes no standard output, emits exactly the supported program name and invalid-JSON diagnostic, and exposes no traceback; the adjacent invalid-UTF-8 regression also remains green. The complete focused chord and conversion suite passes 1,770 tests. The broad Python suite passes 1,875 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and the network-denied CHECK-002 gate pass.

Delivery: Merged as `31abb2eb62676116442608090af83b07c8232089` after workflows [32146362131] and [32146377068] passed at exact reviewed head `c43a71363fd660cf900bdac31a296b7987166327`.

## Six-round continuation verification checkpoint

The I-19 through I-24 continuation was re-verified from a fresh clean worktree based exactly on merged main commit `31abb2eb62676116442608090af83b07c8232089`.

The complete focused chord-normalizer and TiMS-to-JiMS command-line interface suite passed 1,770 tests. The broad Python suite passed 1,875 tests and retained exactly two unrelated pre-existing failures: real-time-export fixtures and prose claim 22 Cargo workspace members while the current workspace contains 24.

A final full Distant Listening Corpus conversion through the supported unified route produced 242,867 records, 240,030 `Named` results, and canonical-name digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`. Chord-token hash `691cdc9573cf90b6b3b86a90d0034b8f7adc1b7815196a5b60116dd256cfb3ad`, work hash `ac7da813b5bddca8b7aac66ee5196b314375b13710ebeec4c4a0e820ab773799`, region hash `b0a97498e18ef845ea438e572c24ef4d004c6c581d726b9b1bb8c9184c50000f`, and summary hash `41231fc8c5c17186d3d9ca0d5d66735365582c1c3287c91b2ce87e309b3c6659` remained exact.

Across the six increments, no musical name, canonical record, schema, result taxonomy, route precedence, evidence marker, adjudication, source corpus, or live authority file changed. Approved behavior changes are confined to truthful offline-gate operation, destructive source/output alias refusal, closed report-consumer containment, and deterministic converter input encoding and JSON-syntax diagnostics.

Architecture rules, dependency boundaries, research aggregates, bytecode compilation, whitespace validation, and the final network-denied CHECK-002 split-readiness gate passed. The two 22-versus-24 real-time-export failures, the pre-existing 31-name live-authority divergence, the unavailable historical 796-token parity population, and existing Cargo dependency and REUSE deprecation warnings remain outside this run.

Final manual acceptance remains pending.

## I-11 — Midstream operating-system write failures

Red: failure-injected output streams raised operating-system error 28, the standard no-space-left-on-device condition, during the first record write, during the final buffered flush, and while writing the summary to the diagnostic stream. The first two exceptions escaped `main`; the third was caught once and then escaped again while the handler tried to write its own diagnostic onto the failed diagnostic stream.

Cause: the stream boundary handled output-open failures and the `BrokenPipeError` closed-consumer case, but no other operating-system exception raised during iteration, writing, summary emission, or owned-stream cleanup. The original narrow correction protected only the write loop; the flush probe proved that the protection must span the complete stream lifetime.

Correction: protect stream acquisition through owned-stream cleanup and final summary emission as one lifetime, retain the silent exit-1 behavior for a closed consumer, then convert any other operating-system stream failure into one program-named diagnostic and exit 1 when the diagnostic stream remains writable. If that stream is itself the failed resource, exit 1 without recursively exposing another exception. Naming, parsing, serialization, summaries, and successful-stream bytes are unchanged.

Green: all three causal failure-injection tests pass; 1,743 focused chord and conversion tests pass. The broad Python suite passes 1,845 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and the four campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and no-network CHECK-002 pass.

Delivery: Merged as `785873b334e43a3b81824316d928570218a964f0` after both exact-head checks passed. One push check initially hit the unrelated `jims-song-assembler` temporary-executable race with operating-system error 26; its targeted rerun and the duplicate pull-request check both passed at reviewed head `1b7677e73a716dce1a4f73e71b18e3356ff2aa2f`.

## I-12 — Unambiguous converter format selection

Red: `convert --format rock --format jht --help` returned success and silently selected the last format, while the undocumented abbreviation `convert --for rock --help` returned success and selected RockCorpus. Both forms could route a conversion to a corpus parser the user did not name exactly.

Cause: the format boundary used standard `argparse` last-value-wins storage and abbreviation, then delegated all remaining arguments to a selected parser. Selected help exits before a delegate diagnoses leftover unknown arguments, so merely disabling abbreviation would not have made the abbreviated help form fail.

Correction: disable parser abbreviation, reject more than one exact `--format` selector across spaced and equals forms, and reject strict long-option prefixes of `--format` at the unified boundary before delegation. One exact selector, its position-independent ordering, equals syntax, default DCML routing, and all delegate arguments remain unchanged.

Green: both causal subprocess tests and all sixteen unified CLI tests pass. The complete focused chord and conversion suite passes 1,745 tests. The broad Python suite passes 1,847 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh scratch unified conversion again produces 242,867 records, 240,030 `Named` results, digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and the four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and no-network CHECK-002 pass.

Delivery: Merged as `b6fe5b820a4af3e061125ab2b6cdecdc42e70883` after both exact-head checks passed at reviewed head `651133501c8ccfef68dcc559fc87ad11f094d51f`.

## I-13 — Invalid UTF-8 input containment

Red: a normalizer input file containing an invalid UTF-8 byte exited 1 with a Python `UnicodeDecodeError` traceback. The JSON Lines record-level error path could not run because the text stream failed before producing a line.

Cause: the command boundary contained operating-system stream errors and typed syntactically invalid decoded JSON, but did not contain decoding failures raised while the UTF-8 text wrapper iterated the input stream.

Correction: catch `UnicodeDecodeError` at the command boundary, emit one program-named invalid-UTF-8 diagnostic, and exit 1; if the diagnostic stream is unavailable, retain the established silent exit-1 fallback. Valid Unicode, partial final JSON lines, record typing, normalization, summaries, and output bytes are unchanged.

Green: the causal subprocess test and all twenty-one campaign baseline tests pass. The complete focused chord and conversion suite passes 1,746 tests. The broad Python suite passes 1,848 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh scratch unified conversion again produces 242,867 records, 240,030 `Named` results, the baseline canonical digest, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and no-network CHECK-002 pass.

Delivery: Merged as `515c1588cef0adea1ea6d517351edbb843c17a97` after both exact-head checks passed at reviewed head `f9e3c81e996c99e34dcc4bc08962bb2d223ab2c1`.

## I-14 — Closed-stream state containment

Red: a Python text output stream raising `ValueError` for a closed file escaped during the first record write, and a closed diagnostic stream escaped while the final summary was being printed. Both failures bypassed the operating-system exception containment added in I-11.

Cause: Python text streams report some unusable closed-state operations as `ValueError` rather than `OSError`; the command boundary distinguished broken pipes, decoding failures, and operating-system failures but allowed every `ValueError` to escape.

Correction: recognize only `ValueError` diagnostics that identify a closed file or stream, route those through the established deterministic stream-error exit, and re-raise every unrelated `ValueError`. This contains the stream state without converting latent programming defects into misleading input/output diagnostics.

Green: both causal closed-stream tests and the unrelated-`ValueError` negative control pass; all twenty-four campaign baseline tests pass. The complete focused chord and conversion suite passes 1,749 tests. The broad Python suite passes 1,851 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh scratch unified conversion again produces 242,867 records, 240,030 `Named` results, the baseline canonical digest, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and no-network CHECK-002 pass.

Delivery: Merged as `30c312bc37c6472eb4c61eafcf82677d60205182` after both exact-head checks passed at reviewed head `488065f7304817a522570fb7d0a91c233d4904af`. Before review, the branch was rebased over the unrelated progress-record pull request 236 and the aggregate and no-network gates were repeated.

## Four-round continuation verification checkpoint

The I-11 through I-14 continuation was re-verified from a fresh clean worktree based exactly on merged main commit `30c312bc37c6472eb4c61eafcf82677d60205182`.

The complete focused chord-normalizer and TiMS-to-JiMS CLI suite passed 1,749 tests. The broad Python suite passed 1,851 tests and retained exactly two unrelated pre-existing failures: real-time-export fixtures and prose claim 22 Cargo workspace members while the current workspace contains 24.

A final full Distant Listening Corpus conversion through the supported unified route produced 242,867 records, 240,030 `Named` results, and canonical-name digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`. Chord-token hash `691cdc9573cf90b6b3b86a90d0034b8f7adc1b7815196a5b60116dd256cfb3ad`, work hash `ac7da813b5bddca8b7aac66ee5196b314375b13710ebeec4c4a0e820ab773799`, region hash `b0a97498e18ef845ea438e572c24ef4d004c6c581d726b9b1bb8c9184c50000f`, and summary hash `41231fc8c5c17186d3d9ca0d5d66735365582c1c3287c91b2ce87e309b3c6659` remained exact.

Across the four increments, no musical name, canonical record, schema, result taxonomy, route precedence, evidence marker, adjudication, source corpus, or live authority file changed. The approved changes are confined to deterministic command-line selection and stream-failure handling, with regression tests and delivery evidence.

Architecture rules, dependency boundaries, research aggregates, bytecode compilation, whitespace validation, and the final no-network CHECK-002 split-readiness gate passed. Final manual acceptance remains pending.

## I-15 — Strict JSON numeric constants

Red: JSON Lines containing Python-supported but JSON-forbidden `NaN`, `Infinity`, or `-Infinity` constants entered the normalizer. Infinity then reached integer folding and crashed the command with an `OverflowError` traceback instead of producing a typed record result or continuing to a following valid record.

Cause: Python's standard JSON decoder accepts these three JavaScript numeric constants by default, while the command contract promises JSON Lines and the output path otherwise assumes JSON-compatible values.

Correction: configure the decoder's constant hook to reject all three spellings with a narrow internal parse exception, route that exception through the existing line-numbered `Unparseable` record path, and continue processing. Standard JSON numbers, valid records, naming, summaries, and output serialization are unchanged.

Green: the causal four-record subprocess test proves all three invalid constants become deterministic `Unparseable` results and the following valid chord is still `Named`. The complete focused chord and conversion suite passes 1,750 tests. The broad Python suite passes 1,852 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and no-network CHECK-002 pass.

Delivery: Merged as `72cd5873dbf6a24c8eb5ff35e681c15270ba8465` after both exact-head checks passed at reviewed head `b11dcf5c5d03e0501aa53863f4f9ed94525cb92c`.

## I-16 — Duplicate JSON object keys

Red: a record with two `mode` keys silently discarded the first value and normalized according to the second, while a nested metadata object with two `source` keys silently retained only the second provenance value. Both ambiguous records returned success without a diagnostic.

Cause: Python's standard JSON decoder resolves repeated object keys with last-value-wins dictionary assignment by default, losing information before record validation or pass-through metadata preservation can inspect it.

Correction: install an object-pairs hook that builds each object while rejecting its first repeated key, at any nesting depth, with a narrow parse exception. Route that exception through the line-numbered `Unparseable` record path and continue processing. Unique-key objects, I-15's strict numeric constants, valid records, and output bytes are unchanged.

Green: the causal three-record subprocess test proves top-level and nested duplicates become deterministic `Unparseable` results and the following valid chord is still `Named`; the I-15 strict-constant control also passes. The complete focused chord and conversion suite passes 1,751 tests. The broad Python suite passes 1,853 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and no-network CHECK-002 pass.

Delivery: Merged as `57583298a80c4a42c604b19aa33f37d0cfab7446` after both exact-head checks passed at reviewed head `7fcf3257b18e945d7ed29157e75bba960fc8bd98`.

## I-17 — Incompatible stdout encoding

Red: valid UTF-8 JSON Lines containing preserved `♭` metadata, read from a file and written to a stdout explicitly configured as ASCII, exited 1 with a `UnicodeEncodeError` traceback. The input was valid and the UTF-8 file-output route was unaffected, but the standard-stream boundary exposed an implementation exception.

Cause: `UnicodeEncodeError` is a `ValueError`, and the I-14 handler intentionally re-raised every `ValueError` not identifying a closed stream. The command had a dedicated input-decoding diagnostic but no symmetric output-encoding containment.

Correction: catch `UnicodeEncodeError` before the general `ValueError` branch, emit one program-named output-encoding diagnostic, and exit 1. If the diagnostic stream cannot encode the diagnostic, preserve the established silent exit-1 fallback. Valid Unicode output bytes, file encoding, naming, and summaries are unchanged.

Green: the causal subprocess test passes under an ASCII `PYTHONIOENCODING`, and the invalid-input-encoding control remains green. The complete focused chord and conversion suite passes 1,752 tests. The broad Python suite passes 1,854 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and no-network CHECK-002 pass.

Delivery: Merged as `5632f06c8973f974d66926df5405e5d579d48186` after both exact-head checks passed at reviewed head `5dff8ba0573d3548b6df64fe7e0f63d4ea8106b7`.

## I-18 — Summary/authority output separation

Red: each of the DCML, RockCorpus, Jazz Harmony Treebank, and HookTheory converter front doors accepted `--summary-output` equal to the authority's `data/chord-tokens.json`. After a successful conversion, the summary writer replaced the canonical partition with the small summary object and returned success.

Cause: the converter implementations atomically wrote both artifacts but never compared the independently supplied summary path with the three authority partition destinations. Atomic replacement therefore made the destructive alias reliable rather than preventing it.

Correction: add one shared path-alias check for `works.json`, `regions.json`, and `chord-tokens.json`, covering exact paths and existing filesystem aliases, and invoke it from all four converter parsers before conversion or writing begins. Separate source, authority, and summary paths and all conversion bytes remain unchanged.

Green: all four causal converter tests preserve the pre-existing partition sentinel, exit 2, emit the same deterministic refusal, and produce no report output. The complete focused chord and conversion suite passes 1,756 tests. The broad Python suite passes 1,858 tests with only the same two unrelated real-time-export 22-versus-24 failures. A fresh full unified conversion again produces 242,867 records, 240,030 `Named` results, canonical digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`, and all four exact campaign-baseline artifact hashes. Bytecode compilation, whitespace validation, architecture rules, dependency boundaries, research aggregates, and no-network CHECK-002 pass.

Delivery: Merged as `00fa23241138a2f40ef92357db3c9f063e4c42be` after both exact-head checks passed at reviewed head `2f56234db53f7833d371cc7d692835688d0b03e5`.

## Second four-round continuation verification checkpoint

The I-15 through I-18 continuation was re-verified from a fresh clean worktree based exactly on merged main commit `00fa23241138a2f40ef92357db3c9f063e4c42be`.

The complete focused chord-normalizer and TiMS-to-JiMS CLI suite passed 1,756 tests. The broad Python suite passed 1,858 tests and retained exactly two unrelated pre-existing failures: real-time-export fixtures and prose claim 22 Cargo workspace members while the current workspace contains 24.

A final full Distant Listening Corpus conversion through the supported unified route produced 242,867 records, 240,030 `Named` results, and canonical-name digest `35504d5cfe11741a4fad252453f28d3f4edfeff04eda74a9abb3c80d73c85860`. Chord-token hash `691cdc9573cf90b6b3b86a90d0034b8f7adc1b7815196a5b60116dd256cfb3ad`, work hash `ac7da813b5bddca8b7aac66ee5196b314375b13710ebeec4c4a0e820ab773799`, region hash `b0a97498e18ef845ea438e572c24ef4d004c6c581d726b9b1bb8c9184c50000f`, and summary hash `41231fc8c5c17186d3d9ca0d5d66735365582c1c3287c91b2ce87e309b3c6659` remained exact.

Across the four increments, no musical name, canonical record, schema, result taxonomy, route precedence, evidence marker, adjudication, source corpus, or live authority file changed. Approved behavior changes are confined to strict and unambiguous JSON input, deterministic output-encoding failure handling, and destructive converter-output alias refusal.

Architecture rules, dependency boundaries, research aggregates, bytecode compilation, whitespace validation, and the final offline CHECK-002 split-readiness gate passed. One unrelated gate-script defect was newly observed but not mixed into this CLI run: setting `MELO_CARGO_DENY_NETWORK=1` removes the Cargo Deny `--offline` argument, whereas the default invocation correctly adds it. The two 22-versus-24 real-time-export failures, the pre-existing 31-name live-authority divergence, the unavailable historical 796-token parity population, and existing Cargo dependency and REUSE deprecation warnings also remain outside this run.

Final manual acceptance remains pending.
