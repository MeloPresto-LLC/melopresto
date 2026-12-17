# The Jammer Tiers — Rationale

**Scope:** Future MeloPresto hardware product and conformance architecture.
**Strategy note (2026-08-21):** These tiers do not govern whether a pre-existing controller can support MeloPresto software. Existing-hardware compatibility is a separate programme developed through practical work with vendors. Dedicated MeloPresto hardware follows the four-platform software launch and evidence from real communities.

## Thesis

The jammer is not one instrument at several price points. It is **one platform in a few bodies**, and the bodies differ along only two axes: **whether expression also lives in the key** (per-key velocity and aftertouch, *on top of* the thumbs-and-motion expression that every tier already has in abundance) and **whether they can host** `MeloPresto Certified Synth` implementations (versus merely control them). Everything else is shared top to bottom: the Wicki isomorphic layout, the Dynamic Tonality engine, **motion sensing**, the thumb-stick control nexus, and above all the certified OSC namespace. Certify the language once; it is spoken by a free phone app and by a boutique flagship alike.

**These are the most expressively capable musical instruments ever built — from Silver up.** Not because of raw channel count. Count honestly and even the entry tier only ties a well-equipped electric guitar: Silver has two thumb-sticks × two axes + stick press + three motion axes ≈ **seven** continuous dimensions; a guitar with bend, vibrato, whammy bar, volume, tone (and pickup selection) is **~six**. Seven versus six is a wash, and the quantity is *not* the argument.

The argument is that Silver's channels are *actually free to play, all at once*, and the guitar's are not. Every one of the guitar's expressive controls taxes a hand that is already busy: a bend competes with fretting, the whammy competes with picking, the knobs make you stop playing to reach them — they are heterogeneous, awkwardly placed, and rarely available simultaneously or independently. Silver's seven are homogeneous, continuous, and independent: both thumbs are free and dedicated to 2-D sticks, motion is always live, and *none* of them steals a resource the note-playing needs. You can drive all seven at once without robbing your fingers.

And that is because of *where* the control sits — the part that can't be counted away. The **thumbs** are the richest control resource in the hand — an outsized share of the motor cortex, opposable, independently and finely steerable, built precisely for continuous pushing and steering — and every traditional instrument *wastes* them on bracing and holding. Likewise **motion**: humans express bodily, swaying and leaning when moved by music, and every other instrument demands the body hold still to protect the sound; an arm-worn instrument that reads tilt/roll/yaw turns that natural motion *into* the music. The jammer doesn't win on how many expressive channels it has — it roughly ties the guitar there. It wins because its channels are routed through the two richest, most intuitive control vectors humans have, cost the note-hands nothing, and can all be played at once — which nothing else can claim.

This reframes what the sensing tiers actually mean. *"There's nothing remarkable about it,"* Bach is supposed to have said of the organ; *"all one has to do is hit the right keys at the right time and the instrument plays itself."* That is the epitaph of the pure on/off keyboard — the key carries no expression, so the instrument plays itself, identically every time. The jammer inverts it: the keys handle the part Bach called unremarkable (right note, right time), and **all** the expression — the part that was never in the organ key at all — lives in the thumbs and the body, on *every* tier. So "sensing" up the ladder is **not** "how much expression" — every tier is maximally expressive through sticks and motion. What the top tier adds is one specific further axis: **per-key, polyphonic** expression — velocity and independent aftertouch per finger, so one note in a chord can swell while another stays flat. That is a genuine and rare capability, but it is an *addition* to an already category-leading expressive surface, not the source of it.

*(The concertina is the architectural precedent for one idea only — that expression need not live in the key — and nothing more: its single scalar of bellows pressure is one dimension against the jammer's seven-plus. Silver is not "a concertina"; it is the most expressive instrument on the market that happens to have on/off keys.)*

**Tiers are defined by features, never by mechanism.** Each tier below is a required set of *capabilities and benefits at a market position* — on/off keys, or per-key velocity + poly-aftertouch, and so on. It does **not** mandate a button, sensor, or synth technology. Any construction that delivers a tier's certified features earns the tier: membrane, molded elastomer, force-sensing resistor, Hall-effect, optical, or something new. The mechanisms named later ("the reference design happens to use…") are one illustrative means, not the definition — leaving wide room for licensees to out-innovate the reference.

Ruggedness is deliberately *not* one of the two axes. It is a **parallel certification** — a modifier that layers onto a base tier — because durability is orthogonal to expression and hosting. Treating it as a tier would have forced mass-market buyers to pay for gig-proofing they don't need; treating it as a certification lets the buyers who need it pay for exactly it, on whichever tier they own.

This whole structure works because there is nothing proprietary underneath. Dynamic Tonality is published, open theory. So the platform's defensible assets are not secrets but **coordination**: the install base, the brand, the certification suite, and the certified OSC namespace that ties them together. Openness at the bottom of the stack is not a leak to be plugged — it is the fuel.

## The base ladder, bottom to top

| Tier | Sensing | Motion | Connector | Hosts synths? | FOB / unit | Retail (est) / role |
|---|---|---|---|---|---|---|
| **The App** | touch + device motion | device sensors | (host device) | Yes (built-in DT synth) | **$0 (FOSS)** | free — demand engine |
| **Silver** | note on/off | 3-axis (core) | micro-USB | No (closed synth) | ~$20 (50k) | ~$59 — on-ramp; first buttons |
| **Gold** | + channel pressure | 6-axis (+gestures) | magnetic pogo | Yes (flashable) | ~$38 (50k) | ~$129 — mass-market platform |
| **Platinum** | + velocity + poly-AT | 9-axis (full set) | sealed pogo | Yes (cartridge) | ~$1,867 (batch 10) | ~$3,300 — expressive flagship |

Only two things climb the base ladder monotonically: **per-key sensing** (nothing → on/off → + channel pressure → + velocity + poly-aftertouch — i.e., how much expression lives *in the key*, on top of the universal thumbs-and-motion expression) and **hosting** (control-only → closed synth → flashable → swappable cartridge). Everything else is held constant on purpose, because the constant *is* the platform.

*On the price figures:* the dollar amounts are a **dated reference point** (the reference-design cost model at time of writing), not part of each tier's definition. Inflation, deflation, and component-cost curves will move them. What is durable is each tier's **market position** — Silver = impulse/education class, Gold = mass-market class, Platinum = boutique class — and the feature set it must deliver *at* that position. Read the tiers as "these features at this market position," with the absolute prices revised periodically in the cost model. (Take care not to draw the price band so tightly that it implicitly names a mechanism — "must cost what only technology X costs today" would smuggle construction back into the requirements through the price door.)

## MeloPresto Rugged — a parallel certification, not a tier

Ruggedness is earned, not tiered. **MeloPresto Rugged** is a modifier that layers the ruggedization delta onto an eligible base tier and is verified against its own spec (IP65 + a fixed MIL-STD-810H subset + a MeloPresto musician-abuse supplement covering beer, embers, and stick-bashing). Any tier that meets the eligibility floor — sealed connector, certification telemetry, replaceable-module construction — can pursue it; in practice Gold and Platinum. Silver is ineligible by construction (it keeps micro-USB as its cost floor).

| Modifier | On | Adds | FOB / unit | Retail (est) / role |
|---|---|---|---|---|
| **MeloPresto Rugged** | Gold | IP65 + 810 subset + supplement | ~$45 (50k) | ~$189 — the pro's daily driver |
| **MeloPresto Rugged** | Platinum | same, boutique build | ~$1,946 (batch 10) | ~$3,600 — gig-ready flagship |

The cost of ruggedizing is small in relative terms — a few dollars of FOB on Gold, and a rounding error on Platinum — but it is *chosen*, so the lean mass-market Gold stays lean for the buyer who plays at home, and the gigging pro pays for exactly the sealing, drop-proofing, and endurance they will actually stress. This mirrors the platform's core discipline: **conformance vs. quality, expression vs. durability — keep the orthogonal things orthogonal.**

## Motion is universal; the gesture set grows

Every tier — the free app included — carries motion sensing, and every tier uses the **same core mapping of motion-gestures to effects** (the canonical one being tilt driving the Dynamic Tonality tuning-bend). What changes up the ladder is *how many* gestures are available, because the sensor grows richer: Silver's 3-axis accelerometer gives the drift-free core tilt set; Gold's 6-axis IMU adds rotation-rate gestures; Platinum's 9-axis fused IMU adds absolute heading for the full set; the app uses whatever its host device exposes. A player's core gestures transfer intact across every body they will ever own — a higher tier simply offers more, never something *different*.

## The universal safety connector

Every tier except Silver uses the **magnetic pogo connector** carrying both power and USB-MIDI. This is a safety decision, not a luxury: on an arm-worn instrument a snagged cable must never wrench the player's arm or rip out a soldered port. The magnet is tuned to break away (~5–12 N) — above normal cable sway, below any force that could hurt the player or the hardware — with the cable as the sacrificial element and the receptacle anchored to the shell. On MeloPresto Rugged builds it is additionally sealed to the IP rating. Because the instrument already carries BLE and/or an on-board synth, a breakaway drops at most an external feed, never the monitored sound. **Silver alone keeps micro-USB**, as the deliberate cost floor of the entry tier.

## Tier 0 — The App: the free, open-source jammer that fuels the rest

Below every physical tier sits one that ships no atoms: a **free, open-source jammer app** deliberately targeting **decade-old low-end devices**. It uses what those devices already have — a touchscreen for the button-field and the built-in motion sensors for the gesture set — and it includes a **Dynamic Tonality modal synth**, so it is a genuine *instrument*, not merely a controller. It emits the **same certified OSC and MIDI/MPE** as every hardware tier.

Its job is demand generation, and it is the most important tier precisely because it earns nothing directly. Targeting old hardware is a deliberate land-grab: it removes every barrier — cost, shipping, platform, region — and puts the isomorphic layout, the muscle memory, and the felt experience of real-time tuning into the largest possible number of hands, making the layout a de facto standard by sheer ubiquity. And it sells the hardware by making its own limits felt: a touchscreen cannot be a play-by-feel button-field, and a phone cannot sense per-finger velocity or polyphonic pressure. Every player who falls in love with the layout in software runs into the ceiling of glass — and the physical jammers answer a desire the app itself created. Free at the bottom is not charity; it is the top of the funnel.

## The base tiers, and why each exists

**Silver** is the first object with real buttons — a physical, play-by-feel button-field you can navigate without looking, at an impulse price (the reference design uses a low-cost on/off key stack). Its own synth is closed, but it *emits* the certified OSC, so a ~$59 unit plugged into a phone drives the full platform. Off-platform as a host, on-platform as a controller: the bridge from software to hardware.

**Gold** is where the platform truly opens. A flashable synth chip makes the sound a software catalog rather than a fixed voice; channel pressure adds the first continuous expression a switch can't give; and it carries the safety pogo and an on-board synth with audio out. This is the lean, mass-market instrument the whole cost-engineering effort exists to serve — and the buyer who gigs adds MeloPresto Rugged on top rather than the whole market paying for it.

**Platinum** is the expressive flagship: per-key velocity and polyphonic aftertouch across every key in the field, a *physically swappable* synth cartridge (open synth hardware), a 9-axis motion set, and the sealed safety pogo (the reference design realizes the per-key sensing with force-sensing resistors, but any mechanism that delivers velocity + poly-AT qualifies). It is also the platform's development instrument — prototype an engine on a cartridge, then ship it as a flash to every Gold unit. A gigging professional adds MeloPresto Rugged; a studio player need not. The buyer pays for expression and openness, and both are real.

## One namespace, four roles

The certified MeloPresto OSC namespace is the spine, and it serves four roles with a single definition:

1. the internal chip-to-synth boundary on Gold and Platinum,
2. the cartridge protocol on Platinum,
3. the external instrument-to-host controller stream on every physical tier, and
4. the software instrument-and-controller in the app.

Notes travel as lattice coordinates `(nPeriods, nGenerators)`; temperament, tuning widths, and the Tone Diamond travel as live global state; and the synth — wherever it runs, in a phone or a cartridge — computes every partial's tempered frequency itself. That is Dynamic Tonality, spoken identically by every tier.

## Why this is a coherent business, not just a coherent architecture

The ladder is a funnel. The free app converts curiosity into fluency at zero friction and global scale. Fluency creates desire for real buttons, which Silver answers cheaply. Real buttons create desire for expression and for the synth ecosystem, which Gold answers. And the ceiling of Gold creates desire for velocity, polyphonic pressure, and open synth hardware, which only Platinum answers. Ruggedness cuts across all of it as an earned badge, not a rung — the gigging musician buys the tier their music needs and the durability their venue demands, independently. Each tier's limitations are the next tier's sales pitch, and none of them requires the player to abandon what they learned, because the layout, the gestures, the theory, and the language never change.

The moat is not Dynamic Tonality, which anyone may implement. The moat is the population of players who speak it on MeloPresto instruments, the brand that assures a synth will work and a rugged unit will survive, the certification suites that make those assurances true, and the namespace that lets one certified synth reach every one of them. Open theory at the core; proprietary coordination on top; a free instrument at the bottom pulling the whole ladder into the world.
