<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Literature-Anchored Cusp Calibration: Journey Model versus Single-Key Frame

**Date:** 2026-08-06. **Workstream:** `TiMS_to_JiMS`. **Authority:** project rulings 17b (modified) and 18b of 2026-08-06, replacing gate 3 of `research/tims_to_jims/trail-preregistration.md` (the frozen-confidence-threshold gate, which failed as pre-registered: decode margins do not separate real trails from scrambles). Per ruling 17b, trails are now delivered UNGRADED — no per-trail confidence grade exists — and this calibration anchors the new cusp metric against the published literature instead. Per ruling 18b, no canon text was touched: the seventh-chord default (the Childs analogy treatment) remains a report-level default only.

## 1. The cusp metric, in plain English

For each passage, two description lengths are computed with the same probe v2 machinery (description length is the cost of writing the passage down under a model, per MDL, the Minimum Description Length principle: the best reading of the data is the one that compresses it most).

- **The free-trail reading** is probe v2 exactly as it stands: the passage is a journey across the map of triads, each move between stations is a move token, repeated moves compress, and the engraved-surprise guard keeps staff-attested breaks.
- **The static-frame baseline** decodes the same passage under the constraint of ONE fixed tonal center for the whole passage. The frame never moves, so there are no move tokens at all: every chord after the first is described by an ADDRESS token — its position measured from the fixed center — priced with the same transition table the free trail uses between consecutive stations, and compressed by the same novelty law. Every candidate center (both triad qualities across the observed tone range) is evaluated and the cheapest wins.

The CUSP METRIC per passage is the static-frame description length minus the free-trail description length, divided by the chord count. A positive value means the journey model genuinely explains the music better, which favors the neo-Riemannian reading (NRT, Neo-Riemannian Theory: the school that treats the moves between triads — the P, L, and R flips — as first-class analytical objects). Zero is the exact cusp. A negative value means a single key frame suffices.

Three fairness decisions, so neither model gets a hidden advantage. First, the opening station is free (emission cost only, no token) in BOTH models, so the token streams have the same length. Second, the address token carries the station's kind, its fifths offset from the center, and its shape — but NOT its member tones, because member content is priced identically on the emission side in both models, and the free trail's move tokens are exactly that coarse (a bare flip letter, or a kind pair plus a fifths delta); a finer static token would compress less and bias the metric. Third, on the candidate-center search: re-measuring a passage in a different tonal frame with the existing frame-override machinery (`interpret_harmony_row(..., frame_override=...)`) is a pure translation of every stack-of-fifths coordinate, and every cost in the v2 machinery is translation-invariant, so the implementation evaluates candidate anchor cells directly on the already-loaded observations — mathematically identical to re-loading the passage once per candidate frame, and stated here so nobody hunts for a missing loop.

Implementation: `tools/tims_to_jims/trail_cusp.py`, with red-first tests in `tools/tests/test_tims_to_jims_trail_cusp.py`. The two pre-registered synthetic oracles both pass: a synthetic planing chain (major triads marching by a constant whole step) scores strongly positive at +0.1614 per chord, and a synthetic diatonic I-IV-V-I loop scores below zero at -0.0260 per chord.

## 2. What was calibrated

The cusp metric was computed for the eight literature-attested amenable passages and the two diatonic controls of the NRT-applicability calibration study (`nrt-applicability-calibration.md`, same spans, same loader, adjudications applied), and for every composition containing workable residue chords — the 96-chord residue enumerated from the data-chain-audit detail file, excluding the owner-excused Schulhoff suite — where each passage is the residue chords' rows plus four context chords on each side, merged whenever the windows touch (69 passages over 48 compositions; every one of the 96 residue chords was located). For a composition with a calibration span, the ordering uses that span's value, because that is the passage the literature verdict actually speaks about; residue-only compositions use their residue passages pooled. Free-trail fits for the cusp comparison run without anchors on both sides.

The literature panel (memberships fixed by the owner; evidence in `phase2-literature-sweep.md` and `oob-examination.md`): APPLICABLE (published smoking-gun nonfunctional, planing, or whole-tone readings) is Liszt's Dante sonata movement and Tarantella, Ravel's Jeux d'eau, the Bartok Bagatelles, and Medtner's Op. 34 No. 3 and Op. 35 No. 4; SPLIT (published disagreement) is Chopin's Op. 56 No. 3, where Leichtentritt 1921 hears a functional tonicized Neapolitan and Longyear 1969 prints the piece as his textbook example of non-functional harmony; BOTH/AND (functional frame with excursions) is Schubert's "Auf dem Flusse"; INAPPLICABLE is the two diatonic controls (Bach BWV 1001 Adagio and Corelli Op. 1 No. 1a openings); everything else is SILENT. Where a saved sweep carries testimony the owner did not classify, it is kept as a note on the SILENT row and never promoted into an anchor class.

## 3. The ordering

All 52 composition rows (48 residue compositions plus the calibration-only Tarantella, Grieg Op. 54 No. 5, and the two controls), ordered by cusp value per chord. Basis "calibration span" means the literature-attested span; "residue passages" means the pooled residue windows. An asterisk marks owner-listed panel members.

| Cusp/chord | Composition | Verdict | Basis |
|---|---|---|---|
| +0.0700 | grieg_lyric_pieces/op68n06 | SILENT (rule-17 recorded expert silence) | calibration span |
| +0.0561 | cpe_bach_keyboard/wq117n13 | SILENT (unclassified linear testimony) | residue passages |
| +0.0272 | medtner_tales/op35n04 | APPLICABLE * | residue passages |
| +0.0249 | liszt_pelerinage/161.07 Dante | APPLICABLE * | calibration span |
| +0.0172 | medtner_tales/op34n03 | APPLICABLE * | calibration span |
| +0.0169 | medtner_tales/op26n03 | SILENT (unclassified functional testimony) | residue passages |
| +0.0160 | ABC/n03op18-3_02 | SILENT | residue passages |
| +0.0156 | liszt_pelerinage/160.09 Les Cloches | SILENT | residue passages |
| +0.0144 | medtner_tales/op42n03 | SILENT | residue passages |
| +0.0138 | ABC/n06op18-6_04 | SILENT | residue passages |
| +0.0102 | ravel_piano/Jeux d'eau | APPLICABLE * | calibration span |
| +0.0089 | chopin_mazurkas/BI89-4op24-4 | SILENT | residue passages |
| +0.0064 | bach_solo/BWV1001_01_Adagio | INAPPLICABLE * | calibration span |
| +0.0061 | schumann_liederkreis/op39n10 | SILENT | residue passages |
| +0.0039 | ABC/n09op59-3_01 | SILENT | residue passages |
| +0.0003 | bach_solo/BWV1003_03_Andante | SILENT | residue passages |
| -0.0002 | beethoven_piano_sonatas/17-1 | SILENT | residue passages |
| -0.0004 | grieg_lyric_pieces/op47n07 | SILENT | residue passages |
| -0.0015 | bartok_bagatelles/op06n14 | APPLICABLE * | residue passages |
| -0.0016 | schubert_winterreise/n07 | BOTH/AND * | calibration span |
| -0.0022 | liszt_pelerinage/161.02 Il Pensieroso | SILENT (unclassified functional testimony) | residue passages |
| -0.0104 | chopin_mazurkas/BI153-3op56-3 | SPLIT * | calibration span |
| -0.0113 | ABC/n10op74_01 | SILENT | residue passages |
| -0.0117 | bartok_bagatelles/op06n01 | APPLICABLE * | residue passages |
| -0.0122 | bach_solo/BWV1002_08_Double | SILENT | residue passages |
| -0.0148 | medtner_tales/op34n01 | SILENT | residue passages |
| -0.0160 | bartok_bagatelles/op06n11 | APPLICABLE * | residue passages |
| -0.0164 | medtner_tales/op34n02 | SILENT | residue passages |
| -0.0164 | rachmaninoff_piano/op42_07 | SILENT | residue passages |
| -0.0172 | medtner_tales/op08n01 | SILENT | residue passages |
| -0.0182 | grieg_lyric_pieces/op68n03 | SILENT | residue passages |
| -0.0199 | beethoven_piano_sonatas/18-4 | SILENT | residue passages |
| -0.0219 | liszt_pelerinage/161.04 Sonetto 47 | SILENT (published disagreement, unclassified) | residue passages |
| -0.0256 | wf_bach_sonatas/F001_n08b | SILENT | residue passages |
| -0.0264 | corelli/op01n01a | INAPPLICABLE * | calibration span |
| -0.0317 | liszt_pelerinage/162.03 Tarantella | APPLICABLE * | calibration span |
| -0.0319 | grieg_lyric_pieces/op62n04 | SILENT | residue passages |
| -0.0319 | ABC/n08op59-2_04 | SILENT | residue passages |
| -0.0369 | grieg_lyric_pieces/op43n04 | SILENT | residue passages |
| -0.0397 | bartok_bagatelles/op06n09 | APPLICABLE * | residue passages |
| -0.0418 | schubert_winterreise/n04 | SILENT | residue passages |
| -0.0500 | bartok_bagatelles/op06n12 | APPLICABLE * | residue passages |
| -0.0503 | ABC/n07op59-1_01 | SILENT | residue passages |
| -0.0508 | medtner_tales/op35n01 | SILENT | residue passages |
| -0.0514 | medtner_tales/op48n01 | SILENT | residue passages |
| -0.0572 | tchaikovsky_seasons/op37a12 | SILENT | residue passages |
| -0.0585 | mendelssohn_quartets/06op80c | SILENT | residue passages |
| -0.0600 | grieg_lyric_pieces/op71n03 | SILENT | residue passages |
| -0.0612 | bartok_bagatelles/op06n02 | APPLICABLE * | residue passages |
| -0.0683 | rachmaninoff_piano/op42_19 | SILENT | residue passages |
| -0.0725 | grieg_lyric_pieces/op54n05 | SILENT (owner-adopted corridor readings) | calibration span |
| -0.0911 | rachmaninoff_piano/op42_08 | SILENT | residue passages |

## 4. The cutoff

The APPLICABLE and INAPPLICABLE anchors do NOT separate: the lowest APPLICABLE value (-0.0612, Bartok Bagatelle No. 2) sits far below the highest INAPPLICABLE value (+0.0064, the Bach control). The cutoff is therefore placed by balanced accuracy — the mean of the two per-class accuracies, chosen because a raw error count over 11 APPLICABLE and 2 INAPPLICABLE anchors would collapse to the degenerate bottom-of-scale cutoff that calls everything applicable. **The cutoff is +0.0083 cusp per chord** (the midpoint between the Bach control at +0.0064 and Ravel at +0.0102), with balanced accuracy 0.682: both INAPPLICABLE anchors fall below it, four of eleven APPLICABLE anchors rise above it, and seven APPLICABLE anchors fall below it — each reported individually in section 5. Per ruling 17b this cutoff GRADES NOTHING: it is a descriptive summary of where the anchors sit, not a per-trail confidence threshold, and no trail was withheld because of it.

## 5. Disagreements between the metric and the literature, each reported as a finding

Per the project's explicit instruction, disagreements are findings, not errors to smooth.

**Finding 1 — the Tarantella, the planing showcase, scores frame-side (-0.0317, APPLICABLE, below the cutoff).** The reason is geometric and worth having on the record: the passage's planing is chromatic (semitone steps), and on the spelled stack of fifths a chromatic semitone is a leap of +7 fifths positions while a diatonic semitone is -5, so what the ear hears as a smooth slide is, in the probe's geometry, a wide zigzag. The free trail pays for every zigzag leg (its largest move tokens cost 0.45 each before compression); the static frame pays each recurring address once and then compresses its repeats. The literature's nonfunctional verdict (Fankhauser, Baker) and the metric's frame verdict are both true of different representations: the passage is a journey in pitch-class space and an oscillation in spelled-fifths space. The cusp metric, as built on the spelled chain, cannot see chromatic planing as a journey.

**Findings 2 through 7 — all six Bartok Bagatelles score frame-side (No. 14 at -0.0015, No. 1 at -0.0117, No. 11 at -0.0160, No. 9 at -0.0397, No. 12 at -0.0500, No. 2 at -0.0612; all APPLICABLE, all below the cutoff).** The shared cause is structural, and it is the most important limitation this calibration surfaced: Bartok's residue verticals are mostly non-tertian, so probe v2 fits them as point-set stations, and point-set stations are deliberately distance-free in BOTH models (a flat entry price of 0.05, no distance term, per gate 5's rule that a located point-set asserts no map role). A passage made of point-sets therefore gives the journey model no room to demonstrate any advantage — the two models' prices nearly coincide, and the small differences (the free side also pays bend penalties, the static side compresses recurring addresses) run slightly negative. The cusp metric measures journey-versus-frame only over stations the flip algebra can actually move; it is structurally silent exactly where the literature's nonfunctional verdicts live. This is a finding about the metric's reach, not about Bartok.

**Finding 8 — the Bach control sits above seven owner-APPLICABLE compositions in the ordering (+0.0064, INAPPLICABLE).** It falls below the final cutoff, so it is not misclassified there, but its position in the ordering is a real disagreement: the solo-violin Adagio's figuration parses into point-sets and sevenths whose consecutive moves are tiny, so the free trail reads it slightly more cheaply than any single frame. A one-line moral: on very short, figuration-heavy passages the free trail wins by nickels, and the metric should not be read as evidence of a journey there.

**Finding 9 — the literature-silent Grieg Op. 68 No. 6 waltz passage tops the ENTIRE ordering (+0.0700), above every owner-APPLICABLE composition.** The passage the literature never analyzed is the one whose journey reading pays for itself most decisively. Its two residue chords (the m. 66 and m. 138 half-measure chords that ruling 12a returned to the residue) sit inside that top-scoring passage, and the fleet's trail assigns them a station-frame candidate (`My:Do5`, the major triad on My). This is the strongest metric-versus-silence disagreement in the study and, in the executor's view, the strongest single case for an project ruling.

**Finding 10 — C.P.E. Bach Wq 117/13 is second in the whole ordering (+0.0561, SILENT).** The owner panel leaves it silent, but the phase-2 sweep carries unclassified testimony pointing the same way as the metric: Bernardy 2020 and Richards 2001 read the opening chromatic sonorities as linear thoroughbass events whose diminished seventh resolves melodically, not harmonically. Metric and unclassified testimony agree against the panel's silence.

**Finding 11 — Schubert's "Auf dem Flusse" (BOTH/AND) lands at -0.0016, essentially exactly at the cusp.** The one composition the literature explicitly calls both functional and journey-like is the one composition the metric scores within two thousandths of zero. This is the study's cleanest agreement, and it is worth stating fully: the metric independently reproduces the both/and verdict without having been told it.

**Finding 12 — Chopin Op. 56 No. 3 (SPLIT) lands at -0.0104, just frame-side of the cusp.** The published disagreement (Leichtentritt's functional reading against Longyear's nonfunctional one) lands near zero with a slight lean toward the functional side — a reasonable numeric portrait of a genuine split, and no embarrassment to either scholar.

**Finding 13 — Ravel's Jeux d'eau is positive over its attested span (+0.0102) but negative over its residue window (-0.0271).** The residue window is only the 18 chords around mm. 68-73; the journey reading pays for itself over the full planing span mm. 62-72 that Baur actually analyzed, not over a clip. Window choice materially changes the verdict on short spans, which is an argument for keeping literature-attested spans as the anchors.

## 6. Honest caveats

- Only two INAPPLICABLE anchors exist, so the cutoff's balanced accuracy rests on a two-member class; the cutoff is descriptive, not a validated classifier.
- The free-trail side carries momentum (bend) penalties for which the static side has no analog; this is deliberate — the free trail is "the probe as it stands" — but it is a systematic asymmetry of a few hundredths per chord on bendy passages.
- The free-trail description length comes from the k-best candidate pool (k-best Viterbi: the dynamic-programming decode that keeps the k cheapest histories per state pair) and the static-frame decode chooses each chord's state greedily before compression; both are approximations to their models' true minima, in the free trail's favor and the static frame's favor respectively, and both are deterministic.
- The panel memberships are the project's; where sweeps carry unclassified testimony (Medtner Op. 26 No. 3 and Il Pensieroso lean functional, Wq 117/13 leans nonfunctional, Sonetto 47 is a published disagreement), it is annotated on the SILENT rows and surfaced in the findings, never promoted.
- Point-set-heavy surfaces (the Bartok problem of findings 2-7) are structurally near-invisible to the metric; any future re-registration that wants the metric to speak there must first decide how a point-set station should be priced at a distance, which is a canon-adjacent design question and therefore the project's.

## 7. Verification evidence

Red-first: `tools/tests/test_tims_to_jims_trail_cusp.py` and `tools/tests/test_tims_to_jims_trail_fleet.py` were written before their modules and observed failing with `ModuleNotFoundError` (module import is the red oracle for a new module); the balanced-accuracy cutoff additionally went red against the raw-error implementation (which returned the degenerate bottom cutoff) and was fixed. Narrow verifier: `python3 -m pytest tools/tests/test_tims_to_jims_trail_cusp.py tools/tests/test_tims_to_jims_trail_fleet.py -q` — 19 passed. Broad gate: `python3 -m pytest tools/tests -q` — 1362 passed — plus `python3 tools/check_tims_to_jims_data.py --mode incremental` — "TiMS-to-JiMS data validation passed (incremental)". Run artifacts: `./Temp/trail-fleet/` (fleet_summary.json with the full calibration, ordering, and cutoff blocks; 69 passage reports; retrodiction.json). The companion fleet report is `research/tims_to_jims/reports/trail-fleet-report.md`.
