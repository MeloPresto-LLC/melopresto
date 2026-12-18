<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Trail Pre-Registration: The Falsification Program for JiMS Trail Notation (v0.1)

## Purpose and status

This document pre-registers the falsification program for JiMS trail notation (v0.1, provisional) and the trail probe, BEFORE that program runs. Pre-registration means the pass/fail specifications below are fixed in advance of the experiments, so results must be reported against these specifications and cannot be tuned after the fact to look like success. The canonical trail-notation rule text is section 9, "Trail notation (v0.1, provisional)," of `JiMS_Chord_Naming.md` in the chord_research repository, which names this program as its acceptance gate; the mirror for downstream consumers is the "Trail notation (v0.1, provisional)" section of `research/tims_to_jims/downstream-interpretation-contract.md`. The program was ordered by the project's priority ruling of 2026-08-06: finish the neo-Riemannian path-naming system — canonization at v0.1-provisional, probe v2 with pattern scoring, this falsification program, then the residue fleet — before the batch-2 correction review.

## Objects under test

- **Trail notation v0.1** — the token grammar, corridor-station rule, operator-silent-station rule, four-way classification, and checksum defined in the canonical chord_research section.
- **Trail probe v1** — `tools/tims_to_jims/trail_probe.py`, landed with this pre-registration; its red-first unit oracle is `tools/tests/test_tims_to_jims_trail_probe.py` (5 tests). The probe fits a passage's chord sequence as a trail across the map with a second-order Viterbi decode (Viterbi: the dynamic-programming algorithm that finds the single lowest-cost state sequence), reporting total cost, runner-up cost, and margin (runner-up cost minus best cost).
- **Trail probe v2** — the pattern-aware scoring upgrade specified in gate 2 below; it does not exist yet, and this document constrains what it is allowed to be.

Baseline evidence already in hand (probe v1, three exploratory runs preserved at `./Temp/trail-probe/`): Schubert, Winterreise D 911 No. 7 "Auf dem Flusse" (whole song) fit as type (b) with net displacement 0 and margin 0.0; Chopin, Mazurka Op. 56 No. 3 mm. 170-224 fit as type (b) with net displacement 0 and margin 0.01; Liszt, Tarantella (Venezia e Napoli) mm. 310-335 fit as an open planing chain, net displacement +6 fifths, margin 0.01. The margins are thin, which is exactly why gate 2 (pattern-aware scoring) and gate 3 (calibrated abstention) exist; recording the thin v1 margins here is part of the pre-registration.

## The gates

Every gate below states what runs, what passes, and what its failure would mean. A gate that fails does not get quietly reworked until it passes; it gets reported.

### Gate 1 — wrong-trail rejection suite

Synthetic scrambles of the validated passages — shuffled chord orders, randomized member substitutions, and frame-shifted copies that preserve surface statistics while destroying the harmonic journey — must be REJECTED: the probe must abstain or grade them below the calibrated confidence threshold, never fit them with the confidence of a real passage. Pass: every scramble lands below the gate-3 threshold. Failure meaning: the probe is a curve-fitter that finds "trails" in noise, and every fitted trail (including the validated three) loses evidentiary standing.

### Gate 2 — pattern-aware scoring upgrade (probe v2)

Trail cost is redefined as description length (the minimum-description-length principle, MDL: the best reading of the data is the one that compresses it most). Requirements: repeated units compress (a sequence-repeat costs its first statement plus a short repeat reference, not full price each time); pattern-fitting readings win ties DECISIVELY rather than by hair-thin margins; and ambiguity is reported only at trail level (one trail-level alternative-with-margin report, not per-station dithering). Pass: the v2 cost function meets all three requirements on the validated pieces while preserving their fitted trails' station identities. Failure meaning: description-length scoring changes the fitted trails themselves, which would say the v1 fits were artifacts of the naive cost function — a reportable finding about the probe, not a license to keep whichever fit looks better.

### Gate 3 — calibrated abstain threshold

Compute the margin distributions of the known-correct fits (Schubert D 911 No. 7 and Chopin Op. 56 No. 3, under v2 scoring) and of the gate-1 synthetic scrambles. Fix the abstain threshold from the separation between those two distributions BEFORE the residue fleet runs, and freeze it. If the distributions do not separate, THAT IS THE REPORTABLE FINDING: the probe cannot distinguish real trails from scrambles at v2, the fleet does not run, and the trail system stays provisional. The threshold may not be revisited after fleet results exist.

### Gate 4 — the engraved-surprise guard

Owner wording, verbatim: "never overwrite an engraved surprise." Pattern priors win ties, but they never override staff-attested breaks: when the engraved surface (the composer-authored score spelling, the top of the contract's evidence order) contradicts the pattern the scoring prefers, the surface wins and the break is flagged as a finding. The test family must exercise BOTH directions: (i) where the surface is compatible with two readings, the pattern prior breaks the tie and wins; (ii) where the surface attests a break, the break survives against an arbitrarily strong pattern prior and emerges flagged, never silently smoothed. Failure meaning: a probe that smooths surprises is manufacturing the pattern it claims to discover, and its fleet output would be unusable as evidence.

### Gate 5 — point-set stations for non-tertian sonorities

A non-tertian sonority is fitted as a point-set station: located by its own members with zero emission cost against those members (emission cost: the per-station price of explaining the observed tones from the hypothesized map state), and never force-fitted to the nearest triad cell. This is the probe-side enforcement of the operator-silent-station rule: the trail is total, the flip algebra partial, and a located non-tertian station asserts no functional role. Pass: point-set stations cost zero against their own members and the surrounding trail is unchanged by their presence. Failure meaning: the probe injects tertian interpretations the evidence does not license.

### Gate 6 — perturbation robustness on the three validated pieces

On Schubert D 911 No. 7, Chopin Op. 56 No. 3, and Liszt Tarantella: small input perturbations — dropped or duplicated observations, boundary shifts of one observation at passage edges, single-member jitter within a station — must not discontinuously flip the fitted trail or its classification. Pass: fitted stations away from the perturbation site and the trail-type classification are stable. Failure meaning: fits are knife-edge artifacts and per-trail confidence grades would be meaningless.

### Gate 7 — token round-trip

Every fitted trail serializes to canonical v0.1 trail tokens (the `trail := token ("·" token)*` grammar of the chord_research section) and parses back to the identical trail: stations, flip letters, silences, corridor stack names, classification inputs. Pass: byte-exact round-trip on all validated and fleet trails. Failure meaning: the notation cannot carry what the probe finds, so the canon text and the instrument disagree — a defect in one of them that must be named.

### Gate 8 — the residue fleet

Only after gates 1-7: run the probe fleet over the 96 workable residue chords (the currently unnamed remainder of the corpus that the owner has judged workable), fitting a trail for each passage and reporting a per-trail confidence grade against the frozen gate-3 threshold, with abstentions reported as honest outcomes in the denominator. Pass is not "everything fits": pass is that every emitted fit clears the frozen threshold and every non-fit is an explicit abstention. Failure meaning: whatever fraction abstains is the honest measure of how much of the residue trail analysis can actually reach.

### Gate 9 — the closing gate: owner acceptance

Final owner acceptance of EVERY fitted trail, trail by trail, is the last gate; no automated result substitutes for it. Only after gate 9 may the canonical section's provisional marker be removed, by a further project ruling.

## Order of operations

1. Land probe v1 plus this pre-registration (this change).
2. Build the gate-1 scramble suite and the gate-2 v2 scoring, with the gate-4 guard and gate-5 point-set stations as part of v2's definition of cost.
3. Calibrate and FREEZE the gate-3 threshold from the Schubert/Chopin versus scramble separation.
4. Run gates 6 and 7 on the three validated pieces.
5. Run the gate-8 fleet against the frozen threshold.
6. Present every fitted trail for gate-9 owner acceptance.

## Non-goals and failure conditions

This program does not extend the flip alphabet beyond P, L, R, does not add enharmonic identification, does not touch the Rust kernel or any production notation surface, and does not promote trail notation out of provisional status — only the owner can do that, after gate 9. The program as a whole is falsified by: confident fits on scrambles (gate 1), non-separating margin distributions (gate 3), a guard that smooths engraved surprises (gate 4), or knife-edge fits (gate 6). Any of those outcomes is reported as a finding against the v0.1 system, with the evidence preserved.

## Annex A — execution record for steps 2-4 (added 2026-08-06, after the runs; the pre-registered text above is unchanged)

This annex records what the pre-registered program produced when it ran. It is additive: nothing above this heading was edited. Full evidence: `research/tims_to_jims/reports/trail-probe-v2.md` and the preserved run artifacts at `./Temp/trail-probe-v2/` (gate-runner results JSON, the three v2 fit JSONs, the applicability JSONs).

- **Probe v2 landed:** `tools/tims_to_jims/trail_probe_v2.py` (MDL pattern scoring, engraved-surprise guard, point-set stations, 4-27 seventh stations), `tools/tims_to_jims/trail_tokens.py` (gate-7 serialization), `tools/tims_to_jims/nrt_applicability.py` (rulings 14a/15a wiring), `tools/tims_to_jims/trail_gates_v2.py` (deterministic gate runner); red-first unit oracles `tools/tests/test_tims_to_jims_trail_probe_v2.py`, `test_tims_to_jims_trail_tokens.py`, `test_tims_to_jims_nrt_applicability.py` (36 tests).
- **Ruling-16a adjudication (pre-declared rule: lower mean description length per chord over the two 4-27-heavy passages):** analogy 0.11192 beats deletion 0.14252 (Chopin op56n3 favored deletion 0.09489 vs 0.10374; Ravel Jeux d'eau favored analogy 0.12010 vs 0.19014); **analogy adopted as the default seventh style**, deletion kept behind the flag.
- **Gate 1 — wrong-trail rejection: FAIL, dependent on gate 3.** With no frozen threshold there is nothing to grade scrambles against; 2 of 72 scrambles additionally fit with no admissible rival (undefined margin).
- **Gate 2 — pattern-aware scoring: PASS.** Repeats compress; the synthetic near-tie dissolves at margin 0.054; ambiguity is trail-level only; station identities on the three validated pieces show zero unsanctioned changes (all changes are gate-5 point-sets or ruling-16a sevenths).
- **Gate 3 — calibrated abstain threshold: FAIL — the pre-registered reportable finding. NO THRESHOLD IS FROZEN.** Known-correct per-chord margins (Schubert 0.000443, Chopin 0.000306) fall INSIDE the scramble distribution (n=70 graded, mean 0.000528, max 0.002722); raw margins overlap the same way (0.0275-0.078 known-correct vs 0.204 scramble max). Under the pre-registered margin metric the probe cannot distinguish real trails from scrambles at v2; **the gate-8 fleet does not run; the trail system stays provisional.** The threshold may not be revisited now that this result exists; any alternative confidence grade (the preserved description-length-per-chord evidence is the candidate, with its own Chopin overlap noted) requires a NEW owner-approved registration.
- **Gate 4 — engraved-surprise guard: PASS.** Both directions tested, including an arbitrarily strong prior (novelty floor 0); the guard is structural inadmissibility (guard gap 0.25 over the observation's best emission), so no pattern strength can smooth a staff-attested break; breaks emerge flagged.
- **Gate 5 — point-set stations: PASS.** Non-tertian sonorities locate by their own members at zero mismatch, operator-silent, never force-fitted; surrounding trails unchanged; measured trail endpoints skip point-sets (Liszt net-displacement regression found, fixed, test-pinned).
- **Gate 6 — perturbation robustness: PASS.** 72 dropout/boundary/jitter runs across the three validated pieces: trail type stable in all; station stability away from the perturbation site mean 0.999/0.9994/1.0, minimum 0.9882.
- **Gate 7 — token round-trip: PASS.** All three fitted trails serialize to v0.1 tokens and round-trip byte-exactly (render-parse-render-parse) with net displacement, type, and the optional checksum (net fifths + mode parity) preserved; multi-letter flip words per the amended grammar `flip := ("P"|"L"|"R")+` round-trip (the real Chopin trail carries an `LR` word).
- **Gate 8 — residue fleet: NOT RUN**, blocked by gate 3 as pre-registered and awaiting the project's go/no-go on these results in any case.
- **Re-validation:** v2 margins 0.078 / 0.0275 / 0.0875 versus the recorded v1 baselines 0.0 / 0.01 / 0.01 (all cleared); types and net displacements identical to v1 (Schubert b/+0, Chopin b/+0, Liszt open/+6).

## Amendment of 2026-08-06: gate 3 is deleted from the grading metric

project ruling, 2026-08-06: delete the calibrated-abstention test from the grading metric. The reason is that the quantity it calibrated does not measure what a confidence grade must measure. The trail margin is the cost gap between the best-fitting trail and the runner-up, so it measures how UNIQUELY a passage decodes, not how WELL the decoding matches the music; a scrambled passage of mostly-exact triads also decodes uniquely, and therefore earns a wide margin for an incoherent reading. A test of an invalid instrument grades nothing, and keeping it would hold the notation provisional on a measurement that cannot discriminate in principle.

Consequences, stated plainly so nothing is smuggled through this amendment. Gate 3 is struck. Gate 1, the scramble-rejection test, was specified to grade scrambles against the gate-3 threshold and therefore has no instrument; it is struck in its current form, and the scramble suite it built is retained as evidence rather than as a gate. Gate 8, the fleet, was specified to report a per-trail confidence grade against the frozen threshold; it ran ungraded by the project's ruling of the same day, and that is now its standing specification. The remaining gates — pattern-aware scoring, the engraved-surprise guard, point-set stations, perturbation robustness, and token round-trip — are unaffected, and all five passed.

What this does not do: it does not assert that trails are trustworthy, and it does not create a confidence grade by fiat. It records that the project has no working confidence measure for trail fits, that the one it tried is provably unsuitable, and that any future measure must be registered afresh before it is used. Until such a measure exists, trails are delivered ungraded and their evidentiary weight rests on the same footing as the rest of the project's dispositions: the staff surface, the published literature, and the project's rulings.

## Closing record of 2026-08-06: the notation is promoted to v1.0

This section is additive and changes nothing above it. The owner accepted the fitted trails on 2026-08-06 — 69 fitted passages across 48 compositions — and ruled that promotion was thereby unblocked, which is the gate-9 acceptance this program named as its closing gate. The canonical section in `JiMS_Chord_Naming.md` is accordingly retitled "Trail notation (v1.0)" and carries an acceptance record in place of its provisional marker; the mirror in `research/tims_to_jims/downstream-interpretation-contract.md` matches it. The program's outcome as recorded above is unchanged by the promotion: five substantive gates passed (pattern-aware scoring, the engraved-surprise guard, point-set stations, perturbation robustness, and token round-trip), two were struck for using an instrument that cannot discriminate in principle, and the project holds no confidence measure for trail fits, so trails remain ungraded and any future confidence measure must be registered afresh before it is used. Trails fitted after this date inherit the same acceptance criteria unless the owner rules otherwise.

## Registered amendment of 2026-08-11: approximate flips and the vocabulary refit

project rulings 1a, 2a, and 3a of 2026-08-11, registered here BEFORE any code runs, so that results cannot be tuned afterwards.

**The vocabulary change.** Canon §9.3a adds the lowercase approximate flip: where exactly one of two adjacent stations is a dominant or half-diminished seventh, and the unique shortest P/L/R route between the ruling-16a stand-in triads is at most three flips, the move is written as that word in lowercase. Seventh-to-seventh moves stay silent pending a separate Childs-1998 amendment. The uniqueness discipline is unchanged.

**The declared pricing rule.** In the probe, a cell-to-seventh or seventh-to-cell step whose stand-in pair admits a unique word becomes the move token `("approxflip", word)` instead of the generic `("move", ...)` token. Its base price is the same transition-plus-momentum arithmetic every move already pays — the transition layer is already seventh-aware — **plus one additional `bit_cost` as the approximation marker**. Approxflip tokens compress under the same novelty law as every other token. No other price changes.

**The refit protocol.** All 78 trails are refitted once, under the new vocabulary, the 31NoteClassNames kernel inventory, and the `!` silent-root marker together. A before/after table is published for every trail: token string, trail type, segment pattern, net displacement, and cusp per chord. Every classification change must be attributable to the vocabulary change or to the marker/inventory rename, and the table must say which.

**What this amendment does not do.** It creates no confidence measure; trails remain ungraded. It does not permit lowercase words anywhere except at exactly-one-seventh boundaries. The cusp cutoff of 0.008292 is not refitted; if the new vocabulary moves passages across it, that is a reportable finding, not a recalibration.

## Registered amendment of 2026-08-11 (second): uppercase rendering and the Childs pricing

Two additions, registered before the second refit runs.

**Rendering correction (owner, 2026-08-11).** The first amendment's lowercase rendering for stand-in-measured flips is withdrawn: flip-slot operations are uppercase, always. The seventh-shaped station name is itself the visible signal that a flip was measured between stand-ins. The internal `approxflip` move token and its registered price — ordinary move price plus one `bit_cost` marker — are unchanged; only the rendering changes.

**The Childs pricing rule.** Canon §9.3b adopts the nine Childs 1998 operations for seventh-to-seventh moves. In the probe, a seventh-to-seventh step related by exactly one Childs operation becomes the move token `("childs", label)`; where no operation or more than one fits, the generic move token stands. The childs token pays the ordinary transition-plus-momentum price with **no surcharge** — it is exact published theory, not an approximation, so it carries no marker bit — and compresses under the same novelty law as every other token. The refit protocol and the not-refitted cutoff rule of the first amendment apply unchanged.

## Registered amendment of 2026-08-11 (third): the Childs token spelling

Rendering only; registered before the third refit. project rulings: the seventh-operation token is the letter, a dot, then the held pair's and moving pair's JiMS interval names — `S.m3M3`, `C.d5M5` — using the kernel's canonical labels, in which the traditional perfect fifth is **M5** and no perfect-quality name exists outside unison and octave. The dot prevents a C-token reading as a chord name. The internal move token `("childs", label)` and its registered no-surcharge price are unchanged; the digit spelling of the second amendment is withdrawn from the grammar and refused by the parser. No step-species annotation is added: the spelled stations determine every voice's step.

## Registered amendment of 2026-08-11 (fifth): the F/T grammar, the enharmonic equals, and TORUS

project rulings 1a–5a with the localization and wrap rulings, registered before the fifth refit; the canonical specification was updated first. Rendering and record only; no pricing change; fits, classifications, and every cost are untouched.

- The seventh-operation kind letters become **F** (Flip, inversion) and **T** (Transposition): the 41 corpus tokens respell `S.`→`F.`, `C.`→`T.`; the S/C forms are refused by the parser. P/L/R always render as abbreviations.
- The crossing renders as the **enharmonic equals** on the separator — `· Re=Mu ·` for one respelled tone, bare `·=·` for several — where a pitch-class-computed operation's held tones are respelled by a uniform twelve fifths.
- A single-operator cycle closing only by such respelling is recorded in a new per-trail `torus_orbits` field, token `TORUS[op x period : unfolded roots → respelled landing]`; the net-d2 arithmetic stays in the data fields. Compound-word orbits are deferred until a corpus case exists. The TORUS token never appears in the token string.
- The applicability scorer's enharmonic-seam heuristic is replaced by the exact respelling computation.

Expected fifth-refit diff: the 41 respelled operators, the equals separators, the new field, and the applicability indicator values — nothing else, and the chord-name digest byte-identical.
