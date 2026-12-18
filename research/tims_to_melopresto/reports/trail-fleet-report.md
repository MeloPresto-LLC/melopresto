<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Trail Fleet Report: Ungraded Trails and Naming Candidates for the Workable Residue

**Date:** 2026-08-06. **Workstream:** `TiMS_to_JiMS`. **Authority:** project rulings 17b (modified) and 18b of 2026-08-06. Per ruling 17b, every trail in this fleet is delivered UNGRADED — the pre-registered confidence-grade machinery (gate 3 of `research/tims_to_jims/trail-preregistration.md`) failed as pre-registered and was replaced by the literature-anchored cusp calibration in the companion report `nrt-cusp-calibration.md`; no trail here carries a grade and none was withheld. Per ruling 18b, the seventh-chord treatment (the Childs analogy style, which fits dominant and half-diminished sevenths as first-class stations) is a report-level default only, and no canon text was touched. This fleet emits NAMING CANDIDATES only — no adjudication records were created or modified; every candidate awaits an project ruling.

## 1. What ran

Probe v2 (the pattern-aware trail fitter) ran over every workable-residue passage: the 96 residue chords enumerated from the data-chain-audit detail file (`./Temp/data-chain-audit/detail.json`), excluding the 13 owner-excused Schulhoff chords, grouped into passages of each residue chord's row plus four context chords on each side, merged whenever the windows touch. That yields 69 passages across 48 compositions, and every one of the 96 residue chords was located and fitted (none missing). Runner: `tools/tims_to_jims/trail_fleet.py`; per-passage deliverables and the machine-readable summary live at `./Temp/trail-fleet/` (one JSON per passage with the fitted trail tokens, type, legs, net displacement, corridor transits, seams and pattern breaks, cusp values, literature verdict, and naming candidates; plus `fleet_summary.json` and `retrodiction.json`).

## 2. Headline numbers

- **69 passages fitted, 69 trails delivered, zero abstentions** (per ruling 17b there is no grading machinery to abstain with; the honest reservations live in the cusp calibration instead).
- **Trail types:** 61 open trails (net displacement neither zero nor a multiple of twelve fifths), 7 closed circuits with excursion (net zero, with tones leaving the naming window), 1 drift trail (net displacement a multiple of twelve fifths — Mendelssohn Op. 80/iii, net +12, closed-sounding only under twelve-tone equal temperament), 0 closed circuits within the window, 0 hybrids. Short windows rarely close, so the dominance of open trails is expected and is a property of the windowing, not a discovery about the music.
- **Naming candidates for all 96 residue chords: 33 station-frame names** (the trail assigns a cell, pair, or seventh station, so the candidate is a functional-shape name such as `My:Do5`), **62 documented-unknown names** (the trail assigns a corridor stack or point-set station, so the candidate is the rule-17 `?@notelist` form built from the chord's own members, bass first), and **1 honest refusal** (Bartok Bagatelle No. 9 m. 33: a member at stack-of-fifths position -19 lies beyond the 35-class note field Fu..Tw, so no `?@` spelling can be written).
- **One trail-token refusal:** the same Bartok No. 9 passage (mm. 29-37) cannot serialize to canonical v0.1 trail tokens for the same off-field reason; its fit, classification, and candidates are delivered with the refusal recorded in place of the token string.

## 3. Retrodiction check on the three validated pieces

The three PR-92 validated fits were re-run with the same anchors and parameters and compared against the preserved artifacts at `./Temp/trail-probe-v2/`: Schubert D 911 No. 7 (description length 13.8236, type b, net 0), Chopin Op. 56 No. 3 (9.3363, type b, net 0), Liszt Tarantella (11.4613, type open, net +6). **All three are unchanged to the fourth decimal place with zero station drift** (station-by-station label comparison; full diff in `retrodiction.json`). The additive payload change this task made to `tools/tims_to_jims/trail_probe_v2.py` (an injectable token string for refusal cases) altered nothing.

## 4. Per-passage table

Passage cusp is the cusp metric computed on the passage itself; composition cusp is the composition's ordering value from the calibration (the literature-attested span where one exists, pooled residue passages otherwise). Candidates are per residue chord in the passage: "station-frame" is a functional-shape name, "?@" is the rule-17 documented-unknown form, "refusal" is an off-field honest refusal.

| Composition | mm | Chords | Passage cusp | Composition cusp | Literature verdict | Trail type | Candidates |
|---|---|---|---|---|---|---|---|
| grieg_lyric_pieces/op68n06 | 62-72 | 9 | +0.1153 | +0.0700 | SILENT | open | 1 (1 station-frame) |
| grieg_lyric_pieces/op68n06 | 134-144 | 9 | +0.1153 | +0.0700 | SILENT | open | 1 (1 station-frame) |
| cpe_bach_keyboard/wq117n13 | 2-2 | 9 | +0.0561 | +0.0561 | SILENT | open | 1 (1 ?@) |
| medtner_tales/op35n04 | 47-51 | 9 | +0.0272 | +0.0272 | APPLICABLE | open | 1 (1 ?@) |
| liszt_pelerinage/161.07_Apres_une_lecture_du_Dante | 160-163 | 9 | +0.0150 | +0.0249 | APPLICABLE | open | 1 (1 ?@) |
| liszt_pelerinage/161.07_Apres_une_lecture_du_Dante | 333-335 | 10 | +0.0485 | +0.0249 | APPLICABLE | open | 2 (2 ?@) |
| medtner_tales/op34n03 | 54-57 | 9 | +0.0044 | +0.0172 | APPLICABLE | open | 1 (1 ?@) |
| medtner_tales/op34n03 | 58-62 | 9 | -0.0033 | +0.0172 | APPLICABLE | open | 1 (1 ?@) |
| medtner_tales/op26n03 | 45-56 | 21 | +0.0169 | +0.0169 | SILENT | open | 7 (2 station-frame, 5 ?@) |
| ABC/n03op18-3_02 | 87-88 | 10 | +0.0160 | +0.0160 | SILENT | open | 2 (2 ?@) |
| liszt_pelerinage/160.09_Les_Cloches_de_Geneve_(Nocturne) | 87-95 | 9 | +0.0156 | +0.0156 | SILENT | open | 1 (1 ?@) |
| medtner_tales/op42n03 | 127-128 | 9 | +0.0144 | +0.0144 | SILENT | open | 1 (1 ?@) |
| ABC/n06op18-6_04 | 22-26 | 9 | +0.0138 | +0.0138 | SILENT | open | 1 (1 station-frame) |
| ravel_piano/Ravel_-_Jeux_dEau | 68-73 | 18 | -0.0271 | +0.0102 | APPLICABLE | open | 3 (3 station-frame) |
| chopin_mazurkas/BI89-4op24-4 | 2-6 | 9 | +0.0089 | +0.0089 | SILENT | open | 1 (1 ?@) |
| schumann_liederkreis/op39n10 | 24-26 | 9 | +0.0061 | +0.0061 | SILENT | open | 1 (1 ?@) |
| ABC/n09op59-3_01 | 186-195 | 9 | +0.0039 | +0.0039 | SILENT | closed circuit with excursion | 1 (1 ?@) |
| bach_solo/BWV1003_03_Andante | 19-21 | 9 | +0.0003 | +0.0003 | SILENT | open | 1 (1 ?@) |
| beethoven_piano_sonatas/17-1 | 92-106 | 9 | -0.0002 | -0.0002 | SILENT | open | 1 (1 ?@) |
| grieg_lyric_pieces/op47n07 | 3-17 | 18 | -0.0004 | -0.0004 | SILENT | closed circuit with excursion | 2 (2 ?@) |
| grieg_lyric_pieces/op47n07 | 41-56 | 18 | -0.0004 | -0.0004 | SILENT | closed circuit with excursion | 2 (2 ?@) |
| grieg_lyric_pieces/op47n07 | 80-95 | 18 | -0.0004 | -0.0004 | SILENT | closed circuit with excursion | 2 (2 ?@) |
| bartok_bagatelles/op06n14 | 71-81 | 10 | -0.0015 | -0.0015 | APPLICABLE | open | 2 (1 station-frame, 1 ?@) |
| schubert_winterreise/n07 | 17-22 | 9 | -0.0248 | -0.0016 | BOTH/AND | open | 1 (1 station-frame) |
| schubert_winterreise/n07 | 44-48 | 9 | -0.0249 | -0.0016 | BOTH/AND | open | 1 (1 station-frame) |
| liszt_pelerinage/161.02_Il_Pensieroso | 26-33 | 9 | -0.0022 | -0.0022 | SILENT | open | 1 (1 station-frame) |
| chopin_mazurkas/BI153-3op56-3 | 184-188 | 9 | -0.0039 | -0.0104 | SPLIT | open | 1 (1 ?@) |
| ABC/n10op74_01 | 110-118 | 9 | -0.0113 | -0.0113 | SILENT | open | 1 (1 ?@) |
| bartok_bagatelles/op06n01 | 3-9 | 9 | -0.0117 | -0.0117 | APPLICABLE | open | 1 (1 ?@) |
| bach_solo/BWV1002_08_Double | 25-29 | 9 | -0.0122 | -0.0122 | SILENT | open | 1 (1 ?@) |
| medtner_tales/op34n01 | 104-108 | 9 | -0.0067 | -0.0148 | SILENT | open | 1 (1 ?@) |
| medtner_tales/op34n01 | 161-163 | 9 | -0.0272 | -0.0148 | SILENT | open | 1 (1 ?@) |
| medtner_tales/op34n01 | 172-174 | 9 | -0.0106 | -0.0148 | SILENT | open | 1 (1 station-frame) |
| bartok_bagatelles/op06n11 | 1-6 | 10 | -0.0458 | -0.0160 | APPLICABLE | open | 2 (2 station-frame) |
| bartok_bagatelles/op06n11 | 12-17 | 9 | -0.0306 | -0.0160 | APPLICABLE | open | 1 (1 ?@) |
| bartok_bagatelles/op06n11 | 45-61 | 16 | -0.0059 | -0.0160 | APPLICABLE | open | 2 (1 station-frame, 1 ?@) |
| bartok_bagatelles/op06n11 | 76-79 | 5 | +0.0380 | -0.0160 | APPLICABLE | closed circuit with excursion | 1 (1 station-frame) |
| medtner_tales/op34n02 | 9-11 | 9 | -0.0033 | -0.0164 | SILENT | open | 1 (1 ?@) |
| medtner_tales/op34n02 | 19-21 | 9 | -0.0278 | -0.0164 | SILENT | open | 1 (1 ?@) |
| medtner_tales/op34n02 | 23-25 | 9 | -0.0344 | -0.0164 | SILENT | open | 1 (1 ?@) |
| medtner_tales/op34n02 | 35-37 | 9 | +0.0000 | -0.0164 | SILENT | closed circuit with excursion | 1 (1 ?@) |
| rachmaninoff_piano/op42_07 | 7-9 | 9 | -0.0164 | -0.0164 | SILENT | open | 1 (1 station-frame) |
| medtner_tales/op08n01 | 47-50 | 9 | -0.0172 | -0.0172 | SILENT | closed circuit with excursion | 1 (1 ?@) |
| grieg_lyric_pieces/op68n03 | 61-72 | 14 | -0.0182 | -0.0182 | SILENT | open | 3 (3 ?@) |
| beethoven_piano_sonatas/18-4 | 93-98 | 9 | -0.0199 | -0.0199 | SILENT | open | 1 (1 station-frame) |
| liszt_pelerinage/161.04_Sonetto_47_del_Petrarca | 32-42 | 20 | -0.0135 | -0.0219 | SILENT | open | 3 (3 ?@) |
| liszt_pelerinage/161.04_Sonetto_47_del_Petrarca | 51-62 | 15 | -0.0272 | -0.0219 | SILENT | open | 2 (2 ?@) |
| liszt_pelerinage/161.04_Sonetto_47_del_Petrarca | 64-67 | 9 | -0.0317 | -0.0219 | SILENT | open | 1 (1 ?@) |
| wf_bach_sonatas/F001_n08b | 24-28 | 9 | -0.0256 | -0.0256 | SILENT | open | 1 (1 ?@) |
| grieg_lyric_pieces/op62n04 | 25-28 | 9 | -0.0319 | -0.0319 | SILENT | open | 1 (1 ?@) |
| grieg_lyric_pieces/op62n04 | 49-52 | 9 | -0.0319 | -0.0319 | SILENT | open | 1 (1 ?@) |
| ABC/n08op59-2_04 | 318-324 | 9 | -0.0319 | -0.0319 | SILENT | open | 1 (1 station-frame) |
| grieg_lyric_pieces/op43n04 | 8-14 | 9 | -0.0369 | -0.0369 | SILENT | open | 1 (1 station-frame) |
| bartok_bagatelles/op06n09 | 9-17 | 9 | -0.0806 | -0.0397 | APPLICABLE | open | 1 (1 ?@) |
| bartok_bagatelles/op06n09 | 29-37 | 9 | +0.0011 | -0.0397 | APPLICABLE | open | 1 (1 refusal) |
| schubert_winterreise/n04 | 49-60 | 14 | -0.0418 | -0.0418 | SILENT | open | 2 (2 ?@) |
| bartok_bagatelles/op06n12 | 29-35 | 9 | +0.0017 | -0.0500 | APPLICABLE | open | 1 (1 ?@) |
| bartok_bagatelles/op06n12 | 40-44 | 6 | -0.1275 | -0.0500 | APPLICABLE | open | 1 (1 ?@) |
| ABC/n07op59-1_01 | 152-166 | 9 | -0.0503 | -0.0503 | SILENT | open | 1 (1 station-frame) |
| medtner_tales/op35n01 | 68-70 | 9 | -0.0508 | -0.0508 | SILENT | open | 1 (1 ?@) |
| medtner_tales/op48n01 | 148-152 | 9 | -0.0494 | -0.0514 | SILENT | open | 1 (1 station-frame) |
| medtner_tales/op48n01 | 426-430 | 9 | -0.0533 | -0.0514 | SILENT | open | 1 (1 station-frame) |
| tchaikovsky_seasons/op37a12 | 105-110 | 9 | -0.0572 | -0.0572 | SILENT | open | 1 (1 ?@) |
| tchaikovsky_seasons/op37a12 | 113-118 | 9 | -0.0572 | -0.0572 | SILENT | open | 1 (1 ?@) |
| mendelssohn_quartets/06op80c | 70-74 | 10 | -0.0585 | -0.0585 | SILENT | drift | 2 (2 station-frame) |
| grieg_lyric_pieces/op71n03 | 23-29 | 9 | -0.0600 | -0.0600 | SILENT | open | 1 (1 station-frame) |
| bartok_bagatelles/op06n02 | 8-19 | 26 | -0.0612 | -0.0612 | APPLICABLE | open | 5 (4 station-frame, 1 ?@) |
| rachmaninoff_piano/op42_19 | 9-10 | 9 | -0.0683 | -0.0683 | SILENT | open | 1 (1 station-frame) |
| rachmaninoff_piano/op42_08 | 12-14 | 9 | -0.0911 | -0.0911 | SILENT | open | 1 (1 station-frame) |

## 5. Proposed first ruling batch

The passages below have the strongest converging evidence — a positive or near-cusp metric AND aligned literature testimony AND clean candidates — and are proposed as the first batch for project decisions, strongest first. This is a proposal only; nothing here pre-empts a ruling.

1. **Grieg Op. 68 No. 6, mm. 62-72 and 134-144 (2 chords).** The top cusp value in the entire study (+0.0700 composition, +0.1153 per passage), rule-17 silence records already adopted for the surrounding chords, and the trail assigns the two ruling-12a returnee chords a clean station-frame candidate, `My:Do5` (the major triad on My). The strongest single case on the books.
2. **Medtner Op. 35 No. 4, mm. 47-51 (1 chord).** Cusp +0.0272 with Markson's smoking-gun linear reading (APPLICABLE); candidate `?@MeSeLiDo`.
3. **Liszt Dante sonata movement, mm. 160-163 and 333-335 (3 chords).** Cusp +0.0249 with Yeagley's nonfunctional whole-tone verdict (APPLICABLE); candidates `?@DyMySiTi` (m. 161, fitted as a diminished-seventh corridor transit) and `?@DoMeLu`, `?@DoMeFiTu` (m. 334).
4. **Medtner Op. 34 No. 3, mm. 54-57 and 58-62 (2 chords).** Cusp +0.0172 with Markson's fifths-chain reading (APPLICABLE); candidates `?@LyDyMySi` and `?@SyTyRiFi`, both fitted as corridor transits at the seam Markson calls deliberate notational misdirection.
5. **C.P.E. Bach Wq 117/13, m. 2 (1 chord).** Second-highest cusp in the study (+0.0561); the sweep's unclassified testimony (Bernardy 2020, Richards 2001: linear, resolution melodic not harmonic) points the same way; candidate `?@TeRaFeLu`.
6. **Schubert "Auf dem Flusse", mm. 20 and 46 (2 chords).** The BOTH/AND anchor sits essentially at the cusp, and the trail's candidates are station-frame names — `Ri:So7` (the dominant-seventh station on Ri) at m. 20 and `Ri:Do5` at m. 46 — which literally write Lewin's applied-dominant-of-the-raised-seventh reading in JiMS terms. The literature, the metric, and the candidates all agree here.

That batch would resolve 11 of the 96 residue chords on maximally convergent evidence. The natural second batch is the remaining APPLICABLE-composition chords (Bartok and Ravel), which carry strong literature but frame-side or window-sensitive cusp values (findings 2-7 and 13 of the calibration report).

## 6. Honest anomalies

- **A1 — repeated-strain duplicates.** Grieg Op. 47 No. 7 appears three times with identical values and Grieg Op. 68 No. 6 and Tchaikovsky Op. 37a No. 12 twice each: these pieces repeat their strains literally, so the residue chords recur in musically identical windows and the fits agree exactly. Counted as separate passages because the residue chords are separate corpus rows.
- **A2 — the off-field Bartok chord.** Bagatelle No. 9 m. 33 (`io7(+b4^bb3)`) contains a member at stack-of-fifths position -19, beyond even the 35-class field; both its naming candidate and its passage's trail-token string refuse honestly. Any name for this chord requires an project decision about the field, not better fitting.
- **A3 — the fleet's cusp caveats carry over.** Point-set-heavy passages (most of Bartok) are structurally near-invisible to the cusp metric, and chromatic planing reads as a fifths-space zigzag; see findings 1-7 of `nrt-cusp-calibration.md` before treating any single passage's cusp value as a verdict.
- **A4 — one type-c drift trail.** Mendelssohn Op. 80/iii mm. 70-74 fits as a drift trail at net +12 fifths (closed-sounding only under twelve-tone equal temperament), the fleet's only one; it coheres with Taylor 2023's reading of the passage as an eruption in a distant key, and it is the kind of trail the drift taxonomy was made for.

## 7. Verification evidence

Red-first: `tools/tests/test_tims_to_jims_trail_fleet.py` observed failing with `ModuleNotFoundError` before `tools/tims_to_jims/trail_fleet.py` existed. Narrow verifier: `python3 -m pytest tools/tests/test_tims_to_jims_trail_cusp.py tools/tests/test_tims_to_jims_trail_fleet.py -q` — 19 passed. Broad gate: `python3 -m pytest tools/tests -q` — 1362 passed — and `python3 tools/check_tims_to_jims_data.py --mode incremental` — "TiMS-to-JiMS data validation passed (incremental)". Fleet command: `python3 -m tools.tims_to_jims.trail_fleet --source-root ./local-corpora/distant_listening_corpus --adjudications research/tims_to_jims/adjudications.json --detail ./Temp/data-chain-audit/detail.json --out-dir ./Temp/trail-fleet` (deterministic; re-runs reproduce every value in this report).
