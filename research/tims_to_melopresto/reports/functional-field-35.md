<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# The functional-naming field, from 21 classes to 35

project ruling of 2026-08-08: the 21-class limit on functional (shape-based) chord naming is obsolete, because the chord-naming namespace has been 35 classes since the ruling of 2026-08-05. Sixty-three chords that the corpus was calling "no function can be assigned to these notes" are ordinary harmony, and now carry the functional names they always deserved. Nothing else in the corpus changed.

## What the limit was, and why it produced wrong names

The note-class field is a stretch of the stack of fifths, measured in `nGen` from Re at zero. The 21-class inner field runs from Fe at -10 to Ty at +10. The extended 35-class field, adopted on 2026-08-05, runs from Fu at -17 to Tw at +17, adding seven double-flats (vowel `u`) below and seven double-sharps (vowel `y`, or `w` where the single-sharp already took `y`) above.

That 2026-08-05 ruling deliberately widened only the spelling namespace and the `?@notelist` gate, leaving functional naming on the inner field. The comment recording the choice said so in as many words: functional naming and the kernel keep the 21-class scope. It was a conservative choice at the time, and it became the sole obstacle in front of a class of perfectly ordinary chords.

The mechanism is the ingestion fold. Folding by twelve fifths is an enharmonic respelling, used to bring a source position into a field that cannot otherwise hold it. It is interval-preserving only when every member of a chord folds by the same amount. Where one member of a chord sat outside the inner field and the rest sat inside, folding that one member alone would have changed the intervals the source states, so the adapter refused the whole chord with `legacy-source-field-crossing-changes-lattice-intervals`. Refusing was the honest answer available at the time: the alternative was to publish a name built on corrupted intervals.

Schulhoff's *Suite dansante en jazz*, Fox-trot m. 50 is the case that made the point. The corpus states `V7(139)/bIV` in E, note classes (-11, -9, -8, -5) with the analytical root and bass at -9. That is an ordinary dominant seventh on De — De, Me, Se and Tu — and the only thing wrong with it was the seventh sitting at -11, one single position past the old edge. On the inner field the normalizer could only reach it by folding that seventh up twelve fifths, which yields `De:So5+My`: a different chord. So the adapter refused, the chord fell through to rule 17, and the corpus recorded `?@DeMeSeTu` for a dominant seventh.

## What changed

The chord-naming layer can now work on either field. `tables.extended_field()` is a context in which `in_scope`, `class_name`, `class_ngen`, and the ingestion fold all measure by the extended bounds; outside it every one of them measures by the inner field exactly as before. The grammar admits the extended class names wherever a note class may appear in a functional name — application base, tail adjunct, bass — which it previously refused.

The widened field is reached at one place only: the rule-17 gate, in `functional_name_on_the_extended_field`. Rule 17's primary meaning is that no function can be assigned to these notes on the available evidence. Where a function *can* be assigned, the `?@` name is simply the wrong name, so a successful functional naming on the extended field takes precedence over the gate — including over an adopted documented-nonfunctional adjudication, whose stated premise is the very thing this falsifies.

Three conditions keep it from disturbing anything already settled.

- It runs only at that gate, after every evidence-based repair has had its turn. A chord the score has already respelled keeps the name the score gave it.
- It accepts only a name reached with no fold at all, so the source's stated spelling survives intact rather than being respelled inward.
- It fires only where the inner field was genuinely the blocker, meaning where the inner field yields no unfolded name of its own.

That third condition is what preserves project ruling 13b of 2026-08-06. A chord that names cleanly on the inner field and was nonetheless adjudicated documented-nonfunctional was adjudicated on its musical merits — a string of non-tertian notes must not be presented as a functional role — and the obsolete field limit had nothing to do with it. Those adjudications stand untouched.

## Two designs that were tried and rejected, with the evidence

The first attempt made the extended field the default for the whole naming layer. It was wrong, and the corpus said so: 220 chords that already carried correct names silently acquired different, worse ones. `Ra:Do7`, an ordinary seventh, became `Ra:Do3+Fy,7`. `Mi:So7/Re` became `Fe:So7/Mu`. The reason is that widening the field widens the candidate search as well as the reachable spellings, so the search began preferring double-accidental readings over clean inner-field ones that were already right. Widening the reachable spellings is the goal; re-picking settled names is not.

The second attempt retried on the extended field at the adapter, immediately after the field-crossing refusal. That was better — nothing was lost or gained — but it still renamed 201 chords, because those chords had been rescued downstream by score-spelling repair, recentering, and renotation, all of which read the actual notated score. Retrying at the adapter pre-empted real score evidence with raw label arithmetic. Score evidence is the better evidence, and it must go first.

Only the third design, the gate, leaves the rest of the corpus alone.

## Result

Sixty-three chords moved from a documented-unknown name to a functional one, in eleven subcorpora: Bartók's bagatelles (14), Grieg's lyric pieces (14), Liszt's *Années de pèlerinage* (14), Medtner's tales (8), Schulhoff's suite (4), Ravel's piano music (3), the ABC quartets (2), and one each in Beethoven's piano sonatas, Chopin's mazurkas, C. P. E. Bach's keyboard works, and Rachmaninoff's piano music.

Many are plain harmony that should never have carried a documented-unknown name.

| Location | Was | Now | What it is |
| --- | --- | --- | --- |
| Schulhoff, Fox-trot m. 50 | `?@DeMeSeTu` | `De:So7` | a dominant seventh |
| Beethoven, Op. 31 No. 2, m. 99 | `?@FyLiDiMi` | `Fy:m3³` | a diminished seventh |
| C. P. E. Bach, Wq 117/13 m. 6 | `?@RaFeLuDu` | `Ra:m3³` | a diminished seventh |
| Ravel, *Jeux d'eau* m. 68 | `?@LeDeMuSe` | `Le:Ti7` | a half-diminished seventh |
| Bartók, Op. 6 No. 11 m. 56 | `?@SeTuRa` | `Se:Mi5` | a minor triad |
| Beethoven, Op. 18 No. 6 m. 24 | `?@MySyTy` | `My:Do5` | a major triad |
| Rachmaninoff, Op. 42 var. 19 m. 10 | `?@RiFyLi` | `Ri:Fa5` | a major triad |

Nineteen documented-unknown names remain, across eleven distinct spellings. They are the ones the widened field does not reach, which is to say the genuinely non-functional ones — `?@FyTyRy` five times, `?@MiFiLaDi`, `?@TeRaMiSo`, `?@LiDiMiSo` and `?@FaLeTiRe` twice each, and six singletons.

Corpus totals are unchanged: 240,029 of 240,030 actual chord annotations named, 1,282 of 1,283 works completely named, and the one remaining unnamed chord is still Schulhoff's Waltz m. 25, which needs the 1931 engraving and is held until 2027-01-01. What changed is not how many chords have names but whether 63 of those names told the truth.

## The superseded adjudications

Sixty-three adopted `documented_nonfunctional` adjudication records now state a premise that is false: that no functional JiMS name is available. They are left in place rather than rewritten, because they are the honest record of what was decided when it was decided, and the project logs corrections as new events rather than editing history. The pipeline supersedes them at the gate, and this report is the record of why. Nineteen such records remain both adopted and true.

## Verification

```
python3 -m pytest tools/tests -q                       # 1,545 passed
python3 tools/check_tims_to_jims_data.py --mode incremental
MELO_CARGO_DENY_NETWORK=1 tools/check_split_readiness.sh   # CHECK-002
```

The narrow oracles are `tools/tests/test_chord_normalizer_field_extension.py`, which pins the two-field machinery, the Fox-trot chord naming as `De:So7` with no fold, the supersession at the gate, and the fact that a chord the inner field already names is never superseded; and `tools/tests/test_tims_to_jims_nonfunctional_precedence.py`, which was already in the tree and still passes unchanged, proving ruling 13b survived.

The broad gate is the full corpus reconversion. The chord-token diff against the previous authority is 63 renamed, 0 lost, 0 gained, 284,394 identical. The trail layer rebuilds byte for byte identically.

```
python3 -m tools.tims_to_jims.convert_dcml \
    --source-root ./local-corpora/distant_listening_corpus \
    --authority-root ./local-corpora/_derived/canonical \
    --summary-output research/tims_to_jims/reports/dcml-conversion-summary.json \
    --tonal-event-evidence ./local-corpora/_derived/tonal-event-evidence.json \
    --adjudications research/tims_to_jims/adjudications.json
```

## What this does not touch

The kernel's own note scope is unchanged. `NGEN_MIN`, `NGEN_MAX`, and `CLASS_NAMES_M5` keep their values and still describe a real 21-class inner field, which is what `Specs/JiMS_MIDI_Spec.md` section 3.1 specifies for the instrument. This ruling governs chord naming, and the widening stops there.

Two further callers of the rule-17 gate were left alone deliberately. `tools/tims_to_jims/linear_span_census.py` and `tools/tims_to_jims/dispose.py` both ask what name a chord would take, for reporting rather than for writing the corpus; the disposition pipeline reaches functional naming by its own separate route. Wiring the widened field into those two is a small, separate piece of work with no effect on any published name.
