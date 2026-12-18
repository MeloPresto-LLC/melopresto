<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Score-Spelling JiMS Name Assignment

## Result

The corrected score-spelling naming pass now assigns exact JiMS names to 31 of its 46 admitted repairs. Together with corrected augmented-triad recognition across the corpus, exact-surface coverage rises from 239,127 to 239,165 of 240,030 chords, or from 99.62% to 99.64%. Completely named works rise from 1,055 to 1,059 of 1,283, or from 82.23% to 82.54%.

The converter found 46 source-field crossings for which the digital score establishes the spelling of every published chord member and verifies the published bass. Thirty-one repaired rows normalize to exact names, nine remain insufficiently interpreted, and six remain unparseable. The earlier 82-row result was invalid because it verified only the member that crossed the JiMS field and could retain unverified enharmonic spellings for the other members.

Within the previously isolated 50-token nearer-enharmonic group, 22 now receive exact names and 28 retain a separate downstream blocker.

## Direct construction of the five complete cases

Grieg's score disproves the earlier hybrid constructions. The two `viio/#VII` tokens become `So:Ti5`, and the two `vii%2/#VII` tokens become `So:Ti7/Fa`. In the seventh chord, Grieg writes C–E-flat–G-flat–B-flat. The former `So+Li,Di,My/My` result had changed only B-sharp to C while retaining the analytical expansion's A-sharp, D-sharp, and F-sharp; it therefore did not describe the score. Once every member is respelled, the published `Ti` diminished-family function constructs the chord normally.

Medtner's `vii/bii` does not present five symmetric JiMS constructions. The score sounds F-sharp–B–D, a minor triad, while the published row claims B in the bass even though F-sharp is the lowest sounding note. The automatic repair therefore abstains at the bass disagreement rather than creating an artificial symmetric set.

Grieg's two `#VI+6` tokens in *Illusion*, Op. 57 No. 3, currently become `Te:M3²`. The engraved and digital scores both spell B-flat–D–F-sharp, a stack of major thirds based at B-flat, while the published analysis reads F-sharp as the analytical root under `IV+6/#iii`. The later symmetric-stack census shows that the canonical repair is incomplete: it preserves the written stack by replacing the supported analytical root with the stack base. The required facts are therefore retained for a grammar repair rather than claimed as one successfully unified name.

## Admission rule

A row is repaired only when the published remote positions do not sound during the harmony span, every published chord member has exactly one score spelling in its twelve-tone enharmonic class, a remote analytical root is itself a sounding member, and the published bass agrees with the lowest sounding score note after complete respelling. The repair changes the exact-surface membership, sounded analytical-root spelling, and bass spelling only where those facts are score-established.

The original published analytical spelling is preserved in the canonical record as an alternative. Ordinary score-established corrections mark it as superseded for the exact surface. Grieg's augmented triads instead mark `Fi:M3²/Li` as a retained functional enharmonic interpretation because the surrounding tonicization supports it. Membership, root, and bass evidence fields identify the score-span spelling wherever it replaced a published value.

## Full field-crossing disposition

Among all 340 source-field crossings, 144 retain their score-confirmed remote spelling and 113 lack the proposed nearer spelling in the score span. Of the remaining 83, 46 satisfy complete member-and-bass verification, 22 lack score support for at least one other published member, 12 disagree with the actual score bass, and three contain competing enharmonic spellings within the annotated span. Therefore the converter does not generalize twelve-fifths folding into a naming policy; it admits only complete spellings independently established by the digital score.

## Remaining coverage

The exact-surface audit now has 865 unnamed chords. The two Grieg augmented triads no longer contribute to that remainder. The 68 genuinely remote spellings remain governed by their separate tonal-event evidence and are not renamed by this pass.

## Reproduction

The repair operation is `tools/tims_to_jims/score_spelling_repair.py`, invoked by the canonical Distant Listening Corpus converter before JiMS normalization. Its focused oracle is `tools/tests/test_tims_to_jims_score_spelling_repair.py`. The aggregate conversion result is `score-spelling-repair-summary.json`; the regenerated restricted authority is under `./Temp/augmented-triad-rerun/canonical/`.
