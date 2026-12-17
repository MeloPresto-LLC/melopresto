# MeloPresto Schema — MeloPresto Wire and File Format

*Living document. Started 3 May 2026.*

*The protocol and file format used by MeloPresto apps to communicate. Lattice-native (not MIDI-derived); OSC-compatible at the inter-device wire layer; JSON-serialized at the file layer; direct-struct on the in-process hot path. Companion to:*

- *`Theory.md` — foundational mathematical claims (especially §1.1: the vector is the interval).*
- *`Nomenclature.md` — terminology canon (NoteClass, PitchClass, intervals).*
- *`MeloPresto_Scales.md` — scale catalog and serialization conventions.*
- *`Libraries.md` — typed crate architecture this protocol calls into.*

---

## 1. The architecture: three concrete layers, one event model

MeloPresto Schema defines an abstract event model with three concrete representations, chosen per runtime context:

| Layer | Encoding | Hot path? | Critical cost |
|---|---|---|---|
| **In-process** (UI ↔ MeloPresto Synth, same device) | C/C++/Rust event struct passed via lock-free queue | Yes | Allocation, GC pauses, lock contention |
| **Inter-device** (MeloPresto Jammer-phone ↔ MeloPresto Sequencer-phone, gaming-laptop sharing) | OSC over UDP | Network-bound | Network latency dominates |
| **File storage** (saved sequences) | JSON with OSC-style addressing | Cold | Disk I/O dominates; readability matters |

The shared abstract event model: every event has a kind (note-on, note-off, set-tuning-generator, …) and typed fields (lattice coordinates, velocity, timestamps, parameter values). All three layers carry the same logical events; only the encoding differs.

**Why three layers, not one.** An Android-8-low-end deployment target (per the conversation 3 May 2026) makes per-event allocation on the audio path a non-starter — the in-process hot path uses pre-allocated structs in lock-free ring buffers; OSC's serialization is reserved for inter-device wire and file storage where the cost is amortized over network or disk I/O.

## 2. OSC lineage and compatibility goal

The wire protocol is **OpenSound Control (OSC)** — Matt Wright et al., CNMAT (1997 onwards) — with MeloPresto-specific address patterns. OSC is structurally aligned with what MeloPresto needs:

- **Typed arguments** (i = int32, f = float32, s = string, …) — no 7-bit-everywhere constraint.
- **URL-style address patterns** with namespace hierarchy (`/jims/global/...`, `/jims/player_NN/...`).
- **Bundles with timetags** (NTP-format) for scheduled execution.
- **Transport-agnostic** (UDP for low latency, TCP/WebSocket for reliability).
- **Mature library ecosystem** in C, C++, Rust, Java/Kotlin, Swift, JS, Python — full coverage of the MeloPresto deployment-target language list.

A MeloPresto Schema-compliant message is, when transmitted on the wire, a valid OSC message. Off-the-shelf OSC tools (TouchOSC, Open Stage Control, MaxMSP, SuperCollider, Reaper, Ableton, …) can route, log, and inspect MeloPresto Schema traffic without special tooling.

OSC, MIDI, and MIDI Polyphonic Expression (MPE) are coequal public controller/export surfaces. MeloPresto Schema remains Dynamic Tonality (DT)-native internally, but a certified jammer may still be used deliberately as a 12-edo (the tuning that divides the octave into 12 equal steps) controller at the boundary; that is a supported interop use, not a failure mode.

## 3. Why not MIDI internally

MIDI 1.0's note-number primitive is structurally wrong for MeloPresto: it's a 7-bit chromatic position assuming a 12-edo piano keyboard. Lattice positions in non-12-edo tunings can't be unambiguously identified by a MIDI note number; the rank-2 (P8, M5) lattice doesn't reduce to rank-1 except at β = 700. MIDI 2.0 and MPE both add per-note pitch fields that work around this, but they remain interop bridges rather than primary representations.

MeloPresto Schema is **lattice-native**: every event that names a note carries `(p8, m5)` lattice coordinates directly, with no MIDI translation step. MIDI appears only at the *boundary* — when importing legacy MIDI files or exporting to MIDI-aware DAWs — never inside the MeloPresto data model. See §10 below for the boundary spec.

## 4. Address scheme

Two top-level namespaces under `/jims/`:

- **`/jims/global/...`** — state shared across all players in a session. Tuning, Tone Diamond, scale, mode, tonic, reference frequency, tempo, time signature. Ensemble unity requires this state to be identical for every player — chords don't line up otherwise.
- **`/jims/player_NN/...`** — per-player state and events. Note events, synth preset, future per-player UI/display config (handedness, layout density, etc.). `NN` is a two-digit zero-padded integer (`player_01`, `player_02`, …, up to `player_99`). For solo sessions, `player_01` is the conventional default.

A future expansion may add reserved namespaces under `/jims/` for non-player roles — `master/`, `recorder/`, `transport/`, etc. The `player_` prefix on player addresses keeps them distinguishable.

## 5. Path-segmented `/set` action convention

Every "set this state" message uses path-segmented `/set` as the action component:

```
/jims/global/tuning/generator/set        ,f      700.0
/jims/global/tone-diamond/set            ,ffs    0.5  0.0  "major"
/jims/global/scale/set                   ,s      "M2 m2 M2 M2 M2 m2 M2"
```

The leaf path component is always `set`; the parent path is the parameter being set. This leaves room for future siblings (`get`, `observe`, `morph`, …) without restructuring the namespace.

## 6. Sentinel conventions for "leave unchanged"

Atomic multi-argument messages can carry sentinel values to indicate "this field doesn't update":

| Type | Sentinel | Meaning |
|---|---|---|
| `i` (int32) | `INT_MIN` | Field unchanged |
| `f` (float32) | `NaN` (IEEE 754) | Field unchanged |
| `s` (string) | `""` (empty string) | Field unchanged |

Example — update Tone Diamond's overtone slider only, leave fundamental and reverse-mapping unchanged:

```
/jims/player_01/tone-diamond/set    ,ffs    0.5    NaN    ""
```

The sentinel approach keeps single-message atomicity for parameters that change together, while allowing partial updates when the UI streams individual axes.

## 7. Locked event catalog

### 7.1 Note events (per-player)

```
/jims/player_NN/note/on         ,iif    p8 m5 velocity
/jims/player_NN/note/off        ,ii     p8 m5
```

- `p8`, `m5`: int32 lattice coordinates. Plenty of headroom; |M5| ≤ 10 in MeloPresto scope per `Nomenclature.md` §5.
- `velocity`: float32 in [0.0, 1.0]. No 7-bit MIDI inheritance; full float resolution.

**Voice-management convention.** Lattice position `(p8, m5)` is the voice key. A `note/on` allocates a voice for that lattice position; the matching `note/off` releases it. Repeated `note/on` at the same lattice position (re-press) stacks voices internally; the most recently allocated voice is matched by the next `note/off` (standard MIDI synth convention). For the prototype, this is sufficient; explicit voice IDs may be added later if per-voice expression on multiple instances of the same lattice point is needed.

### 7.2 Tuning state (global)

```
/jims/global/tuning/generator/set        ,f      700.0
/jims/global/tone-diamond/set            ,ffs    0.0  0.0  "major"
```

- `tuning/generator`: M5 generator value in cents. Constrained to syntonic VTR (≈ 686¢ to ≈ 720¢ per `Nomenclature.md` §6).
- `tone-diamond`: atomic three-parameter — `(overtone-tempering, fundamental-tempering, reverse-mapping)`. Overtone and fundamental are floats in [0.0, 1.0]; reverse-mapping is `"major"` or `"minor"`. Single message because the Tone Diamond is a single planar UI surface where all three parameters update together. See `Theory.md` for the structural framework and Milne's Tone Diamond work for the original Dynamic Tonality control-surface spec.

### 7.3 Musical state (global)

```
/jims/global/scale/set                   ,s    "M2 m2 M2 M2 M2 m2 M2"
/jims/global/mode/set                    ,s    "Do"
/jims/global/tonic-pitch-class/set       ,s    "C"
/jims/global/reference/freq/set          ,f    293.66
/jims/global/tempo/set                   ,f    120.0
/jims/global/time-signature/set          ,ii   4  4
```

- `scale`: a cyclic sequence of MeloPresto interval names, space-separated, summing to P8, serialized starting at Re. See `MeloPresto_Scales.md` for the full vocabulary, serialization rules, and catalog.
- `mode`: tonic syllable string ("Do", "Re", "Mi", "Fa", "So", "La", "Ti").
- `tonic-pitch-class`: the absolute-pitch identity onto which the tonic syllable is anchored. String: "C", "F#", "Bb", etc., in the active locale's PitchClass naming convention. Distinct from MeloPresto's structural NoteClass (M5 lattice coord) per `Nomenclature.md` §3.
- `reference/freq`: the frequency in Hz of lattice (0, 0) = Re. Usually derived from `mode` + `tonic-pitch-class` + the within-octave-tonic-shift rule (per `SessionLog.md` 2026-05-01); explicit override available when needed.
- `tempo`: BPM as float. Mid-piece tempo changes are bundled with their target timestamps.
- `time-signature`: numerator, denominator. Affects visual structure (bar markers in MeloPresto Sequencer / MeloPresto Staff), not synthesis.

**MeloPresto Synth's reference-pitch recomputation rule.** The reference frequency auto-updates *only* on `mode/set` and `tonic-pitch-class/set` events. Generator changes, Tone Diamond changes, scale changes, and synth-preset changes do *not* trigger reference recomputation. The auto-update applies the within-octave-tonic-shift rule: pick reference pitch such that the new tonic at OctaveNumber 0 plays in the scientific-octave-4 region. Relative-mode key changes (e.g., C major → A minor) result in the same Re pitch and so produce no audible reference shift; parallel-mode and other key changes do shift Re.

### 7.4 Per-player state

```
/jims/player_NN/synth/preset/set    ,s    "vibraphone"
```

- `synth/preset`: names a MeloPresto Synth preset by string. The preset is a separate artifact (a file or registered ID) containing the modal-synth's full parameter set — partial frequencies, amplitudes, decay envelopes, excitation model, spectral-alignment parameters, etc. MeloPresto Synth resolves the name and applies it to the named player's voice pool.

### 7.5 Future categories (deferred)

- **Aftertouch** — per-player. `/jims/player_NN/aftertouch/...`. Deferred per discussion 3 May 2026.
- **Expression CC** — per-player. IMU/motion-sensor mapping. The IMU-to-expression-parameter mapping is its own design space; not yet specified.
- **Transport events** — global. Play, pause, stop, scrub, set-position. Needed before any sequencer playback works; spec to follow.
- **Recording-mode events** — global. Start-recording, stop-recording, save-take.
- **Per-player UI/display config** — `/jims/player_NN/layout/handedness/set ,s "right"` and similar. Future expansions for left-handed layouts, ergonomic preferences, color preferences. The lattice is universal; the rendering can vary per player.

## 8. JSON file format

The file format serializes OSC bundles as JSON, with timetags expressed as floating-point seconds from the bundle's reference time. A `.jimseq` (or similar) file is essentially a sequence of OSC-bundle-equivalents in JSON form, with a header bundle establishing initial state and subsequent bundles carrying timestamped events.

Sketch of file structure (informal — schema TBD):

```json
{
  "format": "JiMSchema/JSON",
  "version": "0.1",
  "bundles": [
    {
      "time": 0.0,
      "messages": [
        {"address": "/jims/global/tuning/generator/set", "type": "f", "args": [700.0]},
        {"address": "/jims/global/tone-diamond/set", "type": "ffs", "args": [0.0, 0.0, "major"]},
        {"address": "/jims/global/scale/set", "type": "s", "args": ["M2 m2 M2 M2 M2 m2 M2"]},
        {"address": "/jims/global/mode/set", "type": "s", "args": ["Do"]},
        {"address": "/jims/global/tonic-pitch-class/set", "type": "s", "args": ["C"]},
        {"address": "/jims/global/tempo/set", "type": "f", "args": [120.0]},
        {"address": "/jims/global/time-signature/set", "type": "ii", "args": [4, 4]},
        {"address": "/jims/player_01/synth/preset/set", "type": "s", "args": ["vibraphone"]}
      ]
    },
    {
      "time": 0.0,
      "messages": [
        {"address": "/jims/player_01/note/on", "type": "iif", "args": [0, 0, 0.8]}
      ]
    },
    {
      "time": 0.5,
      "messages": [
        {"address": "/jims/player_01/note/off", "type": "ii", "args": [0, 0]},
        {"address": "/jims/player_01/note/on", "type": "iif", "args": [0, 1, 0.8]}
      ]
    }
  ]
}
```

The OSC address + type-tag-string + arguments triple is preserved exactly, so wire-form and file-form share their event semantics. A file can be replayed by emitting each bundle's messages over OSC at the bundle's time offset.

## 8.1 `.melosong` Harmonic Progression View

A `.melosong` file is the canonical song container for Jammer Shujaa, MeloPresto Jammer, and MeloPresto Learn. Its timed note events remain the authoritative performance data, while `MeloProgression` is the canonical harmonic-progression view extracted from or authored alongside those events.

MeloPresto distinguishes a musical work from its `.melosong` arrangements. A Canonical Scholarly MeloPresto Song Arrangement is the maximum-level arrangement for a work: it may contain the full source evidence, harmonic claim graph, competing interpretations, provenance, rights flags, and audit history needed for publication review and later derivation. Lower-level Leveled MeloPresto Song Arrangements are smaller files optimized for a declared player level; they contain the selected defensible path needed for offline use and must carry a derivation link back to the Canonical Scholarly MeloPresto Song Arrangement from which they were made.

The derivation link in a Leveled MeloPresto Song Arrangement must be stable enough to verify lineage without embedding the full scholarly payload. At minimum, it should identify the source work, the canonical scholarly arrangement, the canonical version or content hash, the derivation date, the declared target level, and the simplification policy used. Consumers may play a lower-level arrangement without fetching the canonical scholarly source, but publishing, auditing, upgrading, or reconciling alternate arrangements depends on that link.

`MeloProgression` records harmonic motion in MeloPresto structural terms: event onset and duration, chord root, chord tones, harmonic transition labels when known, and analysis metadata suitable for tonnetz display and MeloPresto Learn theory work. Roots and chord tones use lattice coordinates, not rendered labels or MIDI pitch classes.

The progression view may be explicitly authored, extracted by analysis tooling, or left absent. When absent, consumers must treat the song as having no verified harmonic analysis rather than inventing one during playback. When present, it is aligned to the same song timing and section boundaries as the note events, so a tonnetz view, lesson prompt, or game overlay can render harmonic motion without maintaining a separate sidecar file.

## 9. The audio pipeline (informational)

MeloPresto Schema events end at MeloPresto Synth, which translates them to audio samples for the platform's audio I/O layer (Oboe on Android, AVAudioEngine on iOS, Web Audio API in browsers, …). The pipeline:

```
MeloPresto Schema event (e.g., /jims/player_01/note/on iif p8 m5 velocity)
     ↓
MeloPresto Synth applies current state (β, Tone Diamond, etc.):
     fundamental_freq_hz = Re₀_freq × 2^((1200·p8 + β·m5) / 1200)
     mode_freqs[]        = (warped per spectral alignment)
     mode_amps[], decays[]
     ↓
modal-synth voice produces samples per audio-buffer callback
     ↓
mixer combines voices into stereo output buffer (float32)
     ↓
Oboe / AVAudioEngine / Web Audio writes buffer to device
     ↓
speakers
```

Oboe (and equivalents) sees only audio samples — no notes, no frequencies, no MeloPresto Schema events. MeloPresto Synth is the bridge. Conceptually MeloPresto Synth has two layers: an outer DT layer that accepts lattice, tuning, temperament, Tone Diamond, and expression inputs, and an inner Hertz (Hz)-based synthesis layer such as `dt-synth`. The internal Hz layer may be modal, but third-party `MeloPresto Certified Synth` implementations need not be modal; they may use additive or another partial-aware method if they accept and act on DT-defined partial inputs instead of merely consuming precomputed Hz output from the MeloPresto host.

Current implementation status is partial and code-backed: MIDI import tooling emits `JiMSchema/JSON` files, checked sample songs use `/jims/global/...` and `/jims/player_01/...` addresses, and `melo-api` exposes rank-2 data-transfer objects using `nPer` and `nGen` naming. Complete `.melosong` parsing, validation, and OSC namespace enforcement remain future work unless implemented by a later crate.

## 10. MIDI boundary spec (import / export)

MeloPresto Schema does not use MIDI internally, but supports MIDI as an import/export boundary for interop with non-MeloPresto tools.

### 10.1 Lattice → MIDI (export)

The conversion is straightforward in 12-edo, but the anchor for Re₀ (the lattice origin) depends on the active key — *not* a fixed MIDI 62 as a casual reading might suggest. In any active key with `tonic_syllable + tonic_pitch_class`, Re's MIDI number is:

> Re_MIDI = tonic_MIDI − (12 · P8_of_tonic_syllable + 7 · M5_of_tonic_syllable)

where the tonic syllable's lattice position is per `Nomenclature.md` §5: Do = (1, −2), Re = (0, 0), Mi = (−1, +2), Fa = (2, −3), So = (1, −1), La = (0, +1), Ti = (−1, +3). The tonic_MIDI is chosen to put the tonic in the middle-octave region (typically MIDI 60–71).

Worked examples:

| Key | Tonic syllable | Tonic PC | Tonic MIDI | Re_MIDI |
|---|---|---|---|---|
| C major | Do | C | 60 | 62 |
| F major | Do | F | 65 | 67 |
| G major | Do | G | 67 | 69 |
| A natural minor | La | A | 69 | 62 |
| C natural minor | La | C | 60 | 65 |
| D Re-mode | Re | D | 62 | 62 |

Once Re_MIDI is known, the lattice-to-MIDI formula in 12-edo is:

> MIDI_note = Re_MIDI + 12 · p8 + 7 · m5

Note that **relative-mode key changes (e.g., C major → A natural minor) leave Re_MIDI unchanged** — the lattice anchor doesn't shift, consistent with the within-octave-tonic-shift rule of `SessionLog.md` 2026-05-01. **Parallel-mode and other non-relative key changes do shift Re_MIDI** — e.g., C major → C natural minor moves Re from MIDI 62 (D) to MIDI 65 (F).

(Octave-numbering convention: per US Patent Application US 2008/0072738 A1, MIDI 60 = "C5" = middle C in MIDI's own octave naming; this is "C4" in scientific pitch notation. MeloPresto adopts MIDI's octave numbering throughout.)

For non-12-edo, two options:

- **MPE (MIDI Polyphonic Expression, 2018).** Each note gets its own MIDI channel from a pool; per-channel pitch bend encodes the cents deviation from the nearest 12-edo note. Widely supported.
- **MIDI 2.0 (2020).** Each note-on carries a 32-bit per-note pitch field; no pitch-bend workaround needed. Cleaner but adoption still limited.

MeloPresto Schema export should support both, selectable at export time.

### 10.2 MIDI → lattice (import)

12-edo MIDI files don't carry lattice spelling. The importer applies a **stack-of-fifths-anchored** spelling convention: for each MIDI note, pick the lattice point with smallest |M5| that produces the correct pitch class. Tie-break (M5 = ±6, the G♯/A♭ ambiguity) defaults to sharps (configurable).

The mapping is *key-aware*: the importer first determines `Re_MIDI` from the file's key signature (or any other available metadata) per the formula in §10.1, and then maps each MIDI note via:

1. `offset = MIDI_note − Re_MIDI`
2. `q = offset mod 12` (using floored modulo for negative offsets)
3. Look up `m5` from the canonical stack-of-fifths-anchored table:

| q | m5 | Solfa label | Concert pitch (when Do = C) | |---|---|---|---| | 0 | 0 | Re | D | | 1 | −5 | Me | E♭ | | 2 | +2 | Mi | E | | 3 | −3 | Fa | F | | 4 | +4 | Fi | F♯ | | 5 | −1 | So | G | | 6 | +6 (or −6) | Si (or Le) | G♯ (or A♭) | | 7 | +1 | La | A | | 8 | −4 | Te | B♭ | | 9 | +3 | Ti | B | | 10 | −2 | Do | C | | 11 | +5 | Di | C♯ |

4. `p8 = (offset − 7·m5) / 12` (always exactly divisible by construction)

The "Concert pitch" column shows the standard Do-anchored-at-C realization; in other keys, the lattice positions are the same but the Western-letter labels shift. Critically, the lattice-coordinate output (P8, M5) doesn't depend on the locale — only the surface labels do.

For MPE or MIDI 2.0 imports that carry per-note pitch information, the importer can use the pitch directly to disambiguate spellings without the stack-of-fifths heuristic. Implementation detail; the convention covers the legacy-MIDI-1.0 case where no pitch info is available.

The reference implementation lives in `tools/midi_import/midi_to_melody_melo_schema.py`, which also handles tempo / time-signature / key-signature meta events, melody-track identification (heuristic: track with lyrics > track with highest mean pitch), and full pipeline conversion to MeloPresto Schema/JSON.

---

## 11. Open design issues

- **Scale interval-name vocabulary expansion.** Standard MeloPresto interval names (M2, m2, A1, d2, A2, M3, m3, …) cover most scale cycles, but `FULL_MELO_CHROMATIC_21`'s pitch-order walk produces small intervals at the lattice edges that don't have established short names. Either extend the catalog (schisma, lesser-diesis, etc.) or allow lattice-vector notation (e.g., `(P8,M5)`) as a fallback in scale strings. See `MeloPresto_Scales.md`.
- **Per-player UI/display config namespace structure.** When the left-handed layout, density-adaptation UI, and similar per-player display configs land, the `/jims/player_NN/layout/...` namespace will need to grow. Specs to follow.
- **Schema validation.** JSON Schema for the file format; OSC address-pattern validation for the wire protocol. Worth specifying once the protocol is stable.

---

*Future work: see `NextSteps.md` for the MeloPresto Schema implementation in the MeloPresto portable-library suite (`melo-format` crate per `Libraries.md`), the MIDI boundary library, and the file-format-validation tooling.*
