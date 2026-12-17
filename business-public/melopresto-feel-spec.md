# MeloPresto Feel Spec — Consistency & Clarity

**Scope:** Candidate feel characterization for future MeloPresto hardware and reference designs. It does not determine whether pre-existing hardware can support MeloPresto software.

Feel is not "does it feel nice" (unmeasurable). Feel is **two orthogonal, measurable axes**, both read from a single **force-displacement curve**, and both **universal and maximized on every tier**:

- **Consistency** — the button behaves the *same*: press-to-press, button-to-button, and today-to-tomorrow. Having pressed a few, you know how they will all behave, always. *(A variance claim.)*
- **Clarity** — the button's *intended* behavior is easy to understand from the finger alone. *(A legibility claim.)*

**"No nasty surprises" is exactly the product of these two, split by tense:** Clarity means *it is easy to understand how a button is supposed to behave*, and Consistency means *every button-press behaves exactly that way, over time and over the whole field.* A "nasty surprise" is therefore a failure of one or the other — an unclear intended behavior (Clarity) or a press that didn't behave as promised (Consistency) — and there is no third failure mode. So there is no third axis; "no surprises" = Clarity × Consistency.

The two are genuinely orthogonal: a button can be **legible but inconsistent** (understandable by design, poorly made) or **consistent but illegible** (reliably confusing). Both are certified from one instrument.

**This spec states required behavior, never a button technology.** A tier is defined by the feel *features and benefits* it must deliver, not by how they are achieved. Membrane, molded elastomer, force-sensing resistor, Hall-effect, optical, or anything not yet invented — any mechanism that meets the Consistency and Clarity targets for a tier qualifies. The reference design for each tier embodies *one* means of meeting them; it is illustrative, not the definition.

Values marked ⚑ are targets to firm from reference-design prototypes.

---

## 1. Consistency — universal, high (variance)

The button reads the same every time you touch it. Consistency is a **variance bound on every characterized force-displacement quantity**, across three dimensions:

- **Press-to-press** — the same button reads the same on the 1st and the 500th press today.
- **Button-to-button** — every button on the field behaves like every other.
- **Over time (day-to-day)** — it behaves the same today and after the endurance life.

| Consistency metric | Target (all tiers) |
|---|---|
| Button-to-button spread (each characterized quantity) | ≤ ±5% FS across the field (≤ ±0.05 for ratios) ⚑ |
| Press-to-press repeatability | ≤ ±3% FS ⚑ |
| Drift over the tier's endurance count and shelf life | ≤ 5% of initial ⚑ |

Consistency never trades against anything — every tier maximizes it, the cheapest on/off tier and the priciest expressive tier alike. A Silver key that behaves identically every time, on every button, for years, has *excellent* feel by this measure. (These are the same measurements as the sensing per-key-consistency and endurance/thermal-drift tests, read as *feel* rather than *signal*.)

## 2. Clarity — universal, high (legibility); its *form* is tier-set

Clarity is legibility: from the finger alone, the button's *intended* behavior is obvious. **Clarity is maximized on every tier** — but its *form* depends on what the button is *for*:

- For an **on/off button**, legible intended behavior = a **crisp snap** — the finger unmistakably feels the actuation and release. (High snap ratio, sharp tactile slope.)
- For an **expressive (velocity/aftertouch) button**, legible intended behavior = a **smooth, monotonic ramp with a clear onset** — the finger unmistakably feels a continuous, gradated response with an obvious start and no hidden knee or false threshold. (Near-zero snap ratio, by design.)

So the expressive tier's ceiling of *snap ratio ≤ 0.1* is **not low Clarity** — it is Clarity expressed as **smoothness instead of snap.** A detent there would be a Clarity *failure*, because it would misrepresent a continuous control as a switch. Clarity's *amount* is universal-high; only its *shape* changes.

Tiers below are named by their required *key behavior* (on/off vs. continuous), not by any mechanism.

| Tier (by key behavior) | Clarity form (what "legible" means here) | Requirement |
|---|---|---|
| **Silver** — on/off key | crisp snap | snap ratio ≥ 0.4 ⚑, sharp tactile slope; unambiguous on/off |
| **Gold** — on/off key (+ aggregate channel pressure) | crisp snap on the key event | snap ratio ≥ 0.4 ⚑ on the key; channel pressure sensed separately |
| **Platinum** — continuous key (velocity + poly-AT) | smooth legible ramp | snap ratio ≤ 0.1 ⚑ (no misleading detent) **and** monotonic, clear onset, no hidden knee |

## 3. Measurement — one curve, two readings

Both axes come from a **force-displacement hysteresis-loop** characterization of the full played stack (keycap + compliant layer + sensor as the finger experiences it), not a bare switch on a bench.

- **Method inheritance:** the technique is the membrane/dome-switch force-displacement method historically standardized as **ASTM F2592** (which consolidated the older tactile-ratio, travel, actuation-force, and sensitivity methods). **F2592 was withdrawn by ASTM in 2023**, so MeloPresto inherits the *method* — actuation/contact/return force, travel, tactile slope angles, snap ratio, ± variance — and authors its own pass/fail thresholds, exactly as it does with IP and MIL-STD.
- **Consistency** reads the curve's *variance* — spread of each quantity across presses, across buttons, and drift over the endurance run.
- **Clarity** reads the curve's *legible shape* — for switch-form, snap ratio and slope angle (must be high); for sensor-form, monotonicity, onset definition, and absence of a knee (snap ratio must be low). The underlying signal monotonicity/linearity is *also* measured in the Performance Spec's sensing section; here the same shape is read for its **felt legibility**.

## 4. Why this shape is correct

Consistency makes the instrument *trustworthy* — you learn it once and it never changes on you, key to key or year to year. Clarity makes each button *honest about what it is* — an on/off key reads unmistakably as on/off, a continuous key unmistakably as continuous — so the finger always understands the intended behavior and the mechanics never fight the musical role. Together they *are* "no nasty surprises": you understand how it's supposed to behave, and it always behaves that way. Because both fall out of one force-displacement curve — one as variance, one as legible shape — the whole of feel is certifiable on a single, established instrument, with no appeal to taste. Taste remains the separate, crowdsourced quality layer; *this* spec is the measurable substrate beneath it.

*Historical note:* the concertina/bandoneon tradition judged button feel by hand for 150 years in exactly these terms — "quick" (return force), "light" (actuation force), "pleasant" (snap/slope) — and prized a light, consistent, findable button with a clean, understandable gate and expression carried elsewhere (the bellows). That is precisely this two-axis model plus the Silver/Gold "button-is-a-gate, expression-lives-elsewhere" architecture. The tradition supplies the dimensions and the validation; it never supplied numbers — which is what this spec adds.

---

## Appendix A — Snap-dome force sensor (informative; not a standard for any tier)

This appendix records a known mechanism explored in the design discussion. **It is informative only. It is not a required, recommended, or certified mechanism for any tier**, and nothing here overrides §1–§4.

**The idea.** For an *on/off-plus-aftertouch* path (no velocity), a single integrated device can deliver both a crisp on/off event and continuous pressure: a snap-dome top layer over an FSR-style interdigitated base, sharing one contact interface. The dome's collapse yields a crisp tactile click *and* a sharp resistance "knee" (read as on/off), and continued force past the knee reads as a falling resistance tail (read as aftertouch) — one sensor, one channel. Because velocity is not sensed, the dome's snap transient falls in a window the signal chain ignores, so it costs nothing. (Note: such a button would present *both* Clarity forms at once — a snap for the note event and a smooth ramp for aftertouch — which is why it is interesting, and why it is filed here rather than mandated.)

**Prior art (this mechanism is not novel).**
- US 6,563,415 — *Analog sensor(s) with snap-through tactile feedback*: a snap-through dome combined with pressure-sensitive variable-conductance material for momentary-on, pressure-dependent analog output with user-discernible actuation feedback. (Filing ~2000 → **likely expired**; confirm status.)
- US 7,129,854 — *Electronic device with force sensing key*: a conductive popple/snap dome for switch closure with resistive force-sensing pads under one keycap.
- US 4,463,234 — *Tactile feel membrane switch assembly*: a snap dome laminated over a membrane switch for tactile feel in a planar stack.
- Snaptron **DT-Series "dual-touch" domes** (commercial, off-the-shelf): one dome, two force levels/closures per press — a *quantized* cousin of continuous aftertouch, in bulk and custom force/geometry.
- Force-sensing-resistor "multi-level button" practice (industry-general): one FSR mapped to distinct actions by press force.

**Freedom-to-operate:** the core concept appears to predate ~2005 and the primary patent is likely expired, but this is a legal question — confirm patent status and scan for live continuations before relying on it. (This is not legal advice.)

**If ever pursued, the reference-build must validate (bench, not paper):** that the dome's snap force gives a *musically* good note-on threshold and aftertouch floor; the aftertouch curve above the knee; and resistive-ink-on-a-flexing-dome durability across the endurance count. These are the only items specific to a musical instrument; the mechanism itself is established.
