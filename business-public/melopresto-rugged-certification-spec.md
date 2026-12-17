# MeloPresto Rugged — Ruggedization Certification

**Scope:** Optional future-hardware durability certification. It is independent of software compatibility for pre-existing controllers.

A **parallel certification**, not a tier. Any product that already holds a base MeloPresto class certification (Silver / Gold / Platinum) may additionally earn the **MeloPresto Rugged** mark by passing this spec. It layers on top of the base cert; it never replaces or redefines it. A "Gold, MeloPresto Rugged" unit is a Gold unit that also passed the ruggedization suite.

**Design principle:** MeloPresto authors almost none of the physics. MeloPresto Rugged is a **named, governed bundle** of two mature, buyer-recognized, litigation-tested standards — **IEC 60529 (IP Code)** and a defined **MIL-STD-810H** method subset — plus a small **MeloPresto supplemental delta** covering the musician-specific abuses those standards don't address (sticky drinks, embers, stick-bashing). We inherit the credibility of the big standards for the ~90% they cover and author only the delta.

**What the mark adds over the raw standards:** MIL-STD-810 is a *method toolbox with no pass/fail authority* — anyone can claim "810-tested" with self-chosen conditions. MeloPresto Rugged fixes the exact methods, parameters, and pass/fail thresholds and enforces them through certification, supplying the governance and buyer-facing consistency that raw 810 lacks — the "Made for iPhone" pattern applied to ruggedness.

---

## 1. Requirements at a glance

| Axis | Standard inherited | MeloPresto Rugged requirement |
|---|---|---|
| Dust + water ingress | IEC 60529 | **IP65 floor** (dust-tight + water jets); **IP66** for *MeloPresto Rugged Plus* |
| Drop / shock | MIL-STD-810H Method 516 | Transit-drop pattern, MeloPresto-defined height/count (§3) |
| Temperature | MIL-STD-810H Methods 501/502 | Operating + storage range (§3) |
| Vibration (transport) | MIL-STD-810H Method 514 | Recommended (required for *Plus*) |
| **Sticky-liquid ("beer")** | *MeloPresto delta* | Soak-and-play, telemetry-verified (§4.1) |
| **Ember / ash ("cigarette")** | IEC 60695 glow-wire, adapted | Point-contact thermal, no burn-through / no function loss (§4.2) |
| **Stick-bash endurance** | *MeloPresto delta* | Actuation-cycle endurance, telemetry-verified (§4.3) |
| **Key endurance** | *MeloPresto delta* | Actuation-cycle endurance, telemetry-verified (§4.4) |
| **Safety breakaway** | *MeloPresto delta* | Magnetic pogo separates in-window, re-enumerates (§4.5) |

Immersion (IP67 / MIL-STD-810H Method 512) is deliberately **out of scope** — overkill for a stage and a cost/complexity burden with no gigging payoff. Full immersion may be added later as a distinct "MeloPresto Submersible" certification descriptor under the MeloPresto brand; it is not part of MeloPresto Rugged.

---

## 2. Adopted standards (inherited, not authored)

- **IEC 60529 — IP Code.** First digit = solids 0–6, second = liquids 0–9. The standard specifies exact duration, flow rate, temperature, depth, and angle for each liquid test, giving an unambiguous, automatable pass/fail. MeloPresto Rugged consumes IP results as-is; it does not restate the test methods.
- **MIL-STD-810H — environmental test methods.** A method toolbox (Method 516 shock/drop, 514 vibration, 501/502 temperature, 506 rain, 510 sand/dust, 512 immersion). MeloPresto Rugged *selects* methods and *fixes* their parameters below. Note MIL-STD-810H Method 512 at 1 m / 30 min is essentially equivalent to IEC 60529 IP67 — we use neither, by the immersion exclusion above.

**Trademark boundary:** "IP54", "IP65", and "MIL-STD-810H" are standards a product is *tested to*; MeloPresto does not own them and does not claim to. "MeloPresto Rugged" is a certification descriptor under the MeloPresto brand, certifying a defined *bundle* of those tests plus the MeloPresto delta. Keep the two visibly distinct in all labeling.

---

## 3. Inherited-standard requirements (fixed parameters)

**Ingress (IEC 60529).** Minimum **IP65** — first digit 6 (dust-tight), second digit ≥5 (water jets from any direction; withstands a dumped drink, not just splash). *MeloPresto Rugged Plus* requires **IP66** (dust-tight, powerful water jets). Verified per IEC 60529 by an accredited method; MeloPresto accepts a conforming IP test report as the ingress input.

**Drop (MIL-STD-810H Method 516, transit-drop procedure).** Because the instrument is arm-worn and played at standing height and gets tossed into gig bags, MeloPresto fixes: drop height **1.5 m**, onto **concrete** (2 mm hardboard over concrete per method), full transit-drop pattern (all faces, edges, corners; 26-drop sequence). Pass = full functional conformance afterward (§6 telemetry), structural integrity of the shell, and no battery compromise. Cosmetic damage permitted.

**Temperature (MIL-STD-810H Methods 501/502).** Operating **0 °C to +45 °C**; storage/transit **−20 °C to +60 °C**. Pass = functional conformance across the operating range and after storage-range soak.

**Vibration (MIL-STD-810H Method 514).** Recommended for MeloPresto Rugged; **required** for *MeloPresto Rugged Plus*. Common-carrier transport profile; pass = no loosened internals, connectors, or fasteners and full conformance after.

---

## 4. MeloPresto supplemental tests (the authored delta)

These cover what IP and 810 do **not**: sugary/corrosive drinks (IP uses clean water), point-source embers, and repeated mechanical bashing. Each is defined for **automation + telemetry** (§6) and each is checked against an **independent calibrated reference**, never the device's own telemetry alone.

### 4.1 Sticky-liquid ("beer") soak-and-play
- **Fluid:** MeloPresto Standard Sticky Fluid — a defined sugar + citric-acid + ethanol solution approximating beer/soda residue behavior (sticking and corrosion), specified by concentration so the test is reproducible. (Clean-water IP tests miss residue sticking; this does not.)
- **Method:** with the unit powered and playing, pour a defined volume across the button field, sticks, and seams; leave to dwell and **dry** (residue is the hazard, not the wetting); repeat for **5 soak-dry cycles**.
- **Pass:** after cycles, full telemetry conformance — every key on/off correct, no stuck or self-triggering keys, sticks within spec, pressure sensors within drift tolerance. Ground truth: the actuation rig commands the presses; the *rig's* sensing, not the device's, confirms what was pressed.

### 4.2 Ember / ash ("cigarette") point-contact
- **Basis:** IEC 60695 glow-wire (hot-contact) methodology, adapted to a playing surface.
- **Method:** apply a calibrated thermal probe at ember temperature (MeloPresto-defined, glow-wire class) to the keypad/overlay and a stick shoulder for a fixed short contact time; and a resting-ash thermal-load variant.
- **Pass:** no burn-through to electronics, no ignition/sustained flame, and no loss of function afterward (telemetry conformance). Cosmetic scorch permitted. Ground truth: calibrated probe temperature + external inspection, not device self-report.

### 4.3 Stick-bash endurance
- **Method:** a motorized rig actuates each thumbstick through full range + click for a defined cycle count (**MeloPresto-defined, ≥1 M cycles**), plus a lateral overload/impact sequence at the guard limit.
- **Pass:** stick output stays within spec (no drift beyond threshold, click still registers) per telemetry, checked against the rig's own calibrated position/force reference. Because sticks are field-replaceable modules, endurance is certified for the module; a replaced module inherits the cert.

### 4.4 Key endurance (and wet-actuate)
- **Method:** actuate keys to a defined count (**MeloPresto-defined, ≥5 M actuations** representative sampling), including an actuate-while/after-wet pass combined with §4.1.
- **Pass:** no dead keys, no drift beyond tolerance, correct on/off and (where present) pressure, per telemetry vs. the rig's commanded actuation.

### 4.5 Safety breakaway (magnetic pogo)
- **Method:** on a **calibrated force gauge**, verify the magnetic pogo connector separates within the MeloPresto window (**~5–12 N**, tuned to cable/exit-angle), that a straight axial pull releases cleanly, and that the cable/breakaway is the sacrificial element (no damaging force reaches the receptacle or mount). Then verify clean re-mate and USB re-enumeration.
- **Pass:** release force in-window on a traceable gauge (not device-reported), clean re-enumeration afterward. *(Silver is exempt — it uses micro-USB and is not eligible for MeloPresto Rugged.)*

---

## 5. Ruggedness levels

- **MeloPresto Rugged:** IP65 + Method 516 drop + 501/502 temperature + §4 supplemental. The gigging floor.
- **MeloPresto Rugged Plus:** IP66 + adds Method 514 vibration + higher endurance counts. For the harshest touring use.

Both are *modifiers* layered on a base class. Any base tier that meets the eligibility floor (sealed connector, cert telemetry, replaceable-module construction) may pursue them; in practice Gold and Platinum. Silver is ineligible by construction.

---

## 6. Automation, telemetry, and ground truth

Consistent with MeloPresto certification generally:
- Every MeloPresto Rugged candidate must expose the **certification telemetry mode** (over the OSC namespace) so the suite reads per-key, per-stick, per-sensor state and the render/latency behavior directly — enabling exhaustive, per-unit, automated verification rather than human spot-checks.
- **Independent ground truth is mandatory.** Every pass/fail is measured against a *calibrated, traceable reference external to the device* — the actuation rig's own force/position sensors, the calibrated thermal probe, the traceable force gauge, external audio/clock capture. Telemetry proves the device agrees with itself; the external reference proves it is *right*. Certification that trusts only the device's own telemetry is self-attestation and is not permitted.
- **Conformance, not quality.** MeloPresto Rugged is binary pass/fail against these thresholds. It says nothing about whether the instrument sounds or feels good — that is the separate, crowdsourced quality/curation layer and must never leak into the Rugged mark.
- **Field signal (optional, labeled):** certified units may contribute in-fleet reliability telemetry as a *curatorial* signal, clearly distinct from the pass/fail mark.

---

## 7. Governance

- **Spec governs; the reference rugged design is illustrative.** A MeloPresto reference design demonstrates a passing build, but conformance is defined solely by §1–§6. An independent design that passes is as MeloPresto Rugged as one cloned from the reference.
- **Versioned with the base spec.** MeloPresto Rugged carries the same version number as the base MeloPresto spec it accompanies, as a distinct document.
- **Re-certification on material change.** A change to sealing, enclosure, connector, stick module, or battery mounting voids the Rugged mark until re-tested. Component EOL re-spins that touch these must re-run the affected tests.
- **MeloPresto self-certifies its own reference under this identical suite — no self-exemption.** If the MeloPresto reference rugged design cannot pass cleanly, the spec is not ready to publish.
