# MeloPresto Target Hardware Specification

**Status:** Historical Android device-floor research retained as an accessibility profile; it is not the four-platform launch definition. **Updated:** 2026-08-21

This document defines the earlier lowest-common-denominator Android target and the engineering constraints it imposes. Current strategy launches the phone instrument on iOS and Android simultaneously and the companion experience on macOS and Windows. Each platform requires a current support matrix before implementation freeze. The low-cost Android profile below remains useful for graceful degradation and later access goals.

## Earlier Android floor

MeloPresto Android must run on the canonical **HOSM**: **Android 8.1 (API 27), 512 MB RAM (Android Go), a quad-core 32-bit Cortex-A7, an OpenGL ES 2.0-class GPU, ~4 GB device storage, and a 4.0″ 480×854 (FWVGA) screen**, often WiFi/Bluetooth-only and offline. The reference device is the **Safaricom Neon Kicka 4** (August 2018). The app runs above this floor and **degrades gracefully** across four tiers — synthesis scales 9 → 32 partials per voice and 3–4 → 8+ voices — while gameplay and Dynamic Tonality stay identical at every tier. The real constraint is not the OS (8.1 gives AAudio for free) but the hardware budget: 512 MB RAM and a slow 32-bit core.

## HOSM reference device — Safaricom Neon Kicka 4

Safaricom, Kenya; August 2018:

| Spec | Value |
| --- | --- |
| OS | Android 8.1 (Go edition) — API 27 |
| RAM | 512 MB (Android Go) |
| SoC / CPU | MediaTek MT6580M, 4× Cortex-A7 @ 1.3 GHz (32-bit ARMv7) |
| GPU | Mali-400 (OpenGL ES 2.0) |
| Storage | 4 GB total |
| Screen | 4.0″, 480×854 (FWVGA) |
| Sensors | 3-axis accelerometer (no gyroscope) |
| Network | WiFi b/g/n + Bluetooth 4.0 |

## The 4-tier graceful-degradation model

The app detects hardware at startup and selects a tier. Button-field geometry, gameplay, and Dynamic Tonality (adjustable generator, period, Tone Diamond) are identical at every tier — only synthesis richness and expressive controls scale. (Canonical source: `JammerShujaa_Spec.md` §2.2, `JammerShujaa_NLSpec.md` §6.1.)

| Capability | Tier 1 (512 MB / A7) | Tier 2 (1 GB / A53) | Tier 3 (2 GB / A53) | Tier 4 (3 GB+ / gyro) |
| --- | --- | --- | --- | --- |
| Reference device | Neon Kicka 4 | Nokia 1 | Redmi 6A | Redmi 6 |
| Partials / voice | 9 | 16 | 24–32 | 32 |
| Polyphony | 3–4 voices | 4–6 voices | 8+ voices | 8+ voices |
| Dynamic Tonality | Full | Full | Full | Full |
| Velocity | None (fixed) | Touch-area approx. | Touch-area approx. | Touch-area approx. |
| Motion expression | None | Accel tilt (2–3 DOF) | Accel tilt (3 DOF) | Full 6-DOF (accel + gyro) |

DSP headroom is ample even at the floor: nine biquad filters at 48 kHz is ≈ 432,000 MAC/s — under 0.1% of a single Cortex-A7 core — so modal synthesis (and thus Dynamic Tonality) runs on the cheapest phone with no non-modal fallback.

## Additional 2018 reference devices (Transsion Android Go)

These reference devices corroborate the Tier 1–2 hardware profiles. See Sources.

| Device | Brand | RAM | SoC / CPU | Arch | Storage | Screen | Cellular | ~Tier |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| itel A22 | itel | 1 GB | Snapdragon 210, 4×A7 @1.1 GHz, Adreno 304 | 32-bit | 8 GB | 5.0″ 480×960 | 3G | T1–T2 |
| Tecno F1 | Tecno | 1 GB | MediaTek MT6580, 4×A7 @1.3 GHz, Mali-400 | 32-bit | 8 GB | 5.0″ 480×854 | 3G | T1–T2 |
| Tecno F2 LTE | Tecno | 1 GB | MediaTek MT6739, 4×A53 @1.3 GHz | 64-bit | 8 GB | 5.0″ 480×854 | LTE | T2 |
| Infinix Smart 2 (Go) | Infinix | 1 GB | MediaTek MT6739, 4×A53 @1.3 GHz | 64-bit | 16 GB | 5.45″ 720×1440 | LTE | T2 |

The Neon Kicka 4 (512 MB / A7 / 4.0″) is cheaper and weaker than any of these — it is the true Tier 1 floor.

## Additional devices for low-end Android testing

These devices can supplement testing on the reference device. Confirm the exact model and Android version before testing. Firmware and product listings identify variants; they do not establish retail availability.

| Device | Variant evidence | Release window | RAM | SoC / CPU | OS / API status | Storage | Screen | MeloPresto use |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Samsung Galaxy J2 Core (SM-J260G / SM-J260G/DS) | Samsung Cambodia `CAM` firmware exists | August 2018 | 1 GB | Exynos 7570, 4× Cortex-A53 @1.4 GHz, Mali-T720 | Android 8.1 Go — API 27 | 8/16 GB | 5.0″ 540×960 | Closest HOSM proxy in this table: stronger than the 512 MB Neon Kicka 4, but same Android Go / 1 GB stress class and directly installable at `minSdk 27`. |
| Samsung Galaxy A2 Core (SM-A260G) | Samsung Cambodia `CAM` firmware exists | April 2019 | 1 GB | Exynos 7870, 8× Cortex-A53 @1.6 GHz, Mali-T830 MP1 | Released as Android 8.0 Go, but Cambodia firmware rows include Android 8.1.0; verify/update before MeloPresto testing | 8/16 GB | 5.0″ 540×960 | Good 1 GB Android Go fallback if the unit can run Android 8.1; CPU is materially stronger than the HOSM floor, so it is less useful for CPU-limit falsification. |
| Samsung Galaxy J4+ / J4 Prime (SM-J415F/DS or SM-J415FN/DS) | Samsung Cambodia `CAM` firmware exists | September/October 2018 | 2–3 GB | Snapdragon 425, 4× Cortex-A53 @1.4 GHz, Adreno 308 | Android 8.1 — API 27 | 16/32 GB | 6.0″ 720×1480 | Android 8.1 fallback for touch/audio/layout checks; not a RAM-pressure proxy because memory and screen are well above the HOSM floor. |
| OPPO A3s | Official OPPO Cambodia product page exists | 2018-era Cambodian A-series device | Above HOSM | Snapdragon octa-core, 64-bit | Android 8.1-era device class; verify exact installed Android version before MeloPresto testing | Above HOSM | 6.2″ | Useful non-Samsung fallback when a local Samsung Go-edition unit cannot be sourced, but too strong to stand in for Tier 1 memory or CPU pressure. |

## The target profile (Tier 1 floor)

- OS: Android 8.1 (API 27). AAudio low-latency audio is available. `minSdk 27`.
- RAM: 512 MB (Android Go). The hardest constraint. App + Rust/WASM heap + assets must fit a tiny footprint; install ≲40 MB.
- CPU: quad-core 32-bit ARMv7 Cortex-A7 @ ~1.1–1.3 GHz. In-order, weak; NEON is single-precision (`f32`) only.
- GPU: OpenGL ES 2.0-class (Mali-400 / Adreno 304). No ES 3.x. Rendering must be simple 2D.
- Storage: ~4 GB total device. Install size must be tiny.
- Screen: 4.0″ 480×854 (FWVGA) at the floor, up to 720×1440. Design low-resolution-first.
- Connectivity: WiFi b/g/n + Bluetooth 4.0 (some same-tier devices are 3G-only). Offline-first is mandatory.
- Sensors: 3-axis accelerometer at the floor; gyroscope only at Tier 4.

## Engineering implications for the MVP build groups

- Group 4 (Android/Kotlin slice): `minSdk 27`; ship one App Bundle with both `armeabi-v7a` (32-bit — Neon Kicka 4 / itel A22 / Tecno F1) and `arm64-v8a`. Google Play delivers the matching native library per device (one SKU, no per-user size penalty). Hold a 512 MB RAM budget and a ≲40 MB install. Implement the 4-tier startup detection and graceful degradation (partials per voice, polyphony) as a first-class feature. Acceptance: profile the synth on a Cortex-A7 floor device and confirm no audio underruns at Tier 1 (9 partials).
- Group 1 (synth pipeline / engine): the synth hot path is `f32` (NEON-vectorizable on ARMv7) — confirmed; control-rate `f64` (tuning/cents) stays. The "Synth O' Nine Filters" floor (9 partials at Tier 1) is the budget. The deferred resonator-bank SIMD vectorization (Future/Deferred §2) is promotable if Cortex-A7 profiling shows tightness, though the 432k-MAC/s estimate suggests ample headroom.
- Group 3 (browser surfaces — renderer + tonnetz): build to an OpenGL ES 2.0 / simple-2D ceiling and an FWVGA-friendly layout. No heavy shaders or 3D.
- Audio timing: AAudio is present on the floor (8.1), so the low-latency path is available; a device-latency calibration step remains good practice.
- Browser audio hosting (note, not a device constraint): the AudioWorklet baseline runs on any HTTPS host with no special headers when the WASM synth runs inside the worklet, single-threaded. COOP/COEP cross-origin-isolation headers are needed only for the optional shared-memory variant — a MeloPresto-Certified hosting option, never a requirement of the target device or of a self-hosting deployer.

## Audio output

The Android reference device assumed a **3.5 mm headphone jack**. Support the audio outputs available on each iOS or Android device rather than require a particular physical connector.

- **Primary path:** analog **line-out via the 3.5 mm jack** — stereo, headphone-level (fine into aux-ins, powered speakers, and amps; a cheap DI trims it for a mixer/PA).
- **Fallback:** **USB-C audio**, or a USB-C→3.5 mm dongle, on jack-less devices. Design to *analog audio out* abstractly; the 3.5 mm jack is its realization on the floor.
- **Latency:** analog out is instantaneous, so the playable configuration is wired-out plus the AAudio low-latency path (see the tier table's Audio API row and `JammerShujaa_Spec.md` §2.3). Bluetooth's 100–300 ms is unusable for real-time play.
- **Power:** the jack and USB-C are separate ports on these phones, so a jammer can **charge while playing** — useful for long sessions and gigs.

This is an Instrument-Mode / audio concern, distinct from the MIDI/OSC control output (`Specs/MeloPresto_RealTime_Export_Spec.md`), which carries no audio.

## Decisions (settled 2026-06-28)

- Canonical floor is the HOSM: Android 8.1 / API 27, 512 MB Android Go, Cortex-A7, 4.0″ FWVGA — reference device Safaricom Neon Kicka 4. `minSdk 27`. Ship one App Bundle with both `armeabi-v7a` and `arm64-v8a`; Google Play installs the correct native library per device (single SKU, no per-user size penalty).
- Precision is not an obstacle to 32-bit. The synth hot path is `f32` (NEON-vectorizable on ARMv7). The remaining `f64` is control-rate only — the lattice→frequency/cents tuning math in `dt-tuning` and the 2032-parity test code in `melo-sound` — and must stay `f64`: it protects syntonic-cents precision and 2032 conformance, and costs nothing in the audio callback. Converting that `f64` to `f32` has zero performance upside and real fidelity risk; converting the hot path to `f64` is also rejected — it halves NEON throughput, doubles memory bandwidth, and desyncs from the `f32` Web-Audio browser oracle.
- Graceful degradation is the floor mitigation, formalized as the 4-tier model: reduce partials per voice (9 at Tier 1 → 32 at Tier 4) and polyphony (3–4 → 8+); gameplay and Dynamic Tonality are identical at every tier. Never silently require high-end hardware.
- Acceptance gate: the synth/render DSP must hold real-time at Tier 1 (9 partials) on a Cortex-A7-class floor device (Neon Kicka 4 / itel A22 / Tecno F1) with no audio underruns.

## Sources

- itel — TRANSSION launches Android Oreo (Go edition) lineup: https://pre.itel-mobile.com/fr/about-itel/press-room/news/28/
- Google — Introducing Android Oreo (Go edition) with Android 8.1: https://blog.google/products-and-platforms/platforms/android/introducing-android-oreo-go-edition/
- itel A22 specifications: https://www.devicespecifications.com/en/model/68b34c3d
- Tecno F1 specifications: https://www.devicespecifications.com/en/model/7d8049a1
- Tecno F2 LTE specifications: https://www.devicespecifications.com/en/model/77a84ba4
- Infinix Smart 2 (Go edition) specifications: https://www.devicespecifications.com/en/model/ce074f49
- Samsung Galaxy J2 Core SM-J260G firmware/specifications and Cambodia `CAM` CSC: https://samfw.com/firmware/SM-J260G
- Samsung Galaxy A2 Core SM-A260G firmware/specifications and Cambodia `CAM` CSC: https://samfw.com/firmware/SM-A260G
- Samsung Galaxy J4 Prime / J4+ SM-J415F firmware/specifications and Cambodia `CAM` CSC: https://samfw.com/firmware/SM-J415F
- OPPO Cambodia — A3s product page: https://www.oppo.com/kh/smartphones/series-a/a3s/
- Canonical HOSM definitions: `JammerShujaa_Spec.md` §2, `JammerShujaa_NLSpec.md` §15 (Safaricom Neon Kicka 4; 4-tier model).
