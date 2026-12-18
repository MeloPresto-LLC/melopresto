<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Restricted Derived-Data Boundary

The source-rights gate found no acquired corpus whose complete converted token data can safely be committed under the JiMS repository's public-destined licensing. When in Rome combines Creative Commons Attribution-ShareAlike material with imported analyses under heterogeneous licenses. Distant Listening and the Jazz Harmony Treebank use Creative Commons Attribution-NonCommercial-ShareAlike material. RockCorpus publishes downloads without a reusable-data license. The unlicensed third-party Hooktheory XML dump was not acquired. The distinct official Sheet Sage HookTheory release is Creative Commons Attribution-NonCommercial-ShareAlike 3.0 and therefore remains in the same restricted token-level partition.

Consequently, the five canonical data families have one logical authority with two physical partitions. The repository partition contains schemas, validation tools, source metadata, content hashes, tests, reproducible code, and non-infringing aggregate findings. The restricted token-level partition is fixed at `./local-corpora/_derived/canonical`, uses the identical schema version, and is never committed or redistributed. `manifest.json` is the sole pointer joining them.

All analyses run directly from the restricted partition and emit only measurements, uncertainty summaries, error categories, and small provenance-safe examples approved for publication. A missing local partition makes restricted-corpus regeneration unavailable; it must never cause the pipeline to fabricate empty success. Hashes of the restricted partition are recorded before final reporting so the computation remains reproducible on the authorized machine.
