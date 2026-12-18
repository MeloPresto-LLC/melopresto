<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Harmonic Identity Versus Surface Sonority

## Bottom line

The adopted analytical-root-omission rule materially improves exact-surface coverage. A typographical strikethrough, serialized as a leading `~`, retains the analytical root and chord identity while excluding that root from the sounding set. The ordinary adjunction tail continues to state any added or replacing note, and `/Zz` states the required sounding bass.

The normalizer exactly names 3,634 of the 3,694 published root-omitting sonorities, or 98.38%. It reconstructs a nameable harmonic identity for 3,660, or 99.08%. Across the analyzable research population after complete score-confirmed field-spelling repair and augmented-triad recognition, exact-surface coverage is 239,165 of 240,030 actual chord annotations, or 99.64%. Completely exact-named works number 1,059 of 1,283, or 82.54%.

The independent harmonic-identity test remains the less stringent measure: 239,237 tokens, or 99.67%, and 1,080 works, or 84.18%, have every reconstructed identity named. The remaining separation identifies surface conversion work without misclassifying it as a failure of harmonic vocabulary.

## Adopted semantics

JiMS pedagogy initially calls this entity the sounding root, because in the ordinary case it sounds. The first silent sounding root motivates progressive disclosure of the technically complete term analytical root. Both terms name the same entity and notational slot. Code, schemas, and research records use `analytical_root` consistently because the technical representation must cover both cases.

The implementation stores `analytical_root_sounded` independently from the analytical root's lattice position. When the flag is false, the full analytical chord remains available for identity and function, but the analytical root is removed from sounding membership. An omitted analytical root requires an explicit bass different from that root. The leading `~` is a vertical membership fact only; it does not assert an upper neighbor, suspension, replacement direction, or any other horizontal explanation.

Examples from the corpus include `~La5+9/Do` for source `i6(2)`, `~Ti9/Re` for `ii%65(2)`, `~Re5+9/Fa` for `ii6(2)`, `~Do5+9/Mi` for `I6(2)`, and `~So5+9/Ti` for `V6(2)`. In each case the analytical root remains the chord's root, the ninth is the ordinary adjunct that sounds in its place, and the slash identifies the actual bass.

## Source population

The analyzed source contains 33,464 rows with published chord-tone changes and usable or score-recovered chord membership: 30,865 pure replacements, 435 mixed replacement-and-addition rows, 2,162 pure additions, and two explicit omissions. The primary replacement population is 31,300 tokens across 1,249 works. Of these, 3,694 omit their published analytical root. One 199-row Frescobaldi analysis with globally missing generated structure is excluded from the research population.

The compact Diatonic Chord Markup Lab syntax assigns an operator to each following interval separately. Thus `+42` means an added fourth followed by replacement of the root by its upper neighbor; it is not one two-digit addition.

## Identity versus source-expansion provenance

Augmented-sixth labels require an important distinction. Diatonic Chord Markup Lab internally expands these labels from diminished templates and chord-tone replacements, but that software construction mechanism does not make the diminished template the musical harmonic identity. The harmonic-identity test therefore retains the published augmented-sixth set. A separate expansion-base reconstruction remains available to the source-versus-score validator so it can still detect sharp-versus-natural disagreements faithfully.

Among the 31,300 replacement-bearing tokens, 696 have the narrow review signature that a tone introduced by the source expansion never occurs in the score segment while exactly one unexpected score tone does. These remain review candidates unless they independently satisfy the stricter field-spelling repair rule. The score-derived candidates are named in 671 cases, insufficiently interpreted in two, and unparseable in 23. Their broader work-level result of 1,070 potentially complete works remains separate from the authoritative score-repaired strict count of 1,059.

## Rerun results

| Surface classification | Replacement-bearing tokens | Share |
|---|---:|---:|
| Named with sounded analytical root | 27,442 | 87.67% |
| Named with omitted analytical root | 3,634 | 11.61% |
| Functional mapping missing | 43 | 0.14% |
| Omitted analytical root still unresolved | 60 | 0.19% |
| Other refusal | 121 | 0.39% |

The 60 unresolved root-omitting surfaces do not constitute one remaining omission-notation defect. Twenty-nine still lack a functional mapping even for the reconstructed identity, six cross the source lattice field at the identity level, and the remainder are localized as exact-surface construction or published-function mismatches rather than generic abstentions.

The underlying-identity rerun names 31,148 of all 31,300 replacement-bearing tokens, or 99.51%. It reports 73 insufficient functional interpretations and 79 refusals. Within the 3,694 root-omitting subset, 3,660 identities are named, 28 lack a functional interpretation, and six cross the source field.

## Pitch-class limitation

In 7,966 replacement-bearing rows, or 25.45%, the reconstructed and expanded lattice note-class sets are identical. The source has replaced one octave doubling while another instance of the same note remains. Because the canonical corpus record stores note classes rather than individual voices and registers, this analysis can confirm harmonic and pitch-class equivalence but cannot claim that a JiMS chord symbol denotes which voice was replaced. That information belongs to score notes or a separate voice-leading layer.

## Verified Rachmaninoff source conflict

Variation 20 of Rachmaninoff's *Variations on a Theme of Corelli*, Op. 42, measure 12, is a verified member of the review set. The score contains D-flat, E-natural, and A-flat, while the published label `bVI(^#2)/III` and `ms3` expansion assert D-flat, E-sharp, and A-flat. E-sharp is enharmonically F-natural in twelve-tone equal temperament, not E-natural, so this is a semitone disagreement rather than a harmless spelling difference. The published set remains preserved for provenance; the score-derived set is nameable. The likely corpus correction is `bVI(^2)/III`, subject to confirmation by the Diatonic Chord Markup Lab maintainers.

## Focused sharp-versus-natural audit

The reproducible follow-up found 83 exact same-letter sharp-versus-natural substitutions across 52 works. The raw MuseScore encoding independently confirms the score-side spelling in the relevant measure for all 83. Direct engraved-score inspection covers 55 tokens across 35 works; all 55 agree with the digital score spelling. The remaining 28 are retained as explicit review abstentions rather than silently corrected; see `sharp-natural-audit.md`.

The layered validator reproduces all 83 published expansions under both historical `ms3` version 2.5.4 and current version 2.6.3, confirms that JiMS preserved both interpretations in all 83 records, and places the first confirmed disagreement between stable Diatonic Chord Markup Lab annotation semantics and the score in the 55 engraved cases. Across the broader corpus, the validator examined 24,617 replacement-bearing annotations whose replacement changes the tonal pitch-class set: 22,006 asserted replacement tones occur during their harmony spans, while 2,611 do not. The latter are provenance-preserving adjudication warnings rather than automatic corpus corrections; see `dcml-provenance-validator.md`.

## Corrected JiMS claim

For the analyzable research population, JiMS names 99.64% of exact sounding chord sets and 99.67% of reconstructed harmonic identities. It names every exact surface in 82.54% of works and every reconstructed identity in 84.18%. The strongest remaining direct grammar or implementation review set contains nine exact-surface tokens and seven harmonic-identity tokens. Root omission is no longer a failure class in the work audit.

## Reproduction

The executable analyzer is `tools/tims_to_jims/harmonic_surface_analysis.py`; its test oracle is `tools/tests/test_tims_to_jims_harmonic_surface_analysis.py`. The public aggregate is `harmonic-surface-summary.json`, and source-located details remain at `./local-corpora/_derived/harmonic-surface-analysis.json`.
