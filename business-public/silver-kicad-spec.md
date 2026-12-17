# Jammer — SILVER Reference Design — KiCad Schematic Spec

One realization of the **Silver tier** (on/off note-buttons, built-in non-flashable synth, USB, accelerometer, two thumb-sticks). The tier is defined by *features* (MeloPresto specs); this is *one means* of meeting them. Every part named here is a reference choice, not a requirement.

**Shape:** a compact **2-layer core PCB** in the wedge body, plus **one rigid button-field PCB per hand** (the whole hand's field on a single board — *not* row-pair sub-modules) on the angled side faces, each joined to the core by a **12-way FFC**. 52 note-buttons total = **2 row-pairs × 13 × 2 hands**, where "row-pair" is a lattice grouping (one octave), not a board. On/off sensing, **full NKRO** (per-note-button diode + scanned matrix). Built-in Dynamic Tonality modal voice (non-flashable). Emits certified **OSC + USB-MIDI** over micro-USB.

- **Tuning/temperament/transpose are software, above firmware** — no tuning controls on the board; the tilt gesture is the only live tuning-bend input.
- **BOM reconciliation:** this design refines the tier's illustrative BOM — the "membrane overlay" is realized as **snap domes on the field PCB + a printed graphic overlay** (crisp on/off, meets the feel spec's Silver Clarity ≥ 0.4); the two "membrane FFCs" are the two field-PCB FFCs; the per-note-button diodes are retained for NKRO. A pure printed-membrane matrix with direct shift-register sensing (no diodes) is an equally valid Silver realization.

---

## 1. Hierarchy

```
JimmySilver.kicad_sch (TOP)
├── MCU + Synth        (CH32V307 — RISC-V RV32IMAFC, FPU, USB-FS)
├── Power + USB        (LiPo, TP4056, LDO, micro-USB, switch)
├── Audio              (I2S DAC → buffer → 3.5 mm TRS)
├── Motion             (3-axis accel, I2C)
├── Thumb-sticks       (2× analog stick → 4 ADC, 2 click GPIO)
├── ButtonField (LEFT)    ButtonField.kicad_sch
└── ButtonField (RIGHT)   ButtonField.kicad_sch   ← same file reused, mirrored
```

Reference MCU **CH32V307** (FPU for the modal synth, USB-FS, ample GPIO/ADC, I2S). Alt: RP2040 (PIO scan + I2S; fixed-point synth). MCU choice is illustrative.

---

## 2. Note-button matrix — one 7×8 matrix, split across the two fields

52 note-buttons as **7 rows × 8 columns = 56 sites** (52 populated). **Rows are driven, columns are read.**

- **Rows `ROW0..ROW6` (7):** common to *both* fields (run to both FFCs). Driven one-at-a-time, active-low (push-pull or open-drain).
- **Columns `COL0..COL7` (8):** split **COL0..3 = LEFT field, COL4..7 = RIGHT field**. Read with pull-ups (MCU internal or 10 k external).
- **Per note-button:** `COLn ─[snap dome]─[diode: anode→dome, cathode→ROWm]─ ROWm`. The series diode blocks sneak paths → **full NKRO, any chord** (the whole point of an isomorphic instrument). Diodes are 4-in-1 SOT arrays on the field PCB.
- **Scan:** drive ROWm low, let others float/high, read all 8 columns; a pressed note-button pulls its column low through dome+diode. Cycle all 7 rows ≥ 1 kHz (Performance Spec S-SCAN). Debounce in firmware (no spurious make/break; Feel spec Clarity is mechanical, debounce protects it).

---

## 3. ButtonField sub-sheet — hierarchical pins (12-wire bus)

Same sheet instantiated twice; LEFT/RIGHT differ only in which columns and which lattice sign they carry.

| Hier pin   | Type     | LEFT net        | RIGHT net       |
|------------|----------|-----------------|-----------------|
| `ROW0..6`  | input    | shared `ROW0..6`| shared `ROW0..6`|
| `COL0..3`  | output   | `COL0..3`       | `COL4..7`       |
| `GND`      | power_in | `GND`           | `GND`           |

12 conductors per FFC (7 row + 4 col + GND). Rows are the shared bus; only the 4 columns differ per hand. **Chirality is firmware, not wiring** — the left field's lattice sign (nGenerators) is negated in software (§6); the two field PCBs are identical, mounted mirrored.

---

## 4. MCU pin map

| Function            | Pins | Notes |
|---------------------|------|-------|
| `ROW0..6`           | 7 GPIO | active-low row drive |
| `COL0..7`           | 8 GPIO | inputs, pull-ups enabled |
| Stick L X/Y, R X/Y  | 4 ADC | `SXL SYL SXR SYR`; series 1 k + 10 nF to GND at each |
| Stick click L/R     | 2 GPIO | pull-ups |
| Battery sense       | 1 ADC | `VBAT/2` divider |
| I2C (accel)         | 2 | `SDA SCL`, 4.7 k pull-ups |
| Audio I2S           | 3 | `BCLK LRCLK DIN` → DAC |
| USB                 | 2 | `USB_DP USB_DM` from micro-USB |
| Status LED / haptic | 1–2 | optional |

Comfortably within a CH32V307 LQFP64. Keep the 4 stick ADC lines short and guarded from the row-scan digital.

---

## 5. Shared nets, net classes, power tree

- **Power:** `VBAT` (LiPo) → TP4056 charge (micro-USB `VBUS`) → LDO `+3V3` (MCU, accel, DAC, domes' pull-up rail). Wide `VBAT`/`+3V3` fills; star ground; separate quiet analog ground pour under sticks + DAC, single-point tie.
- **Net classes:** `POWER` (wide); `USB` (`USB_DP/DM` ~90 Ω differential, short — FS is lenient but route as a pair); `I2C` (`SDA/SCL`, pull-ups); `MATRIX` (`ROW*/COL*`, standard digital); `ANALOG` (`SX*/SY*`, filtered, guarded); `AUDIO` (`I2S*` digital kept off the analog output; post-DAC analog star-grounded, away from row-scan).
- **Decoupling:** 100 nF at every IC power pin; bulk 10 µF at LDO out and at the DAC.

---

## 6. Firmware-facing notes (they shape the schematic)

- **USB = composite device:** class-compliant **USB-MIDI** (generic hosts) **+ USB-CDC** carrying SLIP-framed **certified OSC** (the MeloPresto namespace). One micro-USB, both interfaces (per the synth-interface spec §8). This is why the MCU must expose native USB-FS.
- **Pitch model — the lattice *is* the temperament.** Each site is a fixed lattice coordinate `(nPeriods, nGenerators)` from Re0; sounding/emitted pitch = `refPitch + nPeriods·Period + nGenerators·Generator(tempered fifth)`. Tuning = generator width, set live by the tilt gesture. No pitch is stored per note-button — only its coordinate.
- **Chirality:** LEFT field negates `nGenerators` in the site→coordinate table; hardware identical.
- **Motion → tuning-bend (shared core mapping):** 3-axis accel tilt drives the live generator width, the canonical MeloPresto core gesture, identical across tiers.
- **Built-in modal synth:** non-flashable DT modal voice, ≥ 4-voice polyphony (Performance Spec C-VOICE), action-to-sound ≤ 5 ms / jitter ≤ 0.5 ms (deterministic loop, no host). Emits OSC as a controller even though its own synth is closed (Silver is off-platform as a *host*, on-platform as a *controller*).
- **Instrumentation:** exposes the mandatory certification telemetry mode + gated injection over the OSC namespace (Performance Spec §8).

---

## 7. DFM / build order

1. **Core PCB bring-up:** MCU + power + USB; enumerate composite MIDI+CDC.
2. **I2C accel**, then tilt→generator mapping on the bench.
3. **One ButtonField:** populate one row-pair (13 sites), verify domes + diodes + NKRO on the worst chord before laminating the overlay.
4. **Sticks + battery sense** on ADC; filter/guard check.
5. **Audio:** I2S DAC → buffer → jack; verify SNR ≥ 70 dB / THD+N ≤ 0.5% (Performance Spec O-AUDIO). *If the ultra-low-cost PWM+filter path is used instead of the I2S DAC, it must be validated against these numbers — it is the cost floor, not a guaranteed pass.*
6. **Second ButtonField**, mirrored; NKRO over all 52 note-buttons + latency/jitter cert run.
