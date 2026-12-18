<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Does the disposition tool carry every rule the corpus was named by?

Asked on 2026-08-08. The answer was no, and this report records what was missing, what was added, and what is still missing, as a number rather than an impression.

`convert_dcml.convert` and `tools/tims_to_jims/dispose.py` are two front ends over one body of chord-naming rules. The converter writes the corpus; the disposition tool explains, chord by chord, which rule fired and why. They are only useful together if they agree. Nothing measured whether they did, so they had quietly drifted apart, and the tool was reporting chords as unnameable that the corpus had in fact named. That is worse than having no tool: it is a confident wrong answer.

## The four rules that were missing

Each is a rule the converter applies and the tool did not, so each was a class of chord the tool got wrong.

- **The arpeggiation admission.** An arpeggio states a harmony across time rather than at an instant, so where a chord's span lies inside one unbroken single-note run, a member sounding anywhere in that run counts as sounding. The tool's staff comparison read the annotated span and the quarterbeat beside it, and nothing else. The admission now sits in the counterpart search below the span and its margin, because it reaches furthest and so is the last of the pitch-preserving repairs to be consulted.
- **The adjudicated frame shift.** An adopted score surface may state the frame its membership is measured in, and the owner adopted frame and membership together. The tool had no route for it.
- **The 35-class field.** The project ruling of 2026-08-08 that the 21-class functional-naming limit is obsolete. Without it the tool still answered `?@DeMeSeTu` for Schulhoff's Fox-trot m. 50, where the corpus now says `De:So7`.
- **~~The supersession of a standing owner park.~~ Withdrawn on 2026-08-08, the same day it was added.** The tool had implemented project ruling 13b of 2026-08-06, under which a recorded park took a chord out of the machine's hands, and this change had narrowed that so an available name was given anyway, with the park travelling on the disposition as the reason the chord was once held. The owner then observed that this had the relationship backwards. A chord was parked because the rule-set did not yet reach it, so once the rule-set reaches it the parking is a fact about when the rules grew, not a property of the chord. The tool applies the rule-set; it does not record the rule-set's evolution. All park handling is therefore gone from the tool, and this report is where that history now lives. Removing it changed no outcome: parity stayed at exactly 45 of 63 with identical causes, which is the empirical form of the project's point — the parks were doing no work on the chords.

The stage order is unchanged; the frame shift and the extended field are new routes inside stage 5, in the order the converter applies them: the chord as it stands, then the frame an adopted surface states, then a re-centring on an established tonicization, then an adopted re-notated reading, and last the 35-class field. The extended field is last on purpose. It is reached only where every route on the 21-class inner field has already failed, so a chord the inner field names keeps the name it has.

## One pipeline, and what it cost to get there

The disagreements were never really about rules. They were about there being **two implementations of one pipeline** — the converter's, which writes the corpus, and the tool's, which had been rebuilding the same answers from the same inputs by its own code. Four separate reimplementations had drifted: the score-spelling repair, the surface-establishment rule, the symmetric-surface route, and the reader for adopted score surfaces.

Chasing that with four more reimplementations would have closed the gap and reset the drift clock. Instead the converter's naming cascade — 290 lines that had lived inline inside `convert` — is now one function, `name_harmony_row`, and the indexing of adopted adjudications is another, `build_adopted_evidence`. `convert` runs the first over a corpus to write the canonical records; `dispose` runs it over one chord to explain which rule fired. There is one implementation, so the two cannot drift.

Both extractions were verified by the strictest available oracle: the `canonical_name_digest` over all 240,030 chord names is **byte-identical** before and after each one. The refactor changed no name.

| Probe | Before | After |
| --- | --- | --- |
| The 63 hardest chords | 49 of 63 (77.8%) | **63 of 63 (100%)** |
| 800 random chords, corpus-wide | not measured | **796 of 796 (100%)** |

### The measurement bug the random probe found

The random probe reported exactly one disagreement, at Mahler's *Kindertotenlieder* I, m. 67. It was not a divergence. **49 source locations in the conversion carry two harmony rows**, sharing measure, measure number and onset while differing in staff or duration, and the measurement was keyed by location — so it compared one row's disposition against the other row's name. Keyed by `token_id`, which is unique, both probes are 100%.

That is worth recording as its own lesson: the narrow probe could not have found this, because it never sampled a shared location. Widening the population found a defect in the instrument, not in the thing being measured.

### What became of the four defects

| Defect | Fate |
| --- | --- |
| Adopted surface states `root_relative`, tool ignores it | Gone: the tool no longer reads the record: the pipeline does |
| Label-only surface never established | Gone: naming no longer waits on staff corroboration, which the measurement showed the converter never required |
| Symmetric-surface route absent | Gone: the route lives in the pipeline both front ends call |
| Score-spelling repair reimplemented | Gone: there is one implementation |

## The measurement

`tools/tims_to_jims/dispose_parity.py` compares a `dispose --records-out` file against the canonical chord tokens and reports agreement, disagreement, and the cause of each disagreement. It takes `--require-agreement` so it can be used as a gate once the number is high enough to hold a floor under. It needs the restricted corpus, so it does not run in continuous integration; it is a local measurement whose result is committed at `dispose-parity-summary.json`.

```
python3 -m tools.tims_to_jims.dispose \
    --source-root ./local-corpora/distant_listening_corpus \
    --chain-detail <a detail file naming the population> \
    --adjudications research/tims_to_jims/adjudications.json \
    --records-out /tmp/records.json --on-judgement continue --dry-run

python3 -m tools.tims_to_jims.dispose_parity /tmp/records.json \
    ./local-corpora/_derived/canonical/data/chord-tokens.json \
    --summary-output research/tims_to_jims/reports/dispose-parity-summary.json
```

## The residue itself

**Zero, as of the project's decree of 2026-08-08.** Every one of the 240,030 actual chord annotations in the Distant Listening Corpus conversion carries a JiMS name, and all 1,283 works are completely named. The work-failure audit reports no failure classes at all.

The last chord was Schulhoff's *Suite dansante en jazz*, Waltz m. 25, whose labelled E-flat sounds nowhere the machinery can reach. It had been held under project ruling 4a of 2026-08-06, which permitted a dropped-member surface only where an authoritative engraving had been read, and the only published engraving is the 1931 Éditions de la Sirène printing, under United States copyright until 2027-01-01. The owner decreed the name `De:So3+6` directly, on the corpus note table the project lawfully holds. Reading the page is one way to know a member is absent; the project ruling on lawfully held evidence is another. The two routes are separate arguments in the code and the emitted record says which one authorised the drop, because the value of the provenance is that it reports truthfully where the knowledge came from.

## Verification

```
python3 -m pytest tools/tests -q                       # 1,579 passed
python3 tools/check_research_aggregates.py
MELO_CARGO_DENY_NETWORK=1 tools/check_split_readiness.sh   # CHECK-002
```

The narrow oracles are `tools/tests/test_tims_to_jims_dispose.py`, which pins the five-route order, the arpeggiation admission's place in the repair precedence, the extended field being tried before the documented-unknown name, and a park record at a location making no difference to what the tool decides or reports; and `tools/tests/test_tims_to_jims_dispose_parity.py`, which pins that the measurement notices each way the two front ends can disagree.
