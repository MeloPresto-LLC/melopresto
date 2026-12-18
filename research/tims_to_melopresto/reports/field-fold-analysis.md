<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# JiMS Note-Field Boundary Analysis

## Bottom line

The earlier description of five diminished-function chords as a native JiMS chord-naming weakness was wrong. Those five were only the refused half of ten exact diminished triads whose source spellings cross the current JiMS note field, the adopted vocabulary of 21 named lattice positions. Independent twelve-fifth folding changed the chord's lattice intervals in all ten cases; five corruptions happened to receive JiMS names and five were refused. The later corpus-wide tonal-event analysis also showed that this boundary must not be treated as proof that the field itself is too small: 179 rejected tokens occur in return-supported tonicizations, 65 in source-notated tonicization candidates, 13 in tonicization-or-unnotated-modulation ambiguities, and 83 outside any source-annotated applied event.

The subsequent score-spelling and whole-event audit proves that the 179 return-supported cases are not one note-field population. Sixty-eight use score-confirmed remote spellings, 50 use a nearer enharmonic score spelling than the analytical expansion, and 61 do not sound the expanded remote tone during the annotated span. Target re-centering makes all 108 chords in the 58 complete event spans containing the score-confirmed remote spellings exactly representable, but only seven events have independent evidence strong enough to confirm a short tonicization; the other 51 require tonal-event boundary review. See `tonicization-field-analysis.md`.

The complete source-wide census found 340 boundary-crossing tokens, meaning individual chord annotations, among 240,027 Distant Listening Corpus harmony tokens with published chord members, or 0.142%. In 292 tokens, or 0.122%, some members were folded and others were not, changing at least one interval on the generator axis, the JiMS lattice coordinate that counts successive fifths. The other 48 tokens span more than the 21-position field and have no common twelve-fifth shift that can place every source member inside it. Before the new guard, the legacy adapter, meaning the conversion layer for Traditional Western source notation, gave names to 187 of these 340 altered sets.

This is not evidence that the JiMS chord grammar cannot name diminished function. Every one of the ten diminished triads becomes an ordinary transplanted `Ti5` after a coherent twelve-fifth respelling. It proves that the legacy adapter was wrong to hide conflicting source frames by folding each member independently. Whether a refused spelling represents a short tonicization, a persistent modulation, a non-diatonic scale, or a genuine note-vocabulary boundary requires passage-level analysis.

## What happened to the ten diminished triads

All ten source chords are coherent stacks of two smaller thirds before ingestion. Four recurring boundary geometries occur: `[5, 8, 11]`, `[6, 9, 12]`, `[-13, -10, -7]`, and `[-11, -8, -5]`, expressed as positions on the generator axis. The source root lies at one end of each three-position stack.

Independent folding moves only the members beyond the allowed range from −10 through +10. For example, `[5, 8, 11]` becomes `[5, 8, −1]`. Its two successive generator intervals are no longer the two smaller thirds stated by the source. The resulting set is not the source diminished triad.

A common shift of the whole example by −12 produces `[−7, −4, −1]`, which preserves the stack and can be named `So:Ti5`. The other coherent surrogates normalize through `Di:Ti5`, `Ri:Ti5`, or `Re:Ti5`, with the published bass retained where applicable. All ten are therefore grammatically nameable after respelling.

That common shift is not a tuning-independent identity. Twelve fifths equal seven octaves only when the generator is 700 cents, where a cent is one hundredth of a twelve-tone equal-tempered semitone. At other JiMS tunings, a note and the note twelve generator steps away are different pitches and different lattice positions. Calling the common shift a lossless repair would contradict JiMS's purpose of preserving those distinctions.

Of the ten cases, six occur in La mode and four in Do mode. The boundary is therefore neither a La-based Minor defect nor a mode-specific effect.

## The full boundary census

| Classification | Tokens | Share of analyzed tokens | Legacy result before the guard |
|---|---:|---:|---|
| Entire source set already inside the field | 239,687 | 99.858% | No boundary problem |
| Independent folds change lattice intervals | 292 | 0.122% | 152 named, 85 lacked a shape root, and 55 were unparseable |
| No common field representative exists | 48 | 0.020% | 35 named, 11 lacked a shape root, and 2 were unparseable |
| Total boundary-crossing source sets | 340 | 0.142% | 187 received names for altered note-sets |

The 292 mixed-fold cases include 168 Do-mode tokens and 124 La-mode tokens. Their published functions cover every diatonic shape root, led by 70 `So` functions and 33 `Ti` functions, plus 86 tokens whose source analysis does not establish a JiMS shape root. This is a general boundary condition rather than a diminished-chord exception.

For the 152 mixed-fold tokens that the legacy adapter named, coherently respelling the entire source set produced a different name in all 152 cases. The disagreement proves that independent folding was not harmless canonicalization, meaning conversion of equivalent spellings to one standard form. It changed the musical object presented to the normalizer, the JiMS chord-naming operation.

## Repair alternatives tested

Independent per-note folding is invalid for a source set whose members receive different fold deltas, because it changes the source intervals. This path is now rejected by the legacy adapter.

Coherent whole-set shifting preserves interval geometry but changes every affected lattice position. It is a defensible twelve-tone equal-temperament surrogate, where the octave is divided into twelve equal semitones, only when a consumer explicitly chooses enharmonic equivalence, meaning that differently spelled positions with the same 700-cent pitch are treated as one note. It is not suitable for the tuning-independent corpus authority.

Expanding the JiMS note field would preserve the source spellings exactly, but any fixed expansion merely moves the failure outward. The corpus-wide result makes expansion the wrong first repair: the converter must establish each complete tonal event and apply one consistent Reference Pitch, mode, and event interpretation to every chord in that passage before diagnosing a note-vocabulary limit.

Explicit refusal is therefore the truthful current behavior. The adapter now returns an unparseable result with the reason `legacy-source-field-crossing-changes-lattice-intervals` before the JiMS-native normalizer sees a corrupted set. Safe folds in which every position receives the same twelve-fifth shift remain accepted.

## Consequence for the compression claim

The corrected denominator retains all 340 tokens, while none may contribute a JiMS identity until passage-level state and function are interpreted without independent folding. This slightly reduces named-token counts and removes identities that described folded surrogates rather than published source chords. The effect is small in frequency but important in kind: the study now records an interpretation queue instead of misreporting it as either a chord-grammar success or a five-token diminished-function failure.

The result strengthens the narrow chord-naming conclusion: the diminished `Ti5` operation works whenever the chord's lattice members are interpreted in the correct continuing state and functional context. The former claim that the present JiMS note vocabulary fails to cover 0.142% of published source sets is withdrawn; 340 is the size of the interpretation queue, not an established JiMS vocabulary defect.

## Reproduction and sources

The deterministic census is generated by `tools/tims_to_jims/field_fold_analysis.py`; the public aggregate is `field-fold-summary.json`, while token-level diagnostics remain in the restricted local partition. The Distant Listening Corpus represents harmony-note positions on the line of fifths, as documented by the [Diatonic Chord Markup Lab workflow](https://dcmlab.github.io/standards/build/html/workflow/workflow.html). JiMS's tuning-dependent distinction between twelve-fifth-separated lattice positions is specified in `Chord Naming/JiMS_Chord_Naming.md` section 5.5.
