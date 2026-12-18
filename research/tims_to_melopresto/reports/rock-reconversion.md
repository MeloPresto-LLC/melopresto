<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# RockCorpus Reconversion

## Registration

The original reconversion registration was committed before its scratch and authoritative conversion. This complete-naming tranche was separately registered on base commit `ce3e15c0ed81d8cb83d311d2f0d7e240981b5ce9` before research or parser changes. It reconverts only the 37,403 restricted `rock-corpus` chord rows through the native Rock front end and shared Naming Pipeline, adopts JiMS's authoritative 35-note-class naming field, and preserves every non-Rock authority component byte-for-byte.

### Prerequisites and baseline

The accepted prerequisite chain includes Naming Pipeline, V35 repair, extended-field serialization, TORUS (toroidal harmonic-orbit) validator, and the original Rock reconversion. The complete-naming research authority merged independently before this implementation was promoted.

The source snapshot is `./local-corpora/RockCorpus`: raw archive SHA-256 `ad715fbd132380a3f6ecc686a87008d5e6d6ae8d05cf23ea09094229eabe3bab`, timed archive SHA-256 `796582dcb5e2a945cb1dcf5307dc193ccb5a2e574866a4c7d6958888fa2dd30a`, and expanded archive SHA-256 `7054ae6599280732bfba2ce2d531b93ca06274004380c2549756e468a8793fee`. Inventory is 200 works, 400 expanded analyses, 400 timed analyses, 37,403 expanded tokens, and 36,570 timed change events. All 400 timed label streams are ordered subsequences of their expanded counterparts with zero alignment failures; 298 are exact sequences and 102 contain intentional timed omissions.

The complete-naming baseline validates successfully and contains 36,844 Named, 130 InsufficientInterpretation, and 429 Unparseable Rock rows. The 559 residuals cover 28 source labels, 51 works, and 66 analyses; the complete census and source digests are frozen in `data/rock-residual-semantics.json`.

### Registered measurements and stop conditions

Coverage movement is the complete old→new `normalizer_result` transition matrix joined by identical `token_id` sets. The run has no coverage-improvement threshold and may not weaken a refusal to improve coverage.

Rule firing records every attempted shared-pipeline route, exactly one final route for each Named row, every Rock function-status class, mode status, result class, and explicit refusal. A Named row without a recognized final route is a hard failure.

Cross-analyst determinism compares byte-identical canonical results only where the complete serialized naming input and immediate-neighbour context match across the two analysts for a work. Tolerance is zero violations. Per-song agreement maps each timed label stream monotonically into its expanded token stream, aligns both analysts on the union of timed boundaries, and records total overlap, each analyst's Named duration, both-Named duration, identical-name duration, agreement rate, and disagreement-span count for all 200 works.

The partition name digest uses the shared `canonical_name_digest`: sort each Rock row's `(source_location, canonical_jims_name)`, tab-delimit, newline-terminate, and hash with SHA-256. The full Rock-partition and containment digests serialize stable-ID-sorted rows as compact canonical JSON with sorted keys before SHA-256.

The deterministic owner sample uses seed `20260812`, the 200 sorted stable Rock work identifiers, and `random.Random(seed).sample(..., 24)`, then sorts the selection. The population digest is `8d71742efefe6a2290f8b38dc5d601df82843bb21dae8e622cd3f6199bb988be`; the selected-list digest is `0902ac81625c6e699123db91183b1639418d1551cffa68b0604b2a5fa22084a3`. Sample identifiers and content remain in the restricted external artifact only.

Containment baselines are: DCML (Distant Listening Corpus) canonical-name digest `76066a814405af0782407caf7f1a92b5dc2256ff3f9b6811443c737b0abb7d0c`; non-Rock works digest `7a1a65d9a6eb24d311f35eed118ab192c6ba28b78f593b37a197b3d03b71a8d4`; non-Rock regions digest `251c6fb9b55fdb65e133fb7d9fa8398dda319b0ae8e68855a745869d0ff01c32`; non-Rock chord digest `3808b998ee08151b11ade12d1d0c4f8e1f634b93cc6fe6ecd4dff6aebf65dd40`; manifest SHA-256 `df960987214a5b7c4da733d25b5907820247e8c337ae31cbee5819863185f350`; sources SHA-256 `cde07dd83ae301d93ad24df3e4ee11586d016aa22a45d6da3147fc9f41f110e0`; note-events SHA-256 `947c9db9fe0740c10a3660dcd92de9be1714468734c50c77c668e76a0e7114c6`; and trails SHA-256 `1274e5a1034bf6a4ec6d39d9611d1cf0c3b42d7ca6d3e7e448ec6066a7e65775`.

Execution stops before authoritative mutation if any source pair is missing, timed labels fail ordered alignment, the token population differs from 37,403, token identifiers move, scratch containment changes, determinism has any violation, an unregistered route appears, or the final authority does not validate. After mutation, any non-Rock change, scratch/real mismatch, failing check, or restricted-data leak requires restoration from the verified backup and stops delivery.

## Results

### Complete naming outcome

The contained scratch run emitted exactly 200 works, 400 analyses, 766 regions, and 37,403 chord tokens. Coverage moved from 36,844 Named / 130 InsufficientInterpretation / 429 Unparseable to exactly 37,403 Named / zero InsufficientInterpretation / zero Unparseable. The complete transition matrix is 36,844 Named→Named, 130 InsufficientInterpretation→Named, and 429 Unparseable→Named. All 200 works and all 400 analyses are completely named.

| Priority | Scientific category | Baseline residuals | Final Named | Folds |
| --- | --- | ---: | ---: | ---: |
| P0 | 35-class functional adoption | 12 | 12 | 0 |
| P1 | Corpus-defined `V11` family | 129 | 129 | 0 |
| P2 | Ninth and altered-fifth grammar | 211 | 211 | 0 |
| P3 | `II`, `II6`, and `vii` function closure | 130 | 130 | 0 |
| P4 | Analyst- and song-scoped dialect | 77 | 77 | 0 |

All 559 baseline residual locations have one old-to-new transition and one semantic class. The 12 P0 results are the registered 35-class names. The 119 `II`/`II6` results reuse the reviewed JiMS shape-So mapping. The 11 song-specific `vii` passages become zero-fold exact-surface `?@SiRi` names, preserving the established root-fifth surface without inventing a function. The 10 *Living for the City* `I#9` rows use exact location evidence for the documented dominant-seventh-plus-raised-ninth surface. Unknown or contradictory suffix combinations remain explicit parser refusals outside the adopted census.

### Evidence and mode assurance

The restricted adjudication authority contains 213 exact-location records: 170 adopted mode decisions, 21 adopted source surfaces, 11 adopted documented-nonfunctional decisions, and 11 recorded literature findings. Its SHA-256 digest is `b6f10ff87492bfa4f5d82dcbcd07b5e5ca67036e46fe3f2cdf4a588a59685ba4`. The converter rejects stale locations, malformed typed evidence, and duplicate adoptions at the same location and semantic grain.

The separate 170-row mode-assurance track adopts 162 Do-mode and 8 La-mode decisions before Rock interpretation. It upgrades the evidence status of 162 rows without changing their names and makes exactly eight reviewed corrections: four `Me:Do5`→`Do5`, two `So7`→`Mi:So7`, one `So:Re5`→`Mi:Re5`, and one `Te:So5`→`So5`. No nearest-tonic heuristic was broadened, and rejected mode alternatives remain serialized.

### Naming routes and reproducibility

The selected final routes are 37,366 `as_written`, 16 `extended_field`, 10 `adjudicated_source_surface`, and 11 `documented_unknown`. The Rock canonical-name digest is `22a004564ee78d7c16716893a6be635c0661296f438a159e4df05ca8694304f1`, and the full Rock-partition digest is `26cf8b7bfc1b0d0f3255ebce10a547c5b8fc7b1a0b59c5e579aaaf4330e4d6f5`.

Cross-analyst determinism found 1,709 recurring byte-identical full-input neighbourhood contexts and zero violations. The fully named timed comparison covers 21,353.50 beats for each analyst; byte-identical JiMS names occupy 17,144.87 beats, or `0.8029067834312875`. A deterministic 10,000-resample whole-work bootstrap gives a 95% interval from `0.7676941379551657` to `0.8369361642459014`. This agreement statistic is descriptive: the Corpus intentionally retains legitimate analyst disagreement.

The restricted 200-song comparison is `./Temp/rock-corrected-scratch.mdLFqP/measurements/per-song.json`, SHA-256 `9a0532acb769c446a4ccd0ec50be5f3a0e74c908d475fa4b85d5b632997f3e0a`. The restricted 24-work review packet is `./Temp/rock-corrected-scratch.mdLFqP/measurements/owner-sample.json`, SHA-256 `1747d640778a5e0809b97bbb4def3b57fb6745000141c6905bbbf8dd4308cc49`.

### Containment and uncertainty

The final validator passes on the full scratch authority. Token identifiers are unchanged, all 559 new names have zero folds, and the only changes among the 36,844 previously Named rows are the eight registered mode corrections. Non-Rock works, regions, and chord tokens compare byte-for-byte with their baseline rows. The manifest, sources, note-events, and trails files also remain byte-identical.

No epistemic gap remains that prevents truthful naming. Functional uncertainty remains explicitly represented in the 11 `?@SiRi` results, and analyst disagreement remains represented rather than normalized away. Review agreement is reported after the independent challenge wave; Krippendorff's alpha is not asserted where the review categories have no variation, because the coefficient is undefined for unanimous single-category ratings.
