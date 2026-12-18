<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Corpus-Wide Tonal-Event Evidence Enrichment

## Bottom line

Aligned score evidence improves the tonal-event authority but does not justify any new JiMS state change yet. Of the 7,818 previously unresolved applied events, 970 now have convergent score, independent-estimator, and non-conflicting form-parallel evidence of return to the parent and are resolved as tonicizations. Another 24 have unusually strong evidence for an unnotated modulation, but their complete musical start and end remain unresolved, so they retain the authoritative status `tonicization_or_unnotated_modulation` and do not change the continuing Reference Pitch-coordinate or mode timeline. The remaining 6,824 events remain unresolved.

Score notes, measures, and MuseScore sources are aligned for 1,283 of the 1,284 analyzed pieces. The sole piece without those sources remains a valid abstention. Every one of the 25,002 applied events received locally available score, cadence, and repeated-form evidence; the independent estimator ran on every unresolved event plus the frozen source-established calibration sample. Every restricted chord record now distinguishes authoritative tonal nature, evidence-supported tonal nature, exact source-event membership, and inferred boundary-range membership.

## Evidence used

The score channel measures parent-versus-target support in all sounding notes, the lowest sounding onset as bass, and the highest sounding onset as melody. The cadence channel requires the published cadential chord's analyzed root and bass to arrive on a tonal center. The independent comparator is the pinned `music21` Krumhansl–Schmuckler tonal-profile estimator. The repeated-form channel matches exact transposition-invariant harmonic sequences across occurrences and acts only as corroboration or a veto against a modulation claim; it never decides an event by itself.

The repeated-form census found 10,731 events with only parent-established parallels, 438 with only target-established parallels, 8,073 with conflicting established parallels, and 5,760 without an established parallel. This large conflict count is itself useful: a surface-identical harmonic sequence does not carry one fixed tonicization-versus-modulation meaning, so following a pattern match without the surrounding score would be wrong.

## Conservative calibration

The frozen calibration sample contains 1,081 source-return tonicizations selected deterministically and all 164 source-established modulation preparations. The rule produced zero false modulation calls in the tonicization sample. It recognized target convergence in only 3 of the 164 known modulation preparations, showing that the rule strongly favors precision over coverage. The 24 new modulation-supported cases are therefore a review set with unusually convergent evidence, not a claim that the detector has found all omitted modulations.

## Boundary consequence

The 24 cases close cadentially on the target, continue with at least four quarterbeats of target-centered score evidence, and receive the same target from the independent estimator without contradictory form-parallel evidence. That establishes strong tonal-nature evidence, but not the exact earlier onset or later return. Applying their target state only to the source slash-marked chords would repeat the original token-local mistake; extending it through an arbitrary window would turn a measurement threshold into a musical boundary. The converter therefore records the supported nature across 24 events, 110 exact source-span chord tokens, and 174 chord tokens whose inferred ranges touch those events, while withholding a state change.

## Effect on the 340 field-crossing chords

None of the 340 field-crossing chords is among the newly resolved or modulation-supported cases. Their enriched distribution remains 179 source-return tonicizations, 65 source-notated candidates, 13 tonicization-or-unnotated-modulation ambiguities, and 83 chords without a source-annotated applied event. The evidence-enrichment phase therefore does not repair those refusals and provides no honest basis for changing their chord names.

## Compression result

The canonical conversion now names 239,094 of 243,066 Distant Listening Corpus records, with 3,593 cases of insufficient interpretation and 379 unparseable cases. No new state change has been inferred merely from this evidence enrichment; the coverage change comes from exact analytical-root-omission notation and reviewed functional mappings, including the corrected augmented-sixth source-root conversion. Regeneration gives a pooled primary result of 275,685 named tokens, 1,250 distinct JiMS identities, a 4.62-to-1 source-label-to-JiMS-identity ratio, and 90.54% coverage by the preregistered 29-pattern core.

## Remaining truth boundary

The strongest automated evidence has now separated three populations: 970 newly supported tonicizations, 24 modulation-supported events whose boundaries remain unresolved, and 6,824 events for which the evidence does not converge. The next honest action for the 24 is boundary adjudication from complete score context, ideally checked by a musician and recorded as explicit onset and return ranges or exact boundaries. The other 6,824 require additional evidence or must remain ambiguous; an algorithmic guess would weaken rather than repair JiMS's explicit tonal-event representation.

## Reproduction

The executable oracle is `tonal-event-evidence-plan.md`. The deterministic score extractor and adjudicator is `tools/tims_to_jims/tonal_event_evidence.py`. The committed aggregate is `tonal-event-evidence-summary.json`, while the complete source-located evidence remains in the restricted local partition at `./local-corpora/_derived/tonal-event-evidence.json`.
