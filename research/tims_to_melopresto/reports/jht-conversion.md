<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Jazz Harmony Treebank Conversion

The pinned treebank contains 1,170 chord sequences, but only 150 works carry published hierarchical analyses. The converter respects the functional-analysis boundary by selecting those works only. Five works have two alternative trees, yielding 155 analyses and 4,187 complete-constituent-tree leaves.

The source declares major or minor in its TiMS key field, so every region has a source-stated Do-mode or La-mode. Absolute chord symbols state membership and analytical root but do not state Roman-numeral function or JiMS shape root. The adapter therefore places this corpus in an explicitly inferred tier: native and parallel-mode shape roots are inferred from symbol plus tonic, and non-tonic dominant-seventh symbols are provisionally treated as applied dominant shapes. These inferences are useful ground truth for transcription and a separate exploratory compression tier, but they are ineligible for the published-functional-analysis headline.

After the accepted shared Naming Pipeline reconversion, 4,117 of 4,187 leaves receive JiMS names, 16 retain contested shape roots as InsufficientInterpretation, and 54 remain Unparseable note-field refusals. Shape status is 1,620 inferred applied dominant, 2,551 inferred from absolute symbol and tonic, and 16 contested. There are no direct-versus-transposed disagreements. Twenty-six source `sus` symbols are tagged as suspensions; the remaining 4,161 leaves have unknown linear status, so the preregistered linear-status gate also fails in this stratum.

The pre-run restricted authority contained 4,086 Named, 47 InsufficientInterpretation, and 54 Unparseable rows. The older committed summary's 4,113/20/54 and this report's former 4,067 Named / 118 contested / 2 unparseable were stale historical snapshots rather than the live baseline. The reconversion preserves all 54 explicit Unparseable refusals, resolves 31 formerly insufficient rows, and leaves 16 contested rows without changing naming doctrine.

The converter uses the tree's own complete leaf sequence rather than forcing it back onto the raw chord list. This preserves the published analytical object in cases where turnaround repetition or a corrected tree makes the leaf sequence differ from the raw list.

Token data remains outside Git under the source's noncommercial share-alike terms. After composition with the common-practice and popular partitions, the canonical restricted authority is:

- `chord-tokens.json`: `542f7772c7b0395e7d26213c286c9bbaec8451e1766dc92f05bca970c0a1efc1` (499,135,934 bytes)
- `regions.json`: `a75450a6550ad72a8c55d37ce9c3b7f5b5711a64faccb099b2c5663f738604f9` (7,520,189 bytes)
- `works.json`: `626ab60cc043f36bf8890311882368ffc0fb88b38456c9d54d79551f3d3bc624` (1,245,746 bytes)
