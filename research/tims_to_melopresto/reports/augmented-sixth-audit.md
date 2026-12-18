<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Augmented-Sixth Chord Audit

## Answer

JiMS does not need a new augmented-sixth suffix or chord family. An augmented-sixth chord is named with the existing analytical-root, shape, adjunct, and bass grammar. In the ordinary current-mode case, its analytical root is the lowered sixth scale degree, its shape is `Fa`, and its characteristic raised fourth is the adjunct `Ri`.

The common canonical bodies are therefore `Fa3+Ri` for an Italian sixth, `Fa3+4,Ri` for a French sixth, and `Fa5+Ri` for a German sixth. A colon prefix states that the analytical root and shape root differ; an applied or transplanted form therefore uses the same bodies under the appropriate analytical-root prefix. A slash continues to state inversion or sounding bass. No augmented-sixth-specific punctuation is required.

## Why the corpus initially failed

The Diatonic Chord Markup Lab source does not use one root convention for all three families. Italian and German sixth rows place the source `root` at the raised fourth; their JiMS analytical root is ten generator steps below that field. French sixth rows place source `root` at scale degree two; their JiMS analytical root is six generator steps below that field. In every ordinary family member, that conversion reaches the lowered sixth while the JiMS shape remains `Fa`.

The adapter had incorrectly treated the source `root` field as the JiMS analytical root. The normalizer then correctly rejected the requested Fa construction because the wrong root made the published notes appear incompatible. This was an adapter bug, not evidence that JiMS lacked augmented-sixth notation.

## Corpus result

The Distant Listening Corpus contains 1,334 source-labeled augmented-sixth tokens. The repaired adapter names 1,320, or 98.95%.

| Source family | Named | Remaining |
|---|---:|---:|
| German sixth | 694 | 11 field-boundary cases |
| Italian sixth | 353 | 0 ordinary in-field cases |
| French sixth | 273 | 3 altered in-field cases |
| Total | 1,320 | 14 |

The change adds 1,041 exact names to the canonical conversion and makes 219 additional works completely named. Corpus-wide exact coverage rises to 239,094 of 240,230 actual chords, or 99.53%, while fully exact-named works rise to 1,048 of 1,284, or 81.62%.

## Remaining cases

Eleven augmented-sixth tokens require lattice positions outside the accepted 21-position JiMS symbolic field. The owner has explicitly deferred that out-of-bounds notation question until other failure classes have been studied.

Three complete, in-field altered French-sixth sets remain direct exact-set questions: Grieg's `Fr6(#3)/IV`, Medtner's `Fr6(#2)/iv/ii`, and Schulhoff's `Fr7(#6)`. Their source alterations change the canonical French-sixth membership, so they should not be made to pass merely by applying the ordinary family template. They now belong in the seven-token direct no-legal-name review set.

An exact fully diminished seventh carrying a contradictory German-sixth source label remains symmetric and shape-free. Exact score structure takes precedence over forcing the augmented-sixth label onto a different chord family.

## Harmonic-identity safeguard

The source software internally constructs augmented-sixth rows from diminished templates plus chord-tone replacements. That implementation detail is retained for source-versus-score debugging, including the sharp-versus-natural audit, but it is not treated as the underlying musical chord. The harmonic-identity test retains the published augmented-sixth sounding set.

## Verification

Focused tests cover realistic French-root conversion, applied German-sixth conversion, and the contradictory exact diminished-seventh case. The broader TiMS-to-JiMS and chord-normalizer suite passes 1,154 tests. The canonical aggregates and dependent compression and mode analyses were regenerated from the repaired conversion.
