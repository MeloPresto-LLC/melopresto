<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# The Supersession Pass: Naming What the Staff Supports, and Superseding What It Contradicts

**Date:** 2026-08-07. **Workstream:** `TiMS_to_JiMS`.

## The principle this pass executes

The owner ruled on 2026-08-07, in these words: "If you know a valid JiMS chord name, that suits the staff and tonal context — especially, but not necessarily, backed by written expert opinion — then name it. Many of my old blocking decrees were issued before recent improvements to the system."

Three consequences follow, and this pass is built on all three. An owner adjudication is not a permanent block: a prior park, refusal, or adopted surface is superseded wherever the staff plus the tonal context support a valid JiMS name under current machinery. Published expert testimony strengthens a naming but is not required for one. And withholding a name on the ground that overturning an owner-adopted record is the project's decision is now forbidden, which is the exact reasoning that three chords were left unnamed under on 2026-08-07 and that this pass therefore withdraws.

Every supersession below names the record it supersedes and the evidence that supersedes it, both in this report and in the superseded record's own claim text, so that the history stays legible from either end.

## What the defect was

A note class is a position on the stack of fifths. Two spellings that sound alike — G-double-flat and F, or E-flat and D-sharp — are the same pitch class and different note classes, and a JiMS chord name is a claim about note classes. A correction to a chord's surface that is verified by matching pitch classes therefore cannot tell a respelling from a chromatic semitone, and it can assert a note class the score never writes while every one of its pitches sounds.

That is what happened to the fifty-two expansion corrections adopted under project ruling 8a of 2026-08-06. It is the mirror image of the defect the re-examination of 2026-08-06 had already found on the other side of the record, where the same conflation produced five wrong refusals; the disposition pipeline of 2026-08-07 was built to prevent it, and this pass is the first sweep that applies the pipeline's own note-class comparison backwards over records already adopted.

## The check, and where it lives

The check is `tools/tims_to_jims/surface_check.py`, written red first against `tools/tests/test_tims_to_jims_surface_check.py`. It reimplements nothing: the note-class comparison it uses is `note_class_counterpart` in `tools/tims_to_jims/dispose.py`, implemented once and used by every rule that needs it. For one adopted surface it reports which members the score writes inside the annotated span, which sound only within one quarterbeat beside it (the alignment admission of project decision 2a of 2026-08-05), which the score never writes at all, and — where the score writes exactly one other spelling of the same pitch — what that staff spelling is.

Its verdicts are three: `every_member_in_span`, `survives_under_alignment_admission`, and `asserts_class_the_score_never_writes`. Where the last verdict falls, it also proposes the mechanical remedy, or states why there is none: `no_unique_staff_spelling` where the score writes no spelling of the pitch, or more than one, and `respelling_duplicates_a_member` where the staff's spelling is already a member of the same surface.

Run it over the corpus and the committed records with:

```sh
python3 -m tools.tims_to_jims.surface_check \
    --source-root ./local-corpora/distant_listening_corpus \
    --adjudications research/tims_to_jims/adjudications.json \
    --detail ./Temp/supersession/surface-check-detail.json
```

## Part one: the three chords a prior session identified and withheld

On 2026-08-07 the Op. 48 and quartet literature sweep found that at Beethoven Op. 95 fourth movement m. 104, Beethoven Op. 131 first movement m. 60, and Medtner's Skazka Op. 48 No. 2 m. 116 the surface adopted under ruling 8a asserts note classes the score never writes, and that the notes the score does write name functionally. It recorded the finding and withheld the names, on the ground that reversing an owner-adopted adjudication was the project's decision. That ground is now forbidden. Each chord was verified independently against the note table in this session before anything was changed, and the three findings reproduce exactly.

**Beethoven, String Quartet Op. 95, fourth movement, m. 104 — `Di:Ti5+6`.** The label is `#viio7/iv` in F minor, and its expansion is A, C, E-flat and G-flat. The surface adopted under ruling 8a moved the G-flat seven chain positions flatward to G-double-flat, which the measure never writes; what it writes at that pitch is F, and A, C, E-flat and F sound together on the downbeat with F in the cello. Read with the analyst's own published root and bass, that surface names `Di:Ti5+6`, a diminished triad on A with the added sixth. The reading is corroborated by the annotation either side of it: the label carries the phrase-opening bracket and the next annotated chord is `iv6`, B-flat minor in first inversion, so this chord is the applied dominant of iv, and F–A–C–E-flat is that dominant seventh where the label's arithmetic supplied the applied diminished seventh instead. No published testimony was found for this measure and none is claimed.

**Beethoven, String Quartet Op. 131, first movement, m. 60, last quarter — `Di:Ti7/So`.** The label is `viio43/ii` in the A major region, and the mirror audit corrected it in the wrong direction: it moved every member seven chain positions flatward, to E-double-flat, G-flat, A-flat and C-flat, and the span writes none of the four. What the span writes is a cello E sustained through all three of its eighth notes, with F-sharp, B and D above it on the first and G-sharp, A-sharp and C-sharp on the second and third. The chord is therefore the half-diminished seventh A-sharp, C-sharp, E, G-sharp in second inversion, which is the label's own applied leading-tone chord with the applied sharpening restored — in the sharpward direction the staff requires — and with the G-sharp the score writes where the fully diminished form the label states would demand a G-natural. Its bass is both the sounding bass and the bass the label's own figure 43 states, the chordal fifth. It resolves by step to the next annotated chord, `ii6`, spelling B, D and F-sharp. It names `Di:Ti7/So`.

This corrects the primary reading recorded in the withheld-name finding of 2026-08-07, which was `Ti7/Re`, the half-diminished seventh on G-sharp. That reading is what a purely mechanical respelling of the ruling-8a surface produces, and it does not survive checking: B, D and F-sharp belong to the appoggiatura chord on the span's first eighth note and G-sharp to the resolution that occupies its other two, so the set never sounds as a vertical, and its bass D is the first violin's top note rather than the sounding bass. The mechanical route and the sounding vertical disagree here, and the sounding vertical wins.

**Medtner, Skazka Op. 48 No. 2, m. 116 — `Ra:Fa5+Ri,11/Le`.** The label is `Ger2(4)/V/bII`, and the surface adopted under ruling 8a asserts a G-sharp. The span writes no G in any spelling; the one class of that pitch it does write, A-flat, the surface already carried, so the mechanical respelling would have duplicated a member and the check refuses it. The surface adopted instead is the one this repository's own harmonic-surface analyser derived independently and had already recorded at this location as the chord's score-surface reading: the label's four sounding members C-flat, D, F-flat and A-flat, with the B-flat that sounds from the span's first instant standing where the label's arithmetic put a G. The analyser marks that single substitution unambiguous. The chord names `Ra:Fa5+Ri,11/Le`. Two independent derivations, the analyser's and this session's, agree note class for note class.

## Part two: the audit of all fifty-two ruling-8a corrections

The fifty-two records were identified by their own claim text, which cites "project ruling 8a" and the tier the mirror or augmented-sixth sweep assigned. Each was tested member by member against the note classes the score writes in the annotated span.

| Verdict | Corrections |
|---|---:|
| Every corrected member sounds exactly in the annotated span | 28 |
| Survives under the alignment admission: one member sounds only beside the span | 1 |
| Asserts at least one note class the score never writes | 23 |

Twenty-nine of the fifty-two survive the test and are left exactly as they were. Twenty-three carry the defect. In every one of the twenty-three the defective member's pitch sounds under a different spelling, which is precisely the pitch-class-versus-note-class conflation; not one of them asserts a pitch the score does not play.

**The remedy, and why it is not a fresh judgement.** The correction got the pitches right and the spelling wrong, so the supersession corrects the spelling and nothing else. The rule it applies is the project's own, implemented once in `note_class_counterpart`: where a member's own class is absent while exactly one other spelling of its pitch class sounds, the staff's spelling is adopted. It changes no pitch the correction established. The analytical root and the sounding bass of each of these chords are among its own members, so their spellings are membership claims and follow the staff with the rest.

Twenty-one of the twenty-three were superseded that way, two of them by judgement rather than by the mechanical rule, as set out in part one. Two were not, for the reason given under "Seven records that stand" below.

## The scope extension, and why it was taken

The check is general, so it was run over all 239 adopted score-surface records rather than only the fifty-two. Forty-five more assert a note class the score never writes. They come from the other correction families — chiefly the seventy-nine applied-diminished corrections adopted under project ruling 1a of 2026-08-06, and the four engraved-surface records of 2026-08-07 — and they carry the identical defect, with the identical mechanical remedy, found by the identical tested check. Leaving them in place after building the detector would have been the failure to act the project's standing instruction of 2026-08-07 forbids, so twenty-six of them were superseded on the same terms. The rest are reported below rather than changed.

| Population | Flagged | Superseded | Left standing |
|---|---:|---:|---:|
| The fifty-two ruling-8a corrections | 23 | 21 | 2 |
| All other adopted score surfaces | 45 | 26 | 19 |
| **Total** | **68** | **47** | **21** |

## Every supersession, with the class it asserted and the class the score writes

The four engraved-surface records of Medtner's Skazka Op. 26 No. 3 are not in this table; they are under "Seven records that stand".

| Work and location | Label | Superseded surface | Surface adopted | Name before | Name after |
|---|---|---|---|---|---|
| Liszt, Vallée d'Obermann, m. 87 | `viio7/V` | A, C, E-flat, G-flat | A, C, E-flat, F-sharp | `Fa@Re:m3³/Fa` | `Fa@Re:m3³/Fa` |
| Beethoven Op. 131 i, m. 60 | `viio43/ii` | E-double-flat, G-flat, A-flat, C-flat | A-sharp, C-sharp, E, G-sharp | unnamed | `Di:Ti7/So` |
| J. S. Bach, BWV 814 Sarabande, m. 10 | `viio6/III` | E, G-double-flat, C-sharp | E, F-sharp, C-sharp | `Ti3+Fe/Re` | `Ti3+4/Re` |
| Beethoven Op. 111 i, m. 106 | `viio/bII` | C, E-flat, G-double-flat | C, E-flat, F | `La:Ti3+4` | `La:Ti3+4` |
| Beethoven Op. 111 i, m. 38 | `viio/V` | D, F, A-double-flat | D, F, G | `Fi:Ti3+Fe` | `Fi:Ti3+4` |
| Beethoven Op. 111 i, m. 47 | `viio/IV` | C, E-flat, G-double-flat | C, E-flat, F | `Mi:Ti3+4` | `Mi:Ti3+4` |
| Mendelssohn Op. 12, m. 50 | `viio/IV` | D, F, A-double-flat | D, F, G | `Ti3+Fe` | `Mi:Ti3+4` |
| Mendelssohn Op. 44 No. 1, m. 121 | `viio/bII` | B, D, F-flat | B, D, E | `Ti3+Fe` | `La:Ti3+4` |
| Beethoven Op. 18 No. 3 ii, m. 70 | `viio7/V` | G, B-flat, D-flat, F-double-flat | G, B-flat, D-flat, E-flat | `Fi:Ti5+6` | `Fi:Ti5+6` |
| Beethoven Op. 95 iv, m. 104 | `#viio7/iv` | A, C, E-flat, G-double-flat | A, C, E-flat, F | unnamed | `Di:Ti5+6` |
| J. S. Bach, BWV 1003 Fuga, m. 175 | `#viio7/iv` | G-sharp, B, D, F-flat | G-sharp, B, D, E | `Di:Ti5+6` | `Di:Ti5+6` |
| Medtner Op. 34 No. 1, m. 21 | `#vii%7(+#4)/iv` | D-sharp, F-sharp, A-flat, C-sharp | D-sharp, F-sharp, G-sharp, C-sharp | `Di:Ti3+Fe,7` | `Di:Ti3+4,7` |
| Ravel, Jeux d'eau, m. 46 | `vii%7(#9)/bII` | C-sharp, E-flat, G, B | C-sharp, D-sharp, G, B | `La:Ti+Ra,5,7` | `La:Ti+Di,5,7` |
| Ravel, Jeux d'eau, m. 47, first | `vii%7(#9)/bII` | C-sharp, E-flat, G, B | C-sharp, D-sharp, G, B | `La:Ti+Ra,5,7` | `La:Ti+Di,5,7` |
| Ravel, Jeux d'eau, m. 47, second | `vii%7(#9)/bII` | C-sharp, E-flat, G, B | C-sharp, D-sharp, G, B | `La:Ti+Ra,5,7` | `La:Ti+Di,5,7` |
| Schubert, Winterreise No. 8, m. 45 | `viio7/V` | C-sharp, E, G, B-double-flat | C-sharp, E, G, A | `Fi:Ti5+6` | `Fi:Ti5+6` |
| Medtner Op. 48 No. 2, m. 116 | `Ger2(4)/V/bII` | C-flat, D, F-flat, G-sharp, A-flat | C-flat, D, F-flat, B-flat, A-flat | unnamed | `Ra:Fa5+Ri,11/Le` |
| Beethoven Op. 18 No. 2 i, m. 202 | `Ger6` | C, E, G-flat, A-sharp | C, E, F-sharp, A-sharp | `Fa3+De,Ri` | `Fa3+4,Ri` |
| Beethoven Op. 18 No. 5 iii, m. 104 | `Ger6` | B-flat, D, F-flat, G-sharp | B-flat, D, E, G-sharp | `Le:Fa3+4,Ri` | `Le:Fa3+4,Ri` |
| Bartók, Bagatelle Op. 6 No. 6, m. 16 | `Fr43/iv` | C, E-flat, F-sharp, A-sharp | C, D-sharp, F-sharp, A-sharp | `Te:Fa+Le,4,Ri` | `Te:Fa+Si,4,Ri` |
| Rachmaninoff Op. 42 No. 9, m. 9 | `Fr43(#0)` | B-flat, D-flat, E, G-sharp | B-flat, C-sharp, E, G-sharp | `Fa+Le,4,Ri` | `Fa+Si,4,Ri` |
| Beethoven Op. 59 No. 1 i, m. 135 | `#viio7/vi` | D-sharp, F-sharp, A, C | E-flat, F-sharp, A, C | `~My@Si:m3³/Fa` | `Fa@Si:m3³/Fa` |
| Beethoven Op. 59 No. 1 i, m. 136 | `#viio43/vi` | A, C, D-sharp, F-sharp | A, C, E-flat, F-sharp | `~My@Si:m3³/Ti` | `Fa@Si:m3³/Ti` |
| Liszt, Après une lecture du Dante, m. 297 | `viio7/ii` | D-sharp, F-sharp, A, C | D-sharp, F-sharp, A, B-sharp | `Di@Li:m3³/Di` | `Di@Li:m3³/Di` |
| Scarlatti K. 57, m. 117 | `#viio65/iv` | C-sharp, E, G, A-sharp | C-sharp, E, G, B-flat | `~My@Si:m3³` | `Fa@Si:m3³` |
| Scarlatti K. 57, m. 119 | `#viio65/iv` | C-sharp, E, G, A-sharp | C-sharp, E, G, B-flat | `~My@Si:m3³` | `Fa@Si:m3³` |
| Beethoven Op. 59 No. 3 i, m. 65 | `viio7/V` | F-double-sharp, A-sharp, C-sharp, E | G, B-flat, C-sharp, E | `~Ty@Fi:m3³/Do` | `So@Di:m3³/So` |
| Beethoven Op. 59 No. 3 i, m. 67 | `viio7/V` | F-double-sharp, A-sharp, C-sharp, E | G, B-flat, C-sharp, E | `~Ty@Fi:m3³/Do` | `So@Di:m3³/So` |
| Beethoven Op. 95 ii, m. 7 | `#viio6/iv` | A, C, F-double-sharp | A, C, G | `My:Ti+Ra,Fe/So` | `Fa:Ti+Di,4/So` |
| Beethoven Op. 132 i, m. 197 | `viio/V` | D-sharp, F-double-sharp, A | D-sharp, G, A | `Ri:Ti+Me,5` | `Ri:Ti+Me,5` |
| J. S. Bach, BWV 1002 Double, m. 27 | `#viio6/ii` | F-sharp, A, D-double-sharp | F-sharp, A, E | `Re:Ti+Di,4/Mi` | `Re:Ti+Di,4/Mi` |
| Beethoven Op. 13 iii, m. 203 | `viio64/VI` | D-flat, G-sharp, B-flat | D-flat, A-flat, B-flat | `My:Ti+Ra,Fe/Te` | `Fa:Ti+Di,4/Te` |
| Beethoven Op. 13 iii, m. 205 | `viio64/VI` | D-flat, G-sharp, B-flat | D-flat, A-flat, B-flat | `My:Ti+Ra,Fe/Te` | `Fa:Ti+Di,4/Te` |
| Beethoven Op. 31 No. 1 iii, m. 93 | `#viio6/iv` | D, F, B-sharp | D, F, C | `My:Ti+Ra,Fe/So` | `Fa:Ti+Di,4/So` |
| Beethoven Op. 57 i, m. 144 | `viio64/V` | F, B-sharp, D | F, C, D | `Mi:Ti+Di,4/La` | `Mi:Ti+Di,4/La` |
| J. C. Bach Op. 5 No. 1, m. 32 | `viio6/V` | G, B-flat, E-sharp | G, B-flat, F | `Ty:Ti+Ra,Fe/Re` | `So:Ti+Di,4/La` |
| J. C. Bach Op. 5 No. 1, m. 36 | `viio6/V` | G, B-flat, E-sharp | G, B-flat, F | `Ty:Ti+Ra,Fe/Re` | `So:Ti+Di,4/La` |
| Schütz SWV 304, m. 55 | `#viio/v` | C-sharp, E-sharp, G | C-sharp, F, G | `Fi:Ti+Ri,5` | `Fi:Ti+Me,5` |
| Scarlatti K. 87, m. 41 | `#viio6/ii` | D-sharp, F-sharp, B-double-sharp | D-sharp, F-sharp, C-sharp | `Ti+Di,4/Di` | `Ti+Di,4/Di` |
| Scarlatti K. 100, m. 29 | `#viio6/v` | E, G, C-double-sharp | E, G, D | `So:Ti+Di,4/La` | `So:Ti+Di,4/La` |
| Schumann Op. 39 No. 10, m. 25 | `#viio6/v` | C-sharp, E, A-double-sharp | C-sharp, E, B | `Mi:Ti+Di,4/Fi` | `Mi:Ti+Di,4/Fi` |
| Beethoven Op. 132 v, m. 358 | `viio65/ii` | C-sharp, E-flat, G-flat, A | C-sharp, D-sharp, F-sharp, A | `So:Ti+Ri,5,Le/Ti` | `Do:Ti+Ri,My,Si/Mi` |
| Grieg Op. 38 No. 3, m. 12 | `#viio2(+2)/ii` | B-flat, C-sharp, E-sharp, G | B-flat, C-sharp, F, G | `Di:Ti+Ri,5,Le/Te` | `Di:Ti+Me,5,Le/Te` |
| Grieg Op. 57 No. 2, m. 110 | `#viio43/iii` | F-sharp, A, B-sharp, D-double-sharp | F-sharp, A, B-sharp, E | `Ri:Ti+Me,5,Le/La` | `Ri:Ti+Me,5,Le/La` |
| Grieg Op. 68 No. 3, m. 71 | `#viio7/bii` | C-sharp, E, G-sharp, B-flat | C-sharp, E, A-flat, B-flat | `Si:Ti3+Fi,Le` | `Si:Ti3+Se,Le` |
| Liszt, Sonetto 47 del Petrarca, m. 21 | `viio7/V` | B, D-sharp, F, A-flat | B, E-flat, F, A-flat | `Ri:Ti+Me,5,Le` | `Ri:Ti+Me,5,Le` |
| Mozart K. 280 ii, m. 31 | `viio7/V` | F-sharp, A-sharp, C, E-flat | F-sharp, B-flat, C, E-flat | `Ri:Ti+Me,5,Le` | `Ri:Ti+Me,5,Le` |

Seventeen of the forty-seven keep the name they already had. That is not an idle change: at those locations the converter's own field-crossing repair was already respelling the false surface to the score's spelling downstream, so the name was right while the record behind it was wrong. The supersession makes the record say what the pipeline was already computing, and a false surface is worth correcting whether or not a name currently rests on it.

## Seven records that stand, and why

At seven locations the mechanical remedy was tried and rejected on its result rather than on its authorship. Measured from the local tonic the corpus states, the score's own spelling of the chord receives no legal JiMS name, while the adopted enharmonic spelling — the same pitches, differently spelled — names it. Under the project's principle a valid name that suits the staff and the tonal context must be given, so the name stands and the discrepancy is recorded in each record's own claim rather than paid for with a lost name.

| Work and location | Name that would have been lost | What the score spells |
|---|---|---|
| Beethoven Op. 95 ii, m. 91 | `Si:Ti5/Re` | B-flat against the adopted A-sharp |
| Chopin Op. 63 No. 3, m. 49 | `Fa+Te,Ri` | G against the adopted F-double-sharp |
| Grieg Op. 68 No. 3, m. 66 | `Si:Ti3+Fe,Le` | E-flat against the adopted D-sharp |
| Medtner Op. 26 No. 3, m. 48, second onset | `Me:So3+7` | B, D-sharp, A against the adopted C-flat, E-flat, B-double-flat |
| Medtner Op. 26 No. 3, m. 48, third onset | `Me:So3+7` | as above |
| Medtner Op. 26 No. 3, m. 52, second onset | `Me:So3+7` | as above |
| Medtner Op. 26 No. 3, m. 52, third onset | `Me:So3+7` | as above |

What these seven locate is a limit of the naming machinery in the frame the corpus's local key supplies, not an error in anybody's reading. The four Medtner records are the clearest case: the Edition Russe de Musique engraving was read by eye on 2026-08-07 and the report of that reading says in so many words that the printed page spells the label's C-flat, E-flat and B-double-flat as B-natural, D-sharp and A-natural. Measured from the A-flat the corpus states as the local tonic, those sharp-side spellings cross the chord-naming note field and no name is available; measured in the label's own flat-side spelling the chord names `Me:So3+7`. The smallest next action at all seven is a renotated-reading adjudication that measures the chord from a frame twelve fifths away, which is the route already used for the Chopin Op. 24 No. 4 episode; composing a renotated reading with an adopted score surface is not something the converter does today, and building that composition is a change to the naming pipeline's order rather than a data correction.

## Fourteen records with no mechanical remedy

Fourteen further adopted surfaces assert a class the score never writes and offer no unique staff spelling for it. Ten of them — two Beethoven Op. 131 second-movement rows, one Op. 130 row, one Mahler row, one Beethoven Op. 18 No. 4 row, one Grieg Op. 38 No. 3 row, and four Debussy Passepied German sixths — name a member whose pitch class does not sound at all in or beside the span, which is an ordinary incomplete chord rather than a spelling conflation, and the corpus tolerates that everywhere. Four more, at Mendelssohn Op. 13, two Liszt Canzone rows and a Rachmaninoff Op. 42 No. 4 row, would respell onto a class the same surface already carries. Neither group is the pitch-class defect, and neither is changed here. They are reported so that the next session inherits the finding rather than re-deriving it.

## Part three: the residue re-tested against current machinery

The residue was re-tested with the disposition pipeline in the invocation its own report specifies, with both the committed reports directory and the working directory scanned for unencoded evidence.

Two of the cases the project's instruction named specifically had already been cleared on `main` by the engraving-and-mapping wave of 2026-08-07, hours before this pass began, and are recorded here so the owner can see that they are done rather than pending. Chopin's Mazurka Op. 56 No. 3 m. 186, parked because Leichtentritt publishes a function congruent with the corpus label, is named `La@Fi:m3³/Do`: its engraving-confirmed surface spells a stack of three minor thirds, so naming rule 15 gives it no shape root and the general `@` analytical-root operator names it from Leichtentritt's own analytical root. Beethoven Op. 59 No. 1 first movement m. 163, blocked for want of an adapter shape mapping for the `bvii` label family, is named `So:Re5/Te`: the family in La-mode with a minor triad takes the reviewed `vii` family's shape, `Re` borrowed from Mi-mode, and the mapping was implemented red first following the `_REVIEWED_OWNER_MAPPINGS` precedent in `tools/tims_to_jims/dcml.py`. Both are verified present in the authority this pass regenerated.

**One further chord names.** Bartók, Bagatelle Op. 6 No. 1, m. 6, second half, carries the label `biv(+#5#4)` and had been refused by the residue walk of 2026-08-06 on the reasoning that its two corrupt members repair in opposite directions so that the two candidate surfaces are different chords. That refusal predates the disposition pipeline, and it does not survive re-testing. The pipeline resolves the three expanded members under rules the project has already adopted and never composes two of them on one member: F sounds exactly inside the annotated span; A-flat's own class sounds within one quarterbeat beside it, which the alignment admission of project decision 2a of 2026-08-05 admits; and where B-sharp's own class is absent, B-natural sounds, its unique chromatic-semitone neighbour class in the span, which the Medtner substitution of project decision 1a of the same day admits. The surface A-flat, F, B is therefore established and the chord names `Ra:Re3+Si` by the as-written functional route. The staff reading agrees with the printed page: the 1909 Rozsnyai plates carry no accidental in this measure, so the spellings are forced by the two key signatures Bartók wrote, four sharps against four flats, and the right hand's B is a B-natural rather than the B-sharp the label's arithmetic supplies. No published expert assigns this chord a function, and none is needed, because a functional name outranks the documented-unknown name the chord had been held for.

**Five chords still resist, each with its condition named in the pipeline's own vocabulary.**

| Chord | Failing condition | What would settle it |
|---|---|---|
| J. S. Bach, BWV 1003 Andante, m. 20 | `surface_undetermined` | Muñoz 2022 reads the flattened second as a seven-to-six appoggiatura rather than a chord member, which is a dropped-member reading; project ruling 4a of 2026-08-06 admits one only where an authoritative-engraving adjudication stands at the same location, and none does. |
| W. F. Bach, F 1 No. 8b, m. 27 | `surface_undetermined` | The same shape without the literature: the expansion's E sounds nowhere in or beside the span, and the measure-level search of 2026-08-07 found nothing. An engraving reading would settle it. |
| Medtner Op. 26 No. 3, m. 48, first onset | `surface_undetermined` | The Edition Russe de Musique engraving, read by eye on 2026-08-07, shows the arpeggio reaching the label's root only a quarterbeat and a half after this span ends, outside the alignment window. The refusal is evidenced by the printed page rather than asserted. |
| Medtner Op. 26 No. 3, m. 52, first onset | `pending_owner_design_decision` | As above, with a recorded owner park standing at the location from the residue walk of 2026-08-06. |
| Medtner Op. 34 No. 2, m. 24 | `surface_undetermined` | Newly specified by this pass. The label `viio6/iv` expands to D-double-flat, B-double-flat and G-flat, and the span writes C-sharp, A-sharp and F-double-sharp: the label's own diminished triad in first inversion, nineteen stack-of-fifths positions sharpward, which is one enharmonic comma plus one chromatic semitone. Measured from the E-flat the corpus states as the local tonic, that surface crosses the note field and no name is available. The smallest next action is a renotated-reading adjudication of twelve fifths composed with a score surface, which the converter does not currently compose. |

The thirteen Schulhoff *Suite dansante en jazz* chords the owner excused until 2027-01-01 were not touched. The disposition pipeline reports names for seven of them, as it did on 2026-08-07; the tool has no notion of the excusal and those names are not adopted.

## Count movement

| Measure | Before | After |
|---|---:|---:|
| Actual chord annotations named | 240,008 | 240,012 |
| Exact-surface residue | 22 | 18 |
| Residue less the owner-excused Schulhoff chords | 9 | 5 |
| Works in which every actual chord is named | 1,271 | 1,275 |
| Harmonic identities described | 240,016 | 240,018 |
| Works in which every harmonic identity is described | 1,276 | 1,278 |

Thirty-one tokens changed state in all: four gained a name, twenty-seven were renamed, and none lost a name. Named coverage is 99.99% of 240,030 actual chords and 99.38% of 1,283 works.

Twenty-two of the twenty-seven renamings are improvements of the same shape. Nine drop a tilde, which marked an inferred enharmonic renotation the corpus no longer needs once the surface carries the score's own spelling — `~My@Si:m3³/Fa` becomes `Fa@Si:m3³/Fa` and `~Ty@Fi:m3³/Do` becomes `So@Di:m3³/So`. Thirteen replace a double-flat or double-sharp syllable with a plain one, which is the same correction seen from the other end: `Ti3+Fe` becomes `Mi:Ti3+4`, `My:Ti+Ra,Fe/So` becomes `Fa:Ti+Di,4/So`. In every case the new name is shorter, or plainer, or both, and in every case it is the name of the notes the composer wrote.

## Failure classes after the pass

| Exclusive failure class | Unnamed chords |
|---|---:|
| Tonal event unresolved | 5 |
| Published-function shape mismatch | 4 |
| Scale or unnotated tonal-event review | 4 |
| Potential JiMS no-legal-name | 3 |
| Harmony-to-score alignment review | 2 |

The potential-JiMS-grammar-gap class is empty for the first time: its one chord was Medtner Op. 48 No. 2 m. 116, and the gap was never in the grammar but in the surface. The tonal-event-evidence-re-audit class is empty as well.

## Honest anomalies

Five of the thirty-one changed tokens fall inside fitted trail passages — the Bartók chord, one Grieg Op. 68 No. 3 chord, and the three Ravel Jeux d'eau chords — and the trail layer nonetheless rebuilt byte for byte identically, with SHA-comparable digest unchanged. That is expected rather than surprising, because a trail's token string records stations on the stack of fifths rather than JiMS chord names, but it is worth stating that the check was made rather than assumed.

Two source locations carry two adopted score-surface records each, at J. S. Bach BWV 1002 Double m. 27 and Schumann Op. 39 No. 10 m. 25. The converter applies whichever stands last in the file. Both pairs were superseded by this pass and now agree member for member, so the duplication is currently harmless; it is a latent hazard and should be collapsed to one record per location the next time those records are touched.

The Liszt Vallée d'Obermann chord at m. 87 keeps the name `Fa@Re:m3³/Fa` across the supersession. That is not an oversight: its superseded surface spelled the fourth member G-flat and the staff spells it F-sharp, and the analytical-root operator's name happens to be the same either way, because the stack it names is the same stack. The record is corrected because the surface was false, not because the name was.

This pass makes no claim about the twenty-nine ruling-8a corrections that survive the test beyond the test itself: it verifies that every one of their corrected members is a note class the score writes, and it does not re-open the question of whether the correction was the right correction to make.

## Reproduction

- The check: `python3 -m pytest tools/tests/test_tims_to_jims_surface_check.py -q`, twelve tests, written red first against a module that did not exist.
- The corpus sweep: the `surface_check` command line above.
- The disposition pipeline over the residue: `python3 -m tools.tims_to_jims.dispose --source-root <corpus> --chain-detail ./Temp/data-chain-audit/detail.json --adjudications research/tims_to_jims/adjudications.json --evidence-scan research/tims_to_jims/reports --evidence-scan ./Temp --on-judgement continue`.
- The authority: the full reconversion command recorded in `data-chain-audit.md`, followed by the harmonic-surface analysis, the work-failure audit, the data-chain audit, and the trail layer, in that order.
