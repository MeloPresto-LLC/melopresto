<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Corpus-Wide Tonal-Event Analysis

## Bottom line

Tonicization and modulation cannot be inferred chord by chord. The replacement analysis therefore covers every one of the Distant Listening Corpus's 243,066 harmony rows before inspecting the 340 boundary refusals. Every row now belongs to exactly one persistent tonal region, and every source-annotated applied passage is represented as a nested tonal event with its own target, source span, inferred boundary ranges, evidence, and tonal-nature status.

The analysis found 6,854 persistent regions across 1,284 pieces with no coverage, overlap, or parentage violations. After 1,284 initial states, the published analysis contains 5,570 persistent changes: 2,818 change the implied Re0 spelling coordinate while retaining mode, 1,178 change mode while retaining that coordinate, and 1,574 change both. These are symbolic JiMS timeline events derived from published persistent-region evidence, not TiMS keys promoted into JiMS.

The corpus establishes symbolic pitch spellings but contains no tuning or recorded frequency from which to recover a Reference Pitch in hertz. The field named `reference_pitch_re0_spelling_ngen` is therefore the generator-axis spelling coordinate implied for Re0, not a substitute definition of JiMS's Reference Pitch.

The corpus contains 25,002 applied target events. Independent chord-member evidence after the source span supports a return to the parent region for 17,020 events, or 68.07%, so these are classified as supported tonicizations. Another 164 events, or 0.66%, end where the following persistent region adopts the same target; these are modulation preparations, with the published modulation onset at the next row and any earlier onset unresolved. Of the remainder, 6,980 are source-notated tonicization candidates without independent return evidence, and 838 close with a cadence or phrase boundary but lack either return evidence or a published persistent target; those 838 remain explicitly ambiguous between tonicization and unnotated modulation.

## Complete event representation

Each persistent event records its first and last source row, tonal-center spelling, JiMS mode, implied Re0 spelling coordinate, timeline-change type, and source-explicit boundary status. Each applied event records its parent persistent event, target tonal state, exact source-annotation span, musical start and end boundary ranges, modulation-onset status, and evidence counts.

The source span and the musical boundary range are deliberately different fields. A slash annotation can prove that an applied relationship was asserted without proving exactly where the listener begins or stops hearing the temporary target. Adjacent rows expand a boundary range only when they are at least as compatible with the target scale as with the parent scale, and expansion stops at a phrase boundary, conflicting target, persistent-region boundary, or parent-favored row.

Every restricted Distant Listening chord record now carries its persistent tonal-event identifier, optional source-exact applied-event identifier, candidate applied-event identifiers for every inferred boundary range that includes the chord, and tonal-nature status. All 243,066 records have persistent context: 200,991 are directly in persistent regions, 26,395 are in return-supported tonicizations, 11,377 are in source-notated tonicization candidates, 4,013 are in tonicization-or-unnotated-modulation ambiguities, and 290 are in modulation preparations. Ordinary chords and problematic chords therefore use one event authority without pretending that range-only membership is exact.

## What happened to the 340 regression cases

The 340 field-boundary refusals were not used to segment or classify events. After the corpus-wide analysis, they were inspected as a regression subset. Of them, 179 occur in return-supported tonicizations, 65 in source-notated tonicization candidates, 13 in tonicization-or-unnotated-modulation ambiguities, and 83 outside any source-annotated applied event. None occurs in a source-confirmed modulation preparation.

This distribution rejects both token-local repairs. The converter must not force all 257 applied cases into the unchanged parent state merely because they carry slash targets, and it must not recenter them all as modulations merely because the target places many notes inside the button field. Their chord notation must follow the event interpretation shared by every chord in the passage. The 83 cases without an applied event require the same piece-level review for an omitted tonal event, a non-diatonic or symmetric scale, a source problem, or a genuine JiMS naming weakness.

## Contextual conversion result

The Distant Listening conversion was subsequently regenerated with analytical-root omission and reviewed functional mappings and now names 239,094 chords, reports 3,593 cases of insufficient interpretation, and refuses 379 unparseable records. The event analyzer still applies source-established persistent changes without silently choosing one state for the 838 ambiguous events or inventing boundaries for the 6,980 candidates; the coverage change comes from chord interpretation, including corrected augmented-sixth source-root handling, not new event inference.

The score-evidence enrichment requested here is now complete and reported in `tonal-event-evidence-analysis.md`. It resolves 970 events as tonicizations and finds 24 high-precision unnotated-modulation candidates, but no candidate has both a complete start and a complete end. Those 24 therefore retain their prior authoritative state while exposing the stronger evidence separately. Only after a candidate's boundaries are established should all chords within it receive the inferred state and the compression measurements change.

## Reproduction

The executable design and falsification oracle are recorded in `tonal-event-analysis-plan.md`. The deterministic analyzer is `tools/tims_to_jims/tonal_events.py`; the committed aggregate is `tonal-event-summary.json`; and the full source-located event authority remains in the restricted local partition at `./local-corpora/_derived/tonal-events.json`.
