<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Trail Probe v2: Pattern-Aware Scoring, Calibration, and Falsification Gates (Roadmap Steps 2-4)

**Date:** 2026-08-06. **Workstream:** `TiMS_to_JiMS`. **Authority:** project rulings 14a/15a/16a of 2026-08-06, governed by the pre-registration at `research/tims_to_jims/trail-preregistration.md`. **Headline result:** the build and six of the pre-registered gates succeed, but **gate 3 fails as pre-registered — the margin distributions of known-correct fits and synthetic scrambles do not separate, so no abstain threshold is frozen, the gate-8 residue fleet does not run, and trail notation stays provisional.** That non-separation is the pre-registered honest outcome, reported here with the distributions preserved.

## 1. What was built (step 2)

Trail probe v2 lives in `tools/tims_to_jims/trail_probe_v2.py` with companions `tools/tims_to_jims/trail_tokens.py` (token serialization), `tools/tims_to_jims/nrt_applicability.py` (per-window applicability heuristic), and `tools/tims_to_jims/trail_gates_v2.py` (the deterministic gate runner); red-first tests are `tools/tests/test_tims_to_jims_trail_probe_v2.py`, `tools/tests/test_tims_to_jims_trail_tokens.py`, and `tools/tests/test_tims_to_jims_nrt_applicability.py`. Probe v1 (`tools/tims_to_jims/trail_probe.py`) is unchanged except one additive field (`Observation.localkey`).

**Pattern-aware MDL scoring.** MDL (Minimum Description Length — the principle that the best reading of the data is the one that compresses it most) replaces v1's plain path cost: every move between stations becomes a move token (a P/L/R flip word between cells, or a typed jump), each token pays a per-move description charge plus the v1 transition and momentum costs, and an adaptive novelty factor `1/(1 + c0 + c1)` (c0 = earlier occurrences of the token, c1 = earlier occurrences after the same preceding token, floored at 0.1) scales that price down as the token recurs. Repeated units therefore compress — first statement full price, repeats approach the floor — and a pattern-breaking reading pays its full surprise. The decoder collects a pool of candidate trails (a generalized k-best second-order Viterbi, the dynamic-programming decode that keeps the k cheapest histories per state pair) and rescores every candidate by full description length, so ambiguity is judged at TRAIL level: one best trail, one genuinely different alternative with its margin, no per-station dithering.

**The engraved-surprise guard (owner law: "never overwrite an engraved surprise").** The pattern prior only redistributes move costs and never touches emission evidence; any state whose emission cost exceeds the observation's best by more than `guard_gap` (0.25, chosen above the maximum admissible slack 0.18 observed in the three validated v1 fits) is structurally inadmissible, so an arbitrarily strong pattern prior cannot resurrect a smoothing reading the staff contradicts. Tests exercise both pre-registered directions: a surface compatible with two readings lets the pattern break the tie decisively (synthetic near-tie margin 0.054 versus v1's 0.0-0.01 scale), and a staff-attested wrong-note break survives a maximally strong prior (novelty floor forced to 0) and emerges flagged as an `engraved_break` finding, never smoothed. On the real passages the guard flagged 3-8 pattern breaks per piece, all preserved.

**Point-set stations.** Any sonority that is neither a cell, an edge-pair union, an m3/M3 stack (stacked minor or major thirds — diminished-seventh and augmented corridors), nor a 4-27 seventh becomes a located point-set station scored against its OWN member set: zero mismatch, a flat structural description charge (0.25), distance-free entry and exit (0.05), operator-silent tokens rendered as rule-17 `?@notelist` names. It is never force-fitted to a triangle, and by design it asserts no map role: the classification's measured endpoints skip point-sets (see anomaly A1).

**The 4-27 variant (ruling 16a).** Both published extension styles for set-class 4-27 (the Forte class holding exactly the dominant seventh and the half-diminished seventh) are implemented behind `seventh_style`: **analogy** fits them as first-class seventh stations moved by the Childs family (Adrian Childs, "Moving beyond Neo-Riemannian Triads," Journal of Music Theory 42/2, 1998 — single moves hold two common tones and are edge-priced), and **deletion** fits them as their embedded triad cell with the deleted tone licensed at stack-tier emission cost (the dominant seventh deletes its seventh to a major cell; the half-diminished seventh deletes its root to a minor cell). Both styles' basic moves are unit-tested.

**Applicability heuristic wiring (rulings 14a/15a).** `nrt_applicability.py` scores 10-chord windows at 50 percent overlap (window = the calibration study's max observed pattern unit 8 plus 2 context chords), gates each window on the triadic-surface floors at the empirical minima of the amenable set (strict 0.143, lenient 0.333) **as a non-triadic-surface screen only**, and computes the eight weighted indicators and three contra-indicators of the derived heuristic (see section 6 for approximations), emitting (score, firing indicators, seam locations) per window.

## 2. The 4-27 style adjudication (ruling 16a)

Pre-declared winner rule (in `trail_gates_v2.py` before the run): lower mean description length per chord across the two 4-27-heavy calibration passages; higher mean per-chord margin breaks a tie.

| Passage | 4-27 share | analogy DL/chord | deletion DL/chord | analogy margin | deletion margin |
|---|---|---|---|---|---|
| Chopin Op. 56 No. 3 mm. 170-224 | 34.9% | 0.10374 | **0.09489** | 0.0275 | 0.0528 |
| Ravel Jeux d'eau mm. 62-72 | 46.4% | **0.12010** | 0.19014 | 0.0875 | 0.0867 |
| **Mean** | | **0.11192** | 0.14252 | | |

The corpus splits 1:1 — deletion reads the Chopin more compactly, analogy reads the Ravel much more compactly (0.120 versus 0.190, because Ravel's planing seventh streams are Childs-move chains that deletion must caricature as triads) — and the pre-declared mean rule adjudicates **analogy as the winner and the adopted default** (`TrailV2Params.seventh_style = "analogy"`); deletion stays fully accessible behind `--seventh-style deletion`. The adopted style also matches the canonical worked example in section 9.8 of `JiMS_Chord_Naming.md`, which writes the dominant seventh as its own `Ri:So7` station.

## 3. Calibration (step 3): the distributions did NOT separate — no threshold frozen

Per the pre-registration's gate 3, the abstain threshold must come from the separation between the per-chord margins of the known-correct fits (Schubert D 911 No. 7 and Chopin Op. 56 No. 3 under v2 scoring) and of the gate-1 synthetic scrambles, frozen BEFORE any fleet run. The runner (`python3 -m tools.tims_to_jims.trail_gates_v2`) produced:

| Distribution | n | values / summary (margin per chord) |
|---|---|---|
| Known-correct (Schubert, Chopin) | 2 | 0.000443, 0.000306 |
| Scrambles (3 pieces x 3 kinds x 8 seeds) | 70 graded + 2 unique fits | min 0.000000, mean 0.000528, max 0.002722 |

**The distributions do not separate: the known-correct minimum (0.000306) sits BELOW the scramble mean (0.000528) and far below the scramble maximum (0.002722).** Raw (non-per-chord) margins overlap the same way (known-correct 0.0275-0.078 versus scramble maximum 0.204). No threshold is frozen. Per the pre-registration, THIS IS THE REPORTABLE FINDING: under the pre-registered margin metric the probe cannot distinguish real trails from scrambles at v2, the gate-8 residue fleet does not run, and the trail system stays provisional.

Why this happens (evidence preserved, no post-hoc tuning): the trail-level margin measures decode ambiguity — the description-length gap to the closest genuinely different reading — and a scramble whose chords are mostly exact triads still decodes near-uniquely (the guard admits few rivals per chord), so scrambles earn wide margins on incoherent but unique fits, while the real pieces' margins are bounded by their one genuinely ambiguous station. Margin measures "how alone is this reading," not "how real is this journey." Two of the 72 scrambles decoded with NO admissible rival at all (margin undefined), the degenerate extreme of the same effect.

**Exploratory observation (explicitly outside the pre-registered contract, recorded for a possible future re-registration):** description length per chord looks more discriminative — every scramble population mean sits 1.4-2x above its passage's real fit (Schubert 0.0785 real versus 0.1547 scramble mean; Chopin 0.1037 versus 0.1783; Liszt 0.1528 versus 0.2157) — but it does not separate cleanly either (minimum scramble 0.10174 undercuts the real Chopin 0.10374), and the pre-registration froze margin, not description length, as the gate-3 metric. Changing metrics now would be exactly the after-the-fact tuning pre-registration exists to prevent; any such change needs a new owner-approved registration.

## 4. Falsification gates (step 4): pass/fail per gate

| Gate | What it tests | Verdict | Evidence |
|---|---|---|---|
| 1 — wrong-trail rejection | every scramble grades below the frozen threshold | **FAIL (dependent on gate 3)** | no threshold exists to grade against; 2 of 72 scrambles additionally fit uniquely (no margin at all); per the pre-registration this costs every fitted trail its evidentiary standing pending a better-calibrated confidence grade |
| 2 — pattern-aware scoring | repeats compress; ties dissolve decisively; trail-level ambiguity; station identities preserved | **PASS** | compression law unit-tested (first statement full price, repeats discounted); synthetic near-tie dissolves at margin 0.054; real margins widen 0.0/0.01/0.01 to 0.078/0.0275/0.0875; station changes vs v1: 0 unsanctioned in all three pieces (every change is a gate-5 point-set or ruling-16a seventh) |
| 3 — calibrated abstain threshold | known-correct vs scramble margin distributions separate; threshold frozen | **FAIL — the pre-registered honest outcome** | distributions above; no threshold frozen; fleet does not run |
| 4 — engraved-surprise guard | pattern wins ties; staff-attested breaks survive any prior, flagged | **PASS** | both directions unit-tested including a novelty-floor-0 (arbitrarily strong) prior; guard is structural inadmissibility, not a weight |
| 5 — point-set stations | non-tertian sonorities located by their own members, zero mismatch, no triangle force-fit, surroundings unchanged | **PASS** | unit tests (exact point-sets, operator silence, transparency); 19/6/7 non-tertian stations in Schubert/Chopin/Liszt fitted as point-sets |
| 6 — perturbation robustness | dropout, boundary shifts, member jitter leave distant stations and the type stable | **PASS** | 72 perturbation runs across the three pieces: type stable in all; station stability mean 0.999/0.9994/1.0, minimum 0.9882 |
| 7 — token round-trip | fitted trails serialize to v0.1 tokens and parse back byte-exactly with classification inputs | **PASS** | all three real trails byte-exact through render-parse-render-parse, net displacement and type preserved, checksum (net fifths + mode parity) emitted; multi-letter flip words (`PLP`, `LR`) round-trip in tests and appear in the real Chopin trail |
| 8 — residue fleet | 96 workable residue chords against the frozen threshold | **NOT RUN** | blocked by gate 3 as pre-registered, and in any case reserved for the project's go/no-go on these gate results |

## 5. Re-validation against the v1 baselines

All three validated pieces re-fit under v2 (adjudicated analogy style, same anchors as the v1 runs preserved at `./Temp/trail-probe/`); v2 artifacts at `./Temp/trail-probe-v2/`.

| Piece | v1 margin (bar to beat) | v2 margin | Type | Net (fifths) | Station changes vs v1 |
|---|---|---|---|---|---|
| Schubert D 911 No. 7 (whole song, 176 chords) | 0.0 | **0.078** | (b) = v1 | +0 = v1 | 131 same, 19 point-set, 26 seventh, 0 other |
| Chopin Op. 56 No. 3 mm. 170-224 (90 chords) | 0.01 | **0.0275** | (b) = v1 | +0 = v1 | 53 same, 6 point-set, 31 seventh, 0 other |
| Liszt Tarantella mm. 310-335 (75 chords) | 0.01 | **0.0875** | open = v1 | +6 = v1 | 57 same, 7 point-set, 11 seventh, 0 other |

Every margin clears its v1 baseline; types and net displacements are identical to v1; every station change is sanctioned by gate 5 (non-tertian point-sets) or ruling 16a (4-27 seventh stations). The Schubert trail now reads, in canonical tokens, `La5 · La:Re7 · Fa:Do5 · L@La5 · Ti7 · Mi:Do5 · …` — the raised-seventh out-and-back of the v1/Lewin reading intact, with the `?@MiLaTi` suspension verticals as operator-silent point-sets.

## 6. Applicability heuristic: what fires, and what was approximated

Unit gate (required by the task): on a synthetic hexatonic (PL-cycle) passage versus a synthetic diatonic cadential loop, both clear the triadic-surface screen and only the INDICATORS separate them — amenable score 0.78 versus control 0.0, the control vetoed by two firing contra-indicators (functional cadence, monotonal diatonic span). Real-corpus demonstration (not a gate): Chopin op56n3 mm. 170-224 peaks at 0.174 (window 70-80, firing chromatic-parsimony and chromatic-third, one pan-triadic-flagged window, seams at chords 72 and 77) with mean 0.0435; the Bach BWV 1001 Adagio control never fires a load-bearing indicator, never flags, peaks at 0.087 (dominant-absence only), mean 0.0193. The separation is directionally right and weak in absolute terms; the indicator thresholds are literature-derived, not yet corpus-calibrated.

Approximations, documented per the task order (all also in the module docstring): the "prevailing diatonic set" is the best-covering diatonic pitch-class collection of the window rather than a key-annotation-derived set (the DCML localkey string feeds only the tonicization-churn clause); voice-leading distances and equal-octave-division runs are computed in 12-TET (12-tone equal temperament) pitch classes because the literature defines them there, everything else stays on the spelled stack of fifths; indicator 7's "no authentic cadence" clause is folded into indicator 8's dominant-syntax detector; indicator 6's "different hexatonic systems" condition is approximated as "the stack's flanking triads have different pitch-class roots"; hexatonic-pole and SLIDE detection is spelled (stack-of-fifths) rather than enharmonic.

## 7. Honest anomalies

- **A1 (found and fixed, test-pinned):** the first v2 Liszt fit reported net displacement +2 against v1's +6 because the passage's opening `IV(#4)` vertical {Do, Mi, Fi} contains no complete triad, became a point-set under gate 5, and its median-tone rep then defined the measurement start. Fix: a located point-set asserts no map role (section 9.5), so the classification's default measured endpoints skip point-set stations; the regression test `test_point_set_endpoints_do_not_define_net_displacement` pins it. After the fix Liszt reads +6, matching v1.
- **A2:** two of 72 scrambles (both Chopin member-substitution scrambles) decoded with no admissible rival trail, so their margin is undefined — the extreme of the margin-metric weakness that gate 3 surfaced; they are reported in the gate-1 row and excluded from the scramble distribution.
- **A3:** margins under the deletion style are consistently wider than under the adjudicated analogy style (e.g. Schubert 0.209 versus 0.078) because deletion collapses seventh readings into the cell alphabet and leaves fewer rivals; the adjudication rule was description length, not margin, and was declared before the run.
- **A4:** the mode-parity checksum is undefined (reported as null) when a trail's first or last station is not a cell — the real Chopin trail starts on a seventh station and the Liszt trail on a point-set.
- **A5:** the real-corpus applicability separation (0.174 versus 0.087 peak) is weak; treat the wiring as instrumentation, not as a validated classifier, pending corpus calibration of the firing thresholds.

## 8. Verification evidence

Red-first: all three test files were written before their modules and observed failing with `ModuleNotFoundError` (module import is the red oracle for a new module); the engraved-break flagger additionally went red mid-development (2 flags where 1 was correct) and was fixed by strengthening period-1 establishment. Narrow verifier: `python3 -m pytest tools/tests/test_tims_to_jims_trail_probe_v2.py tools/tests/test_tims_to_jims_trail_tokens.py tools/tests/test_tims_to_jims_nrt_applicability.py -q` — 36 passed. Broad gate: `python3 -m pytest tools/tests -q` — **1343 passed** — plus `python3 tools/check_tims_to_jims_data.py --mode incremental` — "TiMS-to-JiMS data validation passed (incremental)". Gate runner: `python3 -m tools.tims_to_jims.trail_gates_v2 --source-root ./local-corpora/distant_listening_corpus --adjudications research/tims_to_jims/adjudications.json --out ./Temp/trail-probe-v2/gates_results.json` (deterministic seeds; results JSON preserved there alongside the three v2 fit JSONs and the two applicability JSONs).

## 9. Next actions

The gate-8 fleet awaits the project's go/no-go on these gate results, and per gate 3's failure it cannot run under this registration in any case. The smallest honest next actions are project decisions: whether to re-register gate 3 with a confidence grade that measures journey quality rather than decode uniqueness (the preserved description-length-per-chord evidence is the natural candidate, with its Chopin overlap noted), and whether the analogy default adopted by the 16a adjudication should also be reflected in the canonical section 9 text. This report takes neither step on its own authority.

## 10. Provenance

This report accompanies probe v2, its tests and the pre-registration annex.

## Gate 3 struck (project ruling, 2026-08-06)

The calibrated-abstention gate has been deleted from the grading metric by project ruling, on the ground that the trail margin measures how uniquely a passage decodes rather than how well the decoding matches the music, so it cannot discriminate a real trail from a scramble in principle. Gate 1 falls with it, since it graded scrambles against the struck threshold; its scramble suite is kept as evidence. The five substantive gates that passed — pattern-aware scoring, the engraved-surprise guard, point-set stations, perturbation robustness, and token round-trip — are unaffected. The project therefore has no confidence measure for trail fits, holds none by default, and must register any future measure before using it. See the amendment section of the pre-registration for the full statement.
