<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Rock Corpus residual adjudication

## Registration

This research freezes the complete 559-row Rock Corpus naming residue before implementation. The population is 429 Unparseable and 130 InsufficientInterpretation rows, covering 28 exact labels, 51 works, and 66 analyses. The source archives and restricted canonical authority are identified by the digests in `data/rock-residual-semantics.json`; token locations and context remain in the restricted source partition.

The inferential unit is a work, not an expanded repeated token. Nineteen of the 28 labels occur in only one work, so token repetition is descriptive and is never counted as independent confirmation. David Temperley contributes 168 residual tokens across 26 analyses and Trevor de Clercq contributes 391 across 40 analyses.

## Evidence protocol

The evidence order is direct Corpus documentation, internal analyst dialect and aligned counterpart analysis, published theory and song-specific scholarship, then restricted recording or transcription evidence. Exact location evidence outranks generic convention, and no public parser is treated as an authority. The Corpus authors explicitly say that suffixes were not fully standardized and that genuine analytical disagreements were retained; therefore, undocumented forms are analyst-scoped unless independent evidence establishes a shared rule.

Surface, bass, analytical root, application, JiMS function shape, mode, and final disposition are separate claims. A complete surface with unresolved function receives JiMS's exact-surface `?@` name rather than an invented function. A generalized rule is admitted only when supported by a direct primary definition plus independent confirmation or by two independent sources with no contradiction in the full census.

## Census and decisions

| Class | Tokens | Decision |
| --- | ---: | --- |
| 35-class functional adoption | 12 | Repair the shared late gate; the source surface and function are already complete. |
| Documented `V11` surface | 129 | Implement the Corpus-defined IV triad over scale-degree-5 bass, including application. |
| Plain ninth dialect | 159 | Use a full ninth stack with Corpus case and dominant-seventh rules. |
| Altered ninth | 40 | Parse explicit alterations; scope *Living for the City* `I#9` to the independently documented dominant-seventh surface. |
| Altered fifth | 12 | Lower the triad fifth; retain each analyst's root spelling. |
| Major supertonic | 119 | Reuse the accepted canonical mapping to JiMS shape So in the format-neutral seam. |
| La-mode `vii` passage | 11 | Replace the mechanically supplied minor third with the song-established root-fifth surface and use documented-nonfunctional naming. |
| Added-extension dialect | 69 | Scope Trevor de Clercq's plus sign to added ninth or eleventh; never read it as augmented. |
| Minor eleventh | 8 | Scope `ii11` to Trevor de Clercq and `v11` to David Temperley's *People Get Ready* analysis. |

The 417 suffix failures contain no parsed members, root, or bass. The 130 function gaps contain a complete triad, root, application base, and bass but no JiMS shape. The 12 field failures contain the complete surface and shape and are blocked only because the shared naming gate computed but declined the valid 35-class result.

`II` is not synonymous with `V/V` at the source-label level: 118 occurrences span 23 immediate contexts, and aligned counterparts include `II`, `IV`, `V/V`, `II7`, and `I`. JiMS nevertheless has an accepted, evidence-backed canonical mapping for the exact major-degree-2 musical signature: the applied-dominant and Fa-mode-borrow readings converge on shape So. Reusing that musical mapping is not collapsing the analysts' source labels.

`V11` is directly defined by the Corpus as a IV triad above scale degree 5 in the bass and is independently reiterated in David Temperley's cadential-IV study. It is a special surface and must be parsed before generic eleventh syntax.

The plus sign is not an augmented marker in this dialect because the Corpus reserves `a` for augmented triads and Trevor de Clercq uses sharp and flat signs for altered extensions elsewhere. Aligned analysts consistently simplify `V+11` to `V` and `bIII+9` to `bIII`, supporting an added color tone rather than a different root or function.

## Implementation contract

The Rock adapter will use a typed suffix parse with separate quality, seventh, inversion, extension, alteration, added-extension, and application fields. Corpus-wide, analyst-scoped, and song-scoped rules remain visibly distinct. Location-specific surfaces and mode decisions live in `./local-corpora/_derived/rock-residual-adjudications.json`; only its digest, aggregate counts, and evidence summary may be committed.

The restricted authority contains 213 exact-location records: 170 mode decisions, 21 source surfaces, 11 documented-nonfunctional decisions, and 11 literature records. Its SHA-256 digest is `b6f10ff87492bfa4f5d82dcbcd07b5e5ca67036e46fe3f2cdf4a588a59685ba4`. Ten of the source surfaces establish the independently documented dominant-seventh-plus-raised-ninth sonority in *Living for the City*; the other 11 establish the thirdless `vii` passage described by Everett. No restricted location or copyrighted transcription is committed.

The final oracle is exactly 37,403 Named Rock rows, zero InsufficientInterpretation, zero Unparseable, unchanged token identifiers, zero folds among the 559 transitions, no unreviewed changes to previously Named rows, and byte-identical scratch and authoritative outputs with all registered non-Rock containment digests unchanged.
