<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Sharp-versus-natural audit

## Question

Could a substantial part of the source-versus-score disagreement be caused by confusing a printed sharp with a printed natural, and is that narrow class small enough to check?

## Result

Yes, the class is tractable, but the evidence does not support a single widespread sharp-versus-natural reading failure. The audit found 83 exact same-letter sharp-versus-natural substitutions across 52 works in 24 Diatonic Chord Markup Lab (DCML) corpus groups. This is 11.93% of the 696 unambiguous source-versus-score conflict candidates and a deliberately narrow review set rather than a claim that the remaining conflicts are correct.

Of the 83 tokens, 51 have a sharp in the published expanded chord and a natural in the score, while 32 have a natural in the published expanded chord and a sharp in the score. Seventy-nine discrepant score tones sound at the start of the annotated harmony. Four enter later and require additional horizontal-context review.

The raw MuseScore XML (Extensible Markup Language) independently contains the score-side tonal pitch class in the relevant measure for all 83 tokens. This rules out the JiMS audit code inventing these spellings while converting the DCML note tables. It does not prove that every corpus score transcription agrees with the composer's engraved score.

## Explicit versus implicit sharps

Only 11 of the 51 published-sharp versus score-natural cases contain an explicit sharp inside the DCML chord-change annotation. The other 40 sharps are consequences of DCML's scale-relative chord expansion, even though no sharp is written in the change annotation. Therefore, visual confusion between the sharp and natural symbols cannot explain those 40 cases.

Direct engraved-score inspection now covers 55 of the 83 tokens, or 66.27%, across 35 works and 19 corpus groups. This includes all 11 explicit-sharp cases, 18 cases whose sharp is generated implicitly by DCML expansion, and 26 reverse-direction cases in which the score contains a sharp absent from the expanded annotation. It also includes three of the four discrepant tones that enter after the annotated chord onset.

Every one of the 55 inspected tokens agrees with the digital score spelling. Twenty-nine confirm the score-side natural and 26 confirm the score-side sharp. No inspected token supports the hypothesis that a digital score transcriber mistook a printed natural for a sharp or vice versa.

The inspected disagreements are annotation defects, expansion-interpretation defects, or defects in a tool-assisted annotation workflow. They are not evidence that JiMS cannot name the engraved sonorities, and they are not evidence that either the digital score transcription or the current JiMS note extractor changed a natural into a sharp.

## The remaining 28 tokens

Twenty-eight tokens across 18 works and seven corpus groups remain source-score review candidates: 12 in the Annotated Beethoven Corpus, five in Corelli, three in Frescobaldi, three in Wagner, two in Couperin, two in Kozeluh, and one in Chopin. These cases should not be guessed or bulk-corrected. Their available source editions are difficult to place at the exact encoded measure, difficult to read confidently, or absent for the exact work. They remain explicit abstentions until suitable source evidence is available.

## Consequence for the DCML fork

The proposed upstream validator remains the right repair boundary: when a replacement-tone expansion asserts a tonal pitch class absent from the notated score, it should emit a provenance-preserving warning and retain both interpretations. It should not silently rewrite the label or change DCML's expansion semantics. The 55 engraved-score confirmations are suitable regression fixtures for that validator; the other 28 remain warnings pending direct source adjudication.

## Layer localization

The implemented provenance validator confirms that all 83 exact sharp-versus-natural conflicts reproduce under both the historical `ms3` version 2.5.4 expansion stored by the corpus and the current `ms3` version 2.6.3 expansion. In all 83 cases, the raw MuseScore encoding agrees with the extracted note table, and the JiMS research record preserves both the published expansion and score-derived interpretation. The first failing boundary is therefore confirmed between the stable DCML annotation semantics and the score for the 55 engraved cases; it remains the evidence-supported candidate boundary for the 28 cases awaiting engraved adjudication.

The corpus-wide validator found 24,617 replacement-bearing annotations whose replacements change the tonal pitch-class set. It confirmed the asserted replacement tone in the applicable score span for 22,006 tokens and warned on 2,611 tokens, or 10.61%. Those warnings are an adjudication queue rather than automatic corrections: the disagreement may reflect an erroneous label, ambiguous syntax, an analytical abstraction, or a score defect.

## Reproduction

The inventory is generated by `tools/tims_to_jims/sharp_natural_audit.py`. The public aggregate is `research/tims_to_jims/reports/sharp-natural-audit-summary.json`; the source-score adjudications are `research/tims_to_jims/reports/sharp-natural-audit-adjudications.json`; and the row-level review inventory is written to the restricted derived-data tree as `sharp-natural-audit.tsv`. The companion `tools/tims_to_jims/sharp_natural_visual_audit.py` resolves each unadjudicated token to its exact digital note occurrence, staff, voice, MuseScore source file, and available engraved-source PDF candidates. The cross-layer join is generated by `tools/tims_to_jims/provenance_validator.py`, summarized publicly in `research/tims_to_jims/reports/dcml-provenance-audit-summary.json`, and explained in `research/tims_to_jims/reports/dcml-provenance-validator.md`.
