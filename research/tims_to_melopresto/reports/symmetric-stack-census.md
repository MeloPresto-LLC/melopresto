<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Symmetric-Stack Base, Analytical Root, and Bass Census

## Question and definitions

This census tests whether JiMS can independently preserve three facts that ordinary tertian notation often allows one syllable to carry: the stack base from which an equal-third operation begins, the analytical root that states harmonic identity and function, and the bass that states inversion. On the JiMS stack-of-fifths lattice, `M3²` begins at its left endpoint and moves right by four positions twice, while `m3³` begins at its right endpoint and moves left by three positions three times. The slash suffix `/Zz` already states bass independently.

The population is every Distant Listening Corpus harmony row whose exact analytical pitch-class set is either a three-note augmented-triad set or a four-note fully diminished-seventh set, regardless of the name currently selected by the JiMS normalizer. This produces 9,392 candidates: 1,411 `M3²` sets and 7,981 `m3³` sets. The one previously accepted 199-row Frescobaldi structural outlier remains excluded because its generated harmony table supplies no chord structure.

## Score verification

For each candidate, the analysis aligns the harmony span with the corpus's digital score-note table. A digital score spelling is accepted only when every analytical member's twelve-tone pitch class has exactly one observed stack-of-fifths spelling during the span. This establishes 1,076 of 1,411 `M3²` spellings, or 76.26%, and 5,336 of 7,981 `m3³` spellings, or 66.86%. Every one of these 6,412 digitally verified sets forms one exact contiguous signed JiMS stack, so the stack base is recoverable from the digital notation. The digital score remains a provisional proxy for composer-authored spelling until an authoritative engraving has been inspected; Grieg's *Illusion* cases have passed that stronger visual check.

The governing JiMS authority order is composer-authored or composer-approved spelling for lattice surface and stack base, followed by surrounding musical context for otherwise-unnotated tonicization, modulation, analytical root, and function. Published corpus analysis remains independent expert evidence but cannot overwrite either. The seven `M3²` cases classified below as an analytical root enharmonically equivalent to a score member are upstream disagreements between the raw harmony analysis and raw digital score; JiMS introduced none of those spellings. They remain provisional until authoritative score inspection identifies whether the digital transcription or the analytical reinterpretation departs from the composer's notation.

The remaining 2,980 cases are abstentions rather than contrary evidence: 2,927 omit at least one analytical member from the sounding score span, 40 contain more than one enharmonic spelling of a required pitch class during the span, and 13 have no overlapping score notes. The large omitted-member class is expected to overlap the already established distinction between an analytical harmonic skeleton and its exact sounding surface.

## Analytical root versus stack base

| Family | Score-verified | Root equals base | Root is another exact member | Root is an enharmonic spelling of a member | Root is outside sounding set |
|---|---:|---:|---:|---:|---:|
| `M3²` | 1,076 | 502 (46.65%) | 427 (39.68%) | 7 (0.65%) | 140 (13.01%) |
| `m3³` | 5,336 | 5,103 (95.63%) | 171 (3.20%) | 37 (0.69%) | 25 (0.47%) |

The augmented-triad result is decisive. Among the 936 score-verified `M3²` cases whose published analytical root corresponds to a sounding pitch class, the stack base and analytical root differ in 434 cases, or 46.37%. The equality assumption therefore fails almost half the time in the relevant augmented-triad population.

The diminished-seventh result is smaller but still real. Among the 5,311 score-verified `m3³` cases whose published analytical root corresponds to a sounding pitch class, the stack base and analytical root differ in 208 cases, or 3.92%. JiMS cannot dismiss this as an augmented-triad-only exception.

The 165 score-verified roots outside the sounding set belong to the separate analytical-root-omission and harmonic-skeleton problem. A leading `~` can say that the analytical root is silent, but it does not identify a different stack base; the two mechanisms remain independent.

## Bass versus stack base

| Family | Bass equals base | Bass is another exact member | Bass is an enharmonic spelling of a member |
|---|---:|---:|---:|
| `M3²` | 403 (37.45%) | 658 (61.15%) | 15 (1.39%) |
| `m3³` | 2,061 (38.62%) | 3,237 (60.66%) | 38 (0.71%) |

In both families, roughly three-fifths of published basses are nonbase stack members. This independently validates the existing `/Zz` inversion slot: bass is neither a substitute for stack base nor evidence of analytical root. A separate automated comparison between the published bass and the lowest digital score note agrees for 5,025 of the 6,412 verified tokens, disagrees for 1,382, and lacks one side for five. Those disagreements are retained for later alignment and annotation review because the lowest simultaneous score note may be a pedal or other non-chord tone; they are not treated here as corpus errors.

## Effect on current JiMS names

At the census's first run, the then-current normalizer explicitly selected an `M3²` identity for 413 of the 1,411 augmented pitch-class sets and an `m3³` identity for 7,750 of the 7,981 diminished pitch-class sets, with score spelling established for 326 and 5,208 of those respective named subsets. Within that score-verified explicitly symmetric subset, 30 `M3²` names and 114 `m3³` names placed the analytical root somewhere other than the score-established stack base — 144 confirmed tokens in which the pre-`@` surface grammar could not state all three facts at once. Five of them, including the two Grieg *Illusion* occurrences, were additionally hidden by a score-repair operation that changed the canonical analytical root to the stack base.

## Grieg correction

Grieg's B-flat–D–F-sharp spelling is JiMS `Te–Re–Fi`. Its `M3²` stack base is `Te`, its published and context-supported analytical root is `Fi`, and its sounding bass is `Te`. The earlier conclusion that `Te:M3²` was the complete exact JiMS name was therefore false: that text constructs the score-spelled stack only by changing the analytical root. `Fi:M3²/Li` preserves the published functional interpretation but does not preserve Grieg's written spellings or sounding bass. The evidence was sound; the pre-`@` notation could not combine it.

## Resolution (2026-08-04): the general `@` operator

The internal representation and surface form this census demanded are implemented; `analytical-root-operator.md` is the primary record. The canonical model now carries `application_base_ngen` independently of `analytical_root_ngen` and `bass_ngen`, and the general surface form `Rr@Xx:gᴺ` states the differing case while ordinary chords continue to omit the distinction. Grieg's *Illusion* measures 28 and 57 convert to `Fi@Te:M3²`. Of the 144-token regression set, 107 now carry `Rr@` names with the published root and score-established base, 19 carry `~Rr@` names preserving an enharmonically respelled published root verbatim as silent, and 18 — the seven `M3²` upstream disagreements above generalized to their `m3³` analogues — are explicit abstentions because the published expansion and the digital score spell the entire chord a uniform twelve positions apart. The regenerated census reports zero score-verified explicitly symmetric names whose canonical analytical root differs from the published root.

The aggregate authority is `symmetric-stack-census-summary.json`, regenerated against the post-`@` canonical authority. Restricted row-level evidence, including source locations, exact member positions, current names, roots, bases, and basses, is stored outside the repository at `./Temp/symmetric-stack-census/detail.json`.
