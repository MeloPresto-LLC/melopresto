<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Debugging the Ten Engraving-Confirmed JiMS Naming Failures

## Result

Seven of the ten previously failing score-derived sonorities are now named. The repaired Diatonic Chord Markup Lab (DCML) adapter preserves the published functional identity of Neapolitan chords, augmented-sixth chords, and altered diminished-function chords. The remaining three failures are two distinct sonorities: one Chopin token and one Tchaikovsky sonority repeated twice. Both require lattice position `nGen +11`, immediately outside the accepted 21-position JiMS symbolic field from `nGen -10` through `+10`. They remain honest refusals because folding that member by twelve fifths changes its lattice spelling and intervals.

Among all 55 engraving-confirmed sharp-versus-natural conflicts, the score-derived result is now `Named` for 52 tokens and `Unparseable` for these three field-boundary tokens. No engraving-confirmed token remains merely `InsufficientInterpretation`.

## Seven repaired tokens

| Composer and work | Published label | JiMS name for the engraving-confirmed sounding set | Repair |
|---|---|---|---|
| Béla Bartók, *Bagatelle*, Op. 6 No. 11 | `bIIM7(4)` | `Te:Do+4,5,7` | Preserve the Neapolitan Do shape. |
| Carl Philipp Emanuel Bach, Wq. 50 No. 4a | `#viio7(6^2)/iv` | `Di:Ti+Di,6,Le` | Preserve the altered diminished chord's Ti function. |
| Franz Liszt, *Vallée d'Obermann* | `viio7(4)/V` | `Ri:Ti+Me,5,Le` | Preserve the applied diminished chord's Ti function. |
| Sergei Rachmaninoff, *Variations on a Theme of Corelli*, Op. 42, Variation 18 | `viio7(4)/V` | `Ri:Ti+Me,5,Le` | Preserve the applied diminished chord's Ti function. |
| Erwin Schulhoff, *Suite dansante en jazz*, “Stomp” | `Fr2/V` | `La:Fa5+Me/So` | Preserve the published augmented-sixth family's Fa shape. |
| Pyotr Ilyich Tchaikovsky, *The Seasons*, Op. 37a No. 4, first occurrence | `viio43(#7)` | `~Ti5+Le,Li/Fa` | Preserve Ti function while marking the unsounded analytical root with `~`. |
| Pyotr Ilyich Tchaikovsky, *The Seasons*, Op. 37a No. 4, repeated occurrence | `viio43(#7)` | `~Ti5+Le,Li/Fa` | Apply the same identity to the repeated passage. |

The adapter also handles a useful contradictory case correctly. In Carl Philipp Emanuel Bach's Wq. 55 No. 4a, a published `Ger6` label becomes an exact diminished-seventh set after the engraving-confirmed spelling is substituted. The exact score-derived structure therefore takes symmetric, shape-free identity rather than allowing the disputed German-sixth label to force a Fa shape onto a different chord family.

## Three remaining refusals

| Composer and work | Published label | Exact obstacle | Prospective name if symbolic construction may reach `nGen +11` |
|---|---|---|---|
| Frédéric Chopin, Mazurka Op. 24 No. 4 | `V7(6#2){` | The engraving-confirmed set maps to native JiMS positions `[-2, 0, 2, 11]`. | `Mi:So+Li,Me,7` |
| Pyotr Ilyich Tchaikovsky, *The Seasons*, Op. 37a No. 12, first occurrence | `III(#2)}` | The engraving-confirmed set maps to native JiMS positions `[2, 3, 11]`. | `Mi:Do+Ri,5` |
| Pyotr Ilyich Tchaikovsky, *The Seasons*, Op. 37a No. 12, repeated occurrence | `III(#2)}` | The repeated sonority has the same native set `[2, 3, 11]`. | `Mi:Do+Ri,5` |

The prospective names are diagnostics, not currently legal JiMS outputs. The name components themselves are available, but constructing their exact sounding sets crosses the accepted symbolic boundary. A fixed wider field would only move the same failure outward. The architectural question is therefore whether chord symbols may denote exact lattice positions outside the playable 21-button naming field; no enharmonic fold should be used as a substitute.

The local tonal-event evidence does not justify reclassifying these three as persistent modulations merely to bring the remote member back into the field. The Chopin chord occurs inside a return-supported tonicization candidate, and the two Tchaikovsky chords are repeated resolution sonorities immediately following `V7/III`. A tonicization supplies functional context but does not change the persistent JiMS Reference Pitch or mode.

## Corpus-wide effect

This focused debug preceded the later augmented-sixth root-convention repair. The current regenerated canonical conversion names 239,094 of 240,230 actual chord annotations, or 99.53%. Completely exact-named works number 1,048 of 1,284, or 81.62%, and reconstructed harmonic identity is complete in 1,071 works, or 83.41%.

The later augmented-sixth repair shows why explicit error localization was valuable: 1,041 of those refusals were traced to inconsistent source-root conventions across augmented-sixth families and became exact names without changing the JiMS-native grammar. Current all-record totals are 239,094 named, 3,593 insufficiently interpreted, and 379 unparseable.

## Reproduction

The adapter rules are implemented in `tools/tims_to_jims/dcml.py` and locked by `tools/tests/test_tims_to_jims_dcml.py`. The canonical aggregate is `dcml-conversion-summary.json`; the replacement aggregate is `harmonic-surface-summary.json`; and source-located evidence remains in the restricted derived-data partition.
