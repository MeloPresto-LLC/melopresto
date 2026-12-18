<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# The approximate-flip refit: before and after, all 78 trails

project rulings 1a, 2a, and 3a of 2026-08-11, executed under the registered amendment in `trail-preregistration.md`. Canon §9.3a defines the lowercase approximate flip: where exactly one of two adjacent stations is a dominant or half-diminished seventh, the unique shortest P/L/R route between the ruling-16a stand-in triads is written in lowercase. The lowercase is the honesty marker: the move rests on a stand-in, not on the sounding four-note chord.

## Part 2 and the uppercase correction (2026-08-11, later the same day)

Two changes landed after the table below was generated, in a second registered refit.

**The owner corrected the rendering: flip-slot operations are uppercase, always.** The lowercase marker of the first draft is withdrawn from canon §9.3a and from the tool; the seventh-shaped station name is itself the visible signal that a flip was measured between stand-ins. All 189 stand-in flips now render in capitals (`Mi:So7 · RL@La:Do5`), and the lowercase form is refused by the parser.

**Canon §9.3b adopts the Childs 1998 operations for seventh-to-seventh moves.** The nine operations (his Figure 5, p. 186, pinned verbatim by test), spelled `S23…S65`, `C32`, `C34`, `C65`, are emitted where exactly one operation relates the two stations. In the second refit **41 Childs operators** appeared across the 78 trails — 41 of the 227 seventh-to-seventh adjacencies (18%); the rest are not two-semitone moves and stay honestly silent. Total operator coverage: **478 of 2,443 moves (19.6%)**, up from 250 (10.2%) before part 1.

Against the part-1 state, the second refit changed one trail's segment pattern (Liszt Tarantella rows 209–226, all_functional → bookends) and crossed no cusp cutoffs. The refit's recomputed separation value (0.011232) is recorded in `fleet_summary.json` beside the pinned registered cutoff, which was not refitted.

## The token respelling (2026-08-11, third refit)

The owner ruled the digit spelling out: a token like `C34` could be misread as a chord name, and the digits were Childs's 12-tone interval classes rather than JiMS quantities. The seventh-operation token is now the letter, a **dot**, then the held pair's and the moving pair's **JiMS interval names** from the kernel — `S.m3M3` for Childs's S3(4), `C.d5M5` for his C6(5) — in which the traditional perfect fifth is **M5** (there is no P5 in JiMS; the kernel accepts "P5" only as a reading alias). The dot is load-bearing: chord names never contain one. The third refit changed exactly the 41 operator spellings and nothing else — zero classification, cusp, or station differences — and the digit form is now refused by the parser.

## The unified F/T grammar, the enharmonic equals, and the first TORUS (project rulings 1a–5a, fifth refit)

The two operator alphabets became one grammar. Every atom is a **Flip** (`F.` — a quality-changing inversion holding a pair; self-inverse) or a **Transposition** (`T.` — quality-preserving), with P/L/R as the always-abbreviated triadic flips; Childs's S/C letters, which encoded the derivable similar/contrary direction, are withdrawn and refused by the parser. The kind letters localize per edition like every verbal element of JiMS — the German edition renders W (Wechsel) and T.

The crossing renders as the **enharmonic equals**, showing the respelling in note syllables — `· Re=Mu ·`, or bare `· = ·` where several held tones respell at once — in place of the abstract d2 marker, which lives on in prose and data fields only. Seven crossings stand in the corpus.

The corpus's one **TORUS orbit** wraps with a shown respelling: `TORUS[T.m3M3x4:Fa-Re-Ti-Si→Le]` — Ravel's four-minor-thirds pump, its fourth root Si in the unfolded chain, written Le on the page. In 12-TET every single-interval orbit family (fifths ×12, whole tones ×6, minor thirds ×4, major thirds ×3, tritones ×2) accumulates exactly one d2 per lap, which is why the learner-facing token shows the respelling and leaves the arithmetic to the record. The applicability scorer's enharmonic-seam indicator now also fires on the exact adjacent-fold computation.

Fifth refit diff, verified against the registration: the 41 respelled operators, the 7 equals crossings, the TORUS field — nothing else, and the chord-name digest byte-identical.

## Headline results

- **189 approximate flips** appeared across the 78 trails; exact flips went 250 → 248 (two stations refit to different kinds under the new vocabulary, detailed below).
- Operator coverage across all trail moves rose from 250 of 2,443 (10.2%) to 437 of 2,443 (**17.9%**).
- **7 trails changed type or segment pattern**, and **4 crossed the registered cusp cutoff** (0.008292). Under the amendment these are reportable findings, not recalibrations, and the cutoff itself was not refitted — the refit's own recomputed separation value (0.009003) is recorded in `fleet_summary.json` as a finding beside the pinned registered value.
- The chord-name digest is byte-identical (`76066a81…`): no chord's name moved. The whole change is the trail layer, as required.

## The population problem the refit exposed

The fleet's population source is the data-chain audit detail, which names residue chords — and the residue is now zero, so a plain re-run fitted nothing. The refit therefore runs from the prior artifacts' own recorded compositions and row intervals (`--refit-dir`, added to both the fleet and the segmenter, red-first). The ten whole-piece profiles were re-requested explicitly.

## The example that motivated the work

Schubert, *Auf dem Flusse*, trail interior (bars 23–34), after the refit:

```
Ri:Ti7 · r@La:Do5 · ?@MiLaTi · Mi:Do5 · ?@DiMiLi · ?@DiMiLi · Ti:La5 · Si:m3³ ·
Mi:So7 · rl@La:Do5 · La:Do5 · La:Do5 · RL@Re:Do5 · Re:Do5 · LR@La:Do5 · Mi:La5 ·
Fi:Do5 · So:Do5 · La:So7 · rl@Re:Do5 · Ti:Re7 · Ri:m3³ · Mi:Do5 · LR@Ti:Do5 ·
RL@Mi:Do5 · LR@Ti:Do5 · RL@Mi:Do5 · RL@La:Do5 · La:Do5 · r@Ri:Ti7 · …
```

Every `Mi:So7`-to-triad boundary that was silent now carries its lowercase word; the exact capitals are untouched; the corridors and `?@` stations stay as they were.

## All 78 trails

| Trail | Exact flips before | after | Approx flips | cusp/chord before | after | Changes |
|---|---|---|---|---|---|---|
| ABC:n03op18-3_02:passage:241-250 | 0 | 0 | 0 | +0.0160 | -0.0335 | pattern all_trail→all_functional; CROSSES CUTOFF |
| ABC:n06op18-6_04:passage:32-40 | 0 | 0 | 0 | +0.0138 | +0.0138 | — |
| ABC:n07op59-1_01:passage:191-199 | 6 | 6 | 0 | -0.0503 | -0.0281 | — |
| ABC:n08op59-2_04:passage:427-435 | 0 | 1 | 0 | -0.0319 | -0.0169 | — |
| ABC:n09op59-3_01:passage:332-340 | 0 | 0 | 2 | +0.0039 | -0.0183 | — |
| ABC:n10op74_01:passage:229-237 | 0 | 0 | 0 | -0.0113 | -0.0002 | — |
| bach_solo:BWV1002_08_Double:passage:34-42 | 1 | 1 | 0 | -0.0122 | -0.0211 | — |
| bach_solo:BWV1003_03_Andante:passage:53-61 | 1 | 1 | 0 | +0.0003 | +0.0003 | — |
| bartok_bagatelles:op06n01:passage:1-9 | 0 | 0 | 0 | -0.0117 | -0.0117 | — |
| bartok_bagatelles:op06n02:passage:15-40 | 3 | 3 | 3 | -0.0612 | -0.0311 | — |
| bartok_bagatelles:op06n09:passage:11-19 | 1 | 1 | 0 | -0.0806 | -0.0806 | — |
| bartok_bagatelles:op06n09:passage:35-43 | 0 | 0 | 1 | -0.0033 | -0.0067 | — |
| bartok_bagatelles:op06n11:passage:0-9 | 0 | 0 | 0 | -0.0458 | -0.0458 | — |
| bartok_bagatelles:op06n11:passage:19-27 | 0 | 0 | 0 | -0.0306 | -0.0306 | — |
| bartok_bagatelles:op06n11:passage:53-68 | 0 | 0 | 0 | -0.0059 | -0.0059 | — |
| bartok_bagatelles:op06n11:passage:93-97 | 0 | 0 | 0 | +0.0380 | +0.0380 | — |
| bartok_bagatelles:op06n12:passage:51-59 | 0 | 0 | 1 | +0.0017 | -0.0017 | — |
| bartok_bagatelles:op06n12:passage:71-76 | 0 | 0 | 0 | -0.1275 | -0.1275 | — |
| bartok_bagatelles:op06n14:passage:64-73 | 0 | 0 | 0 | -0.0015 | -0.0015 | — |
| beethoven_piano_sonatas:17-1:passage:146-154 | 1 | 1 | 0 | -0.0002 | -0.0002 | — |
| beethoven_piano_sonatas:18-4:passage:110-118 | 3 | 3 | 0 | -0.0199 | -0.0199 | — |
| chopin_mazurkas:BI153-3op56-3:passage:416-424 | 0 | 0 | 0 | -0.0039 | +0.0183 | pattern all_functional→all_trail; CROSSES CUTOFF |
| chopin_mazurkas:BI153-3op56-3:whole:0-473 | 24 | 24 | 10 | n/a | n/a | — |
| chopin_mazurkas:BI89-4op24-4:passage:2-10 | 1 | 1 | 0 | +0.0089 | +0.0089 | — |
| cpe_bach_keyboard:wq117n13:passage:20-28 | 0 | 0 | 1 | +0.0561 | +0.0528 | — |
| cpe_bach_keyboard:wq117n13:whole:0-78 | 0 | 0 | 0 | n/a | n/a | — |
| grieg_lyric_pieces:op43n04:passage:9-17 | 0 | 0 | 0 | -0.0369 | -0.0369 | — |
| grieg_lyric_pieces:op47n07:passage:116-133 | 0 | 0 | 0 | -0.0004 | -0.0004 | type b→a |
| grieg_lyric_pieces:op47n07:passage:2-19 | 0 | 0 | 0 | -0.0004 | -0.0004 | type b→a |
| grieg_lyric_pieces:op47n07:passage:59-76 | 0 | 0 | 0 | -0.0004 | -0.0004 | type b→a |
| grieg_lyric_pieces:op62n04:passage:27-35 | 0 | 0 | 0 | -0.0319 | -0.0319 | — |
| grieg_lyric_pieces:op62n04:passage:59-67 | 0 | 0 | 0 | -0.0319 | -0.0319 | — |
| grieg_lyric_pieces:op68n03:passage:70-83 | 2 | 0 | 1 | -0.0182 | -0.0036 | — |
| grieg_lyric_pieces:op68n06:passage:138-146 | 2 | 1 | 2 | +0.1153 | +0.1183 | — |
| grieg_lyric_pieces:op68n06:passage:64-72 | 2 | 1 | 2 | +0.1153 | +0.1183 | — |
| grieg_lyric_pieces:op68n06:whole:0-199 | 23 | 23 | 13 | n/a | n/a | — |
| grieg_lyric_pieces:op71n03:passage:16-24 | 0 | 1 | 0 | -0.0600 | -0.0350 | — |
| liszt_pelerinage:160.09_Les_Cloches_de_Geneve_(Nocturne):passage:93-101 | 0 | 0 | 0 | +0.0156 | +0.0156 | — |
| liszt_pelerinage:161.02_Il_Pensieroso:passage:40-48 | 3 | 3 | 1 | -0.0022 | -0.0055 | — |
| liszt_pelerinage:161.04_Sonetto_47_del_Petrarca:passage:48-67 | 4 | 6 | 1 | -0.0135 | -0.0152 | — |
| liszt_pelerinage:161.04_Sonetto_47_del_Petrarca:passage:80-94 | 1 | 1 | 1 | -0.0272 | -0.0292 | — |
| liszt_pelerinage:161.04_Sonetto_47_del_Petrarca:passage:98-106 | 1 | 1 | 1 | -0.0317 | -0.0350 | — |
| liszt_pelerinage:161.07_Apres_une_lecture_du_Dante:passage:276-284 | 0 | 0 | 3 | +0.0150 | +0.0067 | pattern all_trail→all_functional; CROSSES CUTOFF |
| liszt_pelerinage:161.07_Apres_une_lecture_du_Dante:passage:534-543 | 0 | 0 | 1 | +0.0485 | +0.0455 | — |
| liszt_pelerinage:161.07_Apres_une_lecture_du_Dante:whole:0-631 | 67 | 67 | 55 | n/a | n/a | — |
| liszt_pelerinage:162.03_Tarantella_da_Guillaume_Louis_Cottrau._Presto_e_canzone_napolitana:whole:0-710 | 58 | 58 | 41 | n/a | n/a | — |
| medtner_tales:op08n01:passage:122-130 | 0 | 0 | 0 | -0.0228 | -0.0228 | — |
| medtner_tales:op26n03:passage:65-85 | 0 | 0 | 0 | +0.0169 | +0.0111 | — |
| medtner_tales:op34n01:passage:224-232 | 1 | 1 | 0 | -0.0067 | -0.0072 | — |
| medtner_tales:op34n01:passage:379-387 | 0 | 0 | 2 | -0.0272 | -0.0339 | — |
| medtner_tales:op34n01:passage:422-430 | 1 | 0 | 0 | -0.0106 | -0.0106 | — |
| medtner_tales:op34n02:passage:151-159 | 1 | 1 | 0 | +0.0000 | +0.0122 | pattern all_functional→all_trail; CROSSES CUTOFF |
| medtner_tales:op34n02:passage:36-44 | 1 | 1 | 1 | -0.0033 | -0.0056 | — |
| medtner_tales:op34n02:passage:74-82 | 0 | 0 | 0 | -0.0278 | -0.0278 | — |
| medtner_tales:op34n02:passage:89-97 | 0 | 0 | 0 | -0.0344 | -0.0344 | — |
| medtner_tales:op34n03:passage:149-157 | 0 | 0 | 1 | +0.0044 | +0.0011 | — |
| medtner_tales:op34n03:passage:160-168 | 0 | 0 | 0 | -0.0033 | -0.0033 | — |
| medtner_tales:op34n03:whole:0-403 | 7 | 7 | 2 | n/a | n/a | — |
| medtner_tales:op35n01:passage:241-249 | 1 | 1 | 1 | -0.0508 | -0.0542 | — |
| medtner_tales:op35n04:passage:115-123 | 0 | 0 | 0 | +0.0272 | +0.0272 | — |
| medtner_tales:op35n04:whole:0-344 | 12 | 11 | 16 | n/a | n/a | — |
| medtner_tales:op42n03:passage:354-362 | 0 | 0 | 1 | +0.0144 | +0.0111 | — |
| medtner_tales:op48n01:passage:194-202 | 1 | 1 | 2 | -0.0494 | -0.0811 | — |
| medtner_tales:op48n01:passage:629-637 | 1 | 1 | 2 | -0.0533 | -0.0872 | — |
| mendelssohn_quartets:06op80c:passage:217-226 | 0 | 0 | 0 | -0.0585 | -0.0585 | — |
| rachmaninoff_piano:op42_07:passage:20-28 | 2 | 2 | 0 | -0.0164 | -0.0067 | — |
| rachmaninoff_piano:op42_08:passage:33-41 | 3 | 3 | 0 | -0.0911 | -0.0461 | — |
| rachmaninoff_piano:op42_19:passage:48-56 | 1 | 1 | 0 | -0.0683 | -0.0683 | — |
| ravel_piano:Ravel_-_Jeux_dEau:passage:209-226 | 0 | 0 | 2 | -0.0271 | -0.0247 | — |
| ravel_piano:Ravel_-_Jeux_dEau:whole:0-256 | 0 | 0 | 7 | n/a | n/a | — |
| schubert_winterreise:n04:passage:90-103 | 0 | 0 | 3 | -0.0418 | -0.0358 | — |
| schubert_winterreise:n07:passage:110-118 | 2 | 2 | 0 | -0.0249 | -0.0249 | — |
| schubert_winterreise:n07:passage:33-41 | 2 | 2 | 1 | -0.0248 | -0.0343 | — |
| schubert_winterreise:n07:whole:0-175 | 8 | 8 | 6 | n/a | n/a | — |
| schumann_liederkreis:op39n10:passage:62-70 | 1 | 1 | 0 | +0.0061 | +0.0061 | — |
| tchaikovsky_seasons:op37a12:passage:152-160 | 0 | 0 | 1 | -0.0572 | -0.0606 | — |
| tchaikovsky_seasons:op37a12:passage:164-172 | 0 | 0 | 1 | -0.0572 | -0.0606 | — |
| wf_bach_sonatas:F001_n08b:passage:45-53 | 1 | 1 | 0 | -0.0256 | -0.0211 | — |
