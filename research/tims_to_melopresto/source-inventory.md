<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Phase 0 Source Inventory

Observed 2026-08-02. These are acquisition decisions, not legal advice. Exact versions are re-recorded in `data/sources.json` only after a local snapshot has been accepted and hashed.

| Candidate | Current upstream observation | Rights route | Acquisition decision |
|---|---|---|---|
| When in Rome | `MarkGotham/When-in-Rome`, `master` at `1c61fe41b8c2910296d7d2bcbf6476c7c1f2fe35`, active through 2026-05-27 | New analyses, code, and conversions are stated as Creative Commons Attribution-ShareAlike 4.0; imported analyses retain heterogeneous original licenses; score licenses also vary | Local read-only clone. Do not fork or redistribute the aggregate blindly. Classify every contributing analysis before derived use. |
| Distant Listening Corpus | `DCMLab/distant_listening_corpus`, `main` at `12be0d3ff7c6e0ef67c7d4e8e44541e5f288f39d`, active through 2026-07-28; 40 component repositories are Git submodules | The live repository declares Creative Commons Attribution-NonCommercial-ShareAlike 4.0 for the aggregate and pins every component commit | Local read-only recursive clone is permitted for this noncommercial study. Preserve the aggregate license, component commits, and component-specific attribution; do not publish converted token data. |
| RockCorpus | Official de Clercq–Temperley site exposes two independent Roman-numeral analyses of each of the Rolling Stone 200 songs in raw, expanded, and timed forms | The download page states no reusable-data license | Record the official page and downloadable artifacts in a restricted local snapshot only if retrieval terms permit. Do not fork, commit, or publish source/derived token data without permission; aggregate measurements may be reported after review. |
| Jazz Harmony Treebank | `DCMLab/JazzHarmonyTreebank`, `master` at `26ec6170939054f08ba1b63db44712636d0d1db3`, unchanged since 2021-06-28 | Creative Commons Attribution-NonCommercial-ShareAlike 4.0; underlying iRealPro corpus is separately attributed | Local read-only clone is permitted for this noncommercial study. Keep the converted token dataset outside the public repository and report measurements, provenance, and code only. |
| Hooktheory dump | `owencm/hooktheory-data`, `master` at `6bbda0615cf0183a72162d1b66998ab54c66c402`, unchanged since 2017-04-23 | No license statement; repository says it contains song XML obtained from Hooktheory endpoints | Manifest only. Do not clone, fork, commit, or use the dumped song content unless rights are clarified. The official aggregate application programming interface is a separate possible evidence source, not song-level ground truth. |
| Sheet Sage HookTheory release | Official simplified `Hooktheory.json.gz`, SHA-256 `917b7cd58f5f4e07d6c36acf7bfad958c99ee05472dab3555399141094698e0c`; 26,175 excerpts | Creative Commons Attribution-NonCommercial-ShareAlike 3.0 | Acquired into the read-only source partition for noncommercial comparison. Keep converted token and pair-alignment details restricted; publish code, attribution, aggregate counts, and claim limitations. This is distinct from the unlicensed third-party XML dump. |

The pre-network inventory of `./Sources/` contained no directory matching any candidate corpus. The stable bulk destination is `./local-corpora/`; snapshots there are read-only research inputs and are outside the public-destined repository.

The Distant Listening documentation currently identifies a version 2.3 site while its Zenodo record offers a version 3.1 archive. Acquisition therefore pins an exact Git commit and all 40 component commits instead of relying on an unqualified version label.

## Acquisition instructions

Do not commit these third-party corpora or their converted token-level data.
Download each source into the local, read-only `local-corpora/` partition and
record the exact revision and checksum in `data/sources.json` after review.

1. **When in Rome:** clone the official repository at
   <https://github.com/MarkGotham/When-in-Rome>.
2. **Distant Listening Corpus:** clone the official repository recursively at
   <https://github.com/DCMLab/distant_listening_corpus>, or download a released
   archive from its official Zenodo record at
   <https://zenodo.org/records/15150283>. Preserve the component commits.
3. **RockCorpus:** use the authors' portal at
   <https://rockcorpus.midside.com/harmonic_analyses.html>. For the original
   2011 subset, the authors publish the TdC archive at
   <https://rockcorpus.midside.com/2011_paper/tdc_analyses_pm2011.zip> and the
   DT archive at
   <https://rockcorpus.midside.com/2011_paper/dt_analyses_pm2011.zip>.
4. **Jazz Harmony Treebank:** clone the official repository at
   <https://github.com/DCMLab/JazzHarmonyTreebank> and retain its release
   metadata.
5. **Sheet Sage HookTheory release:** download the official simplified archive
   from <https://github.com/chrisdonahue/sheetsage-data/raw/refs/heads/main/hooktheory/Hooktheory.json.gz>
   and verify SHA-256 before use. The Sheet Sage project documents the release
   and its license at <https://github.com/chrisdonahue/sheetsage>.

The unlicensed HookTheory XML dump listed in the historical inventory is not an
approved acquisition route; do not download or use it unless its rights are
clarified.
