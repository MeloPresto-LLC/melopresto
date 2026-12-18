<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Distant Listening Corpus Conversion

The pinned Distant Listening Corpus snapshot contains 243,066 source harmony rows. The current analyzable conversion contains 242,867 rows in 6,853 contiguous tonal regions across 1,283 works after explicitly excluding one 199-row Frescobaldi analysis whose generated table omits chord membership, analytical root, and bass throughout. The converter reads only the canonical per-corpus `harmonies/*.harmonies.tsv` tables; it deliberately excludes legacy duplicate tables and non-harmony TSV files.

The source Traditional incoherent Music System (TiMS) key claims are retained as provenance, not promoted into the JiMS representation. Each analyzed tonal region derives a lattice tonic position and either Do-mode or La-mode. The resulting distribution is 144,223 Do-mode tokens and 98,644 La-mode tokens. The excluded Frescobaldi analysis contains the snapshot's 199 explicit Phrygian rows; excluding it is a source-structure population decision, not a claim that JiMS cannot represent Mi-mode.

Before chord conversion, the corpus-wide tonal-event analyzer assigns every harmony row to exactly one of the 6,854 persistent regions and nests 25,002 applied target events within them. Every chord record now carries its persistent event, optional applied event, and tonal-nature status. After the 1,284 initial states, the persistent timeline contains 2,818 changes to the implied Re0 spelling coordinate, 1,178 mode changes that retain that coordinate, and 1,574 changes of both. Applied events retain boundary ranges and tonicization-versus-modulation ambiguity where the source and deterministic evidence do not settle them.

The score-evidence pass covers 1,283 of 1,284 pieces and resolves 970 previously unresolved events as score-supported returns to the parent. Another 24 receive convergent evidence for unnotated modulation but retain unresolved boundaries, so their authoritative state remains unchanged. Restricted chord records store authoritative nature separately from evidence-supported nature; 110 exact source-span chords and 174 boundary-range chords expose those 24 candidates without pretending that their complete event boundaries are known.

The normalizer names 240,029 tokens. It returns `InsufficientInterpretation` for 2,837 tokens and `Unparseable` for 1 token. These outcomes remain first-class records; the converter does not guess missing shape roots or silently discard source inconsistencies. Three malformed Scarlatti half-diminished annotations use observed score-span membership and bass while retaining label-derived analytical roots, medium confidence, and explicit source warnings. The score-spelling repair admits 32 source-field crossings for which the digital score proves every chord member's spelling and verifies the bass; 30 receive exact JiMS names, while the remaining 2 expose their next interpretation blocker. The legacy adapter applies JiMS rule 14 when complete triad quality identifies a parallel-mode borrowing; for example, published `iv` in Do mode becomes `Fa:Re5`, while minor `ii` in La mode becomes `Ti:Re5`. Applied uppercase `V` supplies the dominant shape directly. Neapolitan function supplies the Do shape, augmented-sixth functions use the lowered sixth as analytical root and Fa as shape, and altered diminished function supplies Ti. Source `form="+"` now establishes an augmented triad instead of inheriting ordinary major quality from uppercase Roman-numeral case; exact stacks use `M3²`, while extended augmented chords retain their source analytical root without acquiring a false diatonic shape. The augmented-sixth mapping accounts for a source convention that locates Italian and German sixth roots at the raised fourth but French sixth roots at scale degree two; treating those source fields as JiMS analytical roots had caused 1,041 avoidable refusals. An exact three-note diminished chord with published Roman-numeral function supplies the `Ti` shape, including transplanted `Ti5` forms, and an exact half-diminished seventh preserves `Ti7`. Exact fully diminished sevenths and augmented chords retain their symmetric treatment, including twelve-tone-wrapped source sets that must not be misclassified as altered functional chords. The adapter refuses source sets whose positions cross the 21-position JiMS note field unless the score independently establishes a different exact spelling. Source markings identify 23,471 pedal tokens; the other 219,396 analyzed tokens remain `unknown`, rather than being declared non-linear. All testable tokens agree between direct lattice interpretation and the reversible source-frame transposition-to-C route. This is evidence that transposition is a valid adapter implementation option, not proof that it must be the canonical route.

The token-level conversion remains outside Git under the restricted-data boundary. Its canonical local files validate against the frozen schema. The Jazz Harmony Treebank conversion report records the hashes of the final three-corpus composed authority; intermediate composition hashes are intentionally not treated as durable identifiers. The committed JavaScript Object Notation (JSON) summary contains aggregate counts only and is therefore safe to publish. The source corpus and the local derived partition retain their noncommercial share-alike rights notices.

## Running the conversion from nothing

The pipeline is one command-line tool, `python3 -m tools.tims_to_jims`, with a subcommand per stage: `evidence`, `convert`, `dispose`, `parity`. Naming a corpus is two of them, in order, starting from an empty output directory.

```
python3 -m tools.tims_to_jims evidence \
    --source-root <corpus> \
    --output <evidence.json> \
    --summary-output <evidence-summary.json>

python3 -m tools.tims_to_jims convert \
    --source-root <corpus> \
    --authority-root <output directory> \
    --summary-output <conversion-summary.json> \
    --tonal-event-evidence <evidence.json> \
    --adjudications research/tims_to_jims/adjudications.json
```

The first derives the tonal-event evidence — which regions persist, which applied targets nest inside them — from the corpus itself. The second applies every chord-naming rule, in order, and writes `works.json`, `regions.json` and `chord-tokens.json` into the output directory, creating them if they are not there.

`convert` and `dispose` are two views of one pipeline rather than two implementations of it: both call `name_harmony_row`, which holds every rule in its order. `dispose` names one chord at a time and says which rule answered; `parity` exists to prove that they agree rather than to assert it, and on a random 800-chord probe across the corpus they agree on all 796 comparable chords.

Both of the later arguments earn their place. Without the tonal-event evidence and the adjudications the same corpus names 239,747 chords and refuses 264; with them it names all 240,030 and refuses none. The adjudications are the project's recorded decisions and the evidence gathered under them, committed to this repository, so that argument is a path inside the checkout rather than something a reader must reconstruct.

The output is verified by digest rather than by inspection: a run from an empty directory, on evidence derived from the corpus in the same session, reproduces the `canonical_name_digest` of the committed authority byte for byte.

The individual modules still run as `python3 -m tools.tims_to_jims.convert_dcml` and so on, because the reports and the progress record cite that form by name and the record has to stay reproducible. They now say on standard error that they are deprecated, and name the subcommand to use instead.

## Regenerating this report's figures

Every count above comes from `research/tims_to_jims/reports/dcml-conversion-summary.json`, which is written by the converter's required `--summary-output` argument. Point that argument at the committed path, not at a scratch file, or the published aggregate silently freezes while the corpus advances — which is exactly what happened between the merges of pull requests 78 and 113, leaving the published figures 35 pull requests stale. `tools/check_research_aggregates.py` now fails the build when this file disagrees with the work-failure audit, the harmonic-surface summary, or the adjudication count, so that particular drift cannot recur unnoticed.

The summary also carries a `canonical_name_digest`: a SHA-256 fingerprint over every chord's source location and canonical JiMS name. Counts hide renaming, and two candidate designs for the 2026-08-08 field widening each left every count identical while silently changing hundreds of already-correct names. The digest moves whenever any name moves, so such a change is visible in the pull-request diff. A changed digest is not a failure — it is a question the pull request must answer.

```
python3 -m tools.tims_to_jims.convert_dcml \
    --source-root ./local-corpora/distant_listening_corpus \
    --authority-root ./local-corpora/_derived/canonical \
    --summary-output research/tims_to_jims/reports/dcml-conversion-summary.json \
    --tonal-event-evidence ./local-corpora/_derived/tonal-event-evidence.json \
    --adjudications research/tims_to_jims/adjudications.json
```
