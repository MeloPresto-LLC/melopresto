# MeloPresto Performance Spec — the full spectrum

**Scope:** Candidate requirements for future MeloPresto-conforming hardware. This specification is not, by itself, a requirement for a pre-existing controller to support MeloPresto software. Existing-hardware compatibility will use a separate profile based on actual software and vendor integration work.

Performance is **five measurable families** plus one **instrumentation precondition** that makes them all testable. Timing (latency/jitter) is only the first family.

1. **Timing** — latency & jitter, in two roles
2. **Sensing** — resolution, linearity, consistency, crosstalk, scan rate
3. **Capacity** — polyphony & n-key rollover
4. **Motion** — gesture latency/jitter, drift, resolution
5. **Tuning (Dynamic Tonality)** — partial pitch accuracy, retune latency
6. **Output & power** — audio fidelity, runtime, thermal stability

…all gated by the **Instrumentation Mandate** (§8): a device that cannot be observed and driven cannot be certified.

All ceilings are *must-meet* pass/fail values, verified automatically against **independent, calibrated ground truth** — never the device's self-report (§9). Numbers marked ⚑ are targets to be firmed from reference-design prototypes.

**Mechanism-neutral.** Every threshold here is a required *behavior*, not a component choice. Any sensing, synthesis, or connectivity technology that meets a tier's numbers qualifies for that tier; the reference designs embody one means, not the definition.

---

## The governing principle for timing

The two roles pull opposite ways:
- **As a controller of an external synth,** the jammer is one link in someone else's chain; it **matches the best gear and does not chase past it**, since it cannot perceptibly beat the chain it plugs into.
- **Via its internal synth,** it owns the entire action-to-sound path with no packet transport in it; the goal is **guitar-to-amp** — latency essentially nonexistent, jitter effectively zero.

### Reference thresholds
Musical action-to-sound guideline ~10 ms latency / ±1 ms jitter; a steady 10 ms is acceptable but 10 ± 3 ms jitter measurably degrades the instrument (jitter hurts more than latency, and pros feel it more). Embedded best case (no host in path) ~500 µs / ~23 µs — the "guitar-like" benchmark. Wired USB-MIDI floor ~1 ms; best controllers ~2–3 ms. BLE-MIDI ~7.5 ms min interval; best dedicated hardware ~3–6 ms; a phone's own BLE stack is capped ~11–15 ms and is out of the instrument's control.

## 1. Timing — controller role (device → external synth)

| Tier | Wired latency | Wired jitter | Wireless latency | Wireless jitter |
|---|---|---|---|---|
| Silver | ≤ 5 ms | ≤ 2 ms | — (no radio) | — |
| Gold | ≤ 3 ms | ≤ 1 ms | ≤ 5 ms | ≤ 3 ms |
| Platinum | ≤ 3 ms | ≤ 1 ms | ≤ 5 ms | ≤ 3 ms |

Gold = Platinum by design (best-in-class, matched not exceeded). Wireless ceilings cover the instrument's own contribution; a host OS's BLE cap is out of scope and must be disclosed, not blamed on the instrument.

## 2. Timing — internal-synth role (action-to-sound)

| Tier | Latency | Jitter |
|---|---|---|
| Silver | ≤ 5 ms | ≤ 0.5 ms |
| Gold | ≤ 3 ms | ≤ 0.3 ms |
| Platinum | ≤ 1.5 ms | ≤ 0.1 ms |

Guitar-like: all far under 10 ms, jitter near-zero (deterministic loop, no packet transport). **Jitter is the headline** — steadiness is what "guitar-like" means, and it must never regress.

## 3. Sensing

Applies where the tier senses continuously. Silver is on/off only (no velocity/pressure), so for Silver this reduces to debounce and false-trigger rejection.

| Metric | Silver | Gold (channel pressure) | Platinum (velocity + poly-AT) |
|---|---|---|---|
| Continuous resolution (effective, noise-free) | n/a | ≥ 7-bit (channel pressure) | ≥ 7-bit velocity + ≥ 7-bit per-key pressure ⚑ (raw ADC ≥ 10-bit) |
| Linearity (after firmware linearization) | n/a | ≤ 5% FS | ≤ 5% FS ⚑ |
| Monotonicity | n/a | strict | strict (more force always reads higher) |
| Hysteresis (press vs. release) | n/a | ≤ 3% FS | ≤ 3% FS ⚑ |
| Per-key/channel consistency (same commanded force) | actuation-force consistent | ±5% FS across channels | ±5% FS across all 114 keys (post-cal) ⚑ |
| Crosstalk (full press on a key vs. a non-pressed neighbor) | ≤ 1% FS shift | ≤ 1% FS | ≤ 1% FS |
| Full-field scan rate | ≥ 1 kHz | ≥ 1 kHz | ≥ 1 kHz |
| Debounce / false-trigger | no spurious on/off | no spurious | no spurious |

## 4. Capacity

- **N-key rollover: full, on every tier.** Any combination of keys, pressed simultaneously, is read correctly (the "any chord" requirement). No ghosting under the worst chord.
- **Simultaneous expression:** Silver — all keys on/off at once; Gold — all keys on/off + channel pressure per hand; Platinum — **all 114 keys with independent velocity and pressure simultaneously** (the poly-AT promise, made measurable).
- **Controller output is unlimited** — every pressed key emits, always. The only limit is the *internal* synth's voice count.
- **Internal minimum polyphony (guaranteed, full expression):** Silver ≥ 4 ⚑, Gold ≥ 8 ⚑, Platinum ≥ 16 ⚑. At the limit, voice-stealing follows a defined rule (e.g., oldest/quietest) with **no clicks, dropouts, or glitches**.

## 5. Motion

The tilt-drives-tuning gesture is slow, so timing ceilings are looser than notes, but **drift and smoothness are strict** (a drifting or stair-stepping tuning bend is audible).

| Metric | All tiers (core gesture) |
|---|---|
| Gesture latency | ≤ 15 ms ⚑ |
| Gesture jitter | ≤ 5 ms ⚑ |
| Held-still drift | ≤ 2 cents/min ⚑ |
| Resolution | smooth bend, no audible "zipper" stepping |

Higher tiers expose *more* gestures (Silver 3-axis core → Gold 6-axis → Platinum 9-axis), but all meet the core tilt-bend spec identically.

## 6. Tuning — Dynamic Tonality

The DT-specific quality, and the one no ordinary instrument spec has.

- **Partial pitch accuracy:** every partial of every sounding voice within **±1 cent ⚑** of the DT-computed target, across the entire valid tuning range (internal synth). A controller emitting tuning state must carry values accurate to the same tolerance.
- **Retune latency under a live bend:** with the generator (and Tone Diamond) sweeping continuously at full polyphony and max modes, **all** sounding partials retune within **≤ 10 ms ⚑** with **zero audio dropout**. (This is the synth-interface adversarial test, echoed here so a *controller* emitting tuning state is held to it too.)

## 7. Output & power

| Metric | Silver | Gold | Platinum |
|---|---|---|---|
| Internal audio SNR | ≥ 70 dB ⚑ | ≥ 80 dB ⚑ | ≥ 90 dB ⚑ |
| THD+N (internal, at jack) | ≤ 0.5% ⚑ | ≤ 0.5% ⚑ | ≤ 0.1% ⚑ |
| Battery runtime under real playing load | ≥ 8 h ⚑ | ≥ 10 h ⚑ | ≥ 8 h ⚑ |
| Thermal stability (sensor drift, 1 h continuous play) | ≤ 1% FS ⚑ | ≤ 1% FS ⚑ | ≤ 1% FS ⚑ |

"Guitar-like" means clean as well as fast — the internal path must be quiet, not just low-latency. A ratiometric sensing front-end should make thermal drift near-zero; the spec requires proving it, whatever the sensor.

---

## 8. Instrumentation Mandate (precondition for all of the above)

Every device seeking `MeloPresto Certified [Tier] Jammer` status MUST be both **observable** and **drivable**. This is not a performance metric — it is what makes the automated certification model possible at all, so it is a hard conformance clause.

**8.1 Telemetry (observe) — mandatory.** A defined **certification telemetry mode**, exposed over the OSC namespace, reporting: per-key raw and processed values, per-voice state, internal timing marks, and sensor/battery/thermal state. Without it the suite can measure nothing. It is also the substrate for later field-quality signal.

**8.2 Remote-driving (inject) — mandatory, gated.** The device MUST accept **commanded input injection** — synthetic note/pressure/gesture events fed in as if from the sensors — so the rig can exercise the full downstream chain (synth, retune, output) reproducibly without physically actuating every key.

**8.3 The guardrail (non-negotiable).** An injectable path is both an attack surface and a cheat surface — a licensee could inject perfect values and pass tests the real sensors would fail. Therefore:
- Injection is available **only in an authenticated certification mode**, never in normal play, and is **signed/gated** so a third party cannot drive a performer's instrument.
- **Injection never substitutes for physical actuation in conformance.** Certification cross-checks injected runs against physically-actuated runs (§9); a device cannot pass by only ever being driven.
- The device's cooperation is necessary but **never sufficient** — the calibrated physical rig remains ground truth; injection is a convenience layered on top.

*(This clause underpins certification itself, not just performance, and is a candidate for promotion to a top-level MeloPresto conformance requirement.)*

---

## 9. Measurement & certification (ground-truth rules)

- **Actuation** is delivered and timestamped by the certification rig on its own clock; "action" time is known externally, not inferred from the device.
- **Controller timing** = rig actuation clock → event arrival at a reference host with a disciplined clock, per supported transport.
- **Internal timing** = rig actuation clock → external audio-onset capture at the jack.
- **Sensing/tuning/audio** = device telemetry compared against the rig's calibrated references (force gauge, external audio analyzer, external pitch reference).
- **Cross-check:** a physically-actuated pass must corroborate every injected pass; divergence beyond tolerance fails the unit.
- **Binary pass/fail** against the ceilings, over a large trial count (jitter = spread after discarding outlier tails). Every supported transport tested independently.
- **Self-report is diagnostic only.** A device may *report* its own timing/values as telemetry, but conformance is judged solely against external calibrated instruments. **A device cannot self-certify.**

## 10. Why this shape is correct

Controller specs are a promise about *interoperation* — match the best link, don't over-engineer past the chain, don't take blame for a host you can't fix. Internal specs are a promise about *feel* — you press and the sound is already there, steady, like a string under a pickup. Sensing, capacity, motion, tuning, and output specs are the promise that the instrument is *precise and honest*: it reads what you did, plays every chord, bends smoothly, tunes true, and sounds clean. And the instrumentation mandate is the promise that all of those promises are *checkable* — by machine, against calibrated reality, on every unit.
