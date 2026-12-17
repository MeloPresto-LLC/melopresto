<!-- Renamed from Specs/JiMS_MIDI_Decisions.md on 2026-09-11 (owner decision 7a); body unchanged, historical, superseded by Specs/MeloPresto_RealTime_Export_Spec.md. -->
# JiMS MIDI / Dynamic-Tonality Interface — Design Decisions

Status: decision record, created 2026-07-11; re-pointed 2026-07-25. D1–D10 remain **binding**. The current normative specification is `JiMS_RealTime_Export_Spec.md` (v1), which supersedes `JiMS_MIDI_Spec.md` (now a historical DRAFT) and adds the OSC projection as a co-equal third dialect. The spec states *what* the contract is; this file records *why*, and what was rejected, so the calls aren't relitigated later. This file is informative. Section references below of the form "§N" point at the historical DRAFT; the corresponding current sections are indexed in `JiMS_RealTime_Export_Spec.md` §10.

## Context

A JiMS controller (a "jimmy") must drive both pre-JiMS synths (plain MIDI) and JiMS-Certified synths that render Dynamic Tonality (DT). DT means live, continuous control of temperament / generator / period / timbre, with note identity carried as rank-2 lattice coordinates `(nPer, nGen)` rather than a 1-D pitch. These decisions reconcile that with MIDI's 1-D, 12-TET-shaped note model.

## Decisions

**D1 — Two parallel dialects, not one.** Emit plain **MIDI 1.0** (12-TET, full 0–127) for any legacy synth *and* a **MIDI 2.0 / MIDI-CI Profile** stream carrying the DT layer. *Why:* legacy reach and DT are both required and can't be served by one wire representation. *Rejected:* MIDI-2-only (abandons the installed base); MPE-only microtuning (channel-scarce, no tuning-slide under sustain). *Status:* spec §6, §7.

**D2 — Dumb controller, thin DT layer.** The jimmy emits notes + raw control state; the synth owns voicing, effects, output, and control→effect mapping. The *only* cooked, synth-independent payload is the DT layer. *Why:* portability across certified synths and preserving each synth's character — "certified" = renders the DT layer identically, nothing more. *Rejected:* sending cooked musical effects (locks output to one synth, kills variety). *Status:* §2, §10.

**D3 — Note identity = `(nPer, nGen)`; note-numbers are the 12-TET pitch projection.** `N1 = 62 + 12·nPer + 7·nGen`; the coefficients are the octave (12) and fifth (7) *in semitones*, not button counts. *Why:* a note-number must equal the note's pitch for a legacy synth; the isomorphic lattice projects linearly. *Status:* §3, §6, §6.1.

**D4 — Movable-Re0: transpose moves the reference pitch; identities are invariant.** `SHIFT-Do-Xx` updates `reference_tone`; `(nPer, nGen)` never change. *Why:* under DT a "fifth" is a generator, not 7 fixed semitones, so only a reference-pitch move transposes correctly; the reference code fixes naturals at `nGen ∈ [−3,+3]`, confirming a fixed frame + movable anchor. Also, MIDI has no transpose event, so this is the only clean way to express it. *Rejected:* fixed-Re0 with coordinate renumbering (re-emits held notes, mis-transposes under non-12-TET tunings). *Status:* §3.2.

**D5 — MIDI 2.0 spelling = accidental-per-channel.** Channel encodes the accidental level (natural = 1, flat = 2, sharp = 3, extensible: `2|L|` flats, `2L+1` sharps); the note-number is the natural *nominal* (`N2 = N1 − L`). *Why:* within one accidental class the seven nominals have distinct pitch classes, so channels de-collide every enharmonic; accidentals ride the channel axis, decoupling spelling from note-number space and extending to double/triple accidentals for free. *Trade accepted:* the 2.0 channels aren't pitch-correct to a naive reader, so legacy relies on the separate 1.0 stream. *Rejected:* spelling in a Note Attribute (works, but not open-ended). *Status:* §7.

**D6 — The DT snapshot is exactly the engine's tuning-snapshot fields.** `temperament, generator_cents, period_cents, reference_tone, prime_limit, tone_diamond_x/y` (+ per-note `(nPer, nGen)`), matching `set_tuning_snapshot(...)`. *Why:* it is the underivable set a synth can't reconstruct; sourced from code, not invented. *Status:* §5.

**D7 — Multi-jimmy: a Tuning Master plus a shared clock.** One node's tuning frame is authoritative; slaves apply its verbatim sweep on a shared timestamp (JR timestamps). *Why:* a single source of truth fixes *whose* tuning and dissolves trajectory-standardization; the shared clock fixes *when* each rig applies it (master included, so it doesn't run ahead of its own band). *Status:* §9.

**D8 — Conformance is the pitch/timbre behaviour, not the sound.** Certified synths reproduce DTf0 deterministically (absolute, anchor-shared), track tuning transitions in lockstep, keep partial *frequencies* on the shared spectral map (amplitudes free), and recover state on join. Everything else is the synth's personality — variety is the point. *Status:* §10.

**D9 — Transport: MIDI 1.0 + OSC from mobile; UMP where hosts support it.** Web MIDI is 1.0-only; Android UMP is API 33+, but the HOSM floor is API 27 — so OSC (UDP/WebSocket) is the realistic DT carrier off a phone, with MIDI 2.0/UMP reserved for capable desktop hosts. The mapping is one shared Rust crate (`jims-midi` / `jims-osc`) exposed through `jims-wasm` and `jims-uniffi`; Mobile_KB just taps its existing event stream. *Status:* §12.

**D10 — Analog audio-out (3.5 mm jack) is a first-class Instrument-Mode path where the device provides one.** The jimmy's embedded-synth audio goes to the active device output — the *self-contained instrument* half, complementary to the MIDI/OSC *controller* half. *Why:* it needs no external synth and supports direct connection to available sound systems. *Status:* `Target_Hardware.md` (Audio output), `JammerShujaa_Spec.md` §2.3. Historical Global-South-specific market reasoning is preserved at `History/Global_South/jims-market-fit-global-south.md`.

## Open items

Superseded by `JiMS_RealTime_Export_Spec.md` §3, which is now the live open-item register. As of 2026-07-25: the OSC address grammar, the UMP and Property-Exchange assignments, the extended-accidental channel bank and range-edge behaviour are all closed as `proposed` — complete, ratifiable definitions awaiting an authority's signature. One item is genuinely open: the **shared apply instant** required by D7 is `decision_pending`, because MIDI 2.0 Jitter Reduction timestamps were shown not to provide cross-device time alignment.

Still open and outside that specification's scope: Tone-Diamond-X auto-drive (`Theory.md` **§3.6**, not §3.5 — the earlier cross-reference was stale; unbuilt); the `expression.mappings` control-ID vocabulary; building the `jims-midi`/`jims-osc` crates, which **do not exist**; and the MIDI-CI Profile conformance suite. Ratifying the DRAFT is moot: it is superseded.
