<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Existing Harmonic-Analysis Tool Inventory

Observed 2 August 2026 from primary papers, official repositories, and official documentation. Accuracy figures below are not imported into JiMS conclusions unless JiMS reproduced them on a leakage-safe split.

## Runnable and deterministic tools

| Tool | Current evidence | Scope | JiMS disposition |
|---|---|---|---|
| [`music21` 10.5.0](https://pypi.org/project/music21/) | BSD-3-Clause; installed from the pinned research requirements | Symbolic global key, approximate local key, chord construction, Roman-numeral conversion | Implemented on all 335 complete When-in-Rome score/analysis pairs and as an independent event-window comparator for all unresolved Distant Listening tonal events with score data. Global end-to-end exact tonic-plus-mode accuracy is 70.75%; local measure-start end-to-end exact accuracy is 30.81%. The event-window run contributes one evidence channel but never changes state by itself. Full evidence is in `non-ai-baseline.md` and `tonal-event-evidence-analysis.md`. |
| [`partitura` 1.9.0](https://github.com/CPJKU/partitura) | Apache-2.0; released 25 May 2026 | Symbolic score loading, pitch spelling, single-key Krumhansl-Schmuckler estimate | Reproducible alternative to the global `music21` profile. Not separately run because it implements the same single-key method and would not address the local-transcription residual. |
| [Humdrum `key`](https://www.humdrum.org/tool/key/index.html) | Long-lived command-line toolkit; official documentation limits the command to common major/minor | Krumhansl-profile key estimate with correlation and confidence | Useful calibrated deterministic comparator when a corpus already has `**kern`. Not run here because converting MusicXML to Humdrum solely for this duplicate profile would add a format-conversion confound. |
| [Essentia `KeyExtractor`](https://essentia.upf.edu/reference/std_KeyExtractor.html) | Official Essentia algorithm documentation | Audio-domain key and mode | Relevant only for works with a synchronized performance recording. Excluded from the score-only experiment rather than mixing audio and symbolic evidence. |

## Published automatic Roman-numeral systems

| System | Version and availability | Outputs and dependencies | Reproducibility decision |
|---|---|---|---|
| [AugmentedNet](https://github.com/napulen/AugmentedNet) | MIT; accepted comparison version v1.9.1; repository head `46d3475651346fd9053db29bc2bfb7943a869b74`; pretrained HDF5 model and release datasets available | MusicXML to time-step key, degree, quality, inversion, root, and complete Roman-numeral predictions; TensorFlow-era environment | Not scored on the 335-work baseline set. Its training resources include When-in-Rome, so an all-work evaluation would leak training data. A valid run must reconstruct the published split or select a disjoint corpus before adapting its output to JiMS. |
| [ChordGNN](https://github.com/manoskary/ChordGNN) | MIT; archived repository head `2a38dee737a1cb07791c3f66d3c98dab68ced7dd`; official ISMIR 2023 implementation | MusicXML inference; note-graph model with onset-wise chord predictions; pretrained runs stored externally in Weights & Biases | Not scored. The repository is archived, weights are external, and a leakage-safe corpus/split mapping must be established before inference. The model is a strong candidate for onset segmentation and functional-label residuals after that gate. |
| [AnalysisGNN](https://arxiv.org/abs/2509.06654) | 2025 primary paper; no official public code or pretrained artifact located in this search | Unified symbolic analysis including non-chord-tone prediction | Inventory lead only. It directly targets a major residual—distinguishing chord members from non-chord tones—but is not presently a reproducible FOSS baseline. |

## What the inventory establishes

Existing FOSS already supplies credible global mode/tonic estimation and learned end-to-end Roman-numeral systems. The deterministic result shows that whole-work mode is often easy when a result is produced, while local trajectory coverage and exactness are much weaker. The learned systems target more of the upstream judgment problem, but their published training corpora overlap the present ground truth. That overlap is a validity constraint, not an installation inconvenience.

The smallest defensible learned-model experiment is therefore not “run a model on all When-in-Rome.” It is: freeze a complete-work, composer-aware split that is demonstrably absent from the selected model's training data; preserve its segment-level outputs; translate those outputs through the legacy adapter; and score every component plus abstention and complete-record accuracy. No new model training is justified until that comparison exists.
