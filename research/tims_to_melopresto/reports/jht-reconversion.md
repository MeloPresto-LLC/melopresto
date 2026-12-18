<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Jazz Harmony Treebank Reconversion

## Registration

This registration was committed before any scratch or authoritative conversion. The task reconverts only the 4,187 restricted `jazz-harmony-treebank` chord rows through the native Jazz front end and shared Naming Pipeline; it changes no naming doctrine and preserves every non-Jazz authority component byte-for-byte.

### Prerequisites and baseline

The accepted prerequisite chain is present on base commit `bbb356716c40200c77c64a68855f4f44819eed2a`. Naming Pipeline merged to `main` at `bda50799799894f0a91803f8368a7b861241f2de` on 2026-08-12T13:02:08Z; V35 repair merged at `4a0a5dcb2bea05ca2f1654210ccfbd783bc72a05` on 2026-08-13T02:15:17Z; extended-field serialization merged at `7a1b94f9dec4296fbbf5898406cca8657ac28cc9` on 2026-08-13T03:11:42Z; TORUS (toroidal harmonic-orbit) validator merged at `78df547943c97d9c305a8bba662d3c5330520837` on 2026-08-13T03:43:47Z; and RockCorpus reconversion merged at `bbb356716c40200c77c64a68855f4f44819eed2a` on 2026-08-13T04:02:01Z. Each pull request targeted `main`, had both required GitHub checks successful on its accepted head, and is an ancestor of this branch; no competing reconversion pull request was open.

The source snapshot is `./local-corpora/JazzHarmonyTreebank/treebank.json`, SHA-256 `06b8998d811f3fb924edb5332754bff606506755c2db325a5341cceb2e4d5a86`. Its published hierarchical subset contains exactly 150 works, 155 analyses, and 4,187 complete-constituent-tree leaves.

Both incremental and final pre-run validators exit 1 with exactly 4,187 errors. Set comparison proves all and only the 4,187 Jazz rows lack `application_base_ngen`; no non-Jazz row and no other validation category fails.

Live restricted rows establish the authoritative pre-conversion coverage: 4,086 Named, 47 InsufficientInterpretation, and 54 Unparseable. Shape status is 1,620 inferred applied dominant, 2,449 inferred from absolute symbol and tonic, 86 contested, and 32 symmetric without shape root. Refusals classify as 47 shape-root ambiguities and 54 note-field failures. The committed machine summary's 4,113/20/54 and prose's 4,067 Named / 118 contested / 2 unparseable are historical snapshots; neither is adopted as ground truth because both differ from the live rows this run replaces.

The manifest records normalizer commit `94313e9a1ced11d2c2e29bad135bb276e155be01`, while the latest commit touching `tools/chord_normalizer` is `6e7468ad37dee06a1ef2fcfec0de6123e3d60d1d`. This is recorded as pre-existing provenance drift only; the manifest is immutable in this task.

The accepted Rock helper supplies the corpus-neutral canonical partition and canonical-name digest procedures, but its work-level sample is Rock-specific. Jazz therefore uses the preregistered token-grain fallback sample below. The existing format-neutrality structural test already reaches both Jazz modules, so no extension is required.

### Registered measurements and stop conditions

Coverage movement is the complete old→new `normalizer_result` transition matrix joined by identical `token_id` sets, alongside complete shape-status and refusal-class counts. The run has no coverage-improvement threshold and may not weaken a refusal to improve coverage.

Rule firing records every attempted shared-pipeline route, exactly one final route for each Named row, every Jazz function-status class, result class, mode, shape status, and explicit refusal. Applied-dominant inference and any extended-field or documented-unknown mixture route are reported separately. A Named row without a recognized final route is a hard failure.

Cross-tree determinism compares canonical names only where two alternative trees for one work have byte-identical complete serialized naming inputs plus immediate-neighbour contexts; tolerance is zero violations. The live baseline has 96 comparable contexts and zero violations. Cross-run determinism requires byte-identical Jazz works, regions, chord rows, summary, digest, route counts, and frozen sample identifiers across two independent scratch copies and the authoritative run.

The partition name digest reuses `canonical_name_digest`: sort each Jazz row's `(source_location, canonical_jims_name)`, tab-delimit, newline-terminate, and hash with SHA-256. The full partition and containment digests serialize stable-ID-sorted rows as compact canonical JSON with sorted keys before SHA-256.

The deterministic representative sample ranks each row by SHA-256 over UTF-8 `jht-reconversion-v1`, a NUL separator, and `token_id`. It takes the lowest-ranked row for every observed mode, result kind, shape-status class, suffix family, and refusal-detail class, deduplicates, then round-robin-fills `(mode, result kind)` strata to at least 24 rows. The frozen selection contains 24 rows and has identifier-list SHA-256 `c3aee96e8108a480ea51d59e52e18c7defc699b239c218e4f375eefac56e54cc`; identifiers and sample content remain only in the restricted external artifact.

Containment baselines are: Distant Listening Corpus canonical-name digest `76066a814405af0782407caf7f1a92b5dc2256ff3f9b6811443c737b0abb7d0c`; Rock chord-partition digest `d5c75ab0f321446b69546a55e687ee0d7c2d892d04ec8649bb7d291d73d35aa2`; non-Jazz works digest `2d4c9739cec223983167f5fc0fa38d369990c2b9f20704505530357c9e328642`; non-Jazz regions digest `d77c79d2a7df9bc0d2e29535037334e1901147f8f44b36934b432e437b6fd4cd`; non-Jazz chord digest `1a88fb687818f8bc8761d8205cd79e354294399196d90369c9d9122b407002c5`; manifest SHA-256 `df960987214a5b7c4da733d25b5907820247e8c337ae31cbee5819863185f350`; sources SHA-256 `cde07dd83ae301d93ad24df3e4ee11586d016aa22a45d6da3147fc9f41f110e0`; note-events SHA-256 `947c9db9fe0740c10a3660dcd92de9be1714468734c50c77c668e76a0e7114c6`; and trails SHA-256 `1274e5a1034bf6a4ec6d39d9611d1cf0c3b42d7ca6d3e7e448ec6066a7e65775`.

Execution stops before authoritative mutation if the source population differs from 150/155/4,187, token identifiers move, either scratch run retains any validator error, scratch outputs differ, cross-tree determinism has any violation, an unregistered route appears, or containment changes. After mutation, any non-Jazz change, scratch/real mismatch, failing check, restricted-data leak, or nonzero whole-authority validator requires restoration from the verified backup and stops delivery.

The registered final target is zero incremental and zero final errors across the whole canonical authority. Android and automated-sensory evidence are not applicable to this symbolic data reconversion.

## Results

Both independent scratch runs and the authoritative run are byte-identical. Each emitted exactly 150 works, 155 analyses, 155 regions, and 4,187 chord rows; all Jazz rows now carry `application_base_ngen`, including explicit nulls for refused inputs. The Jazz canonical-name digest is `e7a64015082f20f80fcf95487e161b30609c9aa301d48a4619d5c1d863892c89`, and the full Jazz chord-partition digest is `f746c29f4f68cda3835265f622ef96bab012cd9657519716a252f6ae0df57ee7`.

Coverage moved from 4,086 Named / 47 InsufficientInterpretation / 54 Unparseable to 4,117 Named / 16 InsufficientInterpretation / 54 Unparseable. The complete transition matrix is 4,086 Named→Named, 31 InsufficientInterpretation→Named, 16 InsufficientInterpretation→InsufficientInterpretation, and 54 Unparseable→Unparseable. Seventy-one canonical-name values changed: the 31 newly Named rows plus 40 already-Named rows reconverted through the accepted pipeline. No Unparseable refusal was weakened or hidden, and no naming doctrine changed.

Shape status moved as follows: 1,620 inferred applied dominant remained unchanged; 2,449 absolute-symbol inferences remained unchanged; 70 contested rows and 32 formerly symmetric-no-shape-root rows became inferred from absolute symbol and tonic; and 16 contested rows remained contested. Final refusal classes are 16 shape-root ambiguities and 54 note-field failures.

The shared route recorded 4,187 `as_written` attempts and 70 attempts each for the extended-field and documented-unknown fallbacks. All 4,117 Named rows resolved through the recognized `as_written` final route. Final function-status counts are 1,620 inferred applied dominant, 2,551 inferred from absolute symbol and tonic, and 16 contested. Modes remain 3,141 Do-mode and 1,046 La-mode; linear status remains 26 suspensions and 4,161 unknown.

Cross-tree determinism found 96 recurring byte-identical complete-input neighbourhood contexts and zero violations. The frozen 24-row restricted owner sample is `./Temp/jht-reconversion.pXS6jg/measurements/owner-sample-real.json`, SHA-256 `ba8b9438424eaadbd88d6ae5cf0b4544917dd9012c5cf1e277b225c44f468ae4`; its identifier-list hash remains `c3aee96e8108a480ea51d59e52e18c7defc699b239c218e4f375eefac56e54cc` across both scratch runs and the authoritative run.

Both incremental and final whole-authority validators now pass with exactly zero errors. Distant Listening Corpus name digest, Rock partition digest, every non-Jazz mixed-file digest, and the raw hashes and mtimes of `manifest.json`, `sources.json`, `note-events.json`, and `trails.json` match their baselines. No internal naming-field marker or forged adapter field entered canonical rows, no restricted artifact is tracked by Git, and the authoritative summary matches both scratch summaries byte-for-byte.
