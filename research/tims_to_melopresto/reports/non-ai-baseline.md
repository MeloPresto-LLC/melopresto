<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Deterministic TiMS-to-JiMS Mode Baseline

## Result

The first implemented non-artificial-intelligence baseline is `music21` 10.5.0 on the 335 When-in-Rome works that contain both a published `analysis.txt` and a same-directory `score.mxl`. Selection and evaluation are by complete work.

The global Krumhansl-Schmuckler estimate produced a result for 267 of 335 works (79.70% coverage). Among those results, exact tonic-plus-mode accuracy was 88.76%, tonic accuracy was 92.51%, and JiMS Do-mode/La-mode accuracy was 93.26%. Sixty-eight works raised `HarmonyException` and are abstentions. Counting those abstentions as failures, global end-to-end exact accuracy is 70.75%.

The default four-measure floating-key analysis produced predictions at 14,323 of 27,895 published measure starts (51.35% coverage). Among evaluated measure starts, exact tonic-plus-mode accuracy was 60.01%, tonic accuracy was 64.99%, and mode accuracy was 82.13%. Counting missing predictions as failures, local end-to-end exact accuracy is 30.81%.

These figures deliberately retain TiMS tonic spelling only as an evaluation artifact. The transcription target is a JiMS mode trajectory plus a Reference Pitch-at-Re0 trajectory; a JiMS song has no TiMS-style key. The baseline therefore scores the legacy tonic component and the derived JiMS Do/La mode component separately as well as jointly.

## Ground truth and limitations

The published When-in-Rome analysis is primary truth. A TiMS major declaration maps to Do-mode and a TiMS minor declaration maps to La-mode. Explicit source changes inside a measure take effect at the following evaluated measure start; the current baseline does not attempt a beat-level comparison.

The score import and key analysis are deterministic, but they are not a complete TiMS-to-JiMS transcription system. The baseline does not infer JiMS lattice-note assignments, chord membership, analytical root, bass, shape root, or Reference Pitch events. Its local method also has a fixed smoothing assumption: `music21` documents the floating-key analyzer as an approximation operating over a default four-measure window.

The aggregate summary is committed. Per-work identifiers and predictions remain in the restricted derived-data partition. The external detail artifact is recorded by its SHA-256 digest in the progress evidence rather than copied into Git.

## FOSS baseline inventory

- [`music21`](https://pypi.org/project/music21/) supplies the implemented symbolic [global and floating-key](https://music21.org/music21docs/moduleReference/moduleAnalysisFloatingKey.html) baselines and a deterministic [chord-to-Roman-numeral](https://music21.org/music21docs/moduleReference/moduleRoman.html) operation. Its documentation warns that the latter lacks broader musical context, so it is a downstream comparator rather than a substitute for segmentation and frame inference.
- [`partitura`](https://partitura.readthedocs.io/en/stable/modules/partitura.musicanalysis.html) exposes a symbolic `estimate_key` operation with the Krumhansl-Schmuckler method and is the next independent implementation candidate.
- Essentia's [`KeyExtractor`](https://essentia.upf.edu/reference/std_KeyExtractor.html) provides an audio-domain key/mode baseline. It is relevant only when a synchronized performance recording is available and should not be mixed with score-only results.

The baseline dependency is pinned separately from JiMS runtime dependencies in `research/tims_to_jims/baseline-requirements.txt`.

## Reproduction

Install the pinned baseline requirements into the project virtual environment, then run `tools.tims_to_jims.music21_baseline` with the local When-in-Rome corpus root, a committed aggregate-summary destination, and a restricted detail destination. The evaluator discovers only same-directory `analysis.txt`/`score.mxl` pairs and uses the fixed seed 20260802 for deterministic work order.
