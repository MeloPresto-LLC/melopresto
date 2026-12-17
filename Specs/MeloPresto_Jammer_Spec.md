# MeloPresto Jammer App Specification

**Version:** 0.2 (Cross-platform strategy revision) **Date:** 21 August 2026

**Naming revision:** 7 September 2026, applying the current MeloPresto naming decisions. **Author:** Jim Plamondon / Claude (Anthropic)

---

## 1. Overview & Vision

**MeloPresto Music System**, or **MeloPresto**, is the system created by Jim Plamondon. Public product and concept names use the full MeloPresto brand followed by a separate descriptor; `Nomenclature.md` defines the current naming architecture.

### 1.1 What MeloPresto Jammer Is

MeloPresto Jammer is the free MeloPresto instrument for iOS and Android smartphones. Idiomatically, the instrument is called a **jammer** and its players are **jammists**. It implements the **Dynamic Tonality** framework and combines three capabilities in a single app:

1. **A modal synthesis engine** that can reproduce the timbre of any sampled acoustic instrument while supporting real-time tuning changes — something no acoustic instrument can do.
2. **A Wicki-Hayden isomorphic button-field** displayed on the touchscreen, providing interval-shape invariance and note invariance.
3. **Motion-sensor expression** using the phone's built-in motion sensors, mapped to a small fixed set of continuous performance controls (Arousal, the Blue Axis, vibrato and tremolo).

### 1.2 What It Does That Nothing Else Can

A jammer can:

- **Sound like any instrument.** Sample a violin, a mbira, a saxophone, a gamelan — the modal engine extracts the partials, stores them, and resynthesizes them at any pitch and in any tuning.
- **Play in any tuning.** Slide smoothly from 12-edo (the tuning that divides the octave into 12 equal steps) through quarter-comma meantone to 19-edo to 5-edo pentatonic — all in real time, with timbre tracking the tuning so consonance is preserved.
- **Perform effects impossible on traditional instruments.** Polyphonic tuning bends (all notes retune simultaneously), tuning progressions (automated tuning changes over a chord sequence), cross-comma chord progressions, temperament modulations.
- **Reuse interval shapes and note-button patterns.** Moving an interval shape to another starting button preserves its shape. Changing the Reference Pitch or syntonic tuning preserves the exact note-buttons for a given passage.
- **Be played expressively through motion.** Bow and lean the phone to shape dynamics and vibrato — two gravity-referenced axes of continuous expression, hands-free.
- **Cost nothing beyond the phone.** No external hardware is required for the core instrument.

### 1.3 Target User

The initial market comprises Global-North learners, musicians, educators, and creators reached through focused musical communities. The first niche is Choral, followed by creator-led Microtonal work and later evidence-selected niches. The same core instrument serves every niche through Community Packs and must launch with materially equivalent musical behavior on iOS and Android. Support for inexpensive and older devices remains an accessibility and expansion goal, not the definition of the first market.

### 1.4 The MeloPresto Suite

MeloPresto Jammer is part of the **MeloPresto Suite** of product and courseware surfaces:

1. **MeloPresto Jammer** (aka "jammer") — the free iOS and Android performance instrument. *This specification covers MeloPresto Jammer only.*
2. **MeloPresto Sound** — the sampling/analysis app. Converts recordings of physical instruments into `.melosound` files (partial extraction, noise profiling, packaging). This is a separate app (or web service) used by sound designers; it is not part of the jammer.
3. **MeloPresto Learn** — the guided-learning experience on macOS and Windows, driven by the phone instrument and extended by Community Packs.
4. **Jammer Shujaa** — the performance-game experience within the macOS and Windows companion, using the real MeloPresto Staff and phone-based jammer rather than a simplified game controller.

The product surfaces share MeloPresto formats and the Dynamic Tonality framework. Their release paths are coordinated as one four-platform product rather than as unrelated standalone applications. Community Packs provide niche-specific sounds, layouts, notation, lessons, courses, examinations, and other resources without changing the core instrument.

### 1.5 Relationship to Prior Work

MeloPresto Jammer inherits its conceptual architecture from the **X System** (Milne, Sethares, Plamondon, 2006) and its implementation lessons from the existing Dynamic Tonality software suite: The Viking (additive-subtractive synth), 2032 (modal synth), Transformer (analysis-resynthesis synth), Hex (isomorphic sequencer), and RelayerForAll (isomorphic layout mapper). It is the first attempt to unify all three DT pillars — dynamic tuning, dynamic timbre, and isomorphic layout — in a single mobile app.

---

## 2. Platform Requirements

The launch supports iOS and Android simultaneously. The Android requirements below remain the current detailed Android implementation profile; equivalent iOS requirements must be specified and verified before launch. Android-specific application programming interfaces named below are implementation choices, not cross-platform product requirements.

### 2.1 Minimum Hardware

The minimum target is the canonical MeloPresto HOSM (Hardware/OS Minimum): the **Safaricom Neon Kicka 4** (Aug 2018, 512 MB Android Go) — see `Target_Hardware.md` for the device analysis and the 4-tier model. The app detects hardware at startup and **degrades gracefully** across four tiers (9 → 32 partials per voice, 3–4 → 8+ voices); gameplay and Dynamic Tonality are identical at every tier — only sound richness and expressive controls scale.

| Requirement | Minimum (HOSM: Neon Kicka 4) | Recommended |
|---|---|---|
| **OS** | Android 8.1 (API 27) | Android 9+ |
| **CPU** | MT6580M-class, 4× Cortex-A7 @ 1.3 GHz (32-bit `armeabi-v7a`) | Cortex-A53+ (64-bit) with NEON |
| **RAM** | 512 MB (Android Go) | 2 GB+ |
| **GPU** | OpenGL ES 2.0 (e.g. Mali-400, Adreno 304) | OpenGL ES 3.0+ |
| **Storage** | 4 GB total device (app ≲40 MB) | 16 GB+ |
| **Screen** | 4.0", 480×854 (FWVGA) | 720×1440 (HD+) or tablet |
| **Connectivity** | WiFi b/g/n + Bluetooth 4.0; offline-first | WiFi (lower latency) / LTE |
| **Sensors** | 3-axis accelerometer (gravity-referenced tilt — the two expression axes) | + gyroscope (tilt smoothing) and magnetometer (enables the reserved pitch-bend axis) |
| **Audio** | Built-in speaker + mic | 3.5mm jack or USB-C audio |

### 2.2 Audio Subsystem

- **Primary API:** AAudio (available from Android 8.1 / API 27). Provides callback-driven audio with sub-10ms latency on most devices.
- **Fallback:** OpenSL ES — used automatically by Oboe when a device's AAudio is unavailable or unreliable. Higher latency (15–25ms) but functional.
- **Wrapper:** Google's Oboe library for unified AAudio/OpenSL ES access.
- **Sample rate:** 48 kHz (native rate on most Android devices).
- **Buffer size:** 128 samples (2.67ms per buffer at 48kHz). Configurable up to 512 samples for lower-performance devices.
- **Bit depth:** 32-bit float internally; 16-bit PCM or 24-bit output depending on hardware.

### 2.3 Audio Output Paths

- Built-in speaker (mono or stereo depending on device).
- Wired headphones (3.5mm or USB-C).
- Bluetooth audio (aptX Low Latency or LDAC preferred; standard SBC acceptable with ~150ms latency warning).
- USB audio interface (class-compliant UAC1/UAC2).

### 2.4 Speaker/Mic Feedback

When playing through the phone's built-in speaker, the microphone (if active) may pick up the speaker output. This is handled trivially in software: the app mutes the microphone input during performance by default. If the mic is needed (e.g., for a future sampler mode), echo cancellation using the known output signal is straightforward since the phone itself is generating the sound. No external hardware is required to solve feedback.

### 2.5 Optional External Hardware

- **Headphones** for private practice or noisy environments. Wired (3.5mm or USB-C) for lowest latency; Bluetooth acceptable for casual play.
- **External USB audio interface** via USB-C OTG, for higher-quality or higher-volume output (class-compliant UAC1/UAC2 devices are plug-and-play on Android 8+). Not required — the built-in speaker is sufficient for personal practice and small-group performance.

---

## 3. Architecture

### 3.1 Layer Diagram

```
┌──────────────────────────────────────────────────────────┐
│                  UI Layer (Java/Kotlin)                  │
│  ┌──────────────┬───────────────┬──────────────────────┐ │
│  │  Button-field │ Control Panel │  Preset / Sound     │ │
│  │  Display      │ (Sliders,     │  Manager            │ │
│  │  (Canvas)     │  Tone Diamond)│  (File I/O)         │ │
│  └──────────────┴───────────────┴──────────────────────┘ │
├──────────────────────────────────────────────────────────┤
│              Real-Time Engine (C/C++ via NDK)            │
│  ┌──────────────┬───────────────┬──────────────────────┐ │
│  │ Touch Input   │ Temperament   │  Modal Filter Bank  │ │
│  │ (WHOBAWI hit  │ Engine        │  (biquad, NEON-     │ │
│  │  test, Shift) │ (VTR, lattice)│   optimized)        │ │
│  ├──────────────┼───────────────┼──────────────────────┤ │
│  │ Sensor Input  │ Partial       │  Output Mixer       │ │
│  │ (6-DOF, map,  │ Manager       │  (gain, pan,        │ │
│  │  filter)      │ (freq, amp,   │   effects bus)      │ │
│  │               │ envelope)     │                     │ │
│  └──────────────┴───────────────┴──────────────────────┘ │
├──────────────────────────────────────────────────────────┤
│              Platform Layer (Android APIs)               │
│  ┌──────────────┬───────────────┬──────────────────────┐ │
│  │ AAudio /      │ SensorManager │  MediaCodec         │ │
│  │ Oboe          │ (accel, gyro) │  (recording)        │ │
│  └──────────────┴───────────────┴──────────────────────┘ │
└──────────────────────────────────────────────────────────┘
```

### 3.2 Language Stack

The app uses different languages for different layers, chosen to match each layer's performance requirements:

| Layer | Language | Rationale |
|---|---|---|
| **Audio engine** | C (or C++) | Real-time audio demands deterministic, GC-free, cache-friendly code. C is the natural language for biquad filter banks and NEON SIMD intrinsics. No garbage-collection pauses. Direct access to AAudio/Oboe callbacks. |
| **Sensor processing** | C (or C++) | IMU data flows at 100–200 Hz and feeds directly into audio parameters. Keeping this in C avoids JNI crossing overhead on the hot path. |
| **Touch → note mapping** | C (or C++) | WHOBAWI hit-testing and multi-button chording must be fast and jitter-free. Point-in-polygon tests against eye-shaped boundaries run every touch event. |
| **UI rendering** | Java or Kotlin | Android's UI framework (Views, Canvas, RecyclerView) is Java/Kotlin-native. No low-latency requirement here — 60fps rendering is well within managed-language capability. |
| **File I/O, presets, settings** | Java or Kotlin | Standard Android APIs for file access, JSON parsing, SharedPreferences. No performance sensitivity. |

**Design principle:** The entire real-time signal path — from touch event through note mapping, sensor processing, synthesis, and audio output — runs in C/C++ without crossing the JNI boundary during audio callbacks. The Java/Kotlin layer handles only UI rendering and non-real-time file operations.

**Alternative under consideration:** Rust (via the Android NDK's Rust support) for the audio engine, offering memory safety without GC. This is a build-system decision that does not affect the spec's architecture.

### 3.3 Threading Model

| Thread | Priority | Responsibility | Rate |
|---|---|---|---|
| **Audio** (C/C++) | Real-time (SCHED_FIFO) | Synthesis, filter bank, mixing | Every 2.67ms (128 samples) |
| **Input** (C/C++) | Above-normal | Touch hit-testing, sensor polling, parameter mapping | Per-event / 100–200 Hz |
| **UI** (Java/Kotlin) | Normal | Screen rendering, control panel updates | 60 fps |
| **File I/O** (Java/Kotlin) | Background | Preset load/save, audio export | On demand |

### 3.4 Key Libraries / Dependencies

| Library | Purpose | License |
|---|---|---|
| **Oboe** (Google) | Cross-version low-latency audio (AAudio/OpenSL ES wrapper) | Apache 2.0 |
| **Android NDK** | C/C++ toolchain for audio engine and sensor processing | Apache 2.0 |
| **KissFFT** | Partial extraction (analysis phase, used offline) | BSD |
| **Android SDK** (Java/Kotlin) | UI framework, file I/O, system APIs | Apache 2.0 |

---

## 4. Audio Engine

### 4.1 Overview: The Analysis-Resynthesis Pipeline

The audio engine implements Sethares' analysis-resynthesis pipeline, adapted for real-time mobile performance:

```
ANALYSIS (offline, once per timbre):
  Input sound (WAV/AIFF or live recording)
      → Windowed STFT (short-time Fourier transform)
      → Peak detection (partial identification)
      → Partial tracking across frames
      → Noise residual extraction
      → Store as .melosound file:
          - Up to 64 partial descriptors (frequency ratio, amplitude, decay rate)
          - Noise profile (spectral envelope of residual)

RESYNTHESIS (real-time, per audio callback):
  For each active voice:
      → Look up partial frequency ratios from .melosound
      → Compute absolute frequencies from temperament lattice + current tuning
      → Apply Tone Diamond adjustments (timbre matching, intonation)
      → Apply Primeness / Conicality / Richness filters
      → Feed through biquad resonant filter bank (one filter per active partial)
      → Apply ADSR envelope
      → Sum partials + shaped noise residual
  Mix all voices → master output → AAudio buffer
```

### 4.2 Partial Frequency Calculation

Each partial's frequency is derived from the active temperament's lattice. For a rank-2 temperament with period α cents and generator β cents:

**Harmonic partial n** (when Tone Diamond X = 0, fully harmonic):
```
freq(n) = f₀ × n
```

**Temperament-matched partial n** (when Tone Diamond X = 1.0, fully matched):
```
freq(n) = f₀ × 2^((m×α + k×β) / 1200)
```
where (m, k) is the position of partial n in the temperament lattice — i.e., the temperament's mapping of the prime factorization of n to periods and generators.

**Blended partial** (Tone Diamond X between 0 and 1):
```
freq(n) = f₀ × 2^(X × log₂(matched/harmonic) + log₂(harmonic))
```
This interpolates smoothly between harmonic and matched spectra in log-frequency space.

**Intonation adjustment** (Tone Diamond Y):
```
freq_final(n) = freq(n) × 2^(Y × drift(n) / 1200)
```
where drift(n) is the cent offset toward 5-limit JI for partial n (positive = major-favoring, negative = minor-favoring).

### 4.3 Modal Filter Bank

The synthesis engine runs a bank of parallel **biquad resonant filters** (second-order IIR), each modeling one resonant mode. The 2032 DT synth demonstrated that 9 filters ("Synth O' Nine Filters") were sufficient for convincing timbres. The jammer targets 4, 8, or 16 partials per voice — well within the capability of even old Android hardware.

**Filter parameters per partial:**
- **Center frequency:** computed from temperament lattice (see 4.2)
- **Q (resonance):** extracted during analysis; typically 50–500 for pitched instruments
- **Amplitude:** from .melosound file, modified by Primeness, Conicality, Richness, and ADSR envelope
- **Bandwidth:** inversely proportional to Q; determines decay rate of each mode

**Biquad implementation:**
```
y[n] = b₀·x[n] + b₁·x[n-1] + b₂·x[n-2] - a₁·y[n-1] - a₂·y[n-2]
```
Coefficients recalculated at control rate (every 128 samples = 2.67ms) when tuning or timbre parameters change. Coefficient changes are linearly interpolated over the buffer to prevent clicks.

**NEON SIMD optimization:**
- Process 4 filters simultaneously using ARM NEON `float32x4_t` vectors.
- Interleave state variables (y[n-1], y[n-2]) for cache-line alignment.
- Target: 16 filters × 128 samples in < 0.3 ms on Cortex-A53 (the recommended tier). On the Cortex-A7 floor, hold real-time by degrading gracefully (fewer partials per note, lower polyphony) — see `Target_Hardware.md`.

### 4.3.1 Lattice-Point Pooling Optimization

In Dynamic Tonality, every partial of every sounding note maps to a specific point on the temperament lattice. A crucial consequence: **when multiple notes are sounding, their partials converge on a shared set of lattice points.** For example, when C and G are both sounding in the syntonic temperament with matched timbre (Tone Diamond X = 1.0), the 3rd partial of C maps to the same lattice point as the 2nd partial of G — because both resolve to the note at (0 periods, 1 generator) relative to their respective fundamentals, and these coincide at the same absolute pitch.

This means the naive approach of running `voices × partials_per_voice` independent filters is wasteful. Many of those filters are resonating at the same frequency. The **lattice-point pooling** architecture exploits this:

1. **Collect all active partials** across all sounding voices into a single list of (lattice_point, amplitude, Q) tuples.
2. **Merge partials at the same lattice point** by summing their amplitude contributions (weighted by each voice's ADSR envelope, Primeness, Conicality, and Richness settings).
3. **Run one biquad filter per unique active lattice point**, not per voice×partial.
4. **Sum the filter outputs** into the master mix.

**How much does this save?** Consider a C major triad (3 notes, 8 partials each = 24 filters naively). With matched timbre in syntonic temperament, many upper partials of the root align with lower partials of the fifth and third. The number of *unique* lattice points might be 14–18 instead of 24 — a ~30% reduction for a triad. For denser chords (seventh chords, clusters, sustained pedal tones), the overlap is even greater, because the harmonic series of each note fans out across the lattice and increasingly intersects with other notes' partials. A 6-note chord with 8 partials each (48 naively) might need only 25–30 unique lattice points.

**With partially matched timbre** (Tone Diamond X between 0 and 1), the partials don't land exactly on lattice points but near them. The pooling can still operate by snapping near-coincident partials to the same filter (within a configurable cent tolerance, e.g. ±5¢) and summing their amplitudes. At X = 0 (fully harmonic), the harmonic series still produces many coincidences (e.g., the 3rd harmonic of C and the 2nd harmonic of G are both near the pitch "G one octave up"), so pooling still provides significant savings.

**Architectural consequence:** The engine does not maintain a fixed number of "voice slots" each with its own filter bank. Instead, it maintains a **pool of active lattice-point filters** and a **voice table** that tracks which lattice points each sounding note contributes to. Note-on adds entries to the voice table and activates (or increases the amplitude of) the corresponding lattice-point filters. Note-off decreases amplitudes and, after the release phase completes, deactivates lattice-point filters that no longer have any contributing voice.

This architecture makes polyphony almost free in the common case: playing a 10th note costs only the additional lattice points that aren't already active from the first 9 notes — which, for notes within the same key, is very few.

### 4.4 Noise Residual

The noise residual captures the non-harmonic component of the source sound (bow noise, breath noise, hammer impact, etc.). It is stored as a spectral envelope and resynthesized by filtering white noise through that envelope, then amplitude-modulating it with the voice's ADSR.

### 4.5 Timbral Controls

Three controls orthogonal to tuning, inherited from the X System:

**Primeness (P: 0.0–1.0):**
- At P = 0: all partials at their natural amplitudes.
- At P = 1.0: partials whose number is prime (2, 3, 5, 7, 11, 13…) are boosted; composite-numbered partials (4, 6, 8, 9, 10, 12…) are attenuated.
- Implementation: multiply each partial's amplitude by a primeness weighting factor.

**Conicality (C: 0.0–2.0):**
- Controls the rate at which partial amplitudes decay with partial number.
- At C = 0: flat spectrum (all partials equal amplitude).
- At C = 2.0: steep rolloff (only first few partials audible).
- Implementation: `amplitude(n) = base_amplitude(n) × n^(−C)`.

**Richness (R: 0.0–1.0):**
- Controls how many partials per voice contribute to the lattice-point pool.
- At R = 0: fundamental only.
- At R = 1.0: all partials in the MeloPresto Sound active (up to max_partials).
- Number of active partials per voice = `ceil(R × max_partials)`.
- Reducing Richness reduces the number of lattice points each voice contributes, directly lowering CPU load.

### 4.6 Polyphony

With lattice-point pooling (§4.3.1), the CPU cost depends on the number of **unique active lattice points**, not directly on `voices × partials`. The table below shows approximate lattice-point counts for typical playing scenarios:

| Scenario | Voices | Partials/Voice | Naive Filters | Pooled Filters (est.) | Est. CPU (A53) |
|---|---|---|---|---|---|
| Single note, simple | 1 | 8 | 8 | 8 | ~5% |
| Single note, rich | 1 | 16 | 16 | 16 | ~8% |
| Triad, standard | 3 | 8 | 24 | ~16 | ~10% |
| Seventh chord | 4 | 8 | 32 | ~20 | ~12% |
| Two-hand voicing | 8 | 8 | 64 | ~30 | ~18% |
| Dense cluster | 12 | 8 | 96 | ~40 | ~25% |

The preset JSON stores `"polyphony"` as a maximum voice count and `"num_partials"` in the MeloPresto Sound as the partial count (4, 8, or 16). The app's Settings screen also offers a global **Performance Mode** selector that caps the maximum lattice-point count on lower-end devices.

**Note:** These estimates assume matched timbre (Tone Diamond X = 1.0), which maximizes pooling. With harmonic timbre (X = 0), the harmonic series still produces significant overlap (e.g., 3rd harmonic of C ≈ 2nd harmonic of G), so pooling savings of 20–40% are typical even without spectral alignment.

**Voice management:**
- New note triggers → add its partials to the lattice-point pool; create a voice-table entry tracking which lattice points this note contributes to.
- Note-off → begin ADSR release; when release completes, remove contributions from lattice-point pool. Lattice-point filters with no remaining contributors are deactivated.
- If the active lattice-point count exceeds the device's budget, the engine takes a voice that is already releasing, or otherwise steals the oldest held voice (longest since note-on), with a 5ms release ramp. The instrument sends an explicit note-end for a held voice it steals, before the new note starts, so anything listening receives a matched note end.
- Each voice has independent ADSR state; the ADSR envelope modulates the amplitude of that voice's contributions to the shared lattice-point filters.

### 4.7 Envelope Generator (ADSR)

Per-voice, applied to the sum of all partials:

| Parameter | Range | Default |
|---|---|---|
| Attack | 1–5000 ms | 10 ms |
| Decay | 1–5000 ms | 200 ms |
| Sustain | 0.0–1.0 | 0.8 |
| Release | 1–5000 ms | 300 ms |

Button presses carry no velocity or aftertouch (§5.5). A note's onset amplitude is the current global dynamic level at note-on (the bellows model, §7.3); the dynamics macro then scales amplitude, spectral brightness, and attack hardness together in real time across all sounding voices.

---

## 5. Isomorphic Button-Field

### 5.1 Wicki-Hayden Layout with WHOBAWI Button Shape

The default button-field layout is the **Wicki-Hayden** layout — the APS (Adjacent Predominant Steps) arrangement for the 5L+2s diatonic MOS of the syntonic temperament. It is the mathematically optimal layout for the syntonic temperament's 5-limit valid tuning range.

**Geometry:**
- Buttons arranged in a hexagonal grid (alternate rows offset by half a column spacing).
- **Horizontal motion** (left → right along a row) = movement by the large step (L) of the MOS scale (M2 in the diatonic case).
- **Diagonal motion** (end of row → start of next, like a typewriter carriage return) = movement by the small step (s) (m2 in the diatonic case).
- **Vertical motion** (straight up) = movement by one octave (period).

**Interval-shape invariance and note invariance:** See [Nomenclature](../Nomenclature.md#interval-shape-invariance-and-note-invariance). A major triad keeps its triangular shape when moved to another root, and a passage uses the same note-buttons when the Reference Pitch or syntonic tuning changes.

### 5.2 WHOBAWI Eye-Shaped Button (Patent WO2006050575A1, Figure 27)

The buttons are **not** circles, ovals, or hexagons. They use the **WHOBAWI (Wicki-Hayden-Optimized Button-Arrangement, With Inversions)** eye-shaped button defined in the Dense Button-Field patent.

**Construction (Figure 27):** Starting from a base circle of diameter 58% of finger width (FW), four straight tangent lines are drawn perpendicular (90°) to the two axes of adjacency — the line of M5s (5'–5") and the line of m4s (4'–4"). These four tangent lines extend the circle's profile into the gaps that face the m4 and M5 neighbors. The tangent lines are joined to the base circle by smooth fillets with a radius equal to 1/3 of the base circle radius, producing a shape that can be described as a rotated "eye."

**MeloPresto's canonical outline:** MeloPresto's buttons use one fixed outline of this family. It is recorded in `Assets/JiMS Button - Canonical.svg` in the MeloPresto workspace and generated by the Kernel (`melo_wicki::whobawi_contour`). The outline is the base circle (diameter 58% FW) plus one tip circle above it and one below it, each of radius 8.682% FW with its centre 26.046% FW from the button's centre, joined to the base circle along their common tangents. Its flats lie within 1° of the perpendicular that Figure 27 describes, and its tips reach 34.7% FW from the button's centre.

**Dimensions (all expressed as percentages of finger width FW):**

| Parameter | WHOBAWI Value |
|---|---|
| Base circle diameter | 58% FW |
| Gap ratio | 21% FW |
| Tip circle radius | 8.682% FW |
| Tip circle centre, measured from the button centre | 26.046% FW |
| Minimum overlap for a button to sound | 20% FW |
| Row spacing (RS) | 62.4% FW |
| Column spacing (CS) | 96.8% FW |
| RS / CS ratio | 0.645 |
| Button density | 1.65 buttons per FW² |
| Distal extension along m4/M5 axes | ~12% FW per side |

The gap is computed, not chosen. Nearest-neighbour button centres stand at the distance at which a fingertip-wide disk centred on one button exactly touches its neighbour's outline (79.011% FW for the canonical outline), which leaves 21% FW between the two base circles. The Kernel derives the row and column spacing from that distance and the RS / CS ratio (`melo_wicki::whobawi_spacing`).

**Why small buttons with empty space between them — the density argument.** If a note-layout uses space-filling buttons (hexagons, squares, or any tiling that fills the surface), then each button must be at least as large as a fingertip, or the performer cannot help pressing more than one button by accident. This sets a *minimum button size* equal to the finger width (FW), which in turn sets a *minimum center-to-center spacing*, which limits how many buttons can fit on a small screen.

The WHOBAWI arrangement breaks this constraint. Its buttons are deliberately much smaller than a fingertip (58% of FW), with empty space between them. The key insight, formalized in the patent, is that **adjacent buttons share the empty space between them**. When a fingertip presses Button A, it fills the empty space around A — including the gap toward adjacent Button B — but Button B is not triggered because the fingertip does not reach B's touch zone. When the same fingertip lifts and presses Button B instead, it again fills the shared empty gap, but this time A is not triggered. Both button-presses use the same empty space, and in neither case is the neighbor accidentally activated. If that empty space had been filled by an extension of Button A (as in a space-filling tiling), then Button B's center would have had to be further away to avoid accidental activation — and the layout would fit fewer buttons on the screen.

The result: WHOBAWI button centers can be packed much closer together than space-filling buttons would allow — RS = 62.4% FW, CS = 96.8% FW — fitting more note-controlling buttons into the limited area of a smartphone touchscreen, and within the span of a single hand's fingers, without accidental multi-button presses. This is what makes even a small Android phone sufficient for a surprisingly comprehensive note range (see §5.4).

The patent's specific contribution was formalizing the optimal button shape and dimensional ratios for this arrangement, and extending it with the m4-axis optimization (WHOBAWI) to support chord inversions as easily as root-position chords.

**Why this shape matters — single-button precision AND multi-button chording:**

The eye shape is carefully optimized so that the touch-sensing zone of each button has the following properties:

1. **Single-button accuracy.** A fingertip centered on one button does not overlap the touch zones of the minor-third (m3) neighbors — the most common source of accidental presses. The m3 gap is widened to equal FW, eliminating the m3 interference problem that plagues circular-button arrangements.

2. **M5 with one finger.** A single fingertip placed between two adjacent buttons along the M5 axis (the M5 pair) can trigger both simultaneously, because the flat edges of the eye shape face the M5 gap. This is musically critical — the M5 interval appears in virtually every diatonic chord.

3. **m4 with one finger.** Similarly, a single fingertip can bridge two buttons along the m4 axis (the m4 pair), because the eye shape's distal extensions also face the m4 gap. This is essential for playing chord inversions, where m4 intervals are as common as M5s.

4. **Sus2 and sus4 triads with one finger.** Because both m4 and M5 pairs can each be triggered by a single fingertip, the suspended fourth triad (root + m4 + M5) and suspended second triad (root + M2 + M5) can each be played with a single fingertip bridging the appropriate pair, plus one additional finger — making these common triads easy to play.

5. **Major and minor seventh chords with two fingers.** The WHOBAWI arrangement allows CM7, Dm7, G7, and Bm7♭5 chords to be played with just two fingertips each, and dominant/half-diminished seventh chords with three.

**Touch-zone implementation on a touchscreen:** The touch-sensing area for each button is defined by the WHOBAWI eye shape — not by a simple circle or rectangle. The touchscreen reports one point for each touch, and the Kernel (`melo_api::whobawi_touch_hits_json`) models the fingertip as a disk one FW across, centred on that point. A button sounds when that disk overlaps the button's eye-shaped outline by at least 20% FW (the minimum overlap). A touch that is off a button's centre by less than 20% FW toward a nearest neighbour therefore still sounds that button alone. No player centres every touch exactly, and with no minimum only a perfectly centred touch would sound one note. A touch between buttons sounds every button that the fingertip reaches at least 20% FW into, enabling the multi-button chording described above. The user may optionally disable multi-button chording (forcing one-button-per-touch) in Settings.

**Finger-width calibration:** The app shows a box containing two fingerprints side by side, slightly overlapping, with the caption "Hold one hand's index and middle fingers together, side-by-side, and press this box with both fingers together". With the sides of the two fingers touching, the two touch points are one fingertip width apart wherever in the box they land, so the distance between them is taken as FW (the app does this arithmetic itself and hands the Kernel only the resulting width); the fingerprints show the gesture and are not targets. One press varies with how the fingers are squeezed together, so the box counts three presses down, showing the number still to make, and FW is their average; a press that is not a usable width does not count. All button dimensions (base circle, spacing, gap, eye-shape extensions) are computed from FW using the WHOBAWI ratios above. A touchscreen reports the position of each touch reliably but not the size of a fingertip's contact, which is why the measurement uses two touches and not one. The screen scale is the one the phone reports; there is no ruler step and no slider. The user can re-measure at any time. Default FW = 18mm (average adult), used until a player has measured, and FW is limited to 8mm through 30mm.

### 5.3 Visual Design

- **Diatonic notes:** Light-colored eye-shaped buttons (white or light gray).
- **Chromatic notes:** Dark-colored eye-shaped buttons (dark gray or charcoal).
- **Active note:** Bright highlight (cyan or green) with a radial gradient; brightness tracks the current global dynamic level (§7.3), not a per-note velocity.
- **Note labels:** Display labels from the selected SDK note-label pack shown inside buttons. The default pack uses MeloPresto canonical solfa names; optional packs can show relative Western letters, sargam, or other reviewed displays. The label text is sized from the button, not fixed: every line is the largest size at which two lines (a note name and, during a key change, a pitch-name under it, §8.6) fit the button's height and the widest line fits its width, so the text uses the room the button has at every fingertip width. A note name is the same size whether or not a pitch-name is under it.
- **Octave markers:** Subtle line or color-band change at octave boundaries.
- **Button outline:** The eye-shape boundary is rendered as a thin stroke so that the m4/M5 flat edges and the m3 gaps are visually apparent to the player.

### 5.4 Screen Layout

The WHOBAWI arrangement's tight packing is one of the things that makes even a small Android phone screen sufficient for a surprisingly comprehensive note range. With RS = 62.4% FW and CS = 96.8% FW, the center-to-center spacing between buttons is far denser than any piano-style layout could achieve — each row of buttons occupies barely more than half a finger-width of vertical space, and columns are packed to within one finger-width horizontally. The eye-shaped buttons are small enough to leave the chording gaps described in §5.2, yet the *number of distinct note-controlling buttons per unit of screen area* is higher than it would be with space-filling hexagons at a spacing comfortable for single-button play.

**Concrete note ranges on typical screens:**

| Screen Size | Orientation | Approx. Rows × Columns | Note Range | Octaves |
|---|---|---|---|---|
| 4.7" (small phone) | Portrait | 4 × 6 | ~24 notes | ~2 |
| 5.5" (typical) | Portrait | 5 × 7 | ~35 notes | ~2.5 |
| 5.5" (typical) | Landscape | 4 × 10 | ~40 notes | ~3.5 |
| 6.5" (large phone) | Landscape | 5 × 12 | ~60 notes | ~4.5 |

**Buttons at the screen edge:** a button belongs on the screen when its centre is on the screen, which puts at least half of its width and half of its height in view. Such a button is drawn cut off by the edge and sounds by its whole outline, so a fingertip that lands on its visible part plays it. The Kernel applies this rule (`melo_api::whobawi_pane_layout_json`).

**Virtual screen:** the rectangle given to the Kernel (`melo_api::whobawi_pane_layout_json`) is a virtual screen, which may be larger or smaller than a real one. The Kernel returns every button whose centre lies in the rectangle, with the anchor note at the rectangle’s centre. Code that needs buttons beyond a real screen, such as an animatic or a scrolling view, asks for a larger rectangle with the same centre; every button the two rectangles share is in the same place, offset by half the difference in size. An instrument keeps a real-size rectangle for touch.

These note counts assume FW = 18mm (average adult finger). A player with smaller fingers (FW = 15mm, e.g. a child or small-handed adult) gets proportionally more buttons on the same screen, because all WHOBAWI dimensions scale with FW.

A pinch-zoom gesture allows the user to trade octave range for button size (all WHOBAWI proportions scale uniformly with the zoom level). Two-finger drag scrolls the button-field range up or down in pitch.

### 5.5 Touch Input

**Note triggering:**
- Touch-down on a button → note-on.
- Touch-up → note-off with release ramp (ADSR release phase).
- Finger held on button → sustain (ADSR sustain phase).

**No per-touch expression — buttons are note-on / note-off only.** In Play mode, button presses are not interrogated for key velocity, polyphonic aftertouch, or any other per-touch variable. This is deliberate: a capacitive touchscreen cannot measure true strike force or per-finger pressure, and the contact-area proxies for them are device-variable and unreliable on the low-end target hardware. All continuous expression is instead carried globally by motion (§7.3) — the way a bellows drives every sounding reed at once — and a note's onset amplitude is the current global dynamic level at note-on.

**Note on terminology:** The MeloPresto Jammer uses "buttons" (not "keys") for its touch-sensing note-input areas, to avoid confusion with the piano-keyboard sense of "key."

**Multi-button chording:**
- A single touch whose fingertip disk overlaps several WHOBAWI buttons by at least the minimum overlap (20% FW, §5.2) triggers each of those buttons as a separate voice. This is how m4 pairs, M5 pairs, sus2, and sus4 triads are played with a single fingertip (see §5.2).
- All voices triggered by a single multi-button touch share the one global motion-driven expression state, like every other sounding voice.
- The user may disable multi-button chording in Settings, forcing strictly one note per touch contact.

**Multitouch:**
- Up to 10 simultaneous touch points tracked by Android.
- Each touch point = one voice (or multiple voices if multi-button chording is active and the fingertip spans multiple buttons). If polyphony limit is exceeded, the oldest voice is stolen and its note-end is sent (§4.6).
- Stable finger-ID tracking across frames for consistent voice allocation.

**Glissando / portamento:**
- Sliding a finger from one button to another triggers a pitch transition.
- Speed of transition configurable: instant (chromatic glissando) or smooth (portamento with configurable glide time).

**Gestures:**
- Pinch-zoom: resize button-field (trade button size for octave range).
- Two-finger drag: scroll button-field range up/down in pitch.
- Long-press on button: show tooltip with note name, frequency, cents from root.

### 5.6 Layout Computation for Other MOS Scales

When the user selects a different temperament or MOS scale, the button-field layout recomputes automatically using the APS algorithm:

1. Generate the MOS scale by stacking generators modulo the period.
2. Identify the two step sizes (L and s) from the resulting interval sequence.
3. Arrange L steps along rows (horizontal), s steps along the diagonal carriage-return path.
4. Compute pixel coordinates for each button from the temperament lattice position.
5. Assign diatonic/chromatic coloring based on the MOS pattern.

The app ships with the syntonic APS layout as the default. Presets choose a temperament and a tuning (generator) within that temperament's VTR; the other 2032 temperaments (hanson, magic, mavila, srutal, dbl-meantone) are factory temperaments too, each with its own APS layout.

### 5.7 Mirror Mode

Because the human hands are mirror images of each other, the button-field can be **mirrored** horizontally. A jammist playing with the right hand uses the standard (un-mirrored) layout; a jammist playing with the left hand can switch to the mirrored layout so that the same finger patterns produce the same intervals.

**Use cases:**

- **Left-handed players** who want the layout optimized for their dominant hand.
- **Two-phone ensemble play.** Two jammers side by side — one standard (right hand), one mirrored (left hand) — give a single player a two-handed button-field, analogous to the two-manual Thummer concept. Both phones sync tuning via the ensemble network (see §11.2).

**Implementation:** Mirror mode reflects the button-field about the vertical center axis. In the Wicki-Hayden layout, this means the large step (L) runs right-to-left instead of left-to-right, and the diagonal carriage-return reverses direction. All interval relationships are preserved — only the spatial orientation flips. The WHOBAWI eye-shape is symmetric about both axes, so the button shape itself does not change under mirroring.

**Toggle:** Mirror mode is accessible via Settings and also via a Shift-mode button (§8.6). A small "⇆" icon in the corner of the button-field indicates when mirroring is active.

---

## 6. Dynamic Tonality Parameters

The parameters described in this section are **not displayed on the performance screen**. In performance mode, the screen shows nothing but the note-controlling button-field (see §9.1). These DT parameters live on a separate **Settings page**, accessible via Shift + lower-left button (see §8.6). They are set on the Settings page and via Shift-mode button triggers; they are **not** motion-controlled — motion carries expression only (see §7).

### 6.1 Generator (Tuning)

The primary DT control. Sets the generator size in cents, morphing the tuning in real time.

**Syntonic temperament (default):**
- Range: 686–720 cents.
- Tick marks at notable tunings: 7-edo (685.7¢), 19-edo (694.7¢), ¼-comma meantone (696.6¢), 12-edo (700.0¢), Pythagorean (702.0¢), 5-edo (720.0¢).
- Resolution: 0.1 cent.

When the generator changes:
- All sounding notes retune simultaneously (polyphonic tuning bend).
- All partial frequencies update via the temperament lattice.
- The button-field layout adjusts to maintain the APS property.

**In performance:** the generator (and all other parameters in this section) is changed by pre-defining temperament-tuning pairs mapped to Shift-mode buttons — tuning is a deliberate set-point, not a performed motion gesture. A jammist can, for example, assign "¼-comma meantone" to one Shift button and "12-edo" to another, switching between them with a single button press during performance.

### 6.2 Period

Controls the period in cents (usually set once per session).

- Default: 1200 cents (octave).
- Range: 600–2400 cents.
- Custom research temperaments may use non-octave or half-octave periods, but these are outside the in-scope MeloPresto factory defaults.

### 6.3 Tone Diamond

A 2D parameter space governing the relationship between tuning and timbre.

**Horizontal axis (X): Timbre Matching**
- X = 0: Partials follow the harmonic series regardless of tuning.
- X = 1.0: Partials fully matched to current tuning via temperament lattice.
- Between: smooth interpolation in log-frequency space.

**Vertical axis (Y): Intonation**
- Y = −1.0: Intonation nudged toward 5-limit just intervals favoring minor triads.
- Y = 0: Tempered intonation (no JI adjustment).
- Y = +1.0: Intonation nudged toward 5-limit just intervals favoring major triads.

**On the Settings page:** rendered as a square pad (~150×150dp) with a draggable indicator dot. The Tone Diamond is a deliberate set-point — configured here or recalled via a Shift-mode preset — and is **not** motion-controlled.

### 6.4 Temperament & Tuning Selector

Selects the active temperament and the tuning (generator) within it. Changing it:
- Sets the temperament's partial map and updates the generator within that temperament's VTR.
- Recomputes the button-field layout (APS for the new MOS structure).
- Resets the Tone Diamond to center.
- Preserves the current MeloPresto Sound and envelope.

**Factory temperaments** — the full 2032 / Dynamic Tonality set; each preset renders with its own:

| Name | Period | Generator VTR | Comma Tempered | Note |
|---|---|---|---|---|
| Syntonic | 1200¢ | 686–720¢ | 81/80 | 5th partial on major third; widest VTR — the default |
| Hanson, Magic, Mavila, Srutal, Dbl-meantone | 1200¢ | per temperament | per temperament | the other rank-2 temperaments 2032 ships; generator/VTR/comma values live in `MeloSound/library/temperaments/` |

Schismatic is the priority re-add (for Arabic music). Each preset renders with its own temperament + generator (the 2032 way).

Temperament-tuning pairs (a temperament + a specific generator value) can be saved as named entries and mapped to Shift-mode buttons for instant switching during performance.

### 6.5 Prime Limit Selector

Selects: **5** (default), **7**, **11**, **13**.

Effect: any partial whose number has a prime factor exceeding the selected limit is muted. At 5-limit, active partials include: 1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 16. At 7-limit, partials 7, 14 are additionally active.

### 6.6 Primeness, Conicality, Richness

Three timbral parameters orthogonal to tuning (see §4.5 for definitions):

| Control | Range | Default | Effect |
|---|---|---|---|
| Primeness | 0.0–1.0 | 0.0 | Boost prime-numbered partials, attenuate composites |
| Conicality | 0.0–2.0 | 1.0 | Rate of amplitude rolloff with partial number |
| Richness | 0.0–1.0 | 0.8 | Number of active partials per voice |

On the Settings page, these are sliders. They are set in the preset (or recalled via a Shift-mode preset) and left static during performance; they are not motion-controlled.

---

## 7. Motion Sensor Integration

The canonical motion interpretation is specified in `../Libraries/melo/MotionSensing.md` §5.2; this section is the MeloPresto Jammer product view of it. Motion carries **all** continuous expression (the button-field is note-on / note-off only, §5.5) and it is **global** — one motion state shapes every sounding voice at once, like a bellows. Motion never sets tuning, temperament, or timbre-structure parameters; those are deliberate Settings / Shift-mode set-points.

### 7.1 Available Axes

Motion is read as **absolute orientation relative to gravity** — a held position that stays where it is when the phone stops moving — not as movement-speed. In the canonical two-hand playing posture (left hand grips, right thumb anchors against the left hand, right fingers play — see `Libraries/melo/MotionSensing.md` §5.2), the phone and the playing fingers form one rigid assembly, so the device is re-oriented by whole-body motion while the finger-to-button geometry is preserved. Only rotation yields a stable held control; absolute translation cannot be recovered from inertial sensors (double-integration drift). Two rotational axes are gravity-referenced, and a third, yaw, is usable only for effect intensity:

| Axis | Gesture | Status |
|---|---|---|
| **Pitch** | Whole-body bow, forward / back | Usable, gravity-referenced; upward from rest only |
| **Roll** | Whole-body lean, left / right | Usable, gravity-referenced (weaker, limited range) |
| **Yaw** | Whole-body turn about the vertical axis | Usable for effect intensity only — not gravity-referenced (needs the magnetometer or drift-prone gyroscope integration); see §7.3 |

### 7.2 Data Processing

- **Source:** absolute pitch and roll angles derived from the accelerometer's gravity vector, optionally fused with the gyroscope for smoothing. Sample rate 100–200 Hz.
- **Smoothing:** low-pass filter to remove hand tremor; the position paradigm tolerates modest latency because values are held, not integrated.
- **Neutral and range:** a per-jammist neutral and comfortable range are captured (see Capture, §8.6); dead zones center on the captured neutral. Cross-axis range coupling is expected — the available roll range shrinks while the phone is bowed forward in pitch — and calibration must accommodate it.
- **Play-mode only:** motion is inert while Shift is held for command entry, so tilt cannot alter expression underneath a command.

### 7.3 Axis-to-Parameter Mapping

The mapping is **fixed**, not a free routing matrix: each axis carries one stable musical meaning, so expression stays legible across presets and jammists.

| Axis | Parameter | Behavior |
|---|---|---|
| **Pitch** (bow, nose-up from rest) | **Arousal** (the dynamics macro) | One value moves amplitude, spectral brightness, and attack hardness together — a coordinated timbral macro, not a bare volume fader. It adjusts per-mode gains, decay, and attack only, never partial frequencies, staying inside the Hz-only Dynamic Tonality seam. With no key velocity, a note's onset loudness is the current Arousal at note-on (the bellows model). Downward pitch has no effect. |
| **Roll** (lean, left / right) | **Blue Axis** | The one bipolar control: leftward and rightward roll form one value in [−1, +1] that bends only the three blue notes (Me, Te, Fi) along their authored trajectories; the centre is plain 12-edo (the tuning that divides the octave into 12 equal steps). |
| **Yaw** (turn), rightward | **Vibrato intensity** | One value drives vibrato depth and rate together — deeper and faster as intensity rises. Depth spans 0 (no vibrato at rest) → max; rate spans a musical floor → ceiling (≈4.5–7 Hz), never 0. Independent wide-slow / narrow-fast vibrato is deliberately forfeited. |
| **Yaw** (turn), leftward | **Tremolo intensity** | Dead-zoned and resting-point-captured like the other axes. Yaw's drift and magnetometer caveats are acceptable because effect intensity is not pitch-critical: a wandering neutral means slightly more or less shimmer, never detuning. Without a usable magnetometer, yaw degrades to neutral intensity. |

Every axis reaches its full value at **60 degrees** of tilt from the captured rest pose, to each side (for pitch, upward only); the dead zone is 2 degrees. Global pitch bend has no phone motion axis; it remains the job of the future BluStick vertical axis on dedicated hardware.

### 7.4 User Customization

Because the mapping is fixed and small, customization is limited to what preserves its integrity:

- **Depth / range** per axis (how far a bow or lean travels for full-scale effect; the default is 60 degrees per side) and **dead zone** around neutral.
- **Response curve** per axis (linear, exponential, S-curve).
- **Per-axis enable** — e.g. turn vibrato off, or enable the reserved pitch-bend axis where hardware supports it.
- **Global smoothing** slider.
- **Capture / restore resting point** (§8.6) and **drift reset** (re-baseline the neutral).

The *target* parameter of each axis is not user-reassignable: pitch is always Arousal, roll is always the Blue Axis, yaw is always vibrato (rightward) and tremolo (leftward).

### 7.5 Design Principle

Following the Thumtronics patent (WO2006050577A1): motion controls expression, not pitch selection. The hand controls angular position far more coarsely than the ear discriminates pitch, so motion-to-pitch produces unsatisfying results — which is exactly why no pitch-critical control rides the least-reliable axis, yaw (§7.3): the only motion that bends pitch is the Blue Axis on drift-free roll, limited to the three blue notes and returning exactly to centre. Motion-to-dynamics and motion-to-vibrato, by contrast, are expressive precisely because the ear tolerates continuous variation there.

---

## 8. MeloPresto Sounds and Presets

### 8.1 MeloPresto Sound vs. Preset

A **MeloPresto Sound** and a **preset** are different things:

- A **MeloPresto Sound** (`.melosound`) is the sound of a specific physical instrument — its partials, their ratios, amplitudes, decay rates, Q values, and noise profile. A MeloPresto Sound is instrument-specific and tuning-independent. "Mbira," "Violin," "Kora" are MeloPresto Sounds.

- A **preset** (`.melopreset`) is a complete snapshot of the jammer's state: which MeloPresto Sound is loaded, plus the tuning (temperament, generator, period), timbre settings (Tone Diamond position, Primeness, Conicality, Richness), envelope, polyphony, motion-sensor mapping, and effects. "Mbira in Meantone," "Violin in Pythagorean with motion vibrato" are presets.

If you download a MeloPresto Sound, select a temperament and tuning, adjust the Tone Diamond, map some motion axes, and save the result — that saved result is a **preset**. The MeloPresto Sound inside it is unchanged; the preset just records which MeloPresto Sound to use and how to configure everything around it.

### 8.2 Preset Format

A preset is a JSON file (`.melopreset`) containing the complete state of the instrument:

```json
{
  "format_version": 1,
  "metadata": {
    "name": "Mbira in Meantone",
    "author": "Jim Plamondon",
    "created": "2026-02-25T10:00:00Z",
    "tags": ["mbira", "meantone", "African"]
  },
  "tuning": {
    "temperament": "syntonic",
    "period_cents": 1200.0,
    "generator_cents": 696.6,
    "prime_limit": 7
  },
  "timbre": {
    "melosound": "factory/mbira_kalimba.melosound",
    "num_partials": 8,
    "primeness": 0.3,
    "conicality": 0.8,
    "richness": 0.9,
    "tone_diamond_x": 0.85,
    "tone_diamond_y": 0.0
  },
  "envelope": {
    "attack_ms": 5,
    "decay_ms": 150,
    "sustain": 0.6,
    "release_ms": 400
  },
  "polyphony": 8,
  "motion": {
    "enabled": true,
    "smoothing_ms": 80,
    "axes": [
      { "axis": "pitch", "target": "dynamics",   "enabled": true,  "dead_zone": 0.15, "curve": "linear" },
      { "axis": "roll",  "target": "vibrato",    "enabled": true,  "dead_zone": 0.15, "curve": "exponential" },
      { "axis": "yaw",   "target": "pitch_bend", "enabled": false, "dead_zone": 0.40, "curve": "linear" }
    ]
  },
  "effects": {
    "reverb": { "enabled": true, "room_size": 0.6, "wet": 0.25 },
    "chorus": { "enabled": false, "rate_hz": 1.5, "depth": 0.0 }
  }
}
```

### 8.3 MeloPresto Sounds

A **MeloPresto Sound** is the sound of a specific physical musical instrument — real or imagined — captured in a format that contains all the information the jammer needs to play it via Dynamic Tonality. A MeloPresto Sound is what you get when you sample a physical instrument, extract its partials and noise profile, and package the result into a `.melosound` file.

**Producing MeloPresto Sounds is NOT a feature of the jammer app.** MeloPresto Sound production is the responsibility of the **MeloPresto Sound app** — a separate app in the MeloPresto Suite (see §1.4) that performs offline analysis (FFT, partial tracking, noise extraction) on recordings of physical instruments. Sound designers use the MeloPresto Sound app to create `.melosound` files; jammists use the jammer app to play them.

**Using MeloPresto Sounds IS a core feature of the jammer app.** Every jammer must be able to:

1. **Browse and download** MeloPresto Sounds from an online library (see §11.3).
2. **Install** downloaded MeloPresto Sounds into local storage.
3. **Select** the current MeloPresto Sound from the installed collection.
4. **Swap** MeloPresto Sounds quickly during or between performances (via the Shift-mode button menu — see §8.6).
5. **Play** any installed MeloPresto Sound in any tuning, at any pitch, with full Dynamic Tonality support.

**File format (`.melosound`):**

```json
{
  "melosound_version": 1,
  "name": "Mbira / Kalimba",
  "author": "MeloPresto Sound Lab",
  "source_instrument": "Hugh Tracey kalimba, C4 sample",
  "license": "CC BY-SA 4.0",
  "partials": [
    { "ratio": 1.0,    "amplitude": 1.0,   "decay_rate": 2.5,  "q": 200 },
    { "ratio": 2.01,   "amplitude": 0.72,  "decay_rate": 3.8,  "q": 180 },
    { "ratio": 3.03,   "amplitude": 0.45,  "decay_rate": 5.2,  "q": 150 },
    ...
  ],
  "noise_profile": { "spectral_envelope": [0.12, 0.08, 0.05, ...], "level": 0.15 }
}
```

Partial ratios are stored relative to the fundamental, not as absolute frequencies. This allows the same MeloPresto Sound to be played at any pitch and in any tuning — the modal engine maps each partial to the appropriate position in the active temperament's lattice.

### 8.4 Factory MeloPresto Sounds and Presets

The app ships with ~20 factory MeloPresto Sounds spanning common acoustic timbres (piano, strings, brass, woodwind, plucked, mallet percussion) and a selection of presets that pair these MeloPresto Sounds with different syntonic tunings, Tone Diamond settings, and motion-expression settings:

- "Showcase" presets demonstrating DT effects (one with extreme spectral alignment; one with a clear Tone Diamond intonation contrast).
- A "Default" preset: the Pipes MeloPresto Sound, syntonic temperament, 12-edo generator, harmonic timbre, motion expression disabled. The MeloPresto Jammer app starts on this sound; the choice belongs to the app, not to the Kernel.

### 8.5 User Presets

- Saved to app-private storage (`/data/data/.../presets/`).
- Import/export as `.melopreset` files for sharing between jammers.
- Search by name or tags.
- Favorite/star for quick access.

### 8.6 Shift Mode (Volume Rocker)

The phone's physical **volume rocker** is reserved exclusively as the MeloPresto Jammer **Shift** control in Performance mode. Pressing and holding either volume button, or both volume buttons, enters Shift mode. The volume rocker must not be used directly for octave up/down, ordinary volume up/down, transport, tempo, a second Shift layer, or any other app command; it is only the held modifier that changes the meaning of on-screen button presses until Shift is released. The Android power button remains system-owned and is not a MeloPresto control.

While Shift is held, button presses are interpreted as non-note-sounding command input rather than note triggers. The model is the typewriter Shift key: the same physical button-field remains under the fingers, but its meaning changes only while Shift is held. The first note-button pressed selects the command: `Ti0` immediately silences all sounding notes and returns to the home screen; `Do0` starts the Reference Pitch transposition gesture, which commits when Shift is released. Releasing Shift commits other recognized commands, or cancels an incomplete or invalid interaction.

**Note-release timing:** already-sounding notes do not stop merely because Shift mode is entered. While Shift is held, new button-field touches are command input rather than ordinary note input. When Shift exits, the implementation must stop or reconcile sounding notes conservatively so no stale notes remain; an all-off on Shift exit is acceptable until a more precise equally safe reconciliation path is implemented. Entering and exiting Shift must clear or reconcile pre-Shift touch identities so shifted command touches cannot accidentally become ordinary note touches when Performance mode resumes.

**Shift-mode button functions:**

| Button Position | Shift-Mode Action |
|---|---|
| **Lower-left corner** | **Mode swap** — toggle between Performance mode and Settings mode (see §9.1) |
| Top row, left-to-right | Cycle through installed MeloPresto Sounds (previous / next) |
| `Ti0` as the first note-button pressed | Immediately silence all sounding notes and return to the home screen |
| `Do0`, then target button | **Reference Pitch transposition** — change the sound of `Re0` by the interval from `Do0` to the target (see below) |
| Other command-start buttons | Preset changes, MeloPresto Sound selection, synth-variable commands, motion-mapping commands, or other configured command families |
| Third row | Temperament-tuning pair triggers (user-definable, e.g. "meantone," "12-edo," "19-edo") |
| Bottom row | Optional performance utilities; the physical volume rocker itself remains Shift-only |
| Lower-right corner | **Capture resting point** (see below) |
| Upper-right corner | **Restore previous resting point** (see below) |
| Mirror toggle | Toggle mirror mode (§5.7) |

While Shift is held, the button-field displays labels indicating the Shift-mode function of each button where helpful, replacing or supplementing the normal note labels. Releasing the volume rocker exits Shift mode and returns to Performance mode after committing or canceling a command other than the immediate `Ti0` home command.

**Capture resting point:** During performance, the jammist bows and leans the phone to shape the motion-controlled expression (Arousal, the Blue Axis, vibrato and tremolo — see §7.3). At any point, the jammist can press Shift + the "Capture" button (lower-right corner) to capture the current values of all motion-controlled parameters as the new **resting point** — the baseline to which the motion-sensor system considers the phone to be "at rest." The jammist then returns the phone to a comfortable physical resting position and releases Shift. From this point on, the captured parameter values are the new center of the motion-sensor dead zones. This allows the jammist to explore the parameter space through motion, find a sweet spot, lock it in, and continue playing from that new baseline.

**Restore previous resting point:** Shift + the "Restore" button (upper-right corner) reverts to the resting point that was active before the most recent capture. This provides an undo for accidental or unsatisfying captures.

**Reference Pitch transposition gesture:** While holding Shift, tap `Do0`, then tap a target button `Xx`, then release Shift. This signals: "transpose the sound of `Re0` by the interval from `Do0` to `Xx`." On Shift release, MeloPresto computes the interval from `Do0` to `Xx` and changes the Reference Pitch (the pitch assigned to `Re0`, the lattice origin) by that interval. If `Xx` is a `Do` in another octave, the result is an octave change; if `Xx` is a different note, the result is the corresponding key/reference transposition. `Ti0` tapped after `Do0` is a target for this key change, not the home command. The result happens when Shift is released, not when `Do0` or `Xx` is tapped.

**Pitch-names during the gesture:** From the `Do0` tap until Shift is released, each note-button shows two lines: its note name, and under it the name of the pitch it sounds now (for example `Do₀` over `C4`, `Ti₀` over `B4`). The jammist chooses the new key by name: tapping the note-button that shows `G4` moves the pitch G4 to `Do0` when Shift is released. The names are those in force before the change; they do not change when a target is tapped, because the jammist may tap another target before releasing. No note, note name or note-button moves. The pitch-names do not show when Shift is first held, after a prepared state is tapped, or after an invalid sequence has cancelled the command.

A pitch-name is a conventional pitch name (a letter, at most a double sharp or double flat, and an octave number), spelled by the Kernel from the note's lattice position and the name of the Reference Pitch. The Kernel's sound-production component holds the Reference Pitch as a frequency, which has no spelling (in 12-edo F♯4 and G♭4 are one frequency), so the app carries the name beside it: the name starts as the Kernel's default for a new staff (`Re0` = D4) or as the name a prepared state states, and each accepted key change moves it by that change's lattice interval. A note-button whose pitch would need more than a double sharp or double flat shows its note name alone. The transitory Blue Axis bend is not part of a pitch-name. In Jammer Shujaa every state says which pitch its Reference Pitch is, as a pitch name and the key changes made since. The game reads it from the song for each state the song authors and sends it to the phone with that state's tuning. When the jammist changes key by hand, the phone reports the lattice interval the Reference Pitch moved by along with the tuning it now sounds; the game checks the interval against the reported frequency and moves that state's Reference Pitch by it, so the game, its recordings and a resumed performance all keep the Reference Pitch's name.

**Rationale:** The physical volume rocker is the only reliably available non-power hardware control on Android phones. Reserving the whole rocker as Shift gives the jammist one consistent hardware modifier without requiring an external accessory, while keeping all musical meaning on the MeloPresto button-field itself.

---

## 9. UI/UX Design Principles

### 9.1 Two-Mode Architecture

The jammer has exactly two modes:

**Performance mode** (the default and primary mode):
- The screen shows **nothing but the note-controlling button-field**. No sliders, no menus, no chrome, no labels — just buttons. Every pixel of screen space is devoted to the instrument.
- All DT parameters (generator, Tone Diamond, P/C/R) are set via Shift-mode buttons and the Settings page, not via motion and not via on-screen performance widgets. Motion carries expression only (dynamics, vibrato).
- Shift mode (hold either side of the volume rocker) overlays temporary button labels for non-note functions (see §8.6).

**Settings mode** (a separate page):
- Contains all the controls described in §6 (generator slider, period, Tone Diamond pad, temperament selector, prime limit, P/C/R sliders, motion-axis mapping, preset management, MeloPresto Sound library).
- Accessed via **Shift + lower-left button** (see §8.6). This is the mode-swap gesture.
- The same gesture (Shift + lower-left button) returns to Performance mode.
- Settings mode is where you configure the instrument; Performance mode is where you play it.

### 9.2 Core Principles

1. **Performance screen = buttons only.** No on-screen controls compete with the button-field for screen space. This is non-negotiable for a small phone screen.
2. **Direct manipulation.** Touch a button, hear a note. Bow the phone, hear it swell. Press Shift + a button, change the tuning. No abstract indirection.
3. **Immediate feedback.** Every parameter change produces audible feedback within one audio buffer cycle (<3ms).
4. **Dark theme.** Reduces eye strain in low-light performance settings. Light theme available in Settings mode.
5. **Accessibility.** Minimum 48dp touch targets in Settings mode. High-contrast mode. TalkBack screen-reader labels on all Settings controls. Scalable text (90%–180%).

### 9.3 First-Launch Experience

1. Welcome screen: "Your phone is now a jammer — a musical instrument."
2. Audio permission request (for microphone input, optional).
3. Finger-width calibration: "Hold one hand's index and middle fingers together, side-by-side, and press this box with both fingers together" (determines FW for WHOBAWI layout).
4. Motion-sensor calibration: "Hold your phone steady for 2 seconds" (sensor baseline).
5. Performance mode with default preset loaded and a subtle hint: "Hold Volume for Shift mode."
6. Link to tutorial (in-app or web) for deeper explanation.

---

## 10. Performance Requirements

### 10.1 Latency

| Metric | Target | Acceptable |
|---|---|---|
| Touch-to-sound (AAudio) | <10 ms | <15 ms |
| Touch-to-sound (OpenSL ES fallback) | <20 ms | <30 ms |
| Parameter change to audible effect | <5 ms | <10 ms |
| Motion sensor to audio parameter | <15 ms | <25 ms |

### 10.2 CPU Budget

| State | Target | Max Allowed |
|---|---|---|
| Idle (no notes) | <5% of one core | 10% |
| ~16 active lattice-point filters (triad, 8 partials/voice) | <10% | 20% |
| ~30 active lattice-point filters (two-hand voicing) | <18% | 30% |
| ~40 active lattice-point filters (dense cluster) | <25% | 40% |
| With effects (reverb + chorus) | +10% | +15% |

If active lattice-point count exceeds the device's performance budget, the engine automatically reduces partials per voice or steals the oldest voice (graceful degradation with user notification).

### 10.3 Memory

| Component | Allocation |
|---|---|
| App binary + factory presets | ~50 MB |
| Factory MeloPresto Sounds | ~30 MB |
| Runtime synthesis buffers | ~20 MB |
| UI + framework overhead | ~30 MB |
| **Total** | **~130 MB** |

### 10.4 Battery

- Active performance (continuous audio, screen on, sensors active): ~8–12% per hour.
- Idle (app open, no audio): <2% per hour.
- Background: app releases audio resources; negligible drain.

---

## 11. Future Extensions

### 11.1 MeloPresto Learn Integration

The jammer is the instrument; **MeloPresto Learn** is the lessons/courseware category in the MeloPresto Suite (see §1.4). The reference learning client presents that courseware and teaches jammists to play the instrument. The reference learning client runs on a **separate device** — because the jammer's button-field must occupy the entire screen, there is no room on the performance phone for a music staff or lesson UI. The jammist plays on one phone while a second phone (or tablet) running MeloPresto Learn displays the MeloPresto Staff notation, tonnetz, scores, and lesson instructions.

MeloPresto Learn courseware and its reference learning client have their own specification (see `MeloPresto_Learn_Spec.md`). The interface points between the two apps — all of which cross a network boundary — include:

- **Lesson launch:** The learning client sends a message telling the jammer to load a specific preset and enter lesson-ready mode.
- **Performance events:** The jammer streams note-on/note-off events, timing, and pitch data to the learning client for real-time scoring and progress tracking.
- **Tuning sync:** The learning client can command the jammer to change temperament, generator, or key as a lesson progresses.
- **Button highlighting:** The learning client can highlight specific buttons on the jammer's button-field to guide the student's fingers.
- **Shared file formats:** `.melosound`, `.melopreset`.
- **Transport:** UDP over local WiFi (primary) or Bluetooth RFCOMM (fallback). Discovery via mDNS.

The detailed design of MeloPresto Learn — its MeloPresto Staff renderer, tonnetz visualizer, lesson system, implicit-learning pedagogy, and curriculum — is specified in `MeloPresto_Learn_Spec.md`.

### 11.2 Ensemble / Network Play

Multiple jammers on a local WiFi network, synchronized in tuning:

- **Master/follower model:** one device sets the tuning; others follow via OSC (Open Sound Control) messages.
- **Shared tuning progression:** the master broadcasts a sequence of generator changes; all devices execute in sync.
- **Latency target:** <50ms round-trip on local WiFi.

### 11.3 Community Sound Library

A cloud-hosted repository of MeloPresto Sounds (`.melosound` files):

- Sound designers upload MeloPresto Sounds produced via the MeloPresto Sound app (see §1.4).
- jammists browse, preview, and download MeloPresto Sounds in-app.
- Creative Commons licensing metadata.
- Curated collections: "African Instruments," "Orchestral," "Electronic," "Found Sounds."

### 11.4 Advanced Tuning Systems

- **Rank-3+ temperaments:** add a second generator axis.
- **Just intonation mode:** bypass temperament; assign exact ratios to each note.
- **Scala file import:** load any .scl tuning file and compute the nearest APS layout.

### 11.5 Sampler Mode

Real-time sampling:
- Tap a button → record 2 seconds from the microphone → auto-analyze partials → immediately playable as a MeloPresto Sound.
- Enables "sample anything, play it in any tuning" workflow.
- Note: this would be a simplified on-device capability — a lightweight complement to the full MeloPresto Sound app (see §1.4), not a replacement for it.

### 11.6 Audio Recording & Export

- Record the audio output as WAV/FLAC.
- Multitrack overdub recording (layer performances).
- Export to DAW-compatible formats.

---

*End of MeloPresto Jammer App Specification v0.1*
