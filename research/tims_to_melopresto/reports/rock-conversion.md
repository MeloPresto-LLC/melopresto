<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# RockCorpus Conversion

The restricted RockCorpus snapshot contains two independent published functional analyses of each of 200 songs: 400 analyses and 37,403 expanded chord annotations. The current shared Naming Pipeline conversion names 36,844 tokens, preserves 130 as insufficiently interpreted, and preserves 429 as unparseable. The latter includes 417 documented-but-nonstandard suffixes that the adapter refuses to guess. The 2026-08-13 reconversion moved 253 stale InsufficientInterpretation rows to Named while retaining all 429 prior Unparseable refusals; the registered transition matrix and containment evidence are in `rock-reconversion.md`. No direct-versus-transposed conversion disagrees.

RockCorpus's own documentation says its bracketed pitch names do not encode major/minor. They are therefore retained only as TiMS pitch-frame evidence. Mode is inferred from the nearest published tonic chord's quality: 37,233 tokens have nearest-tonic evidence, 135 have no tonic evidence in their pitch-frame span, and 35 are equidistant from conflicting tonic qualities. The latter two groups carry explicit alternatives and low confidence. This inferred trajectory is suitable for the transcription workstream and compression pass B; it is not misrepresented as an analyst-declared pass A.

The Rock notation measures scale degrees against a fixed major template even in minor passages. The adapter first reconstructs that published pitch relationship, then translates it into the inferred JiMS mode. Thus `bVII` in a TiMS minor passage becomes the native seventh degree in La-mode rather than a twice-flattened JiMS note. Simple parallel mixture is handled at the same legacy boundary under JiMS rule 14.

Source suffixes explicitly mark 179 suspensions. The remaining 37,224 tokens have unknown linear status, again exceeding the preregistered validity gate. This prevents a linear-filtered coverage conclusion; it does not erase the descriptive conversion counts.

The official download page states no reusable-data license. Source and converted token data therefore remain outside Git. Only code, provenance, aggregate counts, and this report are committed. The Jazz Harmony Treebank conversion report records the hashes of the final three-corpus composed authority. Running the corpus converters in any order yields the same final hashes because canonical row order is stable by record identifier rather than converter execution order.
