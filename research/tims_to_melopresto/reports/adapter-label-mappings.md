<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Reviewed Adapter Label Mappings: `vii`, `#vii`, and `II`

**Date:** 2026-08-04. **Workstream:** `TiMS_to_JiMS`. **Authority:** these are project decisions under JiMS naming rule 15 (shape roots carry function and are never guessed), adjudicated by Jim Plamondon on 2026-08-04 from the evidence below. The implementation is the `_REVIEWED_OWNER_MAPPINGS` table in `tools/tims_to_jims/dcml.py`, applied only after every existing deterministic and mixture rule has declined, and only to the exact label families reviewed here.

## The population

After the `@`-operator corpus reapplication, the `adapter_function_mapping_missing` failure class held 510 chords across 153 works — the largest residual class, and the first failure in 134 of the 226 incompletely named works. Evidence extraction showed the class collapses without remainder into three label families: `vii` (301 tokens), `II` (172), and `#vii` (37); every one of the 58 distinct source symbols is a figured-bass variant of these three bases.

## Family `vii` — the subtonic minor triad (301 tokens)

All 301 tokens stand in La-mode with the published root on So, the natural seventh degree, sounding a minor triad So–Te–Re (plus sevenths and figures). No La-mode degree supplies this chord; its foreign note is Te. Chain analysis (consecutive same-family tokens collapsed) shows entries from applied dominants of vii (28 chain-entries: `V7/vii`, `V65/vii`, `V2/vii`), adjacency to the Te-bearing `bII` Neapolitan region on both sides, and exits led by V (75 of 218 chain-starts), then `#vii` (28), i (24), iv (16). The largest single cluster is Frescobaldi's Fiori Musicali (55 tokens, liturgical organ repertory bound to chant), with Mendelssohn quartets (59) and Beethoven sonatas (30) carrying the later Romantic-mixture usage.

**Decision (1a): shape `Re`, borrowed from Mi-mode (Phrygian) — `So:Re5` / `So:Re7`.** This is naming rule 16 applied exactly as the established `iv`-in-Do-mode → `Fa:Re5` precedent: Mi-mode is the parallel mode whose single differing note (Te for Ti) is the note that makes the triad minor, and degree 7 of Mi-mode is Re. *A Cadence of Change* (v9, §5) supports the reading twice: Phrygian persisted precisely where repertory is bound to chant, matching the Frescobaldi cluster; and the Phrygian semitone-above-final has its common-practice structural counterpart at the approach to the dominant, matching the exit-to-V plurality. The tonicized-local-tonic alternative (`So:La5`) was considered and declined: it would introduce a new "local tonic shape" principle, and the exit behavior — straight to the home dominant rather than cadencing in its own region — reads as positional mixture within a persisting modal field, the paper's frame.

## Family `#vii` — the raised-leading-tone minor triad (37 tokens)

All 37 tokens stand in La-mode with the published root on Si, the raised leading tone, sounding a minor triad Si–Ti–Ri. The behavior is whole-triad chromatic planing: entries from i (7), exits to i (12) ahead of everything else — the tonic minor triad La–Do–Mi slid one chromatic step down and back. The tokens cluster in late chromatic repertory (Rachmaninoff 12, Bartók 6, C. P. E. Bach 4).

**Decision (2a): shape `La` — `Si:La5`.** The tonic-minor shape standing one chromatic step below the tonic states the observed neighbor motion on the face of the name. No mode borrow is claimed, correctly: no diatonic mode owns a triad on a raised seventh, and per *A Cadence of Change* the raised seventh is positional cadential apparatus, not a scale degree.

## Family `II` — the major supertonic triad (172 tokens)

Major triads on degree 2: root Re in Do-mode (135 tokens) and root Ti in La-mode (37). Tonicized on entry (`V7/II`, `viio6/II`); exits split between the dominant zone (V and vii°, about 38%) and a melt into the minor supertonic `ii`/`ii6` (about 29%) on the way to V — dominant-preparation behavior by either route. The seventh-figured members of this family (`II7`, `II65`…) were already mapped to the dominant shape by the pre-existing seventh-figbass rule; this decision extends the same judgment to the plain, 6, and 64 triads.

**Decision (3a): shape `So` in both modes — `Re:So5` / `Re:So7` and `Ti:So5`.** The convergence case: the applied-dominant reading (V of V) and the rule-16 borrow reading (degree 2 carries a major triad only in Fa-mode, whose second degree is So) independently yield the same shape.

## Scope discipline

The table maps exactly the four reviewed keys — (natural 7, La-mode, minor), (raised 7, La-mode, minor), (natural 2, Do-mode, major), (natural 2, La-mode, major) — and nothing else. Label families outside it remain contested and unnamed rather than guessed; quality outliers inside the families (about 30 tokens whose exact member sets do not fit the shape) are refused honestly by the normalizer downstream. Corpus results of the rerun under these mappings are reported in `work-failure-audit.md` and the conversion summary.

# The additions of 2026-08-07

**Date:** 2026-08-07. **Authority:** the project's standing instruction of that date — where the problem and its remedy are both known and within reach, act. Two chords stood blocked, and the record on both said the blocker was a missing shape mapping. On inspection one of them was, and one of them was not; both statements are set out below, because the second is a correction to this project's own diagnosis rather than a new decision.

## Family `bvii` — the doubly-lowered subtonic minor triad (3 tokens)

**Decision: shape `Re`, borrowed from Mi-mode — the same shape the reviewed `vii` family carries.** The key added to the table is (lowered 7, La-mode, minor).

The Digital and Cognitive Musicology Lab annotation standard says that a Roman numeral states the chordal root and that its case states only whether the chordal third is major or minor. Reading `bvii` mechanically therefore yields a minor triad whose root is a chromatic semitone below the natural seventh degree, and nothing about the shape. The standard cannot settle this on its own, and the reviewed decisions of 2026-08-04 already show why: `vii` and `#vii` sit on the same degree with the same triad species and take different shapes, so an accidental is not free to be ignored.

What settles it is the staff, at the one chord where the family blocks a name. Beethoven, Quartet Op. 59 No. 1, first movement, m. 163 carries the label `bvii6` in F minor. Its machine expansion spells E-double-flat, G-double-flat and B-double-flat. The corrected surface adopted on 2026-08-06 from the corpus note table moves every member seven stack-of-fifths positions sharpward — the chromatic semitone — because the staff sounds G-flat, D-flat, E-flat and B-flat in the annotated span and none of the double flats at all. The three corrected members are E-flat, G-flat and B-flat with G-flat in the bass: the subtonic minor triad So–Te–Re in first inversion, which is exactly the sonority the reviewed `vii` family names. The label's second lowering is an artefact of the expansion, not a sounding fact, so the family that the chord actually belongs to is `vii`, and it takes `vii`'s shape. The chord names `So:Re5/Te`.

**This is a judgement, not a mechanical reading.** The standard does not say that a `bvii` label takes the `vii` shape, and it would be wrong to generalize from one chord to a rule about triads on the doubly-lowered seventh degree in the abstract. The mapping is adopted on the narrow ground that the corpus holds three tokens in this family and that at the only one where the family decides a name the staff shows the numeral's second flat is not sounded. The other two, Bartók, Bagatelle Op. 6 No. 11, mm. 2 and 4, carry adopted documented-nonfunctional names already (`?@MiFiLaDi`); the mapping changes their recorded shape-root evidence from contested to reviewed and leaves their names untouched, because the label's own expansion still fits no Re-shaped stack and no functional name becomes available. If a future corpus adds a genuine triad on a doubly-lowered seventh whose staff bears the label out, this entry should be re-examined rather than relied on.

## Chopin, Mazurka Op. 56 No. 3, m. 186 — not a missing mapping

The residue walk of 2026-08-06 parked this chord with the finding that "the published function of a diminished chord with a lowered second applied to the flat second degree has no reviewed JiMS shape mapping". **That diagnosis was wrong, and no mapping was needed.**

The adopted score surface at this chord is C, E-flat, G-flat and A-natural, with the published analytical root C and the bass E-flat, confirmed by the Schlesinger first edition. Those four notes spell a stack of three minor thirds — A-natural, C, E-flat, G-flat — so the chord is ordinary symmetric material, and the general `@` analytical-root operator (`analytical-root-operator.md`) exists precisely to name it: the published root travels on the left of the `@`, the written stack base on the right. A shape root is therefore not merely unnecessary here, it would be wrong: naming rule 15 gives a symmetric set no shape root, because generating the stack from the analytical root silently rotates the spelling.

What actually blocked the chord was a second gate inside the symmetric path. `score_established_symmetric_row` re-derives the exact surface from the annotated span, and it refused because two of the four members sound only within one quarterbeat beside that span. Both of those members are already carried by an owner-adopted `score_surface` adjudication built member by member from the corpus note table under the rebuild rule, which admits exactly that one-quarterbeat neighbourhood (project decision 2a of 2026-08-05). The adjudication had already passed the gate the symmetric path was re-applying. The fix is to accept an adopted score surface as score-established when the span alone cannot re-derive it, and to read the contiguous stack base off the adopted members; it is implemented in `tools/tims_to_jims/score_spelling_repair.py` and reported by the distinct status `adjudicated_established_symmetric_surface`. The chord names `La@Fi:m3³/Do` — the published analytical root C, the engraved stack from A-natural, and the bass E-flat, which is Leichtentritt's applied dominant tonicizing D-flat as the Neapolitan of C.

**This part is a mechanical consequence of rules the project had already adopted**, not a new judgement: every clause it relies on — the rebuild rule's one-quarterbeat admission, the `@` operator, and rule 15's refusal of a shape root to symmetric sets — was already in force. The only decision was to stop applying one of them twice. Because a functional name is now available, the rule-17 documented-unknown name `?@DoMeFiLa` that the disposition pipeline had proposed for this chord is barred, exactly as rule 17 requires.

Ten rows corpus-wide take the new path. Nine keep the name they already had, six of them because they were already named by a later route and three because an owner-adopted documented-nonfunctional adjudication outranks a machine-derived functional name (project ruling 13b of 2026-08-06): Beethoven Op. 18 No. 3 second movement m. 87 keeps `?@ReFaSiTi`, and the two Schubert *Winterreise* No. 4 chords keep `?@FaLeTiRe`. The tenth is the Chopin chord. Rows the span can still establish are untouched, which is locked by a regression test.

## Nothing else was mapped

No other label family was mapped, and none of the twenty-three chords still open on 2026-08-07 was found to need one. The scope discipline above stands unchanged: five reviewed keys now, and nothing else.
