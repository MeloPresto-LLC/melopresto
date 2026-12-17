# MeloPresto Certification — Silver / Gold / Platinum: Requirements & Test Suites

**Scope:** Future-focused hardware conformance; not the compatibility profile for pre-existing hardware.
**Strategy note (2026-08-21):** Existing products may support MeloPresto software through a separate, jointly informed compatibility profile without satisfying this suite. MeloPresto will not weaken or misapply these future-hardware requirements to create a misleading certification.

This defines what a device must **be** to earn each base-class mark, and the **automated test suite** that proves it. Ruggedness is a *separate parallel certification* (see the MeloPresto Rugged spec) and is not part of any base class.

## A. The certification framework (shared by all tiers)

- **Automated & telemetry-instrumented.** Every check is machine-run against the device's mandatory certification telemetry (observe) and driven via gated, authenticated injection (drive), per the Instrumentation Mandate. A candidate that lacks either capability fails at intake.
- **Ground truth is external and calibrated.** Timing is measured on the rig's clock and by external audio capture; force by a traceable gauge; pitch/audio by external analyzers. Device self-report is diagnostic only — **a device cannot self-certify.**
- **Injection never substitutes for physical actuation.** Every injected pass must be corroborated by a physically-actuated pass; divergence beyond tolerance fails the unit.
- **Conformance, not quality.** Every result is binary pass/fail against a threshold. Feel, taste, and musicality are the *separate, crowdsourced* quality layer and never enter the mark.
- **Signed & revocable.** A passing build is signed; the mark is enforced by signed-image loading (hosting tiers) and can be revoked (and pulled from the MeloPresto Store) if a shipped product is found non-conforming.
- **MeloPresto self-certifies its own reference designs under this identical suite — no self-exemption.**
- **Thresholds** live in the MeloPresto Performance Spec; this document defines *which tests apply to which tier* and *how* each is run.
- **Mechanism-neutral.** A tier is defined by required *features and benefits*, never by a button, sensor, synth, or connector technology. Any construction that passes a tier's tests earns the tier — membrane, elastomer, force-sensing resistor, Hall-effect, optical, or something new. The requirements matrix (§B) lists *capabilities*; the reference designs are one means of meeting them, cited illustratively. Where a mechanism is named anywhere in the suite, read it as "the reference design happens to use…," not as a requirement.

## B. Requirements by tier (what each class must be)

| Capability | Silver | Gold | Platinum |
|---|---|---|---|
| Key sensing | on/off | on/off + channel pressure | per-key velocity + poly aftertouch |
| N-key rollover (any chord) | full | full | full |
| Isomorphic Wicki layout + DT | yes | yes | yes |
| Motion sensing (shared core mapping) | 3-axis (core) | 6-axis (+gestures) | 9-axis (full set) |
| Internal synth | built-in, **non-flashable** (closed) | flashable **platform host** | swappable **cartridge host** |
| Emits certified OSC + MIDI/MPE (controller) | yes | yes | yes |
| Connector | micro-USB (exempt from pogo) | magnetic safety pogo | sealed magnetic safety pogo |
| Wireless (BLE-MIDI) | no | yes | yes |
| Instrumentation (telemetry + gated injection) | yes | yes | yes |
| Controller timing | Silver ceilings | best-in-class | best-in-class |
| Internal-synth timing | ≤ 5 ms / ≤ 0.5 ms | ≤ 3 ms / ≤ 0.3 ms | ≤ 1.5 ms / ≤ 0.1 ms |

Higher tiers are **supersets** in sensing and hosting; a Platinum meets every functional promise Gold does, plus velocity/poly-AT and cartridge hosting.

OSC, MIDI, and MPE are coequal public controller/export surfaces. MeloPresto remains Dynamic Tonality (DT)-native internally, but using a polyphonic, high-degree-of-freedom jammer as a 12-edo (the tuning that divides the octave into 12 equal steps) controller is explicitly permitted and should pass the relevant boundary tests.

Tone Diamond default control mapping remains a live design area, not a certification requirement. The current candidate is: a sprung auto-centering thumb-stick maps well to pitch bend plus tremolo/vibrato controls; a non-auto-centering thumb-stick maps well to emotion controls such as arousal, bright, and dark; Tone Diamond may use motion variables, be left off the standard default surface, or be accessed through a Shift action that swaps the non-auto-centering stick between emotion and Tone Diamond. A per-stick light-emitting diode (LED) may indicate default, alt1, and alt2 state.

## C. The test suite

Each test lists what it verifies, how it is run (with the external ground-truth instrument), the pass condition, and the tiers it applies to. Thresholds "(PS)" are drawn from the Performance Spec.

### Timing
| ID | Verifies | Method / ground truth | Pass | Tiers |
|---|---|---|---|---|
| T-CTRL | Controller latency & jitter, per transport | Rig actuates (its clock) → event arrival at reference host clock; wired and (Gold/Plat) BLE run separately | ≤ tier ceilings (PS §1) over large N | all (BLE: Gold/Plat) |
| T-INT | Internal action-to-sound latency & jitter | Rig actuates → external mic/ADC audio onset | ≤ tier ceilings (PS §2) | all |

### Sensing
| ID | Verifies | Method / ground truth | Pass | Tiers |
|---|---|---|---|---|
| S-DEB | Debounce / no false triggers | Rig actuation patterns; telemetry vs. commanded | zero spurious on/off | all |
| S-XTALK | Crosstalk / ghost rejection | Full press on key; read non-pressed neighbors | ≤ 1% FS shift (PS §3) | all |
| S-RES | Velocity/pressure effective resolution | Force-ramp via calibrated actuator; telemetry vs. rig force | ≥ 7-bit noise-free (PS §3) | Gold*, Platinum |
| S-LIN | Linearity, monotonicity, hysteresis | Commanded force sweep up/down vs. reported | ≤ 5% FS lin, strict monotonic, ≤ 3% hyst (PS §3) | Gold*, Platinum |
| S-CON | Per-key / channel consistency | Same commanded force across all keys/channels | within ±5% FS post-cal (PS §3) | Gold*, Platinum |
| S-SCAN | Full-field scan rate | Timed telemetry / injected transitions | ≥ 1 kHz (PS §3) | all |

*Gold's continuous-sensing tests apply to its channel-pressure sensor(s), not per-key.

### Capacity
| ID | Verifies | Method / ground truth | Pass | Tiers |
|---|---|---|---|---|
| C-NKRO | Any-combination rollover | Rig presses worst-case chords / all keys | every key reported, no ghosts | all |
| C-POLY | Simultaneous expression | All keys pressed w/ tier's expression, telemetry vs. commanded | Silver all on/off; Gold +channel pressure; Platinum all 114 independent velocity+pressure (PS §4) | all |
| C-VOICE | Internal min polyphony + voice-stealing | Drive beyond voice limit; capture audio | ≥ tier minimum voices; defined stealing; no clicks/dropouts (PS §4) | all |

### Motion
| ID | Verifies | Method / ground truth | Pass | Tiers |
|---|---|---|---|---|
| M-GEST | Gesture latency/jitter, drift, smoothness | Motorized tilt platform (known angle/rate) → telemetry + resulting tuning | ≤ 15 ms / ≤ 5 ms, drift ≤ 2 c/min, no zipper (PS §5) | all |

### Tuning — Dynamic Tonality
| ID | Verifies | Method / ground truth | Pass | Tiers |
|---|---|---|---|---|
| D-PITCH | Partial pitch accuracy across tuning range | Sweep tuning; external pitch analysis of each partial (internal synth) / value check (controller) | every partial ≤ ±1 cent of DT target (PS §6) | all |
| D-RETUNE | Retune latency under live bend (adversarial) | Full poly × max modes × continuous generator + Tone Diamond sweep; external capture | all partials retune ≤ 10 ms, zero dropout (PS §6) | all |

### Output & power
| ID | Verifies | Method / ground truth | Pass | Tiers |
|---|---|---|---|---|
| O-AUDIO | Internal SNR, THD+N | External audio analyzer at jack | ≥ tier SNR, ≤ tier THD+N (PS §7) | all |
| O-BATT | Runtime under real playing load | Scripted play profile to cutoff | ≥ tier hours (PS §7) | all |
| O-THERM | Sensor drift over 1 h play | Continuous actuation; telemetry drift vs. calibrated force | ≤ 1% FS (PS §7) | all |

### Protocol
| ID | Verifies | Method / ground truth | Pass | Tiers |
|---|---|---|---|---|
| P-OSC | Certified OSC namespace conformance | Drive/observe full namespace; OSCQuery manifest present & correct | notes as (nP,nG); tuning/temperament/Tone Diamond state; manifest fields valid | all |
| P-MIDI | MIDI / MPE emission | Capture at reference host | correct note/MPE (Platinum poly-AT; Gold channel pressure; Silver note on/off + CC) | all |

### Hosting (platform tiers)
| ID | Verifies | Method / ground truth | Pass | Tiers |
|---|---|---|---|---|
| H-SYNTH | Synth-interface conformance | Load reference DT-modal synth; run D-PITCH/D-RETUNE through it | passes synth-interface spec incl. adversarial retune | Gold, Platinum |
| H-SIGN | Signed-image enforcement | Attempt unsigned load | rejected; fail-safe bootloader recoverable | Gold, Platinum |
| H-CART | Cartridge interface + hot-swap | Insert/remove per pinout; quiesce on CARD_DET; re-enumerate | clean hot-swap, no glitch, correct audio path | Platinum |

### Instrumentation & connector
| ID | Verifies | Method / ground truth | Pass | Tiers |
|---|---|---|---|---|
| I-TEL | Telemetry completeness | Query all required telemetry fields | all present, correct, at scan rate | all |
| I-INJ | Gated injection + cross-check | Inject in cert mode; confirm blocked in play mode; cross-check vs. physical | injection auth-gated; injected⇄physical agree | all |
| X-POGO | Magnetic breakaway + re-enumeration | Traceable force gauge pull; re-mate | release in ~5–12 N window; clean USB re-enumeration | Gold, Platinum (Silver exempt) |

## D. Certification process

1. **Self-test (developer).** The licensee runs the **MeloPresto certification SDK** — the same suite as a self-service bench — against their build, iterating until green. The SDK includes the reference DT-modal synth as one executable definition of "correct."
2. **Submission.** The device (and, for platform tiers, its reference synth) is submitted with its OSCQuery manifest and declared class.
3. **Official run.** MeloPresto runs the full applicable suite on the calibrated golden reference rig, including the injected⇄physical cross-check. Every supported transport is tested independently.
4. **Signing & listing.** On a clean pass, the build is signed and the product may bear the class mark and (if licensed) list on the MeloPresto Store.
5. **Field & re-certification.** Certified units may contribute in-fleet reliability telemetry (a *quality* signal, kept separate from the mark). Any material change — sensing, synth interface, connector, enclosure, or a component EOL re-spin touching them — voids the mark until the affected tests are re-run. A confirmed field non-conformance can trigger mark revocation and MeloPresto Store delisting.

## E. What this suite deliberately does not test

- **Feel / musicality / catalog quality** — the crowdsourced quality layer, never the conformance mark.
- **Ruggedness** — the parallel MeloPresto Rugged certification.
- **A host OS's imposed limits** (e.g., a phone's BLE cap) — out of the instrument's control; disclosed, not charged against it.
