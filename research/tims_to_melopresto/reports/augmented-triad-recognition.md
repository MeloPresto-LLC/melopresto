<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Augmented-Triad Recognition and the Grieg `#VI+6` Chords

## Adapter defect

The Diatonic Chord Markup Lab (DCML) adapter previously ignored `form="+"`. It inferred triad species solely from Roman-numeral case, so an uppercase augmented triad was misclassified as an ordinary major triad. That error manufactured a diatonic shape root and prevented the two score-confirmed Grieg sonorities from receiving their natural `M3²` names.

The adapter now recognizes `+` as augmented. An exact augmented triad needs no diatonic shape root because its score spelling already states a stack of two major thirds. Augmented chords with additional members retain the source analytical root and are named enumeratively when the ordinary normalizer can do so; they are not forced through an unrelated major-triad shape.

## Grieg adjudication

The two cases are measures 28 and 57 of *Illusion*, Op. 57 No. 3. The digital score and the engraved Grieg Gesamtausgabe both spell the sounding set B-flat–D–F-sharp. On the JiMS lattice this is `Te–Re–Fi`, a contiguous stack of two major thirds based at `Te`, with `Te` also in the bass.

The published `Fi` root is nevertheless functionally meaningful. Each occurrence follows `vii%43/#VI`, carries the alternative analysis `IV+6/#iii`, proceeds to `Fr6/#iii`, and resolves to `#iii64`. In A minor, `#iii` is C-sharp minor; the published interpretation therefore reads the sonority enharmonically as F-sharp augmented in first inversion, `Fi:M3²/Li`, within a tonicization of C-sharp minor.

Grieg's spelling serves the horizontal voice-leading. At the first occurrence the preceding C-flat and E-flat descend to B-flat and D, then continue to A and C-sharp before reaching G-sharp and C-sharp. Respelling the middle sonority as A-sharp–C-double-sharp–F-sharp would expose the functional F-sharp root but obscure those descending written lines. JiMS must preserve both truths, but the symmetric-stack census has now falsified the earlier claim that either `Te:M3²` or `Fi:M3²/Li` does so alone: the former changes the analytical root, while the latter changes the written stack and bass.

## Corpus result

The Distant Listening Corpus contains 718 rows whose source form is `+`. Before the repair, 703 were named, eight were unparseable, and seven lacked sufficient interpretation; only two used an `M3` identity. After the repair, 712 are named and six remain unparseable. Seven insufficient cases and two field-crossing cases gain names, while 420 already-named tokens receive a corrected canonical name; 413 augmented-form tokens now use an `M3` identity.

Across all 240,030 actual chord annotations, exact JiMS coverage rises from 239,156 to 239,165, leaving 865 unnamed. Reconstructed harmonic-identity coverage rises from 239,234 to 239,237. Completely named works remain 1,059 of 1,283 because the recovered tokens occur in works that still contain other unresolved chords.

## Representation

For each Grieg token, the current canonical exact-surface record stores `member_ngens=[-4,0,4]`, analytical root `Te`, bass `Te`, and name `Te:M3²`. Its alternative record preserves the published `Fi`-root interpretation. This is now a documented implementation workaround rather than a successful complete name: score repair incorrectly changed the analytical root to the stack base. The required record has members `Te–Re–Fi`, stack base `Te`, analytical root `Fi`, and bass `Te`; JiMS needs independent fields and notation for these facts.
