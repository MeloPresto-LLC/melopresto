<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# The General `@` Analytical-Root Operator: Implementation and Corpus Application

**Date:** 2026-08-04. **Workstream:** `TiMS_to_JiMS`. **Specification authority:** `JiMS_Chord_Naming.md` and `research/tims_to_jims/downstream-interpretation-contract.md`; this report records the implementation, it does not restate or amend the specification.

## What changed

The canonical chord form `[~][Rr@]Xx[:shape][/Zz]` is now implemented end to end. The pre-colon element `Xx` is the interval-pattern application base and the default bass; `Rr@` records a context-established analytical root different from `Xx`; `~` marks the analytical root — `Rr` when present, otherwise `Xx` — as not sounding as that exact lattice note. The operator is general: parser, formatter, constructor, normalizer, adapters, command-line interface, schemas, and gold data all carry it for tertian and symmetric constructions alike, with no special case for augmented triads or symmetric chords. Members always derive from `Xx` and the shape, never from `Rr`; the formatter emits `Rr@` only when `Rr` differs from `Xx`; the colon retains its sole meaning of applying the right-hand shape to the left-hand base.

The internal model now carries the application base and the analytical root as independent facts. `ChordName` gains `application_base` (the pre-colon element) alongside the `analytical_root` override; `ChordInput`, `TiMSChordInput`, the JSON Lines command-line interface (`application_base_nGen`), and every canonical chord-token record (`application_base_ngen` plus an `application_base` evidence-status entry) carry the same distinction. The census field previously called `stack_base` is this same fact.

## The corpus conflation and its correction

The previous converter derived symmetric names from the published analytical root, silently rotating the stack and respelling score-established members, and the augmented-triad repair overwrote the published root with the stack base. Both are removed. Symmetric-family rows whose stated function does not name them in register 1 now pass through `score_established_symmetric_row`: the exact surface and the contiguous stack base follow the unique score spelling, the published analytical root is preserved verbatim, and the base travels as `_jims_application_base` evidence. Grieg's *Illusion*, Op. 57 No. 3, measures 28 and 57, now converts to `Fi@Te:M3²` — members `Te–Re–Fi`, application base and bass `Te`, published analytical root `Fi`, root sounded — at both anchor measures.

A row whose stated tertian function names it in register 1 (for example `VI(64#2)`) keeps its own tertian anchor; the symmetric stack base is not imposed on it. A disagreement between the published bass and the lowest-sounding score note no longer vetoes a score-established surface: member spellings are established either way, the analyst's (respelled) bass is retained, and the disagreement is recorded as a `score_bass_disagreement` alternative — 1,203 tokens carry that alternative, including the tracked Medtner case.

## Disposition of the 144 previously conflated symmetric names

The score-verified regression set of 144 explicitly symmetric names that conflated application base and analytical root (30 `M3²`, 114 `m3³`) resolves as follows.

| Disposition | Count | Example (before → after) |
|---|---:|---|
| `Rr@Xx:gᴺ` with published root and score base | 107 (26 `M3²`, 81 `m3³`) | `Di:m3³/So` → `Di@Li:m3³/So` |
| `~Rr@Xx:gᴺ` with the enharmonically respelled published root preserved and marked silent | 19 (`m3³`) | `My:m3³/Re` → `~My@Si:m3³/Re` |
| Abstained: uniform twelve-position analysis-versus-score displacement | 18 (4 `M3²`, 14 `m3³`) | `So:M3²` → typed insufficiency with both spellings preserved as alternatives |

The 18 abstentions generalize the seven known `M3²` upstream disagreements (one Beethoven, two Grieg, one Liszt, three Medtner, previously identified) to their `m3³` analogues: in each, the published analytical expansion and the digital score spell the entire chord a uniform twelve lattice positions apart, so naming either spelling would silently pick a side of an upstream conflict. Each carries a `requires_authoritative_score_inspection` alternative. The rerun census reports **zero** score-verified explicitly symmetric names whose canonical root differs from the published root.

## Corpus results before and after

| Measure | Before `@` | After `@` |
|---|---:|---:|
| Actual chord annotations | 240,030 | 240,030 |
| Exact-surface names | 239,165 (99.640%) | 239,158 (99.637%) |
| Completely exact-named works | 1,059 of 1,283 | 1,057 of 1,283 |
| Harmonic identities described | 239,237 | 239,238 |
| Identity-complete works | 1,080 | 1,077 |
| Score-verified symmetric names conflating root and base | 144 | 0 |
| Names carrying `Rr@` | 0 | 137 (29 `M3²`, 108 `m3³`), of which 22 silent `~Rr@` |

The small decrease is the honest price of the correction: the pre-`@` figures counted 144 names that overstated semantic success by conflating two facts, and 18 tokens that silently resolved an upstream spelling conflict. Symmetric surfaces score-established corpus-wide: 5,544, of which 5,527 named and 17 refused because the score-established contiguous stack crosses the 21-class note field — the explicitly deferred Out-of-Bounds question, not widened here.

## Verification

Red receipts: 26 failing tests in `tools/tests/test_chord_normalizer_at_operator.py` and a collection-time import failure in `tools/tests/test_tims_to_jims_symmetric_surface.py` before implementation. Green receipts: both suites pass; the broad Python suite passes 1,229 tests with the four known accepted Python 3.9 `zip(strict=True)` failures in `tools/tests/test_tims_to_jims_rock.py`; the gold set (696 entries, including the new `analytical-root-override` family) regenerates bit-stably with its generator; `python3 tools/check_tims_to_jims_data.py --root <authority>` passes over all 284,457 canonical chord tokens; the full CHECK-002 split-readiness gate passes locally. The rock-corpus rows initially received the new schema field by an in-place backfill because the rock adapter sat behind a Python 3.9 `zip(strict=True)` incompatibility; the project environment was then upgraded to Python 3.13 (owner permission of 2026-08-04), the rock conversion was rerun natively, and the reconversion additionally refreshed 105 stale rock tokens from typed insufficiencies to Named results (`Ra:Do5`-family Neapolitan and `Te:Do5`/`Te:Do7` borrowed-mode names reflecting adapter rules that postdated the stored rows), raising rock-corpus Named results from 36,591 to 36,696 of 37,403. On Python 3.13 the broad Python suite passes 1,233 tests with zero failures — the four previously accepted `zip(strict=True)` failures are gone.

## Deferred and unresolved

The 18 uniform-displacement abstentions await authoritative-score inspection. The 17 off-field score-established symmetric surfaces remain under the deferred Out-of-Bounds note-field question. The 1,203 recorded score-bass disagreements remain tracked upstream-annotation questions; nothing is submitted upstream, per the standing deferral. The `M2ⁿ` whole-tone census remains not started, deliberately sequenced after this implementation.
