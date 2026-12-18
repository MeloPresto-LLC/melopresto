# Extended-field canonical serialization repair

Date: 2026-08-13

Branch: `branch/fix-extended-field-serialization`

Baseline: accepted V35 merge `4a0a5dcb2bea05ca2f1654210ccfbd783bc72a05`

## Finding and repair

The predicted cause was confirmed. The two successful 35-class naming routes returned an accepted name without retaining which field produced it. DCML, RockCorpus, and Jazz Harmony Treebank then independently folded members, analytical root, application base, bass, and shape root under the default 21-class inner field.

The repair carries an internal `inner` or `extended` field selection on the format-neutral interpretation, marks both extended-field success routes, and routes all three writers through one field-aware canonical-structure serializer. The internal marker is not persisted. No chord-normalizer file or accepted name changed.

## Red and green receipts

The focused regression command covered `De:So7`, both Grieg Op. 68 No. 6 targets, Medtner Op. 35 No. 1, `?@FyTyRy`, the two naming routes, all three writers, and an inner-field negative control.

- Red: five structural fixture failures, 22 passes. Names were already correct; DCML folded each structure to the inner field.
- Green: 35 passes.
- Full Python suite: 1,736 passes.

The repaired target structures are:

| Target | Source location | Result |
|---|---|---|
| Grieg target 1 | `grieg_lyric_pieces/harmonies/op68n06.harmonies.tsv:mc=60;mn=60;onset=0` | members `[3,6,9,12]`; analytical root `15`; application base `12`; bass `9` |
| Grieg target 2 | `grieg_lyric_pieces/harmonies/op68n06.harmonies.tsv:mc=132;mn=132;onset=0` | members `[3,6,9,12]`; analytical root `15`; application base `12`; bass `9` |
| Medtner target | `medtner_tales/harmonies/op35n01.harmonies.tsv:mc=70;mn=69;onset=1/4` | members `[-5,-1,1,5]`; analytical root and application base `-11`; bass `-5` |
| Five Liszt targets | measures 318, 319, 322, 327, and 330 in the Tarantella source | each name remains `?@FyTyRy`; members `[10,11,14]`; bass `11` |

## Corpus-wide scratch oracle

The same complete DCML conversion was run before and after the patch against independent copies of the verified authority backup.

- 284,457 rows before and after; 284,403 structurally unchanged; 54 structurally repaired.
- The naming pipeline still selected 63 extended-functional names and 19 documented-nonfunctional names. Of the 63 extended-functional selections, 49 required structural changes and 14 were already byte-identical. Exactly five documented-nonfunctional rows changed, all the required `?@FyTyRy` records.
- Changed structural fields: 53 member sets, 8 analytical roots, 8 application bases, 12 basses, and 0 shape roots.
- No inner-field-selected record changed. No nonstructural field changed. No `naming_field` key was persisted.
- RockCorpus and Jazz Harmony Treebank rows were byte-identical and were not reconverted. Their committed summary hashes remained `ca69a35a24e1dfeedf74282c01c1321afb7ef720a2e337cff19722a9cae11a9b` and `6c970cb38f6d91d71d93fba86c264479d52946818f1ecf8700eaab34e19d1319`.
- Canonical name digest stayed `76066a814405af0782407caf7f1a92b5dc2256ff3f9b6811443c737b0abb7d0c`.
- Full-corpus name and identity comparison digests stayed `4168e33c8416413107b713046de7366533195a477ddc9f9cd2e1d1adf87f2fc1` and `35638e0b000bb1115a6d7af1870722d1622953217d7885c79cbc743a46013d79`.
- Canonical trails remained byte-identical at SHA-256 `1274e5a1034bf6a4ec6d39d9611d1cf0c3b42d7ca6d3e7e448ec6066a7e65775`.

After the green scratch audit and a concurrent-drift check, the real authority was regenerated DCML-only and matched the green scratch tree byte-for-byte. The conversion summary remained byte-identical at SHA-256 `d9245a7d0e241ed47a320f4ca2ea5196341b3156453f0b43348e9a4a67620fa8`.

## Validation

- Incremental and final authority validators now report exactly 41,668 known errors: 41,590 stale Rock/Jazz `application_base_ngen` rows and 78 TORUS validator/schema drift errors. All three silent-root errors disappeared.
- Research aggregates, architecture rules, dependency boundaries, and `git diff --check` passed.
- CHECK-002 passed with `MELO_CARGO_DENY_NETWORK` unset and `CARGO_NET_OFFLINE=true`; no download was performed.
- Android and automated sensory evidence: N/A.

The next serialized task is the TORUS trail-schema validator repair, but it must not begin until this repair's separate pull request is explicitly accepted and merged.

## Complete changed-record inventory

The complete stable-token inventory is stored in the independently generated audit at `./Temp/extended-field-backup.cyFd7c/audit_extended_field.py`. It contains all 54 stable token IDs, source locations, before/after structures, and route classifications. The population by source is: ABC 1; Bartók 12; Beethoven 1; Chopin 1; C. P. E. Bach 1; Grieg 13; Liszt 15; Medtner 2; Rachmaninoff 1; Ravel 3; Schulhoff 4. The five documented-nonfunctional records are Liszt Tarantella rows 472, 476, 485, 498, and 510; every other changed record is extended-functional.
