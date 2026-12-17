<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# Real-Time Export — Inventory Wave

Status: complete, 2026-07-25. Output of Phase 2 of `Plans/JiMS_RealTime_Export_Spec_Research_FINAL.md`. Mines the local corpus only; no external search informed this file. Every A-item of the research manifest is dispositioned below.

The machine-readable authority is `data/records.json`. This file records *where things were found and what state they were in* — the audit trail behind the `internal` and `shared` domain records.

## A-item dispositions

| Item | Disposition | What the local corpus actually holds |
|---|---|---|
| A01 identity, D1–D10, authority hierarchy | **found** | `Specs/MeloPresto_MIDI_Decisions_Historical.md` D1–D10, transcribed verbatim. `melo-api` carries `nPer`/`nGen` as `i32` in `LatticePointDto`; `canonical_note_class_name` rejects `nGen` outside `[−17, +17]`. |
| A02 `N1`, transposition, note limits | **partial** | The `N1` formula exists in the DRAFT and in D3 but **nowhere in code**. A repository-wide search across the then-current crates found no implementation of the fixed `N1` formula and no real-time MIDI projector. `melo-staff` now has a separate, tuning-dependent `midi_key` plus `cents_offset` projection for MuseScore playback; that is not `N1` and must not be used as its implementation. `N1` remains a spec-level projection; `code_status: absent`. |
| A03 `L`, `N2`, channel formula, natural scope | **partial** | `L` exists in code only as the `AccidentalKind` classification, not as the integer level; `is_diatonic` is the normative natural predicate. The channels-4+ formula exists only as a DRAFT proposal. |
| A04 DT-snapshot fields and internal types | **found** | `set_tuning_snapshot` = one `&str` + six `f32`, identical at `melo-melosound/src/lib.rs:1381-1398` and `melo-api/src/lib.rs:2338-2359`. Applied by **sequential setters**, not as one atomic transaction. |
| A05 Tone-Diamond clipping, `λ`/`γ`, DTf0, 2032-index separation | **found, with a correction** | `ToneDiamond::clamped()` (`:140-145`) clips `y` to `[−100, +100]` then `x` to `[|y|/2, 100 − |y|/2]`; only then does `controls()` (`:148-154`) derive `λ` and `γ`. See the correction to R8 below. |
| A06 six temperaments, ranges, map ownership | **found** | Six `*.temperament.json` under `MeloSound/library/temperaments/` and six `*.dtf0-map.json` under `melo-melosound/src/dtf0_maps/`. Referenced, never duplicated. |
| A07 expression vocabulary and control IDs | **found: absent** | `expression.mappings` is an optional, **empty** array. No mapping schema, no control identifiers, no source names, no target paths. Nothing to import. |
| A08 D7/D8 timing, sync, join, recovery | **found in specs, absent in code** | D7 and D8 state the requirements. The Kernel has no session, transport, timing, join or recovery layer at all. `code_status: absent`. |
| A09 code status, DRAFT contradictions, crate registration, supersession | **found** | 29 workspace members after the later `dt-spectral`, `melo-vst3` and `melo-defaults` registrations, the 2026-09-12 archiving of `melo-singer` and the 2026-11-19 move of `dt-spectral` out of the Kernel into the SDK as `melo-audio-spectral`; Phase 1 registered `melo-realtime-export`, `melo-midi`, and `melo-osc`, while `melo-wasm` and `melo-uniffi` remain present. Four DRAFT contradictions and the full supersession reference surface appear below. |

## Corrections to the research plan, found during inventory and Phase 1 falsification

**1. Resolution R8's rationale is wrong (record `REC-A05-03`).** The plan states that `dtf0_note_for_period_generator(-1, 0) → Some(50)` coincides with `N1(−1, 0) = 50` "by arithmetic accident." It does not. Exhaustive recomputation over all 1152 rows of `DTF0_JK_ARRAY_2032` shows

```
dtf0_index  ≡  (62 + 12·nPer + 7·nGen)  (mod 128)
```

holds for **every** row, in nine consecutive blocks of 128. The index therefore equals `N1` *exactly* for the 128 rows of block 0 and diverges for the other 1024. The agreement is systematic, not accidental.

B12's operative rules are unchanged and in fact **strengthened**. Of the 1120 array rows whose `nGen` lies in the JiMS scope `[−17, +17]`, **992 carry an index above 127**, which is an illegal note number, while their `N1` may be perfectly legal. `(0, −7)` is the clean example: index 141, `N1` 13. A near-miss coincidence is easy to notice; an exact congruence on the first 128 entries is exactly the trap that produces a plausible-looking wrong note. The rules stand; only the reason for them is corrected.

**2. Theory §3.5 does not say what the DRAFT claims.** `Theory.md` §3.5 is *Higher-rank temperaments*. The Tone-Diamond-X material is §3.6, and it describes X as a **control**, not as a value auto-driven from the generator; `Theory.md` contains no auto-drive mechanism and makes no implementation claim. §3.6 also normalises X to 0→1 while `JiMSound_Spec` uses 0–100. The DRAFT's cross-reference and `NextSteps.md`'s repetition of it are both stale.

**3. Two in-repo documents already own OSC address space (record `REC-A09-03`).** The research plan assumed the OSC grammar was greenfield. It is not:

- `MeloPresto_Schema.md` defines `/jims/global/…` for session-shared state and `/jims/player_NN/…` for per-player state, with `/jims/player_NN/note/on ,iif` carrying lattice coordinates and velocity, `/jims/global/tuning/generator/set ,f`, `/jims/global/tone-diamond/set ,ffs`, `/jims/global/reference/freq/set ,f` — and states that checked sample songs already use these addresses.
- `business-public/melopresto-synth-interface-spec.md` defines a separate certified address table plus an OSCQuery capability manifest for the on-instrument SLIP-over-UART link.

Consequence: the umbrella specification's OSC projection **extends** `/jims/` rather than defining a rival root. Note also the deliberate divergence recorded in `REC-D02-02`: JiMSchema's `tone-diamond/set` carries a third string argument (a chord-quality hint) that has no counterpart in the engine tuning snapshot, so the DT frame carries the two diamond scalars only.

**4. Missing tooling the plan assumed present.** `GitHub/melopresto/tools/progress_rollup.py`, `GitHub/melopresto/tools/run_reuse_lint.sh`, `Plans/ProgressLedger/SCHEMA.md`, `Plans/ProgressLedger/README.md` and `RULES/MeloPresto_Progress_Tracking.md` do not exist. The real REUSE mechanism is `Libraries/melo/tools/run_reuse_lint.sh` with `Libraries/melo/.reuse/dep5`, and its scope is the Rust workspace only — `Specs/` and `tools/` at the repository root are outside it. New files here follow the `perception/` precedent: a `.license` sidecar carrying `SPDX-FileCopyrightText` and `SPDX-License-Identifier`.

## The four DRAFT contradictions (record `REC-A09-02`)

1. **`f64` wire fields.** DRAFT §5.1 types the snapshot wire fields `f64`. The internal setter takes `f32`. Neither settles a wire type — and OSC 1.0 makes `f64` (`d`) a *nonstandard* tag that a conforming receiver may discard. The umbrella specification carries `float32` on OSC and 32-bit fixed point on UMP, so no floating-point wire type is required at all.
2. **Unclipped `λ`.** DRAFT §5.2 gives `λ = (x − |y|·0.5)/100` with no clip. The code clips `x` into `[|y|/2, 100 − |y|/2]` first. Without the clip, `(x, y) = (0, 100)` would yield `λ = −0.5`; with it, `λ = 0`.
3. **Stale `Theory.md §3.5` cross-reference.** See correction 2 above.
4. **"MIDI has no transpose event"** — true, but incomplete. Master Coarse Tuning (RPN 0:2 on MIDI 1.0, Registered Controller `0x0002` on MIDI 2.0) is the nearest standard mechanism and must be named, because a reviewer who knows it exists will otherwise treat the claim as an error.

## Supersession reference surface (record `REC-A09-04`)

Documentation-only; no code, test, gate, `.split-units.toml` entry or `Code_Architecture_Rules.md` rule depends on the DRAFT.

| Site | Nature |
|---|---|
| `Specs/MeloPresto_MIDI_Decisions_Historical.md:3` | Declares the DRAFT the holder of *what the contract is*; strongest authority claim. |
| `Specs/MeloPresto_MIDI_Decisions_Historical.md:33` | Cites DRAFT §13 for the open items. |
| `Specs/Target_Hardware.md:91` | Cites the DRAFT as the MIDI/OSC control-output authority. |
| `Specs/JimmyShujaa_Spec.md:165` | Cites DRAFT §12. |
| `business-public/jims-market-fit-global-south.md:3` | Cites DRAFT §12. |
| `GitHub/melopresto-private/certification/…_TODO.md:7, :20` | Cites DRAFT §10. Outside the target repository. |
| `NextSteps.md:276` | Calls the DRAFT the "source of record." Outside the target repository. |

Section-pinned references (§10, §12, §13) are the fragile part. The two sites outside `GitHub/melopresto` are reported, not edited — this plan writes only inside its target root.

## B11 outcome: the source index holds nothing relevant

The local-only JiMS source index was mined in full (166 lines, six sections). It contains **zero** music-protocol standards: no MIDI 1.0 or 2.0 specification, no UMP, no MIDI-CI, no MPE, no MTS, no MTS-ESP, no OSC specification, no DAW-microtuning literature. The local MIDI corpus holds eight `.mid` song files, not specifications. The two MIDI-adjacent index entries (Prechtl et al., *Hex* and *A MIDI Sequencer That Widens Access…*, CMJ 36:1, 2012) concern sequencer UI, not the wire protocol.

The index also carries no author, publisher, year or rights field for any entry, while several of the underlying papers do carry publisher copyright notices in their own text (Taylor & Francis, MIT Press, Open Research Online). That gap is recorded here, not fixed here.

Consequence: every external protocol claim in this corpus had to be fetched in the Gather wave. Per B11 this is not a stop condition — but it does mean the local corpus contributed nothing to domains B, C, D or E.
