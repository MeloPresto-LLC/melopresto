<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# Real-Time Export — Evidence Register

Status: complete, 2026-07-25. Candidate notes, independent review verdicts, falsification attempts and validator receipts for the Real-Time Export specification research. Unverified candidate material lives here, never in the canonical data.

## 1. Validator receipts

Run from the repository root.

**Phase 1 — empty authority (the "0 entries, OK" invariant).**

```
$ python3 tools/check_realtime_export.py --mode incremental
OK [incremental] Specs/RealTimeExport: 34 manifest, 0 sources, 0 records, 0 vectors, 0 behaviors

$ python3 tools/check_realtime_export.py --mode final
FAIL [final] Specs/RealTimeExport: 34 manifest, 0 sources, 0 records, 0 vectors, 0 behaviors; 41 problem(s)

$ python3 -m unittest tools.test_check_realtime_export
Ran 32 tests ... OK
```

The negative receipt matters as much as the positive one: `--mode final` correctly refused an empty corpus, naming all twelve missing behaviours, all twelve orphan contract symbols, the zero-verified-vector count and all four missing B2 records.

**Phase 7 — populated authority, first pass.**

```
OK [incremental] 34 manifest, 50 sources, 63 records, 56 vectors, 12 behaviors
OK [final]       same counts
Ran 32 tests ... OK
```

**Phase 7′ — after the plan revision that added the Round-Trip Invertibility invariant (RT), and after the second independent review.**

```
$ python3 tools/check_realtime_export.py --mode incremental
OK [incremental] Specs/RealTimeExport: 34 manifest, 50 sources, 67 records, 66 vectors, 12 behaviors

$ python3 tools/check_realtime_export.py --mode final
OK [final] Specs/RealTimeExport: 34 manifest, 50 sources, 67 records, 66 vectors, 12 behaviors

$ python3 -m unittest tools.test_check_realtime_export
Ran 50 tests ... OK
```

Round-trip audit: passing RT vectors for all three projections (`VEC-63` MIDI 1.0, `VEC-58` MIDI 2.0, `VEC-59` OSC); three *justified* non-identity vectors, each naming its reason (`VEC-61` `ambiguous_preimage`, `VEC-64` `unemittable`, `VEC-65` `outside_int32`); one enharmonic-collision vector (`VEC-60`); all three `dtf0_index`-carrying vectors are falsification vectors that pivot through the lattice; all 25 `RTE-` requirement ids now resolve inside the canonical data.

**Rejections the validator actually performed during consolidation** (not fixtures — the real corpus, first promotion attempt):

- 13 load-bearing records cited two or more sources that collapsed into **one** independence group. Independent review established that `midi.org`, `amei.or.jp` and `amei-music.github.io` are one publisher, and that everything by Wright / Freed / Schmeder on `opensoundcontrol.org` is one author group. Each of the 13 was repaired by adding a genuinely independent corroborator (JUCE for MIDI-CI and no-transpose claims, liblo for OSC type handling, OSCQuery for OSC's absent error mechanism, the Kernel for spec-stated types, the temperament files for spec-stated ranges) — never by relabelling a group.
- One record (`REC-A09-03`, the pre-existing `/jims/` namespace) was rejected for citing only in-repo specs on an external wire domain, and repaired by adding OSC 1.0 itself.
- Three test vectors and two behaviours used `midi_ci_px` as a *projection*. It is a record **domain**, not a projection; the frozen schema's projection enum is correct and the data was wrong.
- `BHV-11` was rejected for having no positive vector — every range-edge vector was a boundary or negative case. `VEC-56` was added: the range-edge policy is a gate, not a transform, and inside the range it must do nothing at all.

## 2. Falsification log

Ordered by consequence.

### F1 — R8's "arithmetic accident" is false (SUCCEEDED)

**Attempted:** pin the oracle test asserting that `dtf0_index` and `N1` agree only at `(−1, 0)` and diverge immediately.
**Outcome:** the test failed on the first run. `N1(2, −5) = 51` and jkArray index 51 is `(2, −5)`. Exhaustive recomputation over all 1152 rows: `dtf0_index ≡ (62 + 12·nPer + 7·nGen) (mod 128)`, in nine blocks of 128, so the index equals `N1` exactly for the 128 rows of block 0.
**Disposition:** R8's *rationale* is corrected in `REC-A05-03`; B12's *rules* are unchanged and strengthened. 544 of the 672 in-scope rows carry an index above 127 while their `N1` may be legal. Recorded rather than reopened: this is a factual correction inside a resolution, not a re-litigation of it.

### F2 — JR timestamps do not supply a shared apply instant (SUCCEEDED)

**Attempted:** verify that MIDI 2.0 Jitter Reduction timestamps deliver D7's shared apply instant.
**Outcome:** refuted by the UMP specification's own note in §4.1, which distinguishes jitter from latency and states that time alignment across multiple devices requires a latency measurement and is not addressed by the JR mechanism. Reinforced by: sender-local time domain, 16-bit field wrapping every 2.09712 s, no requirement that either endpoint support full resolution, and the obligation to render as soon as possible when no JR Clock has arrived.
**Disposition:** D7 remains binding. Its assumed mechanism does not survive. `REC-A08-04` records `decision_pending` with a complete preferred candidate (an explicit absolute apply instant in the DT-frame message, out-of-band clock agreement) and two sourced alternatives, one of them the rejected JR-only reading. This is the specification's single genuinely open mechanism.

### F3 — OSC bundles are not transactional (SUCCEEDED)

**Attempted:** rely on OSC bundle atomicity to commit a DT frame.
**Outcome:** refuted on five independent grounds — the specification says *should* where the adjacent ordering rule says *must*; the scope is non-interleaved invocation only; there is no failure, abort or rollback language anywhere; the per-**message** discard rule permits lawful partial application of a bundle; and nested bundles are explicitly exempt. A sixth practical ground: transport independence plus UDP means the whole bundle can simply vanish.
**Disposition:** `REC-D01-04`. Atomicity is supplied by an explicit frame sequence number, not assumed from bundling.

### F4 — Property Exchange cannot carry a float (FAILED — initial claim was overstated)

**Attempted:** confirm the initial claim that a 32- or 64-bit float is unrepresentable in Property Exchange.
**Outcome:** falsified. No prohibition on fractional JSON numbers exists; the "converted to numbers (integers)" wording is scoped to hexadecimal literals; and a declared `mediaType` with MCoded7 encoding carries arbitrary binary, so raw IEEE-754 floats are transportable.
**Disposition:** `REC-C03-02` records the surviving, weaker, true claim — Property Exchange defines no typed binary scalar and no numeric-precision guarantee, and every MMA-defined numeric property located is an integer — and is marked `contested`. The design consequence is unchanged: the swept scalars ride Assignable Controllers as 32-bit fixed point, so no float is needed on the wire anyway.

### F5 — contrary evidence for B9 (SEARCHED SPECIFICALLY; NONE NORMATIVE FOUND)

**Attempted:** find any MIDI 1.0 rule, MMA recommended practice, MPE rule or MTS rule requiring or recommending that an out-of-range note be clamped, wrapped or substituted.
**Outcome:** none exists. Exhaustive negative search of MIDI 1.0 v4.2.1 for out-of-range, outside, clamp, exceeds, limit and transpos\* found no range-edge rule at all; the sole appendix section on transposing addresses local key transpose and prescribes nothing at the edges. MPE does not discuss note-number range. MTS points the *other* way: it reserves a no-change sentinel and tells receivers to ignore data for unplayable notes. MTS-ESP provides a first-class filter-this-note call whose documented handling is "ignore the note-on and don't play anything."
The only contrary practice located is non-normative: one academic library documents octave-wrapping with a 256-entry tracking map, explicitly to avoid stuck notes. Community practice is split between silence and wrap, with no standards body invoked by either camp.
**Disposition:** B9's revision threshold (contrary evidence from **both** Gather and Verify) is not met. `REC-B04-01` stays `proposed` at omission-plus-diagnostic, with clamp and wrap recorded as sourced, rejected alternatives. The one *normative* rule that bears on this — a Note Off for every Note On — argues against any stateful transform, because a clamp or wrap applied at Note On must be replayed identically at Note Off or the note sticks. Omission needs no state at all.

### F6 — MPE as a substitute for the DT layer (SUCCEEDED against MPE)

**Attempted:** find a way for MPE to carry a continuous change of the underlying tuning system to already-sounding sustained notes, in a way a receiver is required to honour.
**Outcome:** impossible, on four grounds from the MPE specification itself: it defines no tuning message; per-note control is explicitly severed at Note Off *including* for notes held by a damper pedal or a long release; the only mechanism that reaches sustained notes is Master Channel Pitch Bend, a single scalar applied uniformly across the zone, which cannot move different scale degrees by different amounts; and MPE defines no shared tuning frame across devices.
**Disposition:** `REC-B02-01`. D1's rejection of MPE-only microtuning now rests on sourced grounds rather than assertion.

### F7 — MIDI 2.0 note numbers are wider than 7 bits (FAILED — they are not)

**Attempted:** find any MIDI 2.0 note-addressed message with a note field wider than 7 bits.
**Outcome:** none. Note On, Note Off, Poly Pressure, Per-Note Pitch Bend, Registered and Assignable Per-Note Controller and Per-Note Management all carry a 7-bit note number, 0–127.
**Disposition:** `REC-C01-02`. `N2` is subject to the same range gate as `N1`; MIDI 2.0 does not escape the range edge. `VEC-08` records the cross-projection consequence: at `(2, +6)`, `N1 = 128` is illegal while `N2 = 127` is legal.

### F8 — MIDI 2.0 defines a transpose message (FAILED, but the claim needed refining)

**Attempted:** prove a transpose message exists. A full-text search for `transpos*` across nine MIDI 2.0 documents returned zero hits.
**Outcome:** no transpose message. But Registered Controller `0x0002` Coarse Tuning is the functional equivalent, and `REC-A02-03` now names it. The DRAFT's bare "MIDI has no transpose event" would have failed review.

### F9 — Process Inquiry can recover DT state (FAILED)

**Attempted:** treat MIDI-CI Process Inquiry / MIDI Message Report as the state-recovery mechanism D8 requires.
**Outcome:** the specification explicitly permits a device not to reply to every request even for messages it implements, and its own example of a permitted omission is a sound generator's note and per-note controller state — precisely what a tuning design needs.
**Disposition:** `REC-C04-01`. The JiMS Profile defines its own snapshot request.

### F10 — OSC 1.0 defines an error mechanism (FAILED)

**Attempted:** locate any error reply, unmatched-address behaviour or malformed-packet rule.
**Outcome:** the word *error* does not occur anywhere in the OSC 1.0 specification. Independently corroborated by the OSC authors in print, who describe OSC as a content format rather than a protocol on exactly this ground, and by OSCQuery, which had to invent HTTP status codes because OSC supplies none.
**Disposition:** `REC-D01-05`. Every diagnostic on the OSC projection is JiMS-defined.

### F11 — OSC 1.1 is a standard (FAILED)

**Outcome:** OSC 1.1 is a NIME 2009 paper. `opensoundcontrol.org` states in its own words that the 1.1 specification the paper cites was never published. The authors write that neither the resources nor the formal structure exist to carry OSC forward as a standard. OSC 1.1 also *abandoned* time-tag semantics outright, so anything relying on scheduled application relies on OSC 1.0 alone.
**Disposition:** `REC-D01-06`. Conformance is phrased against the type and framing set described in Freed and Schmeder 2009, never as "OSC 1.1 compliance."

### F12 — E09 adopter quota (MET, with a revised adopter set)

**Attempted:** verify four MIDI 2.0/UMP adopters across four named categories, rejecting anything not documented by a dated primary or vendor-technical source.
**Outcome:** quota met — Windows MIDI Services (GA 2026-02-17), ALSA in the Linux kernel (UMP merged for 6.5), Android (virtual UMP at API 35) and Core MIDI for the platform category; Logic Pro (12.3, notes 2026-07-01) for the host category; Yamaha MONTAGE M (firmware V2.00) and KORG Keystage for the instrument category; JUCE (MIDI-CI at 7.0.9, 2023-11-20) for the library category.
**Rejected:** Steinberg Cubase — the only evidence located was a screenshot caption in a third party's blog.
**Corrected:** the claim that a MIDI 2.0 *plugin* build exists. KORG states standalone only.
**The finding that matters:** nobody ships the full stack, and **no verified Profiles implementation was found anywhere**. This is a real risk to the JiMS Profile plan and is recorded as such in `REC-E09-01` rather than glossed.

### F13 — the OSC namespace was greenfield (FAILED — see `inventory.md` correction 3)

Two in-repo documents already own `/jims/` address space. The OSC projection extends the existing root.

## 3. Contested and unproven items carried forward

| Item | State | What would settle it |
|---|---|---|
| MIDI-CI version currency | `midi.org` (page modified 2025-12-18) advertises a `v1.2.1` filename but serves a byte-identical `v1.2` PDF; AMEI has no `v1-2-1` file. | The v1.2.1 PDF's own version-history table, or an MMA/AMEI release note. |
| `prime_limit` encoding (`REC-A04-03`) | Contested: literal `{5, 7, 11}` in file data, index `{0, 1, 2}` in engine data, mapped directly with no conversion note. | A Kernel or JiMSound decision fixing one encoding, or an explicit conversion note in `JiMSound_Spec`. |
| Property Exchange numeric precision (`REC-C03-02`) | Contested; see F4. | An exhaustive read of every published PE Resource specification for any declared non-integer number. |
| Piano Profile M2-126-UM | Listing page modified 2026-07-23; touches the Registered Controller space and tuning; **document not retrieved**. | Retrieving the specification and re-running the controller-collision analysis. Does not affect the Assignable Controller choice, which needs no MMA approval. |
| Bitwig "reads UMP directly, preserves 32-bit resolution" | **Unproven.** No Bitwig source located. | A Bitwig technical statement. Recorded as unproven in `REC-E04-01` rather than repeated. |
| MMA documents read via mirrors | MIDI 1.0 v4.2.1, MPE v1.0 and the MTS extensions were read from third-party mirrors, not the publisher's own files, because the canonical PDFs are membership-gated. | Spot-confirmation by an MMA member against the canonical PDFs. Two independent mirrors were cross-checked for MIDI 1.0 and they agree, but mirror agreement evidences accurate mirroring, not publisher fidelity. |
| MPE v1.1 | Publisher states v1.1 supersedes v1.0 editorially with no technical design change; the v1.1 PDF is member-gated and was not obtained, and no primary publication date for it was found. | The v1.1 PDF. All MPE locators here are v1.0 section numbers. |
| USB-MIDI / virtual-port / network throughput | Not sourced. `REC-B01-03`'s throughput limit is scoped to the DIN and current-loop link only. | A primary source for USB-MIDI class throughput. |
| Yamaha V2.00 date | Yamaha's own page carries no per-entry date; the date rests on a community announcement plus a page-updated stamp. | A Yamaha news or press URL. |
| KORG Keystage MIDI 2.0 claim | Undated on KORG's own page. | A dated KORG source. |

## 4. Known limitation of the frozen schema

The canonical record schema (research plan §7.3) has no manifest-item field, and extra fields are rejected by design. Consequently the manifest's `minimum_records` column **cannot be machine-enforced**: nothing in the data links a record to the manifest item it answers. Records carry the item id in `notes` as a human-readable convention only.

This is recorded rather than worked around. Inventing a `manifest_id` field would have broken the frozen schema; silently dropping the requirement would have been dishonest. Final mode enforces what it can: all 34 manifest ids present, every one `consolidated`, and no orphan load-bearing record.

## 5. Independent Markdown review (the human-review gate)

Performed by an independent first-pass reviewer, distinct from the research and verification hands, on the umbrella specification and the class-contract document. **First-pass verdict: FAIL**, with six blockers. This was the single most productive review pass and the findings are recorded in full rather than summarised into approval.

### Blockers, and their disposition

| # | Finding | Disposition |
|---|---|---|
| 1 | **The OSC type-tag string was simply wrong.** `sffffiift` typed `prime_limit` as a float, both diamond scalars as ints and `frame_sequence` as a float. Against the per-field types the same section declared, the correct string is `sfffiffit`. `VEC-31` carried the wrong string and asserted `"valid": true`, because the validator did not cross-check tags against arguments. | **Fixed** in three prose sites and in `VEC-31`. The validator now cross-checks each type tag against its argument and rejects non-required OSC 1.0 tags outside a negative or falsification vector; `tools/tests/fixtures/real_time_export/mutations/16_osc_tag_arg_mismatch/` proves the rejection. Test count 32 → 33. |
| 2 | **Which note number gates which projection was never stated, and §8.1 contradicted §8.3.** §8.3 claimed all three projections omit; §8.1 showed MIDI 1.0 and MIDI 2.0 disagreeing; OSC has no note-number field at all. | **Fixed, and the design improved.** §4.4 now states the gated quantity per projection: `N1` for MIDI 1.0, `N2` for MIDI 2.0, and **not applicable** on OSC with the reason given. §8.1 and §8.3 reconciled. `VEC-49` rewritten as a three-way cross-projection vector. Co-equality now means the rule is stated for all three with one marked not-applicable — not that outcomes are identical. |
| 3 | **The MIDI 1.0 projection could not be implemented: no transmit channel.** §5's only channel row read as a count, and `Midi1Projection` had no channel state. | **Fixed.** One configured transmit channel, default 1, added to §5 and to the projector's initial state, with an explicit note that MIDI 1.0 does not use the channel axis for meaning. |
| 4 | **§3's claim that "no byte, field, argument order, unit, range or behaviour is left unspecified anywhere" was false.** `REC-C03-04`'s own ratification test named four values — the Assignable Controller bank index, the per-field mapping, the Property-Exchange resource name and the sequence-number convention — **none of which appeared anywhere**. The reviewer refused to ratify it: "a shape with no values." | **Fixed by supplying the values.** Bank `0x4A`; indices `0x00`–`0x05`; resource name `X-JiMS-DtFrame` with seven named properties; `reference_tone` range `[8.0, 8000.0]` Hz. Recorded in `REC-C03-04`'s notes with the reviewer as the reason. |
| 5 | **The fixed-point encoding was undefined and structurally racy.** No mapping formula, no rounding rule, no out-of-range rule; and `generator_cents` de-quantises against a range carried by `temperament`, which travels at configuration rate with nothing sequencing the two. | **Fixed.** Formula, half-to-even rounding, and an explicit **reject rather than saturate** rule — saturation is the same silent substitution B9 forbids for note numbers. A `frameSequenceFrom` property now binds a temperament change to the first frame that may de-quantise against its ranges. |
| 6 | **The error model was closed at six codes but three symbols required a seventh.** | **Fixed.** `frame_field_out_of_range` added to both documents' closed sets, plus a per-projection statement of diagnostic carriage — OSC has an address, MIDI 2.0 a Property-Exchange property, and MIDI 1.0 is not applicable and reports to the local host instead. |

### Majors accepted and fixed

- **Resolved 2026-08-11: the complete accidental bank is reachable inside the declared scope.** Over `nGen ∈ [−17, +17]`, `L ∈ {−2, −1, 0, +1, +2}`, so all five claimed channels can be addressed and `canonical_note_class_name` enforces the same scope. `REC-A03-03` now records implemented reachability rather than a forward-looking definition.
- **`prime_limit` at the constructor boundary** — the literal limit crosses, never the `{0, 1, 2}` index; a caller holding the index must convert first.
- **`tone_diamond_x`'s two incompatible ranges** — resolved: the two diamond scalars are the *only* fields that are clipped rather than rejected, and every other out-of-range scalar is rejected.
- **The `t` tag made every DT frame lawfully discardable** — the same defect `f64` was rejected for. Resolved by stating a JiMS conformance floor and noting that the *note* messages deliberately use only OSC 1.0's four required types, so identity still reaches generic tooling when the frame does not.
- **Five versus six controllers** — an off-by-one between `to_ump_controller_updates` and `commit_partial_frame`, fixed.
- **Coalescing obligation-holder** — the projector exposes a budget; the caller paces, because pacing needs a clock and the projectors are pure.
- **A contract MUST that the umbrella listed as a non-goal** — crate siting reworded as a constraint on the future Code plan rather than an instruction here.
- **`is_stale`, `on_frame_loss` and `promote_to_master` were untestable** — a 5-second staleness window (at least twice the 2.09712 s JR wrap, so a wrap cannot be read as silence), a lowest-player-index election rule, and a demote-on-newer-sequence rule. Broader split-brain resolution is stated as out of scope.
- **D1–D10 bound but were never restated**, so the document was not self-contained. §1.2 now restates all ten.
- **MIDI 1.0 velocity had no mapping and a velocity-0 trap** — `max(1, round_half_even(v · 127))`, with the floor at 1 required because a Note On of velocity 0 *is* a note off.
- **Pitch bend appeared with no semantics** — marked not used, with an explicit prohibition on inventing a use.
- **`MUST NEVER`** → `MUST NOT`. **BCP 14 boilerplate** added to the contract document, which used 34 keywords without it.
- **The contract document self-certified its own review.** Removed; the verdict lives here instead, which is why this section exists.

### Findings accepted but NOT fixed — carried forward honestly

| Finding | Why it stands |
|---|---|
| §9 conformance item 3 (partial frequencies follow the shared spectral map) is a MUST with no formula in-document, only a pointer to the temperament files | Restating the spectral map would duplicate data this plan is bound not to duplicate (`REC-A06-02`). The pointer is the correct authority; the reviewer is right that it is less computable than item 1. |
| Normative and informative text are not mechanically separable; long rationale blocks sit unmarked inside normative sections | Partially mitigated — the worst blocks now carry a "why" heading — but a full *Informative* marker pass was not done. Recorded as a documentation-quality debt. |
| Five of six temperaments' ranges live in their own files, and two other documents own OSC address space, so the umbrella is the lead voice rather than literally the only one | Both are true and both are deliberate. §1.1 and §6.3 say so out loud. A single-authority claim that required absorbing `MeloPresto_Schema.md` would be a larger change than this plan is scoped for. |
| `RealTimeExportEvent.velocity` is `Option<f32>` internal with `float32` on the OSC wire, so the internal-versus-wire distinction is nominal there | Accurate. It is nominal because the two genuinely coincide for that one field; the distinction is still stated so no reader infers it from the type. |
| `detail` string in the diagnostic message has no vocabulary or length constraint | Real gap. Smallest next step: enumerate the `detail` vocabulary alongside the seven codes. |

### Second independent Markdown review — after the round-trip revision

A second independent reviewer, distinct from the author and the first reviewer, reviewed the current state with the new RT material specifically in scope. **Verdict: FAIL**, four blockers. The RT *derivations* survived scrutiny — the reviewer re-derived the modulo-12 uniqueness argument, confirmed 12 is exactly the injectivity bound and not off by one, confirmed the kernel is generated by `(7, −12)`, and confirmed the worked collision — but found the material around them defective. Every finding was accepted.

| # | Finding | Disposition |
|---|---|---|
| 1 | **Both round-trips were false under transposition.** `inverse` took no transpose, so it recovered the *transposed* point. No vector exercised it. | **Fixed.** Both the MIDI 1.0 inverse and the oracle now take the transposition and subtract it first; `VEC-63` pins it. |
| 2 | **`N2` transposition contradiction.** The contract asserted `N2` is transposition-invariant while defining `nominal_note_number(event, transpose)`. | **Fixed** in favour of D4/D5: `n2_projection` and `nominal_note_number` now take **no** transposition at all, and a test asserts calling it with one raises. `VEC-09` was wrong (`N2 = 69`) and is corrected to `N2 = 62`; the oracle caught it on the first run after the change. |
| 3 | **RT was only partly enforced; four vectors were constructed that passed while claiming falsehoods.** `inverse_osc` was a literal identity, so any OSC claim was unfalsifiable; `round_trip` for MIDI 2.0 checked no channel or note-number legality; an omitted MIDI 1.0 window defaulted to width 1 and was always identity; and a claimed non-identity could be satisfied by tripping the oracle's own width guard rather than by real ambiguity. | **All four fixed.** `inverse_osc` bound-checks `int32`; the MIDI 2.0 round-trip gates on `N2 ∈ 0–127` and channel ≤ 15 before inverting; a MIDI 1.0 RT vector must declare its window; and a claimed non-identity must name one of `ambiguous_preimage` / `unemittable` / `outside_int32`, with `ambiguous_preimage` requiring the oracle to *enumerate* ≥ 2 preimages. New vectors `VEC-64`, `VEC-65`; new tests, 33 → 50. |
| 4 | **"162" was an undeclared-domain number** presented as a property of the former 21-wide scope; it is infinite with `nPer` unbounded, 96 over the legal note range, and 234 over `nPer ∈ [−16, 16]`. | **Superseded 2026-08-11:** over the 35-wide scope, all **128** legal note numbers have multiple preimages; note-number legality supplies the required `nPer` bound. |
| 5 | MIDI 2.0's "domain of totality" conflated arithmetic injectivity with wire totality: of 1225 arithmetic points only **225** are emittable. | **Fixed.** Both documents now separate the two claims explicitly, and `VEC-64` proves an unemittable point is not counted as round-trip-proven. |
| 6 | The OSC totality claim contradicted the §4.4 scope check, and **no diagnostic code meant "outside the JiMS scope"**, with no operation owning the gate. | **Fixed.** `lattice_out_of_scope` added; `OscProjection::serialise_note_on` named as the owner; `VEC-66` added. |
| 7 | "`RangeEdgePolicy` owns the RT partiality" was prose with no mechanism — no operation, no signature, no code. | **Fixed.** `inverse_undefined` added to the closed code set, and `RangeEdgePolicy` invariant 6 now states that it reports the undefinedness and never picks a candidate preimage. |
| 8 | The contract's "a test asserting **any numeric relation** MUST fail" contradicted §2.2, which documents the modulo-128 congruence, and `VEC-62`, which carries both numbers. | **Fixed** by narrowing to a prohibition on *use*: the relation may be documented, never used as evidence or as a route. |
| 9 | Two absolute no-floating-point-wire claims leaked: OSC does use `float32`. | **Fixed** with the "on the UMP path" qualifier in both places. |
| 10 | The `decision_pending` item was unratifiable: its preferred candidate had **no UMP carrier at all**. | **Fixed** by defining one — Assignable Controller bank `0x4A` indices `0x06`/`0x07` carrying the high and low halves of the same 64-bit NTP-format instant OSC uses, so one clock serves both projections. |
| 11 | The ratification inventory listed four items; the data holds **seven** `proposed` records. | **Fixed**: §3 is now the complete inventory. |
| 12 | **All 25 `RTE-` requirement ids were backed by nothing** in the canonical data. | **Fixed**: every behaviour's `requirement_ids` now carries its `RTE-` ids, and final mode fails if none is present. |
| 13 | Stale counts, a dangling `§6` pointer for the review itself, and a "six codes" regression in the closure table. | **Fixed**, and the receipts above are regenerated from the live run. |
| 14 | The velocity floor `max(1, …)` is a saturation, forbidden three sections later for tuning scalars, with nothing marking it as the permitted case. | **Fixed**: named as the one sanctioned saturation, with the reason. |
| 15 | Broken backtick nesting in the §2.8 table; `RTE-022` out of order. | **Fixed.** |

Two findings were accepted and **not** fixed, and stand as recorded debt: a full *Informative*-marker pass separating rationale from requirement, and the `detail`-string vocabulary for the diagnostic message. Both are documentation-quality items, neither blocks implementation.

### Re-run after the fixes

The first review's six blockers and eleven of twelve majors were fixed; the second review then examined the result plus the new RT material and found four further blockers, all now fixed. The validator passes in both modes and the suite is green at 50 tests.

**Two reviewers have now failed this corpus and both were right.** The pattern is worth recording: on neither pass were the defects in the research or the arithmetic — they were in the *claims made about* the arithmetic. A round-trip asserted rather than proven. A domain quoted without saying over what. An invariant with prose but no mechanism. A requirement index pointing at nothing. And several were caught only because the oracle was hardened first and then re-run against data that had already passed — the wrong type-tag string and the transposition defect were both surfaced by machine checks added *after* a human noticed the class of error. That is the argument for spending effort on the validator rather than on the prose.

**No third review pass has been run**, so the honest state is "second-round blockers fixed, unconfirmed by a third reviewer." The review disposition says that rather than rounding up to a pass.

## 6. Research and verification role assignments

| Hand | Role | Domain |
|---|---|---|
| `corpus-a` | local corpus audit | Kernel code, Decisions, DRAFT, JiMSound_Spec, Theory |
| `corpus-b` | local corpus audit | Source Index, certification stub, reference surface, `MeloPresto_Schema.md`, synth-interface spec |
| `research-b` | research | MIDI 1.0, MPE, MTS, MTS-ESP |
| `research-c` | research | UMP, MIDI-CI, Profiles, Property Exchange |
| `research-d` | research | OSC 1.0, OSC 1.1, OSCQuery, framing, carriage |
| `research-e` | research | comparator sweep E01–E10 |
| `review-c` | adversarial review | domain C — distinct from `research-c` |
| `review-d` | adversarial review | domain D — distinct from `research-d` |
| `review-e` | adversarial review | domain E — distinct from `research-e` |
| `spec-editor` | consolidation and contract editing | all output |

Domain B was researched by `research-b` and verified by `spec-editor`, who was not the originating hand. The validator enforces the separation mechanically: any load-bearing record whose cited sources carry identical found and verify hands is rejected.
