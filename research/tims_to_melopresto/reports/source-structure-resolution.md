<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Source-Structure Resolution

## Result

The former `source_chord_structure_unavailable` class contained 203 rows, but it was not one JiMS chord-naming problem. The revised analysis resolves or excludes all 203 without inventing chord structures: three malformed Scarlatti annotations are reconstructed from score evidence and named, one J. C. Bach row is recognized as a phrase marker, and one structurally incomplete 199-row Frescobaldi analysis is excluded as an outlier.

The analyzable Distant Listening Corpus population is therefore 240,030 actual chords across 1,283 works. JiMS exactly names 239,127 chords, or 99.62%, leaving 903 exact surfaces for the next ordered research buckets.

## The 199-row outlier

Every row in `frescobaldi_fiori_musicali/harmonies/12.16_Toccata_cromaticha_per_l’elevatione_phrygian.harmonies.tsv` lacks generated chord membership, analytical root, and bass. A reviewed companion table supplies most of those fields, but using it would create a special recovery pathway for one globally incomplete analysis. By project decision, the entire analysis is an explicit structural-outlier exclusion. Its 199 rows count as neither JiMS successes nor JiMS failures.

The exclusion is exact-file-specific, appears in the conversion summary with its reason and row count, and removes the work before tonal-region, chord, harmonic-surface, and work-completeness statistics are calculated. This is a population boundary, not an Out-of-Bounds chord-notation decision and not a claim about Mi-mode or Phrygian music.

## The three Scarlatti chords

The source labels `ii%/vi` and `ii%6(9)/i` use malformed Diatonic Chord Markup Lab half-diminished syntax: the percent form normally requires seventh-chord figured bass, while `6` denotes a triadic inversion. The converter now applies a narrow fallback only to this malformed signature. It derives sounding membership from all score notes overlapping the annotated span, derives bass from the lowest note sounding at the span start, and derives the analytical root from the published numeral and applied target.

The K. 57 token receives `Ti3+7`. Both K. 96 tokens receive `Re:Ti3+7,9/Fa`. Each record states `score_span_observation` for membership and bass, `label_derived` for analytical root, medium confidence, the supporting notes table, and an explicit warning that the source syntax is invalid. No silent source correction occurs.

## The J. C. Bach marker

The remaining row contains only `\\`, a legacy phrase-end marker. It is now classified with phrase, cadence, and explicit no-harmony annotations rather than counted as an actual chord. This raises excluded non-chord annotations from 2,836 to 2,837.

## Reproduction

The bounded recovery and exclusion rules live in `tools/tims_to_jims/source_structure.py`. Conversion integrates them in `tools/tims_to_jims/convert_dcml.py`, and harmonic-surface analysis applies the same population boundary. The narrow oracle is `tools/tests/test_tims_to_jims_source_structure.py`; public aggregate results are in `dcml-conversion-summary.json`, `harmonic-surface-summary.json`, and `work-failure-audit-summary.json`.
