# Jammer Shujaa Browser Prototype Specification

**Version:** 0.1 **Date:** 14 June 2026 **Status:** Historical prototype contract; retained for design evidence, not production architecture

---

## 1. Purpose

The Jammer Shujaa browser prototype is a local, browser-based proof of concept for the Jammer Shujaa gameplay loop.

It is not the production four-platform product. Its job is to make selected musical and game ideas testable quickly on a laptop:

- a scrolling MeloPresto-style staff / lattice-roll playfield,
- piano-roll note bars moving toward a fixed now-line,
- keyboard-driven note input standing in for a jammer button-field,
- timing and duration scoring,
- simple synthesized backing and live note audio,
- prototype song loading from local JSON files.

The prototype should stay small, inspectable, and easy to run from the project folder. It exists to answer design questions before the iOS/Android phone instrument and macOS/Windows companion are implemented.

---

## 2. Relationship to the Production Spec

The production product is specified in:

- `Specs/JammerShujaa_Spec.md`
- `Specs/JammerShujaa_NLSpec.md`

This browser prototype is a temporary implementation aid, but the Jammer Shujaa game code is canonical. When production game code exists for a behavior, the browser prototype should reuse that code directly or wrap it thinly rather than reimplementing a parallel version.

Canonical shared behavior includes, where practical:

- song/package parsing and validation,
- MeloPresto lattice, canonical note-class names, temperament, and key/mode mapping,
- button-field geometry and note-to-button mapping,
- timing windows, scoring, streaks, multipliers, and star calculation,
- song state machine and count-in behavior,
- difficulty interpretation,
- reusable staff-rendering math.

The browser prototype may diverge only when the divergence is explicit, localized, and useful for iteration or browser-host constraints.

Most importantly:

- The production app has strict GamePlayer Mode and Staff Mode separation for scored song gameplay.
- The browser prototype may show the staff and the keyboard stand-in on one page.
- The production app uses touchscreen WHOBAWI input.
- The browser prototype uses a laptop keyboard as an input stand-in.
- The production app uses canonical `.melosong` songs.
- The browser prototype may load a minimal `.melosong` fixture subset while the canonical parser and validator mature.
- The production app targets low-end Android hardware.
- The browser prototype targets a modern desktop browser.

Reasonable and practical divergence cases include:

- **Input host:** QWERTY keyboard, mouse, or browser touch stand-ins may replace the Android touchscreen WHOBAWI surface for desktop testing.
- **Display host:** A single browser page may combine Staff Mode and GamePlayer Mode stand-ins for inspection, even though production keeps modes separate.
- **Audio host:** Web Audio may host the output callback and device connection, but playable synthesis should come from the shared Rust-backed engine rather than a separate JavaScript synth.
- **Storage and loading:** Local file input, folder picking, and lightweight fixture files may remain browser-specific, but `.melosong` parsing and validation should converge on the canonical parser as it becomes available.
- **Diagnostics:** Browser-only overlays, debug controls, slow-motion playback, and inspection tools are acceptable when they help test the canonical game behavior.
- **Performance target:** The browser prototype may prioritize inspectability over Android low-end optimization, while avoiding algorithmic choices that contradict the canonical game model.

Any behavior invented in the prototype must be re-evaluated before promotion into the production Android spec or canonical game code.

---

## 3. Prototype Goals

### 3.1 Core Gameplay Loop

The browser prototype must support this loop:

1. User loads a local folder containing `.melosong` files.
2. User selects a song and difficulty.
3. User starts the song.
4. Prototype plays a one-measure count-in.
5. Notes scroll right-to-left toward a fixed now-line.
6. User presses the matching laptop key when a note reaches the now-line.
7. User holds the key for the duration of the note bar.
8. Prototype awards timing points, duration bonus, streaks, multiplier, and final stars.

### 3.2 MeloPresto Learning Value

Even as a rough prototype, the browser version must preserve the important MeloPresto learning shape:

- Notes are labeled from the selected note-label pack.
- The keyboard stand-in uses a Wicki-Hayden style isomorphic layout.
- The same finger pattern works after key rebasing.
- The staff aligns note bars with an in-staff button-field visualization.
- Diatonic notes, tonic notes, and chromatic spellings are visually distinguishable.

### 3.3 Fast Iteration

The prototype must remain easy to edit and inspect. A single-file HTML/JS/CSS implementation is acceptable only while canonical game code does not yet exist for the relevant behavior. As the Android/game codebase becomes real, reusable logic should move into shared modules or generated artifacts that the browser can consume. Browser-only code should mostly be the host shell: DOM, Canvas/WebGL, Web Audio adaptation, file loading, diagnostics, and input stand-ins.

---

## 4. Non-Goals

The browser prototype does not need to implement:

- Android GamePlayer Mode / Staff Mode role discovery.
- Two-phone networking.
- Chromecast or Miracast casting.
- Touchscreen WHOBAWI hit testing.
- Full modal-synthesis fidelity.
- Motion-sensor expression.
- Full canonical `.melosong` packaging.
- Cloud transcription.
- Player profiles.
- Persistent leaderboards.
- Production-grade visual design.
- Low-end Android performance targets.

These remain production concerns unless explicitly promoted into the prototype.

---

## 5. Runtime Target

### 5.1 Browser

Target a modern desktop browser with:

- Canvas 2D rendering.
- Web Audio.
- local file input.
- folder selection via `webkitdirectory` where available.

The current prototype is optimized for a Mac laptop keyboard. Other desktop keyboards may work, but Mac layout is the reference.

### 5.2 Execution Model

The prototype should run as a local HTML file from the workspace, without a build step. If browser security restrictions require a local web server later, that should be documented, but it is not currently required.

---

## 6. Screen Model

The prototype page has one screen with three functional regions:

1. **Controls** - folder picker, song selector, difficulty selector, backing toggle, metronome toggle, start/restart buttons.
2. **Staff canvas** - scrolling staff / lattice-roll display, score-relevant visual feedback, count-in overlay.
3. **Keyboard stand-in** - laptop-keyboard visualization of the playable Wicki-Hayden grid.

This combined screen is acceptable only for the browser prototype. It must not be treated as precedent for the production app's one-screen-one-purpose invariant.

---

## 7. Input Model

### 7.1 QWERTY as jammer Stand-In

The prototype maps physical keyboard codes to a 4-row by 10-column Wicki-Hayden-like grid:

- Bottom row: `Z X C V B N M , . /`
- Home row: `A S D F G H J K L ;`
- Q row: `Q W E R T Y U I O P`
- Number row: `1 2 3 4 5 6 7 8 9 0`

The mapping is by physical key code, not typed character.

### 7.2 Musical Directions

The keyboard stand-in preserves these structural relationships:

- right one key = `+M2`,
- up-and-left = `+m4`,
- up-and-right = `+M5`,
- two rows straight up = `+P8`.

### 7.3 Per-Song Rebasing

On song load, the keyboard is rebased so:

- `T` is `Do_0`,
- `Y` is `Re_0`.

For a C Do-mode song, `T` plays C and `Y` plays D in the prototype's 12-edo (the tuning that divides the octave into 12 equal steps) audio realization. For songs in other keys, those physical keys remain `Do_0` and `Re_0`, preserving the MeloPresto note-invariance demonstration.

### 7.4 Live Note Audio

Pressing a mapped key should trigger immediate Web Audio sound. Releasing it should stop the sound with a short release ramp.

This sound is a prototype oscillator voice, not a MeloPresto modal-synthesis voice.

---

## 8. Staff Display

### 8.1 Scroll Direction

Notes scroll right-to-left toward a fixed now-line near the left side of the staff.

The now-line is the hit zone. The note's left edge reaching the now-line represents note onset. The note's right edge passing the now-line represents release.

### 8.2 Meta Lane

A top meta lane should show compact song state:

- title,
- key and mode,
- time signature,
- effective BPM.

### 8.3 In-Staff Button-Field

The left side of the staff canvas contains a compact, sheared button-field visualization.

This visualization:

- shows only notes in the visible range plus musically useful nearby spellings,
- aligns each button center with its horizontal note lane,
- draws a note-line from each visible button center to the now-line,
- highlights upcoming note buttons about half a beat before their onset,
- is visual only and not clickable.

The in-staff button-field is meant to test the MeloPresto Sequencer idea that note lanes extend out of the button-field.

### 8.4 Note Lanes

The scrolling area should show horizontal lanes for visible note positions.

Tonic lanes receive stronger emphasis. Diatonic lanes receive lighter emphasis. Chromatic lanes may appear only when needed by the song or the visible range.

### 8.5 Note Bars

Each note renders as a horizontal bar:

- x position = onset and duration,
- y position = pitch lane,
- width = duration,
- label = display label from the selected note-label pack when there is room.

Natural notes use smooth rectangular bars. Sharp-spelled notes use a sawtooth top edge. Flat-spelled notes use a sawtooth bottom edge.

### 8.6 Beat and Measure Markers

The staff should draw:

- thin vertical beat markers,
- stronger vertical measure markers.

Markers must scroll in the same time coordinate as the note bars.

---

## 9. Timing and Audio Clock

The Web Audio clock is the master timing source.

During gameplay:

- song time is derived from `audio.currentTime`,
- visual scroll position derives from song time,
- count-in timing derives from the effective tempo,
- backing notes are scheduled relative to the same audio clock.

The prototype should avoid independent visual and audio clocks drifting apart.

---

## 10. Song Loading

### 10.1 Folder Loading

The prototype loads songs from a user-selected local folder. It scans for files ending in `.melosong`.

The reference folder is:

- `Songs/`

### 10.2 Browser MVP Song Subset

The browser MVP may accept a lightweight `.melosong` subset for fixture-driven iteration. That subset is not a separate production format; it is the smallest currently implemented slice of the canonical `.melosong` container.

Required fields:

```json
{
  "format_version": 2,
  "song_id": "unique-id",
  "title": "Song Title",
  "artist": "Artist Name",
  "duration_ms": 30000,
  "tempo_bpm": 100,
  "time_signature": [4, 4],
  "key": "C",
  "mode": "Do",
  "license": "Public Domain",
  "difficulty_levels": {
    "easy": {
      "notes": [
        {
          "onset_ms": 0,
          "duration_ms": 500,
          "canonical_note_class_name": "Do",
          "octave": 0,
          "velocity": 96
        }
      ]
    }
  }
}
```

### 10.3 Note Fields

Each note contains:

- `onset_ms` - note onset from song start.
- `duration_ms` - note duration.
- `canonical_note_class_name` - MeloPresto canonical note-class name. Display labels come from SDK note-label packs.
- `octave` - MeloPresto prototype octave offset relative to the central tonic.
- `velocity` - optional MIDI-style velocity value used only for prototype volume.

### 10.4 Format Boundary

Any browser-only field must either be promoted intentionally into the canonical `.melosong` schema or remain a local test-fixture concern that is stripped before canonical exchange. The browser should not grow a second song model beside `.melosong`.

### 10.5 Mode Support

The current prototype corpus uses Do-mode. The `mode` field should be displayed, but full non-Do-mode playback, spelling, and keyboard-rebasing behavior is not required for version 0.1.

Future prototype work may add true mode-aware mapping once the staff renderer moves closer to the lattice-native model.

---

## 11. Difficulty Handling

The prototype may support any subset of the production difficulties:

- `easy`,
- `medium`,
- `hard`,
- `expert`.

If a selected difficulty is unavailable, the prototype may fall back to `easy`.

The current prototype scales tempo by difficulty:

| Difficulty | Tempo Scale |
|---|---:|
| Easy | 0.70 |
| Medium | 0.85 |
| Hard | 1.00 |
| Expert | 1.00 |

It also scales hit-window tolerance:

| Difficulty | Hit-Window Scale |
|---|---:|
| Easy | 2.00 |
| Medium | 1.50 |
| Hard | 1.00 |
| Expert | 1.00 |

These are prototype choices, not production scoring commitments.

---

## 12. Scoring

### 12.1 Timing Windows

Base timing windows:

| Category | Base Tolerance | Base Points |
|---|---:|---:|
| Perfect | +/- 30 ms | 100 |
| Great | +/- 60 ms | 75 |
| Good | +/- 100 ms | 50 |
| Miss | outside Good or wrong pitch | 0 |

The active tolerance is multiplied by the difficulty hit-window scale.

### 12.2 Streak Multiplier

Streaks increase the score multiplier:

| Streak | Multiplier |
|---:|---:|
| 0-9 | 1x |
| 10-29 | 2x |
| 30-49 | 3x |
| 50+ | 4x |

A miss resets the streak.

### 12.3 Duration Bonus

After a successful hit, releasing the key awards a duration bonus:

- full bonus = 50 percent of the note's base points,
- scaled by how long the key was held,
- keyed to 85 percent of the note duration as the current prototype's hold target,
- multiplied by the current streak multiplier.

### 12.4 End-of-Song Stars

At song end, the prototype reports a 0-to-5 star result based on score as a fraction of theoretical maximum. Current thresholds:

| Stars | Threshold |
|---:|---:|
| 1 | 20 percent |
| 2 | 40 percent |
| 3 | 60 percent |
| 4 | 80 percent |
| 5 | 95 percent |

---

## 13. Audio

The prototype uses the shared Rust-backed synthesis path for playable audio. Web Audio is the browser device/output host, not an independent JavaScript synthesis engine.

### 13.1 Live Voice

Live keypresses enqueue MeloPresto note events into the shared synthesis engine, which renders short-attack voices with release behavior into the browser audio callback.

### 13.2 Backing Track

When backing is enabled, the prototype synthesizes the song's note array as backing audio.

This is not source-separated audio and not modal synthesis. It is only a timing and game-practice aid.

### 13.3 Count-In Click

When metronome count-in is enabled, the prototype schedules click sounds for the count-in measure.

---

## 14. Visual Feedback

The prototype should show immediate result feedback:

- Perfect = gold flash,
- Great = white flash,
- Good = gray flash,
- Miss = red flash.

Hit note bars should recolor according to hit category. Missed note bars should turn red.

The HUD should update:

- score,
- streak,
- multiplier,
- Perfect count,
- Great count,
- Good count,
- Miss count.

---

## 15. Behavioral Invariants for the Prototype

The browser prototype must preserve these invariants:

1. **Audio-clock lock.** Scroll position derives from the audio clock.
2. **Keyboard rebasing.** The same physical pattern remains the same solfa pattern across keys.
3. **Canonical spelling.** Authored MeloPresto canonical note-class names are respected when drawing and scoring notes.
4. **Canonical reuse.** Production Jammer Shujaa game code is the source of truth. The browser prototype reuses canonical logic whenever doing so is practical.
5. **Prototype boundary.** `.melosong`, QWERTY input, single-screen layout, and oscillator synthesis are prototype conveniences, not production commitments.
6. **Notation-first clarity.** The staff display must remain readable enough to evaluate the MeloPresto Notation idea.

---

## 16. Current Reference Implementation

The current implementation lives at:

- `JammerShujaa_Prototype.html`

The current sample songs live at:

- `Songs/CMajor_Scale_Drill.melosong`
- `Songs/Mary_Had_a_Little_Lamb.melosong`
- `Songs/Twinkle_Twinkle.melosong`

This spec should be updated whenever the prototype gains meaningful new behavior.

---

## 17. Open Questions

1. Which optional canonical `.melosong` fields may the browser MVP ignore while still preserving a valid canonical parse-and-validate path?
2. Should the staff renderer move from 12-edo MIDI-position math to direct `(period, generator)` lattice coordinates before the Android implementation begins?
3. Should the QWERTY keyboard stand-in keep rectangular keys, or should it move closer to WHOBAWI geometry for mouse/touch experiments?
4. Should the prototype grow a two-browser-window mode to simulate production GamePlayer Mode and Staff Mode networking?
5. Should the browser version become the official MeloPresto web demo, or remain an internal design sandbox?
