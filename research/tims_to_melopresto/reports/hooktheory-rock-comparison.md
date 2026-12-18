<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# HookTheory and Rock Corpus JiMS comparison

## Outcome

The new Sheet Sage HookTheory front end, the adapter that translates one source format into JiMS, converts the complete preregistered overlap of 120 Rock Corpus song identities without treating HookTheory as a performed-note transcription. The overlap contains 122 HookTheory artist/song slugs, because `Don't Worry Baby`, `Hey Jude`, and `Losing My Religion` have duplicate legacy artist slugs; these are consolidated into 120 work identities. The resulting restricted partition contains 261 excerpts and 3,779 harmony events. `Redemption Song` is the one overlap identity with no HookTheory harmony annotation.

JiMS names 3,706 of the 3,779 HookTheory harmony events, or 98.07%. It returns 69 `Underdetermined` results and four `Unparseable` results. No refusal is hidden as a success. The converted rows validate under the canonical incremental authority checker. Their pitch-class membership is explicitly marked `annotator_encoded_harmony_not_performed_surface`, and their JiMS spellings are marked `inferred_from_pitch_class` because the simplified HookTheory release does not preserve enharmonic spelling.

The principal scientific result is negative but useful: HookTheory independently confirms many analytical encodings, but it cannot repair the Rock Corpus's performed-surface gap. The 3,779-event overlap contains zero explicit root–fifth-only interval arrays. Agreement between the two sources therefore means that two analysts chose the same harmonic completion; it does not prove that a third was performed.

## Sources, rights, and reproducibility

The input is the official Sheet Sage simplified HookTheory release, not the unlicensed third-party XML (Extensible Markup Language) dump. Sheet Sage distributes the dataset under Creative Commons Attribution-NonCommercial-ShareAlike 3.0 and describes it as 50 hours of aligned melody and harmony annotations derived from HookTheory's TheoryTab database. The source snapshot remains read-only outside the repository.

| Artifact | SHA-256 (Secure Hash Algorithm 256-bit digest) |
|---|---|
| `Hooktheory.json.gz` | `917b7cd58f5f4e07d6c36acf7bfad958c99ee05472dab3555399141094698e0c` |
| Rock Corpus `rs200.txt` identity list | `7882b29b420e70b7493c66d593239f62a391ac62de84326af25e8ffdff8a1f3c` |
| Restricted converted HookTheory chord rows | `32fc6bb8d0ba7416f166a722599834c03e1962995caa723eb0b30f5559c2b00f` |
| Restricted pair-comparison details | `95f2d4d04ba37b58d71213ac7c0fb2f41d42e4bd08acf301781021273ff5d645` |

The restricted comparison details are stored at `./local-corpora/_derived/hooktheory-rock-comparison.json`. Only aggregate counts, code, source hashes, and conclusions are committed.

## Front-end contract

The adapter reads HookTheory pitch-class roots, root-position interval arrays, inversions, key events, and beat spans. It maps only the seven exact diatonic step arrays to JiMS modes. A different scale array is refused. Each twelve-tone pitch class is mapped to a deterministic 35-note-class candidate, while every in-field enharmonic alternative is retained as evidence.

Chord membership is reconstructed exactly from the source interval array. A root–fifth array would remain a dyad; the front end never supplies a third. Unknown inversions, contradictory source values, harmony before the first key event, and unsupported mode arrays fail explicitly. The source root, membership, bass, mode, inferred spelling, and JiMS function shape remain separate claims.

The overlap resolver freezes 120 Rock identifiers and resolves punctuation and a small reviewed alias set. It fails on a missing identity or an ambiguous cross-song mapping. Duplicate HookTheory slugs for one song become separate excerpt analyses under one work.

## Comparison protocol

HookTheory excerpts are aligned independently to each Rock analyst's full chord-root sequence using local Smith–Waterman alignment, an algorithm that finds the strongest matching subsequence, on absolute twelve-tone analytical-root pitch classes. A passage is accepted only with at least four aligned chord events, at least 75% excerpt coverage, and at least 80% root agreement. This gate accepts 387 HookTheory-to-Rock analysis alignments in 108 song identities and refuses weak or short coincidences in 12 identities.

The 12 identities without an accepted comparison are `all_apologies`, `billie_jean`, `brown_eyed_girl`, `come_as_you_are`, `georgia_on_my_miind`, `god_only_knows`, `i_walk_the_line`, `light_my_fire`, `no_woman_no_cry`, `redemption_song`, `river_deep_mountain_high`, and `you_really_got_me`. This means “not aligned under the preregistered evidence gate,” not “the analyses disagree.”

Every accepted chord pair is compared on independent axes: absolute root pitch class, analytical pitch-class membership, bass or inversion, tonal center, mode, JiMS shape, spelling, and final JiMS name. Counts below are descriptive aligned-event comparisons; repeated events within one work are not independent observations. Work counts are reported separately.

## Across-source results

The 387 accepted alignments contain 5,081 aligned event-pair comparisons, including the two Rock analysts as separate analyses.

| Analytical pitch-class relation | Event pairs | Share | Works |
|---|---:|---:|---:|
| Exact membership agreement | 3,848 | 75.73% | 107 |
| Same root; extension or omission difference | 734 | 14.45% | 79 |
| Same root; other membership difference | 275 | 5.41% | 44 |
| Same root; third or quality difference | 78 | 1.54% | 18 |
| Root differs inside an otherwise accepted alignment | 146 | 2.87% | 37 |

Bass or inversion agrees in 4,557 comparisons, or 89.69%. The root-agreement rate is partly a consequence of aligning on roots and must not be interpreted as an independent root-accuracy estimate.

Exact JiMS names agree in 3,028 comparisons, or 59.59%. The remaining differences separate as follows.

| JiMS-name relation | Event pairs | Share | Works |
|---|---:|---:|---:|
| Tonal-center difference | 319 | 6.28% | 17 |
| Mode difference | 537 | 10.57% | 21 |
| Functional-shape or analytical-root difference | 448 | 8.82% | 56 |
| Bass or inversion difference | 275 | 5.41% | 38 |
| Enharmonic-spelling or front-end difference | 432 | 8.50% | 59 |
| One side lacks a JiMS name | 42 | 0.83% | 10 |

The comparison with Trevor de Clercq's Rock analysis contains 2,021 exact analytical-surface agreements among 2,635 aligned pairs, or 76.70%. The comparison with David Temperley's analysis contains 1,827 among 2,446, or 74.69%. These are descriptive comparison rates, not analyst rankings: the accepted excerpts and repeated passages are unevenly distributed.

## Within-HookTheory results

Sixty-seven alignments between different HookTheory excerpts of the same song pass the same evidence gate, producing 635 aligned event pairs. Exact analytical membership agrees in 474, or 74.65%. Extension or omission differs in 65, other membership differs in 69, the third differs in six, and the root differs in 21. HookTheory therefore disagrees with itself at approximately the same broad membership rate at which it disagrees with Rock; treating one HookTheory excerpt as ground truth for another would be unjustified.

## What the third disagreements establish

The 78 same-root third or quality differences occur in 18 works. HookTheory supplies a minor third while Rock supplies a major third in 38 comparisons and the reverse in 35. The remaining five compare a more complex HookTheory surface or a Rock dyad with a triadic completion. The concentration includes `smells_like_teen_spirit` (16 comparisons), `born_to_be_wild` (11), `hot_stuff` (9), and `in_bloom` (8).

`In Bloom` is the decisive control on interpretation. Two aligned comparisons pit HookTheory's major-triad completion against the reviewed Rock root–fifth surface. HookTheory does not encode the chord as a power chord; it adds a major third. This independently demonstrates why a HookTheory triad cannot be promoted to proof that the third sounded. The other six `In Bloom` comparisons show major/minor completions moving in both directions across the sources.

The comparison therefore supplies an ambiguity screen, not a performed-note oracle. A same-root major/minor conflict is strong evidence that the third needs score or recording review. Same-root agreement is not evidence that the third sounded, because both corpora can independently complete a power chord analytically.

## HookTheory naming residue

The 73 HookTheory non-names fall into three implementation categories.

1. Sixty-six are valid source surfaces whose JiMS function shape remains contested in Re-, Mi-, Fa-, So-, or La-mode. Forty-four are major triads in So-mode. This is principally a modal function-mapping gap, not a parse failure.
2. Three are suspended root–second–fifth surfaces whose source establishes membership and root but not one JiMS function shape.
3. Four are augmented-triad events in `Bohemian Rhapsody`. Their inferred 35-class spelling reaches an `Unparseable` result with one fold, while four other augmented-triad events in `When Doves Cry` receive zero-fold symmetric names. This is a concrete spelling/normalizer consistency defect.

The residue should not be closed by assigning familiar functions. JiMS needs either reviewed modal mappings or a rooted, shape-neutral exact-surface result that preserves the source root.

## Implications for power chords and the Rock front end

The Rock front end currently turns Roman-numeral case into triadic analytical membership. This remains a useful representation of the analyst's harmonic completion, but it is not a performed surface. The implementation now marks future Rock rows with `membership: analyst_encoded_quality_not_performed_surface` and `spelling: analyst_encoded_spelling_not_performed_surface`. It does not rewrite the existing 37,403 rows or claim that HookTheory supplies the missing performance evidence.

JiMS also has a narrower naming gap exposed by the reviewed `In Bloom` dyad. The source establishes root `Si`, bass `Si`, and surface `Si–Ri`, but the current grammar has no shape-neutral rooted name for a non-diatonic power chord. Without a function shape, the normalizer returns `Underdetermined`; the Rock pipeline then falls back to `?@SiRi`, which preserves the surface but discards the known root. A notation such as `Si+5` would preserve the root and fifth, but the present grammar reserves the unqualified construction head for one of seven diatonic shape roots. Adding a 35-class rooted-power construction therefore requires an explicit grammar decision, parser/unparser support, construction semantics, and gold tests; it must not be approximated by choosing one arbitrary diatonic shape.

## Priorities

1. **Priority zero — separate analytical completion from performed membership.** Add distinct canonical fields or linked evidence objects for analyst-encoded membership and independently established performed membership. Evidence-status strings prevent overclaiming now, but one `member_ngens` field cannot carry both claims safely.
2. **Priority zero — add a rooted, shape-neutral power-chord construction across all 35 note classes.** It must retain root, bass, and exact root–fifth membership without asserting a tertian shape, meaning a chord shape built as a stack of thirds. Replace the eleven `?@SiRi` Rock results only after that grammar is adopted and round-trip tested.
3. **Priority one — audit the 18 same-root third-conflict works.** Start with `In Bloom`, `Smells Like Teen Spirit`, `Born to Be Wild`, and `Hot Stuff`; use recording-specific scores or lawful recording review. Do not infer a performed third from agreement.
4. **Priority one — repair the four augmented-triad spelling failures.** The same source interval class already names successfully elsewhere, so this is an implementation inconsistency with a compact regression population.
5. **Priority two — research the 66 modal function-shape gaps.** Generalize only when the mode, surface, root, and context support one shape; otherwise use the future rooted exact-surface route.
6. **Priority two — investigate the 12 unaligned identities with recording and section metadata.** Keep weak sequence matches refused.

## Acceptance and limitations

The focused adapter, conversion, overlap, comparison, Rock evidence-boundary, and command-line tests pass. The 120-work scratch partition passes incremental canonical validation. The comparison is deterministic for the registered sources and thresholds.

This study does not establish the complete performed accompaniment of any song. It does not align audio, inspect commercial scores, or infer absent HookTheory excerpts. It compares analytical objects at matched passages and identifies where stronger evidence or a clearer JiMS representation is required.

Sources: [Sheet Sage HookTheory dataset and license](https://github.com/chrisdonahue/sheetsage#hooktheory-dataset), [Sheet Sage paper](https://arxiv.org/abs/2212.01884), [Rock Corpus harmonic-analysis documentation](https://rockcorpus.midside.com/harmonic_analyses.html), [de Clercq and Temperley 2011 corpus paper](https://davidtemperley.com/wp-content/uploads/2015/11/declercq-temperley-pm11.pdf).
