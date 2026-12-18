<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Tonicization Field and Score-Spelling Analysis

## Bottom line

The 179 chords previously treated as one deferred note-field population are three different populations. Sixty-eight contain remote lattice spellings confirmed by the digital score, 50 use a nearer enharmonic spelling in the score than in the published analytical expansion, and 61 contain an expanded remote tone that does not sound during the annotated harmony span. The old conclusion that all 179 were established note-field boundary cases is withdrawn.

The diagnosis itself did not change coverage, but the subsequent complete score-spelling assignment and augmented-triad recognition do. JiMS now exactly names 239,165 of 240,030 analyzable chords, or 99.64%, and all chords in 1,059 of 1,283 works, or 82.54%.

## The 68 score-confirmed remote spellings

Sixty-five tokens sound only the remote spelling and three sound both the remote spelling and its twelve-fifths enharmonic counterpart. These 68 tokens occur in 58 applied tonal events. Re-centering on each event's published applied target makes every one of the 68 candidate chords exactly representable. More importantly, the 58 complete source-exact event spans contain 108 chords, and every one of those 108 chords becomes exactly representable under the same event-wide target frame. This is not an isolated-chord repair.

The event-type evidence is not yet equally decisive. A fresh run of the pinned `music21` Krumhansl–Schmuckler tonal-profile estimator, an independent key-estimation algorithm, confirms return to the parent for seven events. The other 51 events remain unresolved under the frozen convergence rule: all 58 have source-exact chord-row starts but only a range for the musical onset, and all 58 have range-only ends. None satisfies the stringent evidence rule for an unnotated modulation. Therefore seven tokens remain explicitly deferred note-field cases inside independently confirmed tonicizations, while 61 tokens require complete tonal-event boundary review before JiMS can decide whether the passage is a tonicization or an unnotated modulation.

The decisive structural fact is nevertheless clear: target re-centering repairs all 108 chords across all 58 complete event spans. The remote spellings are therefore evidence about an unresolved tonal event, not evidence that chromatic music somehow exceeds a chromatic scale.

## The 50 nearer enharmonic score spellings

For all 50 tokens, the note table contains the nearer enharmonic spelling and not the remote analytical spelling. All 50 nearer spellings are also present in the corresponding raw MuseScore XML measure. The mismatch therefore does not originate in JiMS note-table extraction and is not a natural-versus-sharp recognition error.

The remote position is reproducibly generated from the published harmony table, while the score itself uses the nearer spelling. These are published-analysis-versus-score enharmonic disagreements. The exact sounding-surface test follows the score only when every published member has one matching score spelling and the bass is verified, while retaining the functional analytical spelling as a superseded alternative. Twenty of these 50 tokens now receive exact JiMS names; 30 reach a different downstream blocker.

## The 61 absent expanded tones

Fifty-two of the 61 absent tones occur within one quarterbeat immediately before or after the annotated harmony span. Thirty-nine touch the boundary exactly; ten are one half-quarterbeat away, two are one quarter-quarterbeat away, and one is one quarterbeat away. Twenty-two occur only after, nine only before, and 21 on both sides. These are harmony-to-score span-alignment candidates rather than note-field cases.

Of the remaining nine, three omit the analytical root, four omit one otherwise isolated chord member while the other expected members sound, and two have a broader analytical-skeleton-versus-surface mismatch. These belong to the already established distinction between an analytical harmonic skeleton and the exact sounding sonority, not to the Out-of-Bounds question.

## Whole-event context

The original 143 exact source spans contain 283 chords: 104 named in-field chords and 179 refusals. Their inferred boundary ranges contain 410 unique chords, including 127 outside the exact spans; 117 of those boundary-only chords are already named, three lack a function mapping, and seven remain scale-or-unnotated-tonal-event reviews. Range membership remains a candidate boundary, not an established event assignment.

## Consequence

The work audit now records seven `deferred_note_field_boundary` tokens, 61 `tonal_event_boundary_review` tokens, 30 residual `published_analysis_score_enharmonic_disagreement` tokens, 52 `harmony_score_alignment_review` tokens, and nine `analytical_skeleton_surface_review` tokens. This preserves the distinct evidentiary problems instead of forcing all 179 into the project's deferred Out-of-Bounds design question. The corpus-wide version of the complete score-spelling rule repairs 46 field crossings and assigns 29 new names in total.

## Reproduction

The executable audit is `tools/tims_to_jims/tonicization_field_analysis.py`; its narrow oracle is `tools/tests/test_tims_to_jims_tonicization_field_analysis.py`. The public aggregate is `tonicization-field-summary.json`, while source-located token evidence remains in the restricted local derived partition at `./local-corpora/_derived/tonicization-field-analysis.json`. The independent tonal-profile rerun uses pinned `music21` 10.5.0 under the existing Python 3.13 research environment because the project Python 3.9 environment cannot install that pinned release.
