<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# NRT-Applicability Calibration: Empirical Thresholds from the Amenable Passages

**Date:** 2026-08-06. **Workstream:** `TiMS_to_JiMS`. **Authority:** project rulings 14/15/16 of 2026-08-06 ("derive from compositions within the corpus KNOWN amenable to NRT analysis"). Compute-only study; no corpus data was changed. NRT (Neo-Riemannian Theory) is the branch of transformational music theory that treats the moves between triads — the P/L/R edge-flips — as first-class analytical objects; this study derives the numeric thresholds that decide when the JiMS trail machinery should even attempt an NRT-style reading of a passage.

## What was computed, and how

The amenable set is the eight literature-attested NRT passages already cited in the project record, drawn from our own distant-listening corpus (the DCML — Digital and Cognitive Musicology Lab — harmony/note TSV (Tab-Separated Values) tables under `Sources/TiMS_to_JiMS/distant_listening_corpus/`). Each passage was reduced to its per-row member sets with the existing `tools/tims_to_jims` machinery, read-only and exactly as the earlier trail probes did: `passage_observations` in `tools/tims_to_jims/trail_probe.py`, which applies `recover_missing_chord_structures`, the adopted score-surface adjudications in `research/tims_to_jims/adjudications.json`, and `interpret_harmony_row`, all in the piece's global-key frame with zero context rows outside the stated measure spans. The study script and full JSON results live at `./Temp/nrt-calibration/` (`compute_calibration.py`, `calibration_results.json`).

Three quantities per passage, all over stack-of-fifths (nGen) member sets, so spelling is respected and no enharmonic identification occurs:

- **Triadic-surface share** — the fraction of chord rows whose member set is a complete major or minor triad, allowing doublings (set equality after deduplication). Reported **strict** (the set IS a triad) and **lenient** (the set contains a complete triad and has at most one added tone).
- **Pattern-unit run lengths** — two detectors: the longest maximal chain of consecutive chords whose successive analytical-root steps are one constant nonzero fifths value (planing chains), and the longest period p such that the DCML label sequence immediately repeats a p-chord unit for at least one full extra period. A passage's **max unit length** is the larger of the two. This is the empirical basis for window size: a window must hold the longest common unit plus 2 context chords.
- **4-27 share** — the fraction of rows whose member set is a dominant seventh or half-diminished seventh (Forte set-class 4-27, the class containing exactly those two seventh-chord species), i.e. normalized fifths-shapes (0,2,3,6) or (0,3,4,6).

## Calibration table (pooled per passage; multi-span passages pool their spans)

| Passage (citation) | Spans (mm) | n rows | Triadic strict | Triadic lenient | Max unit length | 4-27 share |
|---|---|---|---|---|---|---|
| schubert_winterreise/n07, Auf dem Flusse (Lewin 1982) | 1-54 | 134 | 0.649 | 0.851 | 4 | 0.142 |
| liszt_pelerinage/162.03 Tarantella (Fankhauser/Baker planing) | 310-335 | 67 | 0.791 | 0.925 | 2 | 0.134 |
| liszt_pelerinage/161.07 Apres une lecture du Dante (Yeagley 1994 whole-tone revolving door) | 155-170, 328-342 | 105 | 0.410 | 0.590 | 2 | 0.143 |
| chopin_mazurkas/BI153-3op56-3 (Leichtentritt/Longyear) | 170-224 | 86 | 0.360 | 0.791 | 4 | 0.349 |
| grieg_lyric_pieces/op68n06 (the ?@ waltz passage) | 55-70, 128-142 | 24 | 0.500 | 0.667 | 2 | 0.167 |
| medtner_tales/op34n03 (Markson fifths-chain) | 49-62 | 36 | 0.278 | 0.611 | 3 | 0.222 |
| ravel_piano/Jeux d'eau (Baur planing streams) | 62-72 | 28 | 0.143 | 0.893 | 8 | 0.464 |
| grieg_lyric_pieces/op54n05 (adopted So:m3³ viio7/#VII passages) | 25-35, 160-167 | 6 | 0.333 | 0.333 | 2 | 0.000 |

Cross-passage statistics over the eight pooled passage values (SD = standard deviation, the sample standard deviation over the eight passages):

| Quantity | Mean | SD | Min | Max |
|---|---|---|---|---|
| Triadic share, strict | 0.433 | 0.208 | 0.143 (Ravel) | 0.791 (Tarantella) |
| Triadic share, lenient | 0.708 | 0.198 | 0.333 (Grieg op54n05) | 0.925 (Tarantella) |
| 4-27 share | 0.203 | 0.144 | 0.000 (Grieg op54n05) | 0.464 (Ravel) |
| Max unit length | 3.375 | 2.066 | 2 | 8 (Ravel) |

## Derived recommendations

- **Gate threshold (strict triadic share):** the empirical minimum across amenable passages is **0.143** (Ravel); the alternative mean-minus-1-SD is 0.225. The empirical minimum is the lower of the two, so a strict-share gate must sit at **>= 0.143** to admit every literature-attested amenable passage.
- **Gate threshold (lenient triadic share):** the empirical minimum is **0.333** (Grieg op54n05); mean-minus-1-SD is 0.510. Again the empirical minimum is lower and is the admitting bound. Note the lenient minimum is carried by a 6-row corridor-heavy passage (see caveats).
- **Window size:** per-passage max unit lengths are [2, 2, 2, 2, 3, 4, 4, 8] (median 2.5). The rule "window = max observed unit length + 2 context chords" gives **window = 10** from the Ravel chain of 8; seven of the eight passages would already fit a window of 6 (largest non-Ravel unit 4, plus 2).
- **4-27 verdict:** the cross-passage mean 4-27 share is **0.203 (20.3%)**, exceeding the ~15% materiality line, so **deferring the seventh-chord (4-27) trail variant costs real coverage**. Quantified: 98 of the 486 amenable chord rows (20.2%) are exact 4-27 sets that a triads-only variant cannot address as cells; the cost is concentrated where the literature's claims live — Chopin op56-3 (34.9% of rows) and Ravel Jeux d'eau (46.4%).

## Separation check against the controls

Two known-non-amenable plain diatonic controls, opening 16 chord rows each (2 and 3 leading non-chord rows skipped by the loader, respectively):

| Control | n rows | Triadic strict | Triadic lenient | Max unit length | 4-27 share |
|---|---|---|---|---|---|
| bach_solo/BWV1001_01_Adagio | 16 | 0.562 | 0.688 | 2 | 0.125 |
| corelli/op01n01a | 16 | 0.688 | 0.750 | 3 | 0.062 |

The honest result: **the triadic-share gate does not separate these controls in the rejection direction** — both diatonic controls clear the derived floors easily (strict 0.562 and 0.688, above even the amenable mean of 0.433). The gate therefore functions as a **necessary-condition floor** that screens out non-triadic surfaces before trail fitting, not as a detector of NRT-worthiness: plain diatonic music is maximally triadic and passes. What differs in the controls on this evidence: neither control contains any repeated multi-chord unit (repeat period 0 in both, versus periods up to 4 in the Schubert, Tarantella, Chopin, and Ravel passages), and their 4-27 shares (0.125, 0.062) sit below the amenable mean (0.203) — but both quantities overlap the amenable range (five of eight amenable passages also lack a repeated unit), so no single scalar in this study cleanly rejects a diatonic control. Rejecting "NRT adds nothing here" passages remains the job of the trail fitter's own description-length and abstain machinery (the pre-registered program in `research/tims_to_jims/trail-preregistration.md`), not of the applicability gate.

## Provenance and companion changes

- This report lands in the same pull request as the trail-notation mirror fix to `research/tims_to_jims/downstream-interpretation-contract.md` (flip slot is a word over {P, L, R}, per the owner correction of 2026-08-06).
- The canonical flip-word amendment to `JiMS_Chord_Naming.md` section 9 merged in commit `e0fd85913c6567abde56a75e8af7e1d2b5659400`.
- This pull request's own merge SHA (Git commit identifier) is recorded post-merge in the workstream final report and in the study copy at `./Temp/nrt-calibration/`.

## Honest caveats

- **Small n.** Eight passages is a small sample, and the Grieg op54n05 entry has only 6 chord rows pooled (4 + 2), because the passage's harmonic rhythm is one chord per 2-4 bars; that 6-row passage single-handedly sets the lenient-gate minimum (0.333). Its low triadic share is structural rather than noisy — the passage is amenable precisely via its m3³ (stacked-minor-thirds diminished-seventh) corridor, whose stacks contain no complete triad — but a threshold resting on 6 rows is fragile by construction.
- **Span-boundary sensitivity.** The op54n05 mm 160-167 span contains only 2 harmony rows, and same-progression rows sit just outside both stated spans (mn 159 and 168); at these sizes moving a span edge by one bar changes n and the shares materially. The Dante spans likewise differ from each other (strict 0.486 vs 0.368), so pooled values depend on which attested spans the literature happens to delimit.
- **Surface basis.** Member sets are the harmony-table chord surfaces (DCML `chord_tones` interpreted in the global-key frame, with the adopted score-surface adjudications applied — 5 rows per Grieg op68n06 span, 1 per op54n05 span); the note-table fallback never triggered in these spans. These are analyst-labeled verticals, not raw simultaneities, which is also why the solo-violin Bach control shows complete triads at all.
- **Repeat detection is label-exact.** The repeated-unit detector requires exact DCML label equality, so patterned sequences whose labels all differ (planing, sequences by step) register only through the constant-root-step chain detector; the unit lengths are therefore a lower bound.
- **Window recommendation is max-driven.** The window of 10 comes entirely from one passage (Ravel's 8-chord planing chain); if the owner prefers a typical-case window, 6 covers seven of eight passages and the distribution median is 2.5.
- **Controls are n=2.** Two 16-row diatonic openings demonstrate the floor's non-rejection honestly but cannot establish a distribution for non-amenable music.
