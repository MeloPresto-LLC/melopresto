<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# The Five-Position Displacement Sweep: A Class That Is Not a Spelling Class

**Date:** 2026-08-07. **Workstream:** `TiMS_to_JiMS`. **Directive:** a displacement class the project has never audited exists. Every sweep so far has hunted seven stack-of-fifths positions, the chromatic semitone, and twelve, the enharmonic comma; five positions, the diatonic semitone, has never been swept. Sweep the whole Distant Listening Corpus for uniform five-position displacements between a label's machine expansion and the staff, in both directions, over named tokens as well as unnamed ones, report the hit count by tier and direction, and adopt only what the staff verifies outright.

## What five positions means, and why it is not the same kind of thing as seven or twelve

A note class is a position on the stack of fifths. Two classes seven positions apart are a chromatic semitone apart — the augmented unison, written A1 — which is C and C-sharp: the same letter, one accidental changed, and in twelve-tone equal temperament two different pitches a semitone apart. Two classes twelve positions apart are the same pitch spelled differently — C-sharp and D-flat. Two classes five positions apart are a diatonic semitone apart — the minor second, written m2 — which is C and D-flat, or B and C: **different letters and different pitches.**

That difference decides what a sweep of each kind can mean. The plus-seven and minus-seven sweeps of 2026-08-06 hunted a specific, well-understood defect: an applied-chord label whose machine expansion drops the sharpening of its tonicized degree, so that every member lands a chromatic semitone flat of what the staff plainly sounds. Correcting such a row restores an accidental the label meant and the expansion lost, and the corrected chord is the same chord the analyst named. The twelve-position class is the same story with spelling instead of pitch: analysis and score disagree over how to write one sound.

A uniform five-position displacement cannot be that. Moving a whole chord five positions transposes it by a minor second: F–D–A becomes G-flat–E-flat–B-flat, a different chord on different pitches. No accidental has been recovered and no spelling reconciled. If a label's expansion and the staff differ by a uniform five positions, the honest reading is that the two are describing different music at that point — a tonal frame measured from the wrong tonic, an annotation aligned to the wrong span, or a genuine disagreement about what the passage is — and not that the expansion has a repairable spelling error.

## The sweep

The detector has the same shape as the mirror sweep's. For every chord annotation in the research population, the machine expansion is compared member by member against the staff sounding inside the chord's annotated span and within one quarterbeat of it, by note class throughout. Every member takes one of six verdicts: it sounds in the span exactly as spelled; the staff sounds that pitch spelled differently; it sounds only beside the span; it is absent while a chromatic-semitone neighbour class sounds; it is absent while a diatonic-semitone neighbour class sounds; or it is silent, which contradicts nothing. The whole expansion is then moved five positions sharpward and five positions flatward, and each move is scored: a move is **verified** when every displaced member sounds in the span exactly as spelled, **supported** when every displaced member either sounds exactly or is silent. Both tiers additionally require that at least one member the staff contradicted becomes an exact match, and that no member moves off a note the staff plainly sounds during the chord. Rows whose expansion already matches the staff exactly, and rows the staff contradicts nowhere, are not candidates and are skipped.

The population is the 240,030 actual chord annotations of the Distant Listening Corpus research population, adopted score surfaces applied where they exist, named and unnamed tokens alike.

## Result

| Tier | Rows |
|---|---:|
| Uniform minus five, verified | 47 |
| Uniform minus five, supported | 23 |
| Uniform plus five, verified | 18 |
| Uniform plus five, supported | 22 |
| **Total** | **110** |

**All 110 rows already carry a JiMS name in the shipped corpus.** Three of them — the opening bars of Rachmaninoff's Étude-tableau Op. 42 No. 8, all labelled `V+6/V` — are named by a later route than the label's own expansion, which is why the sweep's own per-row check records them as unparseable. **None of the 110 was adopted.**

## Why none was adopted

Three things about the 110 rows say together that this is not a chord-level spelling class.

**They arrive in runs, not singly.** Twenty-four of them are consecutive or near-consecutive rows in one Grieg piece, the Lyric Piece Op. 71 No. 1, covering mm. 35 to 54; seventeen more are in the first movement of Beethoven's Piano Sonata Op. 7, and five in the finale of Op. 2 No. 4; six are the opening bars of Rachmaninoff's Étude-tableau Op. 42 No. 8, in the shape of an alternating two-bar figure; six are in Grieg's Op. 57 No. 1 and five in his Op. 68 No. 6; seven are in the Liszt Tarantella. A spelling error in a label's expansion is a property of that label. A whole stretch of a movement in which the analysis stands a minor second away from the score is a property of the passage, and the run structure is the signature of a region-level disagreement about the tonal frame or about where the annotation sits, not of many independent errors.

**The corrected chord is a different chord.** At Mozart's Piano Sonata K. 332, first movement, m. 39, the label is `V`, the expansion is G, D and B, and the staff sounds A-flat, E-flat, F, C, G and D. Moving five positions flatward gives A-flat, E-flat and C, which the staff does sound exactly — but that is an A-flat major triad, and the label says the chord is the dominant. Adopting the move would replace the analyst's harmony with another one while leaving the analyst's Roman numeral in place, which is the opposite of a spelling repair. The same is true of the verified rows at Beethoven Op. 132 first movement m. 221, where the expansion's diminished seventh on B-sharp and the staff's diminished seventh on C-sharp are four distinct pitch classes apart, and of the Grieg Op. 71 No. 1 run, where the analysis reads a D-minor region while the staff sounds an E-flat-minor one.

**The adoption test the earlier sweeps used does not transfer.** The load-bearing clause of that test is that at least one member the staff contradicts must become an exact staff match, which is what distinguishes a real correction from a coincidence. Under a seven-position move that clause is meaningful, because the contradicting relation the sweep hunts — a member absent while its chromatic-semitone neighbour sounds — is exactly the relation a seven-position move repairs. Under a five-position move the clause is satisfied by any passage the analysis happens to measure a minor second away, because every member of such a passage is contradicted and every one is repaired at once. The tier is therefore evidence about the passage, not about the chord.

For all three reasons the sweep's output is a referral, not a correction batch. **Nothing in this sweep was adopted, and no shipped name changed.**

## What to do with it instead

The 110 rows are worth an project decision of a different kind from the one the earlier sweeps invited. Two questions are worth asking of them, in this order: whether the local key claim or the annotation alignment is wrong in the runs, which is an upstream question about the corpus and might be reported to its maintainers rather than repaired here; and whether the three Rachmaninoff Op. 42 No. 8 rows whose labels the converter cannot expand into a name at all are unexpandable for the same reason the run around them is displaced. Neither question is a naming question, and neither is answered here.

## Reproduction

The sweep is `Temp/surface-mappings/sweep.py` in the outer staging tree, run as

```
python3 Temp/surface-mappings/sweep.py \
    --source-root ./local-corpora/distant_listening_corpus \
    --adjudications research/tims_to_jims/adjudications.json \
    --out Temp/surface-mappings/sweep-five.json
```

with the repository root on `PYTHONPATH`. Its full per-row detail — every hit's tier, label, staff spelling, expansion, corrected surface, and per-member verdicts before and after the move — is `Temp/surface-mappings/sweep-five.json`. The script is deliberately not committed as a tool: it is a one-shot audit of a class this report concludes is not a repair class, and committing it would suggest a maintained detector for something the project should not be detecting chord by chord. The same run also measured two populations this session needed, both against the corpus as it stood before this session's own records were added, and both reported where they are used: the three-token `bvii` family (`adapter-label-mappings.md`) and the 121 rows corpus-wide whose expansion is a diminished seventh by pitch class but not a spelled stack of three minor thirds.
