<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Transposition-to-C Pilot

The stratified pilot contains eleven cases: nine common-practice cases, one popular-music case, and one jazz case. It covers Do-mode, La-mode, and Mi-mode; multiple source tonics; tonic and dominant harmony; inversion; a minor local region; an applied dominant; a Neapolitan sixth; three named augmented-sixth types; and a source whose explicit Phrygian claim lacks chord-membership fields.

Ten cases had enough source evidence to run both routes. All ten produced byte-equivalent native JiMS chord inputs and normalizer results after direct interpretation and after reversible mechanical transposition of the TiMS source tonic to C. There were no disagreements. This establishes that the boundary implementation is transposition-invariant for the pilot; it does not yet establish that transposition to C should become canonical preprocessing for every corpus adapter.

Seven of the eleven cases produced names. Four returned explicit insufficiency. Three insufficiencies are named augmented-sixth functions whose Distant Listening pitch/root encoding cannot be mapped to the JiMS shape root without a reviewed semantic rule. The fourth is the Phrygian record whose older table supplies a mode and chord label but no chord-member, analytical-root, or bass columns. These records were not guessed or discarded. The later full-corpus adapter additionally proves that parallel-mode mixture mapping belongs at the legacy boundary: the JiMS-native normalizer correctly leaves `iv` underdetermined from notes, analytical root, and mode alone, while the TiMS mixture label plus rule 14 supplies Re as its borrowed-mode shape root.

The jazz pilot's chord membership comes from a published absolute chord symbol, while its JiMS shape root is an inference from that symbol and the source tonic. It is therefore suitable for evaluating an inferred transcription route but not for the headline published-functional-analysis compression result. The popular-music pilot carries a published Roman-numeral function and is eligible for the published-analysis tier subject to the corpus's restricted rights boundary.

The complete case-level artifact remains local and restricted. Its SHA-256 digest is `387b44e27a5d5975f1a1cd6b74896122cc92e5a51ca2e8daeefe8fe62299582a`; its size is 13,053 bytes. The committed `pilot-summary.json` contains only aggregate counts.
