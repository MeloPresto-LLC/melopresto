<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# The Final Five: The Last Open Chords in the Chord-Naming Residue

**Date:** 2026-08-07. **Workstream:** `TiMS_to_JiMS`. **project instruction:** resolve the last five open chords, each of which had a known route and none of which needed an project ruling; the standing instruction governs, that where the problem and its remedy are both known one acts, and that a prior park or refusal is superseded wherever the staff plus the tonal context support a valid JiMS (Jim's Music System) name under current machinery.

## Bottom line

All five are now named. The residue of unnamed exact surfaces falls from 18 to 13, and every one of the 13 that remain is a chord of Schulhoff's *Suite dansante en jazz*, which the owner excused from all further consideration until 2027-01-01. **Every chord in the Distant Listening Corpus that the owner has not excused now carries a JiMS name.**

Two published engravings were read by eye at 600 dots per inch, and both reversed the expectation the task carried, in the same way and for the same reason. One new evidence rule was implemented, the arpeggiation admission, with an explicit fence that stops it reaching past the figure it lives in. One new composition of two existing mechanisms was implemented, a score surface that carries the frame its membership is measured in. Two locations that had been carrying duplicate adopted records were collapsed to one record each.

| Chord | Route | Outcome |
|---|---|---|
| J. S. Bach, BWV 1003, Andante, m. 20 | engraving read, member dropped | `~La:So3+Le/Di` |
| W. F. Bach, Sonata F. 1, Minuetto, m. 27 | engraving read, member dropped | `~La:So3+Le/Di` |
| Medtner, Skazka Op. 26 No. 3, m. 48, first onset | arpeggiation admission | `Me:So3+7` |
| Medtner, Skazka Op. 26 No. 3, m. 52, first onset | arpeggiation admission | `Me:So3+7` |
| Medtner, Skazka Op. 34 No. 2, m. 24 | score surface composed with a frame shift | `Re:Ti5/Fa` |

A leading tilde (`~`) in a JiMS name records that the chord's analytical root — the lattice note the chord analytically stands on — does not itself sound.

## The two Bach chords, and what the engravings actually showed

Both chords carry a label of the same shape, `V6(b2)` applied to another degree: the J. S. Bach is `V6(b2)/ii` and the W. F. Bach is `V6(b2)/iv`. In both, the parenthesised `b2` is a lowered second above the chord's root, standing in place of that root, and in both the corpus's machine expansion of it lands on a double flat — B-double-flat in each case — which crosses the note field and leaves the chord unnameable.

The task's expectation was that the engraving would show the flattened second not sounding, so that it could be dropped as a member under project ruling 4a of 2026-08-06 (a score-surface adjudication may carry `dropped_members_relative` where an authoritative-engraving adjudication stands at the same location), with a 2022 dissertation by Munoz reading it as a linear appoggiatura as the published support. The printed pages say something different, and they say it identically in both works.

### J. S. Bach, Sonata No. 2 in A minor for solo violin BWV 1003, third movement Andante, m. 20

Edition read: the Bach-Gesellschaft Ausgabe, *Johann Sebastian Bach's Werke*, sixth volume of the *Kammermusik*, *Sechs Sonaten für Violine*, edited by Alfred Dörffel, Breitkopf und Härtel, Leipzig, November 1879, plate B. W. XXVII. (1), printed page 24. The International Music Score Library Project, which lists this as its first complete score, now serves its files behind an automated bot-check, which I did not attempt to defeat; the same public-domain engraving was read instead from the Internet Archive's copy of the Bach-Gesellschaft Ausgabe. The movement is engraved complete on one page in nine systems. The target is the second measure of the seventh system, located by detecting the staves and the barlines programmatically and matching the printed events against the corpus note table.

What beat 1 prints is exactly two notes, a double stop: an upper **B-flat**, written with a single flat and carrying the tie that arrives across the barline from the identical B-flat that ends the previous measure, over a lower **C-sharp**, written with a sharp. On the second half of the beat the upper voice falls to A over the same C-sharp, which is the appoggiatura resolving onto the chord's root.

So the flattened second is not the member to drop, because it sounds. It is engraved B-flat, seven stack-of-fifths positions sharpward of the expansion's B-double-flat, which is the ordinary `note_class_counterpart` respelling this corpus already prescribes and applies elsewhere. The member the engraving shows absent is the labelled **E**, which appears nowhere on that beat; the only E in the measure is its final sixteenth, well outside the annotated span.

### W. F. Bach, Keyboard Sonata in C major F. 1, second movement Minuetto, m. 27

Edition read: Wilhelm Friedemann Bach, *Sonata VIII* in C major, edited by Friedrich Blume, *Nagel's Musik-Archiv* No. 156, Adolph Nagel's Verlag, 1941, printed page 16. No download was needed and the bot-check was never an obstacle, because this is the very engraving the corpus encoding was made from: the MuseScore file's own metadata names International Music Score Library Project file 3838 as its source, and the corpus ships that scan locally at `wf_bach_sonatas/pdf/IMSLP03838-WF_Bach_Sonata_VIII_-_F1.pdf`. The corpus encodes Minuetto I and Minuetto II as a single 42-measure movement, so the target is local measure 11 of Minuetto II; it was located by detecting the six systems and their barlines programmatically, and confirmed twice, because the printed rehearsal number 10 stands over the measure whose content matches measure count 28 exactly and the target is the next one.

Beat 1 prints exactly two notes: an upper **B-flat**, carrying the slur that arrives from the identical printed B-flat ending the previous measure, over a lower **C-sharp**, written with a sharp as a half note sounding through beats 1 and 2. Beat 2 falls to A and beat 3 to G, exactly as the appoggiatura reading predicts. This is note for note the same phenomenon as the J. S. Bach chord and it settles the same two questions the same way.

One candidate source was consulted and set aside as inapplicable rather than as evidence. The Dresden manuscript copy of Falck 1 (Sächsische Landesbibliothek Dresden, shelfmark Mus.1-T-17,2, pages 92 to 95, found through Répertoire International des Sources Musicales record 211007075 and fetched over the library's own International Image Interoperability Framework service) transmits the sonata as Allegro, Grave, Vivace, with no Minuetto at all. It is a different version and cannot testify about this measure.

### What was written, and what Munoz's reading is worth

Each chord received one record, of source kind `authoritative_engraving` and status `adopted`, carrying its `score_surface` adoption directly — the shape the Grieg Op. 47 No. 7 records of 2026-08-07 established, where one labelled member was engraved nowhere and dropped while another stood seven positions away and was respelled. That is precisely this case, twice.

- `adj:bwv1003-03-m20-0:engraved-surface` adopts members C-sharp and B-flat, drops the labelled E, and keeps the analyst's silent A as analytical root and the engraved C-sharp as bass.
- `adj:f001-n08b-m27-0:engraved-surface` adopts the same shape in the local A-minor frame.

Both name `~La:So3+Le/Di`.

The Munoz dissertation was verified to exist and to be about this work: Leonardo Jayson Munoz, *Thoroughbass Reductive Analysis Applied to Arranging Bach's Solo Violin Sonata BWV 1003 for Guitar*, University of Toronto, 2022, handle 1807/125096. It is recorded at the J. S. Bach location as `adj:bwv1003-03-m20-0:munoz-2022`, with status `recorded` rather than `adopted`, and the distinction is the point. His reading does **not** license dropping the flattened second from the exact surface, because a JiMS exact surface records what sounds and a sounding appoggiatura sounds; the engraving confirms the note is printed and struck. What his reading does support is the part of the surface that would otherwise look arbitrary: an appoggiatura that displaces a chord's root implies that root, which is why the silent analytical root A is retained even though the violin never plays it inside the annotated span.

## The two Medtner Op. 26 No. 3 chords, and the arpeggiation admission

At Medtner, Skazka Op. 26 No. 3, measures 48 and 52 at the first onset, the evidence was never in doubt. The Édition Russe de Musique first edition (plate R.M.V. 213) had already been read by eye and recorded at both locations, and it shows each measure to be six eighth-note dyads containing no flat, no F in any spelling and no G-sharp. Two of the label's five members are therefore engraved nowhere and drop: the flat fifth, G-double-flat, which would sound as F, and the added sixth, A-flat, which would sound as G-sharp against an engraved G-natural a chromatic semitone below it. What remains is the label's own three-member core — the root C-flat with its major third E-flat and its minor seventh B-double-flat — which is exactly the surface already adopted at each measure's second and third onsets.

What blocked the same record at the first onset was a rule, not the evidence. The third and the seventh are engraved inside the chord's annotated span, as D-sharp and A-natural. The root is not: Medtner's descending arpeggio reaches its B-natural only on the measure's last eighth note, a quarterbeat and a half after the chord's span ends, and the alignment admission adopted on 2026-08-05 (project decision 2a) admits a member only within one quarterbeat of the span.

### The rule, and why it is right

An arpeggio states a harmony across time rather than at an instant. Requiring every member of a labelled chord to sound inside the annotator's span therefore mistakes the notation for the music: the annotator marks where the harmony begins, while the composer spells it out one note at a time. Where a chord's labelled span lies inside a single continuous arpeggiation figure, a member sounding anywhere within that figure counts as sounding, with its own staff spelling.

An **arpeggiation figure** is one unbroken run of single notes in the same voice: every onset in it carries exactly one note, and no silence separates one note from the next.

### The fence, and why the rule cannot over-reach

The figure boundary is the whole of the fence, and it is deliberately mechanical rather than a matter of judgement. A rest ends the run. A chordal attack — any onset carrying more than one note in that voice, which is another chord arriving — ends the run, and belongs to no run on either side of it. A member on the far side of either is not admitted, however close it may be in time. The rule also refuses when two spellings of a member's pitch class sound inside the figure, since that establishes neither; and it abstains entirely when every member already sounds, so it can never displace an ordinary reading.

The tests hold that fence explicitly and were written before the rule existed. `tools/tests/test_tims_to_jims_arpeggiation_admission.py` contains, among fifteen tests, one that removes the notes at a single beat so that a rest separates the root from the figure and asserts refusal; one that adds a second note attacking with the run so that a chordal attack separates them and asserts refusal; one that asserts a doubled onset belongs to no figure at all; and one that asserts abstention when nothing needs admitting.

### What was written

Each location received one record of source kind `authoritative_engraving` and status `adopted` — the engraving witness it needs in order to drop a labelled member already stood there — adopting the same three-member core, root and bass as its two siblings in the same measure, and dropping the flat fifth and the added sixth explicitly. They are `adj:op26n03-m48-0:arpeggiated-surface` and `adj:op26n03-m52-0:arpeggiated-surface`. Both name `Me:So3+7`, which is the name their siblings already carry, so each measure now reads consistently across all three of its onsets.

Both emitted chords are marked `adjudicated_score_surface_admitted_by_arpeggiation` and carry medium confidence, exactly as the alignment admission marks its own results.

## The Medtner Op. 34 No. 2 chord, and two mechanisms composed

At Medtner, Skazka Op. 34 No. 2, m. 24, the score writes the label's own diminished triad — unaltered in shape, still a diminished triad, still with the same root, third and fifth relationships — nineteen stack-of-fifths positions sharpward of where the declared frame expects it. Measured where the frame says, the triad spells D-double-flat, B-double-flat and G-flat, crosses the note field, and cannot be named. Measured nineteen positions over, the same triad spells C-sharp, A-sharp and F-double-sharp, and those are exactly three of the four note classes the annotated span sounds.

The staff decides this and nothing else does. Sweeping every frame from twenty-four stack-of-fifths positions below the local tonic to twenty-four above, **nineteen is the only shift under which all three members are note classes the score actually sounds here**, and under that shift the bass, A-sharp, is also the lowest sounding note of the span. That uniqueness is asserted as a test rather than as a claim, in `tools/tests/test_tims_to_jims_surface_frame_shift.py`.

Naming it therefore needs two mechanisms the converter has always had separately and never composed. A `renotated_reading` moves the frame a chord is measured in and leaves the label's membership alone. A `score_surface` replaces the membership and leaves the frame alone. So `score_surface` now takes an optional `shift_ngen`, used in the same sense `renotated_reading` already uses it: the adopted membership is measured in the shifted frame.

Two things keep that honest. First, the shift here is not a multiple of twelve, and the difference is real rather than cosmetic: twelve positions respell the same pitches enharmonically, while nineteen is a re-measurement of the frame, so the test that matters is not enharmonic equivalence but whether the score sounds every member — which, uniquely at nineteen, it does. Second, the validator fences the field to a nonzero integer within twenty-four positions either way, the range the corpus's own frame searches already use, so that a typo cannot silently relocate a chord to an arbitrary corner of the lattice.

The record is `adj:op34n02-m24-3_8:renotated-surface` and the chord names `Re:Ti5/Fa`. It supersedes the three recorded refusals standing at that location, whose common reason was that no chromatic-semitone neighbour class of any member sounds in the span. That was true, and beside the point: the members needed no neighbour substitution at all, only the right frame to be measured in.

The corpus's own staff checker was taught the same lesson. `tools/tims_to_jims/surface_check.py` now applies a record's shift before testing it, because a shifted surface tested in the declared frame is reported false for saying exactly what the score says.

## No other location changed result kind

The converter's before-and-after counters, taken from full reconversions of the whole corpus at both ends, account for every change:

| Counter | Before | After | Change |
|---|---:|---:|---:|
| `result:Named` | 240,012 | 240,017 | +5 |
| `result:Unparseable` | 18 | 13 | −5 |
| `result:InsufficientInterpretation` | 2,837 | 2,837 | 0 |
| `adjudicated_score_surface_applied` | 237 | 242 | +5 |
| `adjudicated_surface_frame_shift:Named` | 0 | 1 | +1 |
| `arpeggiation_admitted_surface` | 0 | 11 | +11 |
| `adjudications_attached` | 648 | 654 | +6 |
| `score_spelling:folded_spelling_not_established_by_score` | 59 | 54 | −5 |

Exactly five tokens changed result kind, and they are the five this work was pointed at. The chord-token count (242,867), region count (6,853) and work count (1,283) are unchanged. The `score_spelling` movement of five is the same five chords leaving that path for the adjudicated-surface path.

The one line that deserves explanation is `arpeggiation_admitted_surface`, which counts 11 rather than 2. Two are the new Medtner records. The other nine are adopted surfaces that already existed and already named, at four Beethoven quartet locations, four Debussy *Passepied* locations and one Mahler *Kindertotenlieder* location; each of them turns out to rest on a member that sounds only inside its arpeggiation figure. They keep their names — `Re:Ti3+Fi,7/La`, `Ri:Ti+Ra,5,Le/Do` twice, `Di:m3³` twice and `~De:Fa+Li,Di,Ri,Fi/Do` four times — and the only change is that each now says which warrant it rests on and carries medium confidence instead of high. That is a refinement of honesty rather than of coverage, and it is reported here because it is a real change to nine tokens outside the five.

## The duplicate adopted records, collapsed

Two locations carried two adopted `score_surface` records each, and the converter silently used whichever stood last in the file.

- Bach, BWV 1002, Double, m. 27: `adj:bach_solo-BWV1002_08_Double-mc29-mn27-onset1/2:corrected-expansion` and `adj:bwv1002_08_double-m27-1_2:note-table`.
- Schumann, Op. 39 No. 10, m. 25: `adj:schumann_liederkreis-op39n10-mc25-mn25-onset1/4:corrected-expansion` and `adj:op39n10-m25-1_4:note-table`.

The two records at each location agreed: identical root, identical bass, and memberships differing only in list order, which the converter sorts anyway. So nothing turned on which one won, and nothing turns on the repair. In each pair the earlier record is one the supersession pass of 2026-08-07 had already declared superseded — its claim opens with the word SUPERSEDED — but it had been left carrying its adoption, so it remained a second live authority. Each is now demoted to a recorded historical claim, keeping its provenance while leaving exactly one adopted surface at each location. The surviving record is in both cases the one the converter was already using, so no emitted name changed.

## New corpus totals

| Result | Chords | Share of 240,030 actual chords |
|---|---:|---:|
| Exact surface named | 240,017 | 99.99% |
| Exact surface unnamed | 13 | 0.01% |

| Result | Works | Share of 1,283 works |
|---|---:|---:|
| Every actual chord receives an exact JiMS name | 1,279 | 99.69% |
| At least one actual chord remains unnamed | 4 | 0.31% |

All 13 unnamed chords, and all 4 incompletely named works, are Schulhoff's *Suite dansante en jazz*.

## Honest anomalies

1. **Two of the five new surfaces are flagged by the corpus's own staff checker, exactly as their siblings are.** `surface_check` reports the two Medtner Op. 26 No. 3 records as `asserts_class_the_score_never_writes`, taking the count from 21 to 23. The records adopt C-flat, E-flat and B-double-flat, while the score writes those pitches as B, D-sharp and A. This is not new and not peculiar to them: the four sibling records at the same two measures, adopted on 2026-08-07, carry the identical verdict, and the supersession pass of that day deliberately left seven such records standing because respelling them to the staff's own spelling would cost the corpus a name — the sharp-side spelling receives no legal name in the frame the local key supplies. The new records are consistent with that settled position rather than departing from it, but they do inherit its open question.

2. **The converter's arpeggiation naming path fired nowhere.** The admission is wired into the converter one step after the alignment admission, so it can only act where nothing else named, and across the whole corpus it named nothing: the counter `arpeggiation_admitted:Named` does not appear. The rule's load-bearing use in this pass is the evidential one — establishing that a member sounds, which is what licenses the surface records — and that use fired 11 times. The naming path is tested in isolation and is genuine machinery, but it is honest to record that it currently changes no chord by itself.

3. **The International Music Score Library Project is no longer directly fetchable.** Its file URLs now return an automated bot-check with a CAPTCHA. I did not attempt to defeat it. Both engravings were obtained by other legitimate routes, one from the Internet Archive and one from the copy the corpus already ships, but future engraving work should expect to need such routes.

4. **The authority still does not pass `--mode final`.** Validation reports errors only on the Jazz Harmony Treebank and Rock Corpus partitions, which lack `application_base_ngen` because they were converted before that field existed; none falls on a Distant Listening row. Their reconversion was deferred by the owner on 2026-08-07 until the Distant Listening residue reached zero. With the residue now at zero outside the excused Schulhoff chords, that condition is close to met and the deferral is worth revisiting.

## Reproduction

```
python3 -m tools.tims_to_jims.convert_dcml \
    --source-root  ./local-corpora/distant_listening_corpus \
    --authority-root ./local-corpora/_derived/canonical \
    --summary-output /tmp/final-five.json \
    --tonal-event-evidence ./local-corpora/_derived/tonal-event-evidence.json \
    --adjudications research/tims_to_jims/adjudications.json
```

The new evidence rule is `tools/tims_to_jims/arpeggiation_admission.py`, with its test oracle at `tools/tests/test_tims_to_jims_arpeggiation_admission.py`. The composed frame shift is tested at `tools/tests/test_tims_to_jims_surface_frame_shift.py`. Both were written red-first.
