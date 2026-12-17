# Jammer — SILVER Button-Field Module — KiCad Schematic Spec

The repeating unit of the Silver reference design: **one hand's button-field = 2 row-pairs × 13 = 26 note-buttons**, on a rigid 2-layer PCB, instantiated **twice** (mirrored L/R) by the top sheet. On/off snap-dome note-buttons with a diode for each note-button for full NKRO, a printed graphic overlay for the finished surface, and a 12-way FFC to the core.

- **"Row-pair" = lattice grouping, *not* a board.** It names one octave (2 physical rows, 13 sites) *within* this single per-hand field PCB. The old row-pair-as-separate-module unit is gone: the whole hand's field is **one board**, which is cheaper than several row-pair boards (fewer boards to fab and handle, and no inter-board connectors/FFCs — those seams become free copper traces).
- **Matrix slice:** this field owns **7 rows × 4 columns = 28 sites** (26 populated). Rows are the shared bus; the 4 columns are this field's own (`COL0..3` left / `COL4..7` right, assigned by the top sheet).
- **Identical PCBs, mirrored mount.** Left/right differ only in firmware lattice sign (§4); do not spin two boards.
- **N variants:** the row-pair carries 13 sites at the baseline; the same artwork supports depopulating to fewer, or a wider row-pair, without a re-spin (populate fewer domes).

---

## 1. Per-site cell (the repeating note-button)

```
COLn ──┬───────────────┐
       │            [snap dome]      ← shorts COL pad to node when pressed
       │               │
      (open)         NODE ──▶|── ROWm     diode: anode=NODE, cathode=ROWm
```

- **Snap dome** (peel-n-place, metal): center contact = `NODE`, outer ring = `COLn`. Collapse shorts ring→center → connects `COLn` to `NODE`. Gives the crisp on/off event (Feel spec Clarity, switch-form: snap ratio ≥ 0.4).
- **Diode** `NODE→ROWm` (4-in-1 SOT-363 array, one array per 4 note-buttons): blocks reverse sneak paths so any chord reads cleanly (full NKRO).
- **Read direction:** top sheet drives `ROWm` low and reads `COLn` (pulled up). Pressed note-button: `COLn` pulled to `ROWm` through dome + diode.
- **Pad geometry:** dome-vendor footprint (center + ring), ENIG finish for reliable dome contact over life; keep `NODE` pour small to limit capacitance.

---

## 2. Matrix wiring within the field

- **Rows `ROW0..6` (7):** horizontal buses across the field; arrive on the FFC, common with the other field.
- **Columns `COL0..3` (4):** vertical buses; this field's own; leave on the FFC to the core.
- 7×4 = 28 intersections; **populate 26** (2 row-pairs × 13). Leave the 2 unused intersections unstuffed (no dome, no diode) — the column simply never sees them.
- Tie nothing extra: an unpopulated site is an open intersection and cannot ghost (no dome to close it).

---

## 3. Hierarchical pins (12-wire FFC)

| Hier pin  | Type     | Net (top sheet)                    |
|-----------|----------|------------------------------------|
| `ROW0..6` | input    | shared `ROW0..6` (both fields)     |
| `COL0..3` | output   | this field's `COL0..3` / `COL4..7` |
| `GND`     | power_in | `GND`                              |

Rows in, columns out, plus ground. No power rail needed on the field (domes are passive; pull-ups live on the core).

---

## 4. Site → lattice map (the isomorphic layout)

Each site is a fixed **lattice coordinate `(nPeriods, nGenerators)`** from Re0 — the field carries no pitch, only geometry. Firmware turns coordinate into pitch (`refPitch + nP·Period + nG·Generator`).

- **Within a row-pair** (2 physical rows = one octave): the two rows are the two whole-tone runs of the Wicki layout, offset by one generator; the 13 populated sites span **nGenerators −6 … +6** (symmetric about Re) at that row-pair's period.
- **Two row-pairs stacked** = two adjacent periods: `nPeriods = p` and `p+1`.
- **Chirality:** the **LEFT** field negates `nGenerators` in its site table; the RIGHT field uses them directly. Same PCB, opposite sign — this is why one board serves both hands.

The exact (row,col)→(nP,nG) table lives in firmware as a 28-entry map (26 used); the PCB only guarantees a stable, documented intersection-to-site assignment so that map is fixed.

---

## 5. Mechanical / feel (per the Feel spec)

- **Clarity (switch-form):** dome selected for snap ratio ≥ 0.4 ⚑ and a sharp tactile slope — unmistakable on/off.
- **Consistency:** dome + pad process controlled so actuation force holds ±5% FS across the field and ±3% press-to-press ⚑; ENIG + dome plating chosen for drift ≤ 5% over the endurance count.
- **Findability:** overlay embossed per site with a tactile cap profile; the two "home" sites per hand get a distinct texture (concertina-style) so fingers locate position without looking.
- **Overlay:** printed graphic + emboss laminated over the dome layer; perimeter bonded to the field for a splash-tolerant seam (base Silver is not IP-rated — that is the parallel Rugged cert, not applicable to Silver's micro-USB build).

---

## 6. DFM / populate order

1. **Bare field + domes + diodes for one row-pair (13 sites);** verify each note-button closes and each diode blocks (NKRO on a worst chord of 6 note-buttons) *before* laminating the overlay.
2. **Second row-pair;** NKRO over all 26 note-buttons on the field.
3. **Laminate overlay;** re-verify actuation force and snap ratio against the Feel-spec bands on a sample.
4. **FFC to core;** integrate per the top-level spec §7.
5. **Mirror for the opposite hand** (same board, flip mount); confirm firmware sign flip yields the correct pitches.
