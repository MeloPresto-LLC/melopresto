<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# The Trail Layer: Fitted Trails as First-Class Canonical Corpus Data

**Date:** 2026-08-06. **Workstream:** `TiMS_to_JiMS`. **Authority:** project instruction of 2026-08-06 that trails must become first-class corpus data alongside chord names rather than living only in report files, together with the same day's project ruling striking the confidence-measure gate that had previously blocked this integration.

## 1. What the trail layer is

A trail is a passage's harmonic journey across the JiMS button-field's map of tonal space, written as a `·`-separated string of station names in the canonical section-9 trail notation (section 9 of `JiMS_Chord_Naming.md` in the `chord_research` repository, mirrored in `research/tims_to_jims/downstream-interpretation-contract.md`). Until now the fitted trails existed only as loose artifacts under `Temp/trail-fleet/` and as prose in `reports/trail-fleet-report.md`, which meant no consumer of the canonical authority could ask "which journey is this chord part of?" or "which chords does this journey cross?" without re-running the fitter.

The trail layer closes that gap. The canonical authority now carries a sixth data family, `data/trails.json`, beside `chord-tokens.json`, registered in `manifest.json` under `data_files.trails` exactly as the other five families are. One row is one fitted trail, of record schema `jims-trails/v1`. The load-bearing addition is `chord_token_ids`: the ordered list of chord-token identifiers the trail covers, which turns a trail from a description into a join.

Nothing in this layer re-fits anything. Trail fitting stays in `tools/tims_to_jims/trail_probe_v2.py`, segmentation in `trail_segments.py`, and the fleet run in `trail_fleet.py`. The generator ingests what those wrote and links it to the authority.

## 2. The schema, `jims-trails/v1`

The file envelope is the authority-wide one — exactly `{"schema_version": "jims-tims-to-jims/v1", "rows": [...]}` — so every existing reader keeps working; each row names its own record schema in `trail_schema_version` so trails can be versioned independently of the authority.

| Field | Meaning |
|---|---|
| `trail_id` | Stable identifier, `trail:<analysis_id>:<passage\|whole>:<start>-<end>`. Unique across the dataset. |
| `trail_schema_version` | `jims-trails/v1`. |
| `scope` | `residue_passage` (one of the fitted residue passages of the trail fleet) or `whole_piece` (a whole-composition segmentation profile). |
| `composition`, `work_id`, `analysis_id`, `corpus_id` | Identity, using the same identifiers `chord-tokens.json` uses. |
| `row_interval` | The covered span as observation-row indices within the composition. |
| `source_location_start`, `source_location_end` | The source-location strings of the first and last covered chord. |
| `mn_range`, `n_chords` | The measure range and the number of chords covered. |
| `token_string` | The trail in canonical section-9 notation, or `null` when the strict v0.1 grammar refused a station. |
| `token_refusal` | The refusal text whenever `token_string` is `null`. |
| `trail_type`, `trail_type_name` | The v0.1 taxonomy — `a` closed circuit in window, `b` closed circuit with excursion, `c` drift, `d` hybrid — plus the classifier's honest `open`, each with its plain-English name. |
| `type_note` | The classifier's own sentence about why it chose that type. |
| `net_displacement_fifths` | Net displacement along the stack of fifths. |
| `out_leg`, `home_leg` | The outward and homeward legs as station labels. `null` for whole-piece records, whose segmentation artifact does not carry legs. |
| `corridor_transits`, `pointset_stations` | The diminished-seventh and augmented stacks the trail passes along, and the non-tertian point-set stations it stands on. `null` for whole-piece records for the same reason. |
| `segment_pattern`, `notated_global_key` | The segmenter's verdict (`all_trail`, `bookends`, or `all_functional`) and the notated key gloss for the composition. |
| `segments` | The segmentation into `tonal_bookend` and `trail_interior` segments, each with its absolute row interval, measure range, chord count, home centre (`home_center_label`), notated-key gloss (`notated_key`, `notated_local_key`), token string, and the chord-token identifiers at its first and last chord. |
| `seams` | The chord-exact switches between segments: absolute row index, measure and onset, direction (`departure` or `return`), the home centre and notated key in force, whether the seam moved under refinement, and `chord_token_id`, the exact chord at which the notation switches. |
| `cusp` | The passage's cusp value and its description lengths, plus the composition-level cusp value and the basis it was computed on. |
| `applicability` | The applicability seams, the literature verdict and its source, whether the owner listed the composition, the literature-anchored cusp cutoff, and an explicitly `null` score with the reason it is null. |
| `chord_token_ids` | **The join.** One `token_id` from `chord-tokens.json` per covered chord, in order. |
| `provenance` | The corpus, citation, rights, transformation version, and consumer, as the other families carry. |

**How a consumer joins a chord to its journey.** Position *i* of `chord_token_ids` is the chord standing at position *i* of `token_string`. To go from a chord to its station, find the trail whose `chord_token_ids` contains that chord's `token_id` and read the station at the same index. To go from a trail to its chords, read the list. Segment and seam boundaries name the same identifiers, so a segment's first chord and a seam's switching chord are chord-exact rather than approximate.

## 3. Generating and validating

The generator is `tools/tims_to_jims/trail_layer.py`, with a command line consistent with the other tools in that directory:

```
python3 -m tools.tims_to_jims.trail_layer \
    --fleet-dir ./Temp/trail-fleet \
    --source-root ./local-corpora/distant_listening_corpus \
    --authority-root ./local-corpora/_derived/canonical \
    --adjudications research/tims_to_jims/adjudications.json \
    --summary-output /tmp/trail-layer-summary.json
```

It writes `data/trails.json`, registers it in the authority manifest, and prints a machine-readable coverage summary. `--dry-run` builds and reports without writing. It must be run after the authority itself is regenerated, so the two stay consistent.

The link is established this way: a fitted artifact records its span as a row interval over the composition's observation sequence — the time-ordered chords that survive the stage-1 vertical reduction of `trail_probe.passage_observations` — and every observation carries the `source_location` string that the canonical chord tokens also carry. Re-deriving that observation sequence is a deterministic read of the source tables, not a re-fit, and it names the exact chord token behind every station. Measure number plus onset would have been the obvious shortcut and is unsafe: ten of the fifty works involved contain duplicate measure-and-onset pairs, so the full source location is the only sound key.

Validation lives in `tools/check_tims_to_jims_data.py` and runs on every invocation. The trails dataset is optional-but-validated-if-present, so an authority predating the trail layer keeps validating unchanged. Where the dataset is present the checker requires every field with the right type, restricts `trail_type` to the four-way taxonomy plus `open` and requires the plain-English name to agree with it, parses every `token_string` with `tools/tims_to_jims/trail_tokens.py` and rejects any the grammar refuses, requires every referenced chord-token identifier — in `chord_token_ids`, at segment boundaries, and at seams — to resolve against `chord-tokens.json`, requires the reference count to equal the chord count, requires a recorded refusal wherever a token string is absent, and rejects duplicate `trail_id` values.

## 4. Coverage

Numbers are from the rebuild of 2026-08-07 after the engraved-surface and shape-mapping work of that day, against the authority regenerated by the same session's full reconversion command.

- **78 trails**, comprising **69 residue-passage trails** (every passage the trail fleet fitted) and **9 whole-piece trails**.
- **49 compositions**, all from the Distant Listening Corpus: the 48 residue compositions plus one whole-piece composition not among them.
- **3,996 chord slots** across all trails, resolving to **3,878 distinct chord tokens** — 118 chords lie in both a residue-passage trail and the whole-piece trail of the same composition. Residue-passage trails alone cover 718 chords; whole-piece trails cover 3,278.
- **3,872 of those 3,878 chords carry a canonical JiMS name** (`normalizer_result` of `Named`), as of the rebuild of 2026-08-07 that followed the engraved-surface work and the merge of the Op. 48 literature sweep; the earlier rebuild of the same day reported 3,857 and the build of 2026-08-06 reported 3,850. The fifteen the difference names include the six Grieg Op. 47 No. 7 chords and the four Medtner Op. 26 No. 3 chords the engravings settled.
- Against the whole converted corpus of **284,457 chord tokens** (280,685 of them named after the rebuild of 2026-08-07 that followed the engraved-surface work and the merge of the Op. 48 literature sweep; 280,670 earlier the same day and 280,666 on 2026-08-06), a fitted trail contains **1.36 percent of all chords and 1.37 percent of all named chords**. Against the Distant Listening Corpus alone — the only corpus any trail touches, 242,867 tokens of which 240,008 are named — the figures are **1.60 percent of chords and 1.60 percent of named chords**.
- **96 segments** (74 tonal bookends, 22 trail interiors) and **18 chord-exact seams**.
- **Trail types:** after the re-fits of 2026-08-07, 70 open, 6 closed circuits with excursion, 1 drift, 1 closed circuit within the window, 0 hybrids; the build of 2026-08-06 read 70, 7, 1, 0, 0. The one closed circuit within the window is the Medtner Op. 8 No. 1 passage described in gap 2 below, which no longer needs an excursion once its corrected station is in place. Short windows rarely close, so the dominance of open trails is a property of the windowing, not a finding about the music.
- **Segmentation verdicts:** 56 trails whose passage the segmenter reads as functional throughout (`all_functional`), 12 read as trail throughout (`all_trail`), and 10 with the bookend pattern.

## 5. Honest gaps and anomalies

1. **One whole-piece profile yields no trail record.** `grieg_lyric_pieces/op54n05` segments as `all_functional`: the segmenter found no trail interior anywhere in the piece, so there is no fitted trail to record. Recording it as a trail would assert a journey the segmenter explicitly declined to find. Every one of the 69 fitted residue passages was integrated; this is the only fitted artifact that produced no row, and it is a segmentation profile rather than a fitted trail.

2. ~~**One trail carries no token string.** `trail:dcml:bartok_bagatelles:op06n09:published:passage:35-43` (Bartók, Bagatelle Op. 6 No. 9, mm. 29–37) has a member at stack-of-fifths position −19, outside the 35-class note field Fu..Tw, so the strict v0.1 grammar refuses to serialize it. The record carries the refusal text in `token_refusal` and `null` in `token_string`, exactly as the fleet delivered it; its classification, legs, transits, and chord links are all present.~~ **Corrected 2026-08-07 under project ruling 5a: this gap is closed and every trail in the dataset now carries a token string.** The refusal was inherited: the trails layer ingests fitted output and never re-fits, so the record still carried the refusal from the day the passage was fitted, when the chord at m. 33 was unnamed and its station was built on the corrupt expansion's out-of-field tone at −19 fifths. That chord has since been named `?@DoMuSeTe` from its rebuilt staff surface. Re-fitting the passage with the current probe and segmenter replaced the station `?@DoSeTu(-19)` with `?@DoMuSeTe`, and the trail now reads `Do7 · Le:Do5 · La:Ti7 · Fa:Do5 · ?@DoMuSeTe · ?@SeDoRa · ?@MuFaLe · Fe:Re7 · ?@DeMeFeTe`. The trail's type is still open and its net displacement is still −8 fifths, so the journey's shape is unchanged; what changed is that its fifth station can now be written. The rebuilt dataset reports zero token refusals. Two further fitted artifacts were stale for the same inherited reason and were re-fitted in the same pass, because ruling 2a of the same day had adopted new staff surfaces inside them. The Medtner Op. 8 No. 1 residue passage (rows 122 to 130, mm. 47 to 50) had its fifth station corrected from `Sy:m3³` to `Ri:m3³` and its corridor transit from `SEG[m3:Fi-Ri-Ty-Sy]` to `SEG[m3:Do-La-Fi-Ri]`, which changes the trail's classification from a closed circuit with excursion to a closed circuit within the window: the passage no longer leaves the naming window at all. The Grieg Op. 68 No. 6 whole-piece profile changed at six of its 198 stations, two of them the chords ruling 2a renamed (`Dy:Ti7` to `Di:So7` at rows 60 and 134) and four of them consequential re-fits elsewhere in the same path; its bookend pattern and both seam positions are unchanged.

3. **The applicability score is null everywhere.** The trail-fleet run computed windowed neo-Riemannian applicability scores but persisted only the seam list, and every fitted artifact's seam list is empty. Each record therefore reports `applicability.score` as `null` with `score_basis` stating why, alongside the seams, the literature verdict, and the cusp cutoff that were persisted. Recomputing the scores would have meant re-deriving analysis rather than ingesting it, which this layer does not do. Persisting per-window scores in a future fleet run would fill this in without any schema change.

4. **One trail has no composition-level cusp or literature verdict.** The whole-piece profile for `liszt_pelerinage/162.03_Tarantella_da_Guillaume_Louis_Cottrau._Presto_e_canzone_napolitana` belongs to a composition that is a cusp-calibration anchor rather than a residue composition, so the fleet summary's per-composition table does not cover it. Its `cusp.composition_cusp_per_chord` and `applicability.literature_verdict` are `null` rather than invented.

5. **Whole-piece trails carry no legs or transits.** The segmentation artifact records a trail interior's type, net displacement, and token string but not its outward and homeward legs, corridor transits, or point-set stations. Whole-piece records report `null` for those four fields rather than an empty list, which would have read as "none found".

6. **Coverage is deliberately narrow.** The trail fleet fitted passages around the workable residue chords, not the corpus at large, so 1.4 percent corpus coverage is the expected consequence of that scope, not a shortfall of this layer. Widening coverage means fitting more passages, which is a fleet decision, not a schema one.

7. **Pre-existing chord-token validation failures remain, and twelve of them sit inside trails.** Validating the whole regenerated authority reports 41,605 chord-token errors. Of these, 41,590 are rows of the Jazz Harmony Treebank and Rock Corpus partitions that lack `application_base_ngen` because they were converted before that field existed and the Distant Listening reconversion does not touch them. The remaining 15 messages fall on 12 Distant Listening rows, and every one of those 12 rows is a rule-17 `?@` documented-unknown name — `?@ReSoSiTi` in Beethoven Op. 18 No. 3, four `?@` names appearing twice each in Grieg Op. 68 No. 6, `?@TiReFaSi` twice in Medtner Op. 34 No. 2, and `?@MeSoLaDi` in Medtner Op. 35 No. 1. The checker's rule that a silent analytical root must be spelled with a leading tilde does not accommodate the `?@` form, whose analytical root is not attributed at all; that is a gap in the chord-token checker, not in the data or in the trail layer. All 12 lie inside a fitted trail, which is unsurprising: `?@` names are exactly the residue the trail fleet was pointed at. All 41,605 errors are reproduced identically by the pre-change checker on the same regenerated data, so none is caused or worsened by the trail layer. They are noted here because they mean the authority does not pass `--mode final` today, and they belong to a separate piece of work. **Updated 2026-08-07:** the Distant Listening half of this gap is closed. The checker change that landed with the re-examination pass of 2026-08-06 accommodates the `?@` form, so re-validating the regenerated authority on 2026-08-07 reports 41,590 chord-token errors and every one of them is a Jazz Harmony Treebank or Rock Corpus row missing `application_base_ngen`; none falls on a Distant Listening row and none falls inside a trail. The authority still does not pass `--mode final`, but only because of the stale jazz and rock partitions, whose reconversion the owner deferred on 2026-08-07 until the Distant Listening residue reaches zero.

8. **The trails themselves validate clean.** Against that same regenerated authority the checker reports zero trail errors: every one of the 3,996 chord-token references resolves, every token string round-trips byte-exactly through parse-and-render, and no `trail_id` repeats.
