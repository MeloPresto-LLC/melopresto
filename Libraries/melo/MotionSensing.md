# MeloPresto Motion Sensing

This document captures the architecture boundary for motion sensing and other real-time performance inputs in MeloPresto apps.

It complements the project-root `../../Code_Architecture_Rules.md` and `LICENSE_ARCHITECTURE.md`. The rules file gives the canonical architecture rule IDs; the license document answers "which layer and license does this code belong to?" This document answers "where is the seam between platform motion APIs, shared app code, canonical Rust control logic, and the audio engine?"

## 1. Scope

This document covers:

- phone and tablet motion sensors
- real-time control paths such as tuning drags and motion-sensed expression
- the boundary between Kotlin Multiplatform and Rust
- which parts are ordinary plumbing that may be borrowed from FOSS libraries
- which parts are MeloPresto-specific musical semantics and therefore canonical code

This document does not attempt to define the final user-facing motion mappings for every product. It defines where that logic belongs.

## 2. Research Findings

### 2.1 Kotlin Multiplatform

Kotlin Multiplatform does not by itself provide a built-in cross-platform motion-sensor API.

The official KMP pattern is:

- use a multiplatform library when an acceptable one exists, or
- wrap platform APIs behind `expect`/`actual`, interfaces, different entry points, or dependency injection.

Sources:

- <https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html>
- <https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html>

### 2.2 Android

Android exposes motion sensing through the sensor framework, including `SensorManager`, `SensorEventListener`, raw sensor data, delivery-rate control, and software-derived sensors such as gravity and linear acceleration.

The Android docs also note that sensor callbacks can arrive at a high rate, so code in those callbacks should do as little work as possible.

Source:

- <https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview>

### 2.3 Apple Platforms

Apple exposes motion sensing through `CMMotionManager`, which can provide:

- accelerometer data
- gyroscope data
- magnetometer data
- fused device-motion data including attitude, gravity, user acceleration, rotation rate, and calibrated magnetic-field-relative orientation

Apple also documents a polling-style pattern that is suitable for games and other applications that want the latest motion sample with minimal overhead.

Source:

- <https://developer.apple.com/documentation/coremotion/cmmotionmanager>

## 3. Core Architectural Conclusion

The correct seam is not:

- Kotlin owns the controller and Rust is a passive model

The correct seam is:

- platform code acquires motion samples
- shared app code normalizes platform differences when useful
- Rust owns the canonical motion-to-music interpretation
- the audio/render path stays native and hot

Practical rule:

- borrow the boring physics plumbing
- keep the MeloPresto musical meaning

## 4. What Belongs Where

### 4.1 Platform layer / platform bindings

Platform-specific code owns:

- Android `SensorManager` / `SensorEventListener`
- Apple `CMMotionManager`
- browser device-motion APIs
- capability probing
- permissions and lifecycle
- access to OS-provided fused motion data when used

This belongs above the kernel in the platform-binding layer.

### 4.2 Shared Kotlin layer

Shared Kotlin code may own:

- a common `MotionSource` interface
- platform selection through `expect`/`actual`, interfaces, entry points, or DI
- app-facing motion settings UI and configuration flow
- lightweight normalization of platform naming and availability differences

Shared Kotlin code should not become the canonical home of MeloPresto musical semantics.

### 4.3 Canonical Rust control layer

Canonical Rust code should own:

- dead zones
- baseline capture / resting-point capture
- smoothing policy when it affects musical feel
- gesture extraction
- modulation routing
- mappings from motion to timbre, expression, effects, and other synth-relevant controls
- any other performance-control semantics that must match across platforms

This is the layer that defines what MeloPresto motion control means.

### 4.4 Rust audio/DSP layer

The audio layer should:

- consume already-interpreted control state
- apply control changes on the next control tick or audio block
- avoid platform callbacks and managed-language state machinery
- avoid blocking locks and heavy allocations on the audio path

## 5. Real-Time Control Lanes

### 5.1 Hardware Shift Commands

MeloPresto Jammer reserves the Android volume rocker exclusively as a held Shift modifier in Performance mode; see `../../Specs/MeloPresto_Jammer_Spec.md` §8.6 for the product behavior. The platform layer reports volume-key down/up state and shifted button sequences, but it must not assign octave changes, volume changes, transport, tempo, or a second Shift layer directly to volume-up or volume-down.

The canonical command model is typewriter-like: while Shift is held, on-screen button presses become command input; when Shift is released, the recognized command is committed or the incomplete/invalid command is canceled. The firm Reference Pitch (the pitch assigned to `Re0`, the lattice origin) transposition command is `Shift + Do0`, then target button `Xx`, then Shift release; on release, MeloPresto changes the Reference Pitch by the interval from `Do0` to `Xx`.

The note-release policy is that already-sounding notes do not stop merely because Shift mode is entered. While Shift is held, new button-field touches are command input rather than ordinary note input. When Shift exits, the implementation must stop or reconcile sounding notes conservatively so no stale notes remain; an all-off on Shift exit is acceptable until a more precise equally safe reconciliation path is implemented. This policy belongs in canonical performance-control semantics, not ad hoc platform UI code.

MeloPresto needs at least two distinct API/control lanes:

- **Ordinary API lane:** load/save, preset selection, schema validation, compatibility helpers, state snapshots
- **Real-time control lane:** note on/off, tuning drags, motion samples, and other continuously varying controls

The ordinary lane may optimize for clarity and stability.

The real-time lane must optimize for:

- low latency
- low allocation
- low synchronization overhead
- predictable handoff into native control state

Motion sensing belongs on the real-time control lane.

### 5.2 Motion Expression Model (MeloPresto Jammer)

This section records the MeloPresto Jammer realization of the canonical motion interpretation named in §4.3. It is one product's mapping, not a claim about every MeloPresto product, but the paradigm, posture, and axis analysis are expected to hold for any handheld MeloPresto instrument. The interpretation itself lives in canonical Rust; the platform layer only supplies normalized motion samples (§4.1, §6).

**Premise — the button-field carries no expression.** In Play mode, button-field presses are note-on / note-off only; they are not interrogated for key velocity, polyphonic aftertouch, or any other per-touch variable. (This supersedes the velocity/aftertouch behavior currently described in `../../Specs/MeloPresto_Jammer_Spec.md` §5.5, which must be reconciled to this decision.) All continuous expression therefore rides on motion, and motion is global: one motion state shapes every sounding voice at once. There is no per-note (polyphonic) expression — expressively, MeloPresto Jammer is an organ/accordion-class instrument, not a per-voice controller.

**Control paradigm — position, not rate.** Motion is interpreted as absolute orientation held at rest: the jammist tilts to a value and it stays, rather than a movement-speed that must be sustained to hold a value. A resting-point capture lets the jammist tilt to a desired state, lock it as the new neutral, relax to a comfortable posture, and keep playing with that value held. Expression is thus made of occasional, deliberate changes of state, not constant movement — which is what keeps the playing surface still enough to finger accurately between changes.

**Playing posture — the brace.** The canonical hold is hardware-free: the left hand grips the device; the right thumb anchors firmly against the inside of the left hand near the device edge; the four fingers of the right hand play the button-field. This welds both hands and the device into one rigid assembly, so whole-assembly rotation preserves the finger-to-button geometry — a touchscreen reports contact in the screen's own frame, so a finger that co-rotates rigidly with the screen keeps its button. The right thumb's absence from the button-field is not an expressive loss: each playing finger can sound a consonant unit (a pair or a small chord) through multi-button contact, so four fingers place more harmonious notes than five would on a one-note-per-finger keyboard. An optional forearm mount may later recover full mechanical rigidity for advanced jammists; it is not part of the base posture.

**Available axes — two gravity-referenced control axes, plus drift-tolerant Yaw.** The brace is a single compression contact, so it cannot transmit differential (asymmetric) arm motion; any rotation that preserves the playing surface must therefore be whole-body motion, not wrist or independent-arm motion. Of the three rotations:

- **Pitch** (whole-body bow, forward/up from rest) — changes tilt relative to gravity, so it reads as an absolute held value. Usable and comfortable in the upward direction only.
- **Roll** (whole-body lean, left/right) — also gravity-referenced and usable, but a weaker, more awkward, limited-range controller. It is the one axis with a symmetric bipolar left/right range from rest, which is why it carries the Blue Axis (below).
- **Yaw** (whole-body turn about the vertical axis) — not gravity-referenced; absolute heading needs the magnetometer (poor or absent on low-end devices) or drift-prone gyroscope integration. Never acceptable for anything pitch-critical; acceptable for effect intensity, where a wandering neutral means slightly more or less shimmer, never detuning (below).

Translation yields no usable axis: absolute position cannot be recovered from inertial sensors (double-integration drift), so only rotation gives a stable held control. That is why every expressive motion axis is rotational.

**Range constraints.** At rest, the device's touch surface is almost parallel with the floor, tilted perhaps 20 degrees upward to face the performer. Pitch is one-sided: only upward bowing from rest is active, clamped to a 60-degree control range and saturated before the physical maximum tilt, which is not quite 90 degrees from rest; downward Pitch has no expressive effect. Roll is symmetric: leftward and rightward Roll each get a 60-degree control range from rest to maximum, and the two halves together form one bipolar control. Yaw, where used, takes the same direction-split 60-degree half-ranges with heavy dead zones.

**Axis assignments.** Motion axes are defined from the user's perspective and gravity, not from the phone sensor frame or an external observer's frame. On the unfolded Samsung Z Fold internal portrait screen, the camera dot at the upper right fixes the user's portrait orientation; if the user turns the unfolded internal screen to landscape so the camera dot is at the lower right, the musical axes stay fixed from the user's perspective and therefore change relative to the hardware axes. Imagine an airplane flying from the user's eyes into the screen: Pitch is the top/bottom tilt, Roll is the steering-wheel tilt, and Yaw is the left/right swivel. The rest/default pose is captured on the first accepted note-on; each active half-axis saturates at 60 degrees from that default.

The map below is the complete phone target map as of the 2026-07-24 Blue Axis owner decisions (canonical behavior source `melo-papers/Research/blue_axis/The_Blue_Axis.md`, decision D-BA2). The kernel side ships on the Blue Axis branch: `blue.axis` is the canonical live parameter, with the blues dataset and per-note tuning functions in the kernel crates. The Roll and Yaw motion wiring below is implemented in the MeloPresto™ Jammer app on the phone-wiring branch: `melo-uniffi`'s MeloPresto™ Jammer motion router parses one rotation-vector sample into all three axes and applies them, publishing the motion values for the real-time export adapters. The Blue Axis vibration cue is steady, not a passing buzz: the phone vibrates continuously while a Blue Note (Me, Te or Fi) is held and the axis is at or very close to one of its just-intonation landings (within 0.05 axis units, `melo_sound::BLUES_BLUE_AXIS_CONSONANCE_TOLERANCE`), and is still otherwise, including at the tempered center and whenever no Blue Note is held. The kernel decides whether the cue applies (`melo_api::blue_axis_consonance_at`, `melo_api::blue_axis_note_is_blue`) and publishes one yes-or-no value; the Kotlin/UI layer owns all vibration code and runs the motor while that value is yes.

- **Nose-up Pitch → Arousal (unchanged).** The upward Pitch half-axis maps to the Arousal macro: nose-up from the first-note default means higher Arousal, clamped at 60 degrees. Downward Pitch has no expressive effect.
- **Roll (bipolar, both directions) → Blue Axis.** The full left/right Roll range is one control: the dimensionless Blue Axis position `t` in [−1, +1], driving the kernel's canonical per-note blues functions (Me, Te, Fi) through `blue.axis`. Leftward Roll reaches the Left and Far Left alignment points and rightward Roll the Near, Mid, and Far Right points, so the physical directions match the axis's alignment names; center is the plain 12-edo (the tuning that divides the octave into 12 equal steps) rest, resting-point-captured like every axis. The Blue Axis rides Roll because it needs the one symmetric, bipolar, gravity-referenced (drift-free) range — Pitch is one-sided by posture, and no pitch-critical control may ride Yaw.
- **Leftward Yaw → tremolo intensity.** Moved from leftward Roll, keeping its left/right handedness as the recorded default (owner-flippable by ear); dead-zoned and resting-point-captured like the other axes. Yaw's drift and magnetometer caveats are acceptable here because effect intensity is not pitch-critical — a wandering neutral means slightly more or less shimmer, never detuning — and devices without a usable magnetometer degrade gracefully to neutral intensity.
- **Rightward Yaw → vibrato intensity.** Moved from rightward Roll under the same recorded-default handedness, dead-zoning, resting-point capture, drift rationale, and graceful magnetometer-less degradation. Independent wide-slow or narrow-fast vibrato remains deliberately forfeited.
- **Global pitch bend → no phone motion axis.** The former guarded, default-off Yaw reservation for global pitch bend is withdrawn (owner decision, 2026-07-24): global pitch bend keeps no phone motion axis and remains the future BluStick vertical axis's job on dedicated hardware. This strengthens the old safety rationale — no pitch control of any kind now rides the unreliable axis, and the blue-note bending that does ride motion sits on drift-free Roll with exact-return-to-center semantics.

**Scope of motion — expression only, with one bounded exception.** Motion maps exclusively to expressive/performance variables (dynamics, tremolo and vibrato intensity, and blue-note bending via the canonical Blue Axis per-note functions — the deliberate, bounded exception under which motion may bend the three blue notes along their authored trajectories). Motion still never sets temperament, tuning reference, Tone Diamond, or any other tuning or spectral-structure set-point; those remain deliberate set-points chosen through the Settings UI or Shift-mode commands, never performed through motion.

**Calibration and interaction.** The canonical Rust layer captures a per-jammist neutral and comfortable range, applies dead zones, and must accommodate cross-axis range coupling — the available roll range shrinks while the device is bowed forward in pitch. Motion expression is a Play-mode behavior only: while Shift is held for command entry, motion is inert, so tilt cannot alter expression underneath a command.

## 6. The Rust/KMP Motion Seam

The seam into Rust should be MeloPresto-defined, not OS-defined.

Rust should not see:

- `SensorManager`
- `SensorEvent`
- `CMMotionManager`
- `CMDeviceMotion`
- other OS-native sensor objects

Rust should see a MeloPresto-defined motion/control representation, for example:

```text
MotionSampleDto {
  timestamp_us,
  gravity_xyz,
  linear_accel_xyz,
  angular_velocity_xyz,
  attitude_quat?
}
```

The exact shape may change, but the principle should not:

- platform APIs stay outside the kernel
- kernel code sees normalized MeloPresto motion/control data

The seam must also support control-rate updates that reach the synth fast enough to feel immediate.

## 7. What Can Be Borrowed

The following are largely plumbing and may be borrowed where good FOSS or OS support exists:

- motion acquisition
- sensor fusion / orientation estimation
- gravity separation / linear-acceleration separation
- generic low-pass or IIR smoothing filters
- bias estimation and calibration primitives

The following are too small to justify special libraries unless a dependency already provides them cleanly:

- dead-zone checks
- simple clamps
- range mapping
- baseline subtraction

The following remain MeloPresto code:

- gesture semantics
- musical control semantics
- mapping from motion to canonical MeloPresto synth and tuning behavior

## 8. Known Candidate Libraries And Services

These are examples of low-level plumbing that may be reused after normal license and quality review:

- OS-provided fused motion services on Apple platforms
- Android gravity / linear-acceleration / related software-derived sensors
- `FSensor` (Kotlin Multiplatform, Apache-2.0) for shared sensor fusion and smoothing
- `Fusion` (C, MIT) for IMU fusion, axis remapping, and calibration plumbing
- `biquad` (Rust, MIT OR Apache-2.0) for small `no_std` control filters

These help below the musical layer. They do not define MeloPresto musical meaning.

## 9. Performance Rule

For expressive control to feel immediate, the path should look like:

```text
platform motion sample
-> lightweight normalized sample handoff
-> native canonical control state update
-> Rust audio/control tick sees latest values
-> audible change on the next block
```

Avoid this path:

```text
motion sample
-> heavy app state update
-> UI recomposition
-> slow wrapper/state round-trip
-> eventual synth change
```

The goal is not magical zero latency. The goal is for control changes to be heard on the next sensor/control update and next audio block, which is musically immediate.

## 10. Relationship To Future Crates

If the control semantics grow large enough, they may deserve a dedicated kernel crate or module, for example a future `melo-performance-control` layer.

That layer would still belong in canonical Rust code, because its job would be to define performance-control meaning rather than platform integration.
