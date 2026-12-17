# MeloPresto Certified Synth Interface — Protocol Boundary + High-End Cartridge Pinout

**Scope:** Candidate interface for future MeloPresto hardware and hosted synthesizers. It is not the minimum compatibility contract for pre-existing controllers that support MeloPresto software.

**The one invariant:** there is a single logical socket — the *MeloPresto Certified Synth Interface* — and it is identical on both tiers.

- **Gold:** the synth chip is soldered down; the interface is board traces. Voices arrive by **flashing** (host → sealed pogo-USB/BLE-DFU → main SoC → synth).
- **Platinum:** the synth lives on a **swappable cartridge**; the interface is a connector. The cartridge is *also* flashable.

The connector defined below is the soldered interface made physical. **Certify once → runs flashed (low-end) or cartridged (high-end), no fork.** Anything that would make a synth behave differently across the two realizations is a spec violation.

---

## 1. Signal groups crossing the boundary

Four groups, same on both tiers:

1. **Control link** — the MeloPresto protocol: note events (as lattice coordinates), expression, and live tuning state, host→synth; status/ID/ack synth→host.
2. **Audio return** — synth renders and returns **digital I²S**; the codec/amp/jack live on the **main board** (fixed, consistent across all cartridges).
3. **Flash / boot control** — reset + boot-mode so the main SoC can force the synth into its bootloader and update it over the control link.
4. **Power, ground, presence/auth** — supply, sequenced ground, hot-swap detect, and a certification/ID secure element.

The main SoC is host/master for the control link and the I²S clock domain (its codec clocks everything). The synth is a data source, not a clock master.

---

## 2. Platinum cartridge connector — 20-pin (2×10), hot-swap keyed

Ground and power pins are **long** (make-first / break-last); signals **short**. Insert/remove is quiesced by firmware via `CARD_DET`.

| Pin | Name | Dir (SoC↔synth) | Group | Function |
|----|------|----|----|----|
| 1 | GND | — | Pwr | Long pin (mates first) |
| 2 | +3V3 | → | Pwr | Synth digital supply |
| 3 | +3V3 | → | Pwr | 2nd supply pin (current headroom for DSP/FPGA cartridges) |
| 4 | GND | — | Pwr | Return |
| 5 | CTRL_TX | → | Control | MeloPresto protocol, host→synth (UART, ≥2 Mbps) |
| 6 | CTRL_RX | ← | Control | Status / ack / ID, synth→host |
| 7 | CTRL_FLOW | ↔ | Control | Optional flow-control / DFU-bulk handshake |
| 8 | GND | — | Pwr | Signal-return / shield between control and audio |
| 9 | I2S_BCLK | → | Audio | Bit clock (main-board codec is I²S master) |
| 10 | I2S_LRCLK | → | Audio | Word/frame clock |
| 11 | I2S_SD | ← | Audio | Rendered audio, synth→main (to codec/jack) |
| 12 | GND | — | Pwr | Audio return/shield |
| 13 | nRESET | → | Flash | SoC resets the synth (recoverable flashing) |
| 14 | BOOT/DFU | → | Flash | Boot-mode strap: force bootloader |
| 15 | ID_SDA | ↔ | Auth | I²C to cartridge secure element / ID EEPROM |
| 16 | ID_SCL | → | Auth | I²C clock |
| 17 | CARD_DET | ← | Auth | Presence (short pin: breaks first → quiesce) |
| 18 | RSVD | — | — | Reserved (future control lane / SPI upgrade) |
| 19 | RSVD | — | — | Reserved |
| 20 | GND | — | Pwr | Long pin (breaks last) |

*Notes:* audio return is **digital I²S only** in the certified baseline — no analog crosses the connector (keeps output quality identical across cartridges and matches the low-end's soldered path). A boutique cartridge wanting its own analog stage is a *non-baseline* vendor option and would use its own jack, not these pins. `MCLK` is intentionally absent: the main-board codec generates its own; the synth slaves to `BCLK`/`LRCLK`.

---

## 3. The protocol boundary — Open Sound Control, DT-extended

The control link speaks **Open Sound Control (OSC)**, SLIP-framed over the UART on-instrument (and trivially UDP off-instrument — §3.5). OSC is the platform-correct choice: its **address namespace *is* the certified API** (self-describing; versioned by adding addresses, not renegotiating a binary contract), its bundles carry **timestamps** (preserving event timing), and the *identical* stream can drive an off-instrument MeloPresto synth (plugin/app/desktop) unchanged.

The boundary is pushed all the way to the developer: the synth receives **lattice-coordinate notes + the full DT state** and computes or otherwise acts on partial **frequencies *and* spectral tempering** itself. Critically, **DT tempers timbre as well as tuning**, so the state has four parts — a single tuning message is *not* enough to be DT-native.

### 3.1 The four-part DT state (global; synth derives everything from it)

| OSC address | Args | Rate | Role |
|---|---|---|---|
| `/melo/temperament` | name, periodBasis, generatorBasis, commaSeq[] | on load / rare | **DT temperament** = rank-2 mapping (period, generator, **comma sequence**) fixing how each partial/prime maps into (period, generator) space — the "R-matrix." |
| `/melo/tuning` | periodWidth¢, generatorWidth¢, refPitchHz | streamed (live bend) | **Current widths** of period + generator, and Re0 reference. The continuously-swept coordinates. |
| `/melo/tonediamond` | regularity, harmonicity, richness | streamed (timbre morph) | **Tone Diamond values** — controls the trade-off between tuning regularity, harmonicity of timbre, and sensory dissonance; sets how far each partial is tempered toward the tuning and how rich the spectrum is. |

### 3.2 Notes + expression (per-voice hot path)

| OSC address | Args |
|---|---|
| `/melo/note/on` | voiceID, nPeriods, nGenerators, velocity |
| `/melo/note/off` | voiceID |
| `/melo/voice/pressure` | voiceID, value — poly aftertouch (high-end) |
| `/melo/chan/pressure` | value — mono channel pressure (low-end) |
| `/melo/program` | patchID |
| `/melo/sys` | "panic" \| "allNotesOff" \| "quiesce" \| "reset" |

### 3.3 Capability discovery + synth → host (OSCQuery)
Capability discovery uses **OSCQuery**, not a bespoke status message. Every certified synth publishes an **OSCQuery capability manifest** describing its address space — each method's type and range — plus the MeloPresto-required fields: `certID`, `protocolRev`, `maxPolyphony`, `maxModesPerVoice`, `retuneLatencyClass`, and `toneDiamondSupport`. The host queries this manifest at boot and caches it; the **certification test-bench queries the same manifest** to verify a synth's claims before a note is ever sent. This folds discovery, self-documentation, and the certification capability-manifest into one existing standard.

Runtime synth→host traffic is then just `/melo/ack` and `/melo/status`.

**Manifest transport:** on-instrument, the synth answers an OSCQuery request over the control link once at enumeration (SoC caches it); when the instrument is host-connected, the SoC re-serves that manifest to external tooling over the **standard OSCQuery channel (HTTP/WebSocket + JSON)** across the sealed USB/BLE path. Real-time control (§3.1–3.2) always rides the UART; discovery need not — it comes up at boot and on host connection.

### 3.4 What the synth computes
For a voice at lattice `(nP, nG)`:
`f0 = refPitch × periodRatio^nP × generatorRatio^nG`   (ratio = 2^(width¢/1200))
and each partial *i*:
`f_i = f0 × temperedRatio(i | temperament, tuning, tonediamond)`, amplitude-weighted by `richness`.
**Notes** come from `/note`, **pitch** from `/tuning`, partial **mapping** from `/temperament`, partial **tempering + richness** from `/tonediamond`. Move any of the four and the synth retunes *and re-timbres* every sounding voice — that is Dynamic Tonality, and it is why all four are on the wire.

### 3.5 Encoding / bandwidth / portability
OSC is **already a binary wire format** — arguments are binary and 32-bit-aligned; only the address pattern + type-tag string are strings, and on the hot path those are short and fixed (a dispatcher hashes them once). So no custom compaction is introduced: where address enumeration/aliasing is wanted it comes from the **OSCQuery** manifest (§3.3), not a private packing. Global state stays global, so per-voice traffic is only note on/off + pressure — comfortably within a ≥2 Mbps UART at control rate. On-instrument framing is **SLIP over `CTRL_TX/RX`**. Off-instrument, the same OSC (over UDP) plus OSCQuery (over HTTP/WebSocket) drives desktop/app synths — the certified boundary is transport-agnostic by construction.

---

## 4. Certification — a behavioral contract (pass/fail, implementation-agnostic)

A synth is `MeloPresto Certified Synth` eligible iff it measurably:

1. **Is DT-native:** accepts lattice-coordinate notes + `TUNING_STATE` and acts on DT-defined partials internally (rejects any build that needs only pre-computed Hertz (Hz) frequencies from a MeloPresto host). A modal synth may qualify, but modal synthesis is not mandatory; additive synthesis or another partial-aware implementation may also qualify.
2. **Passes the adversarial retune test:** under worst case — full rated polyphony × max modes × a **continuous fast generator bend *plus* simultaneous Tone Diamond morph** — it retunes *and re-timbres* all partials of all sounding voices within the tier's **retune-latency ceiling** with **zero audio dropout**. This is the single most important gate; a synth that lags here feels like the *instrument* is broken.
3. **Meets tier minimums:** polyphony × modes/voice at or above the tier floor — declared in its OSCQuery manifest (§3.3) and verified under load.
4. **Responds to excitation/damping** (velocity→excitation, pressure→mode damping/brightness) within the latency ceiling.
5. **Emits standard I²S** (sample rate/format/bit depth per spec).
6. **Is safely flashable:** accepts **signed images only** (this is how certification is *enforced technically*, not just contractually), with an A/B or fail-safe bootloader so a bad flash cannot brick a gigging instrument.

The certification suite (adversarial timing bench + signing toolchain + reference DT-modal engine as one executable reference for "correct") ships as the **MeloPresto certification SDK**. The suite is the brand's immune system: fund it like one.

---

## 5. Flash / DFU path — identical on both tiers

`host → sealed pogo-USB (or BLE-DFU) → main SoC → control link (synth held in bootloader via BOOT/DFU + nRESET) → synth`

- Gold: the control link is internal traces.
- Platinum: the control link is `CTRL_TX/RX` (+`CTRL_FLOW`) across the cartridge connector — which is exactly why `nRESET` and `BOOT/DFU` are on the connector. A pro never buys new hardware for a software fix.
- Signed images enforce "certified-only." Fail-safe bootloader guarantees recoverability. No open port is required — flashing rides the same sealed path as MIDI.

---

## 6. Gold vs Platinum realization

| | Gold (fixed-flashable) | Platinum (swappable) |
|---|---|---|
| Synth physical | Soldered chip | Cartridge module |
| Interface | Board traces | 20-pin connector (§2) |
| Get new voices | Flash (sealed USB / BLE-DFU) | Flash **or** swap cartridge |
| New *engine* (DSP/FPGA/analog) | No (fixed silicon) | Yes (new cartridge) |
| Control protocol | **Identical (§3)** | **Identical (§3)** |
| Certification suite | **Identical (§4)** | **Identical (§4)** |
| Audio path | Synth → I²S → main-board codec | Synth → I²S → main-board codec |

**Rule:** the connector must expose *nothing* that changes synth behavior versus the soldered case. Same protocol, same signing, same tests — one realized in solder, one in a connector. Certify once, run everywhere.

---

## 7. Electrical / hot-swap notes

- **Power sequencing:** long GND pins (1, 20) mate first / break last; `+3V3` mid-length; signals shortest. `CARD_DET` (17) is a short pin so removal is detected *before* signal/power break — firmware issues `Quiesce`, mutes audio, and parks the link.
- **Current:** two `+3V3` pins give headroom for a beefier DSP/FPGA cartridge; budget the main-board regulator for the highest-power certified cartridge class.
- **Signal integrity:** keep `I2S_*` and `CTRL_*` short and ground-referenced (pins 8, 12 are the adjacent returns); the link is deliberately full-speed-class, not high-speed, so a modest connector is fine.
- **Auth vs. lockout:** `ID_SDA/SCL` secure element authenticates a genuine cartridge for UX/anti-counterfeit, but **certification is enforced by signed firmware**, not by refusing to boot on ID alone — keep the platform open to legitimate developers, closed to unsigned code.

---

## 8. External OSC emission — every tier is a platform controller

Every jammer — **including Silver with its closed, non-flashable synth** — emits the **same certified OSC namespace (§3)** to a connected host over USB (and BLE where present). So any jammer can drive off-instrument `MeloPresto Certified Synth` implementations (phone, tablet, desktop), independent of whether it can *host* synths internally.

**Transport:** a composite USB device — standard **USB-MIDI** (generic DAW compatibility: note on/off, controls as CC) **+ USB-CDC serial carrying SLIP-framed OSC** (the full MeloPresto namespace). Costs firmware only; the USB connector is already present on every tier.

**Silver's dual identity:** its built-in synth is closed (off-platform as a *host*), but as an OSC *source* it is fully on-platform. Plugged into a phone/desktop running a certified synth, a ~$59 Silver drives the entire expressive platform — bounded only by what it can *sense*. It emits `/melo/note/on {nP,nG}`, tilt-derived `/melo/tuning`, and control-mapped `/melo/tonediamond`, but **no velocity and no pressure** (fixed velocity, pressure omitted). That is the conversion funnel: buy cheap, taste the built-in voice, plug into the ecosystem, then upgrade to a tier that senses velocity/pressure and hosts platform synths on-board.

**Consequence — one namespace, three roles.** The identical certified OSC namespace is now:
1. the **internal chip↔synth boundary** (Gold/Platinum),
2. the **cartridge protocol** (high-end, §2–3),
3. the **external instrument→host control stream** (every tier, this section).

Certify the namespace once and it is simultaneously the synth API, the cartridge contract, and the controller output across the whole product line. That is the platform spine fully realized: the moat is this namespace + the brand + the certification suite — nothing proprietary underneath, everything coordinated on top.
