<!-- Renamed from Specs/JiMS_MIDI_Spec.md on 2026-09-11 (owner decision 7a); body unchanged, historical, superseded by Specs/MeloPresto_RealTime_Export_Spec.md. -->
# JiMS MIDI Specification (jimmy ↔ MIDI 1.0 / MIDI 2.0)

Status: **Historical DRAFT v0.1. Superseded by JiMS Real-Time Export Specification v1 (`Specs/MeloPresto_RealTime_Export_Spec.md`); not the current normative authority.**

Created 2026-07-11; superseded 2026-07-25. Retained as historical input only. Four of its statements are corrected in the superseding specification and MUST NOT be cited from here: the `f64` DT-snapshot wire fields (§5.1 — OSC 1.0 makes `d` a nonstandard, discardable tag, and the UMP projection uses 32-bit fixed point); the Tone-Diamond `λ` formula stated without the diamond clip that the code applies first (§5.2); the cross-reference to `Theory.md` §3.5 for Tone-Diamond-X auto-drive (§5.2 note, §13 item 2 — §3.5 is *Higher-rank temperaments*, and the relevant content is §3.6, which makes no implementation claim); and "MIDI has no transpose event" (§3.2), which is true but incomplete — Master Coarse Tuning (RPN 0:2, Registered Controller `0x0002`) is the nearest standard mechanism. The §13 open items are closed or reclassified in the superseding specification §3.

Original status line, for the record: *Defines how a JiMS controller (a "jimmy") emits MIDI, in two dialects — plain **MIDI 1.0** for any legacy synth, and a **MIDI 2.0** binding carried by the **JiMS MIDI-CI Profile** for JiMS-Certified synths that render Dynamic Tonality (DT). Grounded in the `jims` reference implementation (see §13, Provenance). Where this document and the code disagree, the code is normative until this spec is ratified.*

---

## 1. Scope & audience

This spec covers the *wire contract* between a jimmy and a synth: which notes, tunings, and control signals cross the boundary, and what a synth must do to be "JiMS Certified." It deliberately does **not** specify voicing, effects, output, or how raw controls map to musical effect — those belong to the synth (see §2).

Two audiences:

- **Jimmy implementers** — what to emit.
- **Synth-makers seeking certification** — what to consume, and the conformance bar (§10).

---

## 2. Design principles

**Dumb controller, thin DT layer.** A jimmy emits exactly two things: (1) a **note stream** (which buttons are on) and (2) **raw control state** (touch, motion). Everything else — polyphony, portamento, envelopes, effects, master output, and the mapping of raw controls onto musical effect — is the synth's job. The jimmy cooks **only** the Dynamic-Tonality information a synth cannot otherwise derive.

**The certification line.** A JiMS-Certified synth must render the **DT layer identically** to every other certified synth; everything else is that synth's own personality. "Identical" means *pitch-and-tuning behavior*, not audio — variety of timbre and voice is the point, not a defect.

**Two dialects, emitted in parallel.**

| Dialect | Consumer | Carries |
|---|---|---|
| MIDI 1.0 (§6) | any legacy synth | plain 12-TET notes, full 0–127 range |
| MIDI 2.0 / JiMS Profile (§7) | JiMS-Certified synth | full spelling + the DT layer |

A device that speaks only MIDI 1.0 receives only the 1.0 stream and plays a correct 12-TET rendering. Legacy compatibility lives entirely in the 1.0 stream — the 2.0 note-numbers are **not** pitch-correct to a naive reader (§7.2).

---

## 3. The note lattice

Every JiMS note-class is an integer pair on a rank-2 lattice:

- **nGen** — position on the line of fifths (the *generator* axis).
- **nPer** — position on the *period* (octave) axis.

The origin `(nPer, nGen) = (0, 0)` is **Re0**. The lattice is centered on Re because D is the axis of symmetry of the diatonic set on the line of fifths.

### 3.1 Note-class scope and accidental bands

The JiMS scope is **nGen ∈ [−17, +17]**, comprising 35 note classes: seven nominals across double-flat, flat, natural, sharp, and double-sharp sets. The accidental *level* `L` partitions the scope:

| Accidental | nGen band | Level L |
|---|---|---|
| double-flat (♭♭) | [−17, −11] | −2 |
| flat (♭) | [−10, −4] | −1 |
| **natural (♮)** | **[−3, +3]** | **0** |
| sharp (♯) | [+4, +10] | +1 |
| double-sharp (♯♯) | [+11, +17] | +2 |

The seven naturals (`is_diatonic(nGen)`, nGen ∈ [−3, +3]) are, in fifths order:

| nGen | −3 | −2 | −1 | 0 | +1 | +2 | +3 |
|---|---|---|---|---|---|---|---|
| class | Fa | Do | So | **Re** | La | Mi | Ti |
| letter | F | C | G | **D** | A | E | B |

General rule: **L = floor((nGen + 3) / 7)**; each ±7 in nGen is one further accidental (double-flat at [−17,−11], double-sharp at [+11,+17], …). The per-nGen canonical name is given by `canonical_note_class_name(nGen)`; octave register by `octave_number(nPer, nGen)`. These functions are normative.

### 3.2 Movable Do (transposition)

JiMS is **always movable-Do**. The `SHIFT-Do-Xx` gesture transposes the field by the Do→Xx interval. Transposition **re-points Re0 at a new reference pitch — nothing more**:

```
reference_tone *= 2^((by_nPer·period + by_nGen·generator) / 1200)
```

where `(by_nPer, by_nGen)` is the transposing lattice vector and `period`/`generator` are the *current* tuning's values (so "up a fifth" tracks the tuning). Consequences:

- `(nPer, nGen)` note-identities are **transposition-invariant**. The button→lattice table is a fixed constant.
- On the **MIDI 2.0** path, transposition never touches the note stream — it rides entirely in `reference_tone`. Held notes re-anchor; you can transpose mid-sustain with no re-emission.
- On the **MIDI 1.0** path there is no anchor, so transposition is baked into the note-numbers (§6), affecting notes struck after the transpose only.

Why it's expressed this way: **MIDI has no transpose event** — neither 1.0 nor 2.0 defines one — so transposition must ride a reference-pitch move (2.0) or note-renumbering (1.0). The nearest standard mechanism, Coarse Tuning (RPN 0:2 / Master Coarse Tuning SysEx), shifts only by whole 12-TET semitones and so cannot express a generator-sized "fifth" under a non-12-TET tuning; that is why the certified path uses `reference_tone`, not a tuning offset.

---

## 4. Pitch model — "in tune as JiMS defines it" (DTf0)

The fundamental frequency of a lattice point is deterministic. This is the ground truth every certified synth must reproduce (normative implementation: `dtf0_note_for_period_generator(nPer, nGen)`, `dt-tuning`):

```
regular_cents = nPer · period + nGen · generator          # rank-2 regular temperament
ji_cents      = JI target for (nPer, nGen)                 # Top map for γ<0, Bottom map for γ>0
cents_total   = lerp(regular_cents, ji_cents, |γ|)         # = regular_cents when γ = 0 or JI absent
f0            = reference_tone · 2^(cents_total / 1200)
```

- **Units:** cents (1/1200 octave); frequencies in Hz.
- **Precision:** the cents/lattice→Hz math is computed in **f64** and must stay f64 (protects syntonic-cents precision and cross-engine parity); the audio hot path is f32.
- **γ** is the Tone-Diamond intonation control (§5.2).

### 4.1 Defaults and ranges (Syntonic, the 1.0 temperament)

| Parameter | Default | Range |
|---|---|---|
| `period` (cents) | 1200.0 | 1184.0 – 1215.75 |
| `generator` (cents) | 700.0 | 685.7143 – 720.0 |
| `reference_tone` (Hz) | 293.66 (= **D4 = Re0**) | settable |
| `prime_limit` | 11 | {5, 7, 11} |

At `(nPer, nGen) = (0,0)`, `f0 = reference_tone`; i.e. Re0 = `reference_tone`.

---

## 5. The DT semantic layer (the cooked payload)

This is the **only** cooked, synth-independent information the jimmy emits. It is exactly the engine's tuning snapshot plus per-note identity.

### 5.1 The tuning snapshot (global)

Mirrors `set_tuning_snapshot(...)`:

| Field | Type | Notes |
|---|---|---|
| `temperament` | string | e.g. `"syntonic"` (6 active: Syntonic, Hanson, Magic, Mavila, Dbl-Meantone, Srutal) |
| `generator_cents` | f64 | the tuning slider — the core DT control |
| `period_cents` | f64 | usually the octave |
| `reference_tone` | f64 (Hz) | the anchor (Re0); also the transposition carrier (§3.2) |
| `prime_limit` | int | 5/7/11 — masks spectral partials above the limit |
| `tone_diamond_x` | f64 | 0–100 (§5.2) |
| `tone_diamond_y` | f64 | −100…+100 (§5.2) |

Per-note, the identity is `(nPer, nGen)` (§7 shows how it is carried). Everything else a jimmy sends is **raw control state** (§8), which the synth is free to interpret its own way.

### 5.2 The Tone Diamond

A 2-D crosshair `(x, y)` deriving two controls `{λ, γ}` (via `ToneDiamond::controls()`), after diamond clipping:

```
λ = (x − |y|·0.5) / 100      # spectral-match amount
γ = y / 100                  # JI intonation amount
```

- **λ (spectral match)** places each partial `p` by interpolating between the natural harmonic series and the temperament-matched spectrum:

  ```
  harmonic_cents = 1200·log2(p)                          # λ = 0
  matched_cents  = n_period[p]·period + n_generator[p]·generator   # λ = 1
  cents_p        = lerp(harmonic_cents, matched_cents, λ)
  freq_p         = f0 · 2^(cents_p / 1200)
  ```
  This is dynamic timbre: at λ = 1 the spectrum tracks the tuning, keeping notes consonant as the generator moves.

- **γ (intonation)** pulls the *fundamental* from regular-temperament toward a Just-Intonation target (§4). The `n_period`/`n_generator` partial map (64 entries) and the Top/Bottom JI maps are temperament data.

> Note (§12): auto-driving `tone_diamond_x` from the generator — the central tuning-aligned-timbre feature (Theory §3.5) — is **not yet implemented**; the engine currently reads the stored value for 2032 parity. Default `(x, y) = (0, 0)` → λ = 0 (harmonic timbre), γ = 0 (regular temperament).

---

## 6. MIDI 1.0 binding (legacy)

Plain, standard MIDI. A jimmy emits each sounding note at its **12-TET note-number**, so any legacy synth plays a correct 12-TET rendering.

- **Note-number:** the 12-TET projection of the lattice point (generator → 7 semitones, period → 12 semitones, *fixed* — independent of the live DT tuning):

  ```
  N1 = 62 + 12·nPer + 7·nGen  + (12·T_nPer + 7·T_nGen)
  ```
  where `62 = Re0 = D4` and `(T_nPer, T_nGen)` is the current transposition (§3.2).

- **Comma folding:** distinct lattice points that share a 12-TET pitch collapse to the same `N1`. Correct for 12-TET; the distinction is preserved only on the 2.0 path.
- **Range:** the standard `0–127` (~10 octaves). Notes whose `N1` falls outside are omitted (edge behavior; no wrap).
- **Velocity:** MIDI convention `0–127` (§8 for how a phone derives it).
- **No DT:** a 1.0 synth cannot follow tuning changes; it renders 12-TET at concert pitch.

Worked examples (`nPer = 0`, no transposition):

| (nPer, nGen) | class | N1 |
|---|---|---|
| (0, 0) | Re / D | 62 (D4) |
| (0, +1) | La / A | 69 (A4 = 440 Hz) |
| (0, +4) | Fi / F♯ | 90 |
| (0, −7) | Ra / D♭ | 13 |

### 6.1 The offset table, and why its coefficients are interval sizes

A jimmy MAY implement §6 as a lookup table keyed by each physical button's `(nPer, nGen)`, storing a fixed **offset from Re0** that is added at emit time to Re0's current note-number:

```
N1     = reference_note_number + offset(nPer, nGen)
offset = 12·nPer + 7·nGen
```

`reference_note_number` (default `62` = Re0 = D4) is **jimmy-internal** state — never transmitted — that the transpose gesture moves in lockstep with `reference_tone` (§3.2). The offset table itself is a fixed constant.

The coefficients **12 and 7 are interval sizes, not counts**:

- **12** = semitones in a period (octave) — the note-number cost of one step along the `nPer` axis.
- **7** = semitones in a generator (fifth) — the cost of one step along the `nGen` axis.

That is what makes a note-number equal the note's 12-TET *pitch*, which is mandatory: on a legacy synth the note-number **is** the pitch, so it must be pitch-derived.

This is deliberately **not** a count of physical buttons. A field may expose an inner subset of the semantic `nGen ∈ [−17, +17]` scope and any practical `nPer` span. These ranges size the table and bound the emitted note-number spread; they are not multipliers. Numbering by physical position would yield a button serial identifier bearing no relation to pitch. On a Wicki field, physically adjacent buttons are a fifth, a fourth, or a whole tone apart, never a chromatic step, so a serial index and a note number are different quantities. The table may be indexed by physical button, but the value it stores is always the pitch offset `12·nPer + 7·nGen`.

Physical mnemonic: step one column sideways (a fifth) → note-number `+7`; the same note one octave up (the next row-pair in that column) → `+12`.

The MIDI 2.0 nominal (§7) is the same projection, less the accidental: `N2 = 62 + 12·nPer + 7·nGen − L`.

---

## 7. MIDI 2.0 binding — the JiMS MIDI-CI Profile

The 2.0 stream preserves full spelling and carries the DT layer. A synth advertises support via a **MIDI-CI Profile** ("I speak JiMS Dynamic Tonality"); with the Profile off, it falls back to the 1.0 stream.

### 7.1 Accidental-per-channel

The **channel encodes the accidental level**; the **note-number encodes the nominal**. This decouples spelling from the note-number space and extends to arbitrarily many accidentals by adding channels.

| Level L | accidental | channel |
|---|---|---|
| 0 | natural | 1 |
| −1 | flat | 2 |
| +1 | sharp | 3 |
| −2 | double-flat | 4 |
| +2 | double-sharp | 5 |
| −k | k-flat | 2k |
| +k | k-sharp | 2k+1 |

`channel(L) = 1 if L = 0; 2|L| if L < 0; 2L+1 if L > 0.` The 35-note JiMS vocabulary uses channels 1–5; one MIDI group of 16 channels can represent up to seven accidental levels on either side of natural.

- **Note-number** = the natural nominal's number:

  ```
  N2 = 62 + 12·nPer + 7·nGen − L          # L = floor((nGen+3)/7)
  ```
  equivalently `N2 = N1 − L` (the 12-TET number minus the accidental), always a natural (white-key) pitch-class. `N2` is **transposition-invariant** (transposition rides in `reference_tone`, §3.2).

- **Decode (synth side):** `(channel, N2)` → nominal (from `N2`'s letter) + accidental (from channel) → note-class → `nGen`; octave (from `N2`) → `nPer`. The pair `(nPer, nGen)` then drives §4. The Profile MAY also carry `(nPer, nGen)` explicitly in a Note Attribute as belt-and-suspenders, but `(channel, N2)` alone is sufficient.

Worked examples (`nPer = 0`):

| (nPer, nGen) | class | L | channel | N2 (nominal) |
|---|---|---|---|---|
| (0, 0) | Re / D | 0 | 1 | 62 (D) |
| (0, +4) | Fi / F♯ | +1 | 3 | 89 (F) |
| (0, −7) | Ra / D♭ | −1 | 2 | 14 (D) |

### 7.2 De-collision (why 3 channels suffice)

Within any one accidental class the seven nominals have **distinct pitch classes**, so two notes on the same channel can never share a note-number. Every enharmonic collision (C↔B♯, C♯↔D♭, E↔F♭, …) is between *different* accidental types, so partitioning by accidental separates them all by construction — no channel-splitting needed for note-off or per-note messages.

Caveat: because `N2` is the nominal (not the pitch), the 2.0 channels are **not** legacy-safe. Only certified synths that apply the channel→accidental offset render correctly; legacy devices must receive the 1.0 stream.

### 7.3 Carrying the DT layer

The tuning snapshot (§5.1) is streamed as global (per-Profile) state, not per-note. Its transport encoding — which Registered/Assignable Controllers, Property-Exchange messages, or the JR-timestamp scheme carry each field, and at what update rate — is covered by §12 (transport), with the remaining wire specifics still open (§13). Requirements the encoding must meet are in §10.

### 7.4 Negotiation

MIDI-CI capability inquiry enables the JiMS Profile. The jimmy reserves the accidental channels (1..2k+1) for note-class semantics; a certified synth MUST NOT reinterpret them as voicing/MPE zones. Per-note expression, when present, uses MIDI 2.0 per-note messages within those channels.

---

## 8. Control-state (expression) — raw and tiered

A jimmy is an Android phone (Jammer Shujaa). It has **no physical thumbsticks**; expression comes from the capacitive touchscreen and the device IMU, and it is **tiered** by hardware. All of it is sent as **raw control state** — the synth maps it to musical effect (data-driven via the JiMSound `expression.mappings` block, a JiMS extension, currently empty).

| Capability | Tier 1 (512 MB / A7) | Tier 2 | Tier 3 | Tier 4 (+gyro) |
|---|---|---|---|---|
| Velocity | none (fixed) | touch-area approx. | touch-area approx. | touch-area approx. |
| Aftertouch | none | none | touch-area delta | touch-area delta |
| Motion | none | accel tilt 2–3 DOF | accel tilt 3 DOF | full 6-DOF (accel+gyro) |

Default motion map (user-configurable): fwd/back tilt → pitch-bend, L/R tilt → vibrato depth; gyro rotation → tremolo rate (Tier 4). Dynamic Tonality itself is identical at **every** tier — only expression scales. Consumers MUST treat expression as optional and tier-dependent, never assumed present.

---

## 9. Multi-jimmy synchronization (Tuning Master)

For an ensemble to stay mutually in tune through tuning changes, one node is the **Tuning Master**; all other jimmies slave their **global DT frame** to it. (The master need not be a player — a conductor tablet or an automation track can hold the role.)

- **Trajectory:** the master emits the actual tuning sweep; slaves apply each value verbatim (no independent interpolation), so the path is shared by construction.
- **Clock:** every node — master included — schedules each value to a shared future timestamp (MIDI 2.0 JR timestamps) and applies it together; the master must not apply its own change early.
- **What is slaved:** the global DT frame only (temperament, generator, period, reference_tone, prime_limit, Tone Diamond). Per-note expression stays local — a sideman keeps their own vibrato and bends.
- **Robustness:** master handoff on dropout (promote another jimmy), a defined "hold last tuning" fallback, and sync-on-join (a latecomer pulls the current snapshot). Tuning values are absolute (idempotent), so a dropped update self-heals on the next.

---

## 10. Conformance — what "JiMS Certified" requires

A certified synth MUST:

1. **Play in tune, absolutely.** Reproduce §4's `f0` for every `(nPer, nGen)` under the current snapshot, anchored to the shared `reference_tone`. The mapping is deterministic — exact formula, f64 precision, agreed parameter ranges, no implementation freedom. "In tune" means absolute pitch, not merely correct intervals.
2. **Track tuning changes in lockstep.** Under a continuous change, agreement on endpoints is not enough: honor the shared **trajectory** (§9) and apply it **time-aligned** (JR timestamps), re-voicing held notes as the snapshot moves.
3. **Stay in timbre coherently.** Partial *frequencies* follow the shared spectral map (λ, `prime_limit`, the temperament's partial vectors); partial *amplitudes*, envelope, and character stay free. Lock where the partials sit, not how loud they are.
4. **Recover state.** Obtain the current snapshot on join/hot-plug/after loss, and apply a defined default (§4.1, §5.2) until it arrives.

Everything else — voicing, effects, output, the mapping of raw control state to musical effect — is explicitly **not** constrained. That is where synths differ, and should.

---

## 11. Reference summary

- **Lattice:** `(nPer, nGen)`, origin Re0; scope nGen ∈ [−17, +17]; naturals [−3, +3]; `L = floor((nGen+3)/7)`.
- **Pitch:** `f0 = reference_tone · 2^((nPer·period + nGen·generator [→JI via γ]) / 1200)`.
- **MIDI 1.0:** `N1 = 62 + 12·nPer + 7·nGen (+ transposition)`, 12-TET, 0–127.
- **MIDI 2.0:** channel = accidental level; `N2 = N1 − L` (nominal); transposition-invariant.
- **DT snapshot:** temperament, generator_cents, period_cents, reference_tone, prime_limit, tone_diamond_x/y.
- **Tone Diamond:** `λ = (x − |y|·0.5)/100`, `γ = y/100`.

---

## 12. Implementation & transport

*Informative.* Where the two bindings live and how they reach a wire, given the JiMS codebase and the target platforms. This does not change the normative contract (§1–§10).

### 12.1 Where the mapping lives (shared)

The `(nPer, nGen) → note-number/channel` projection (§6, §7), the DT-snapshot encode (§5), and the OSC message forms are **platform-independent logic**. They belong in the shared Rust core — a new crate (`jims-midi`, with `jims-osc` as a sibling serializer over one shared event model) beside `dt-tuning` in `Libraries/jims/crates/`. This is the spec, in code: deterministic, `no_std`-friendly, unit-tested.

It MUST be a single implementation, exposed through **both** binding crates — `jims-wasm` (browser) and `jims-uniffi` (Android) — so a browser jimmy and an Android jimmy emit byte-identical streams. Re-implementing the projection separately in JavaScript and Kotlin would let them drift, which §10 forbids; it is the same rationale that already keeps the f64 tuning math in Rust for browser/native parity. The core stays MIDI-agnostic (events are held in structural `(nPer, nGen)` terms, per `jims-song`); the mapping crate is the adapter from structural terms to a wire.

### 12.2 Where the transport lives (per-platform)

Pushing bytes is platform-specific and belongs in the shell (or a thin platform crate), never in the core:

| Platform | MIDI | OSC |
|---|---|---|
| Browser (mobile-kb, JiMSim) | Web MIDI API (`requestMIDIAccess` → `MIDIOutput.send`) | OSC-over-WebSocket (no raw UDP in a browser) |
| Android (mobile-kb-kotlin) | `android.media.midi` (`MidiManager`; USB / BLE-MIDI) | UDP `DatagramSocket` |

The shell owns device discovery, connection, permissions, and byte delivery.

### 12.3 How Mobile_KB taps it

Mobile_KB is a consumer, not a home for the mapping. Both shells already compute `(nPer, nGen)` and drive the embedded synth (`note_on_2032`). Adding output means routing that **same** event stream — notes, the continuous control-state (§8), and the transpose gesture — through the mapping crate to the platform transport, as an additional sink. No mapping logic enters the shell; only the transport glue and the tap.

### 12.4 Platform availability (what shapes carriage)

MIDI 2.0 / UMP is not available on the mobile platforms at the HOSM floor:

- **Web MIDI** carries MIDI 1.0 bytes only — no UMP.
- **Android** platform UMP support arrived in API 33 (Android 13); the HOSM floor is API 27 (Android 8.1), so its native MIDI stack is 1.0-only.

Therefore, from a phone:

- **MIDI 1.0** — the legacy note-out path (§6); universally available.
- **OSC** — the realistic carrier for the **DT layer** (§5, §7) off mobile: OS-version-independent, works on the floor Android and in the browser (via WebSocket), and a natural fit for the typed snapshot + Tone Diamond + per-note identity. `jims-osc` is therefore *primary* for DT from mobile, not secondary.
- **MIDI 2.0 / UMP** (§7) — the path for hosts whose stack supports it (desktop DAWs, USB-MIDI-2.0 interfaces), reached from those hosts, not from an API-27 phone.

The OSC address grammar and the UMP controller assignments remain to be specified (§13).

---

## 13. Open items (not yet normative)

1. **DT-layer wire grammars** — the OSC address / typed-argument layout, and (for UMP-capable hosts) the Registered/Assignable Controller assignments, update rate, and JR-timestamp scheduling. Carriage is decided (§12.4); the grammars are not.
2. **Tone-Diamond X auto-drive** from the generator (Theory §3.5) — designed, not yet implemented; the certified default remains stored-value (2032-parity).
3. **`expression.mappings` vocabulary** — the raw-control → parameter namespace is defined but unpopulated; the canonical control IDs (touch-area, tilt axes, gyro) need naming.
4. **Transport endpoints** — resolved in principle (§12): MIDI 1.0 + OSC from mobile, MIDI 2.0/UMP on capable hosts. The concrete USB-MIDI / BLE-MIDI / WebSocket endpoint and discovery details remain.
5. **Extended-accidental channel bank** — confirm channels 4+ for double/triple accidentals and the group/zone reservation.
6. **Range edges** — precise omit/clamp behavior when `N1` leaves 0–127.

---

## 14. Provenance

Grounded in the `jims` reference implementation and design docs:

- `JiMSound/JiMSound_Spec.md` — DTf0 formula (§5.2, §9), tuning snapshot, Tone Diamond controls, temperament schema.
- `GitHub/jims/sdk/web/jimsound/wasm/jims_wasm.d.ts` — `dtf0_note_for_period_generator`, `is_diatonic`, `octave_number`, `canonical_note_class_name`, `set_tuning_snapshot`, scope [−17,+17].
- `GitHub/jims/Specs/Target_Hardware.md`, `GitHub/jims/Specs/JammerShujaa_Spec.md` — the HOSM device, tiers, sensing.
- `GitHub/jims/Theory.md` — rank-2 regular temperament, tuning continua, isomorphic layout.
- `GitHub/jims/Libraries/jims/crates/` (`dt-tuning`, `jims-wasm`, `jims-uniffi`, `jims-song`) and `GitHub/jims/sdk/examples/mobile-kb{,-kotlin}` — the shared-core + bindings architecture and Mobile_KB wiring behind §12.

Design rationale for the two-dialect split, the accidental-per-channel scheme, the dumb-controller boundary, and the Tuning-Master model was developed in session and is captured in §2–§10 above.
