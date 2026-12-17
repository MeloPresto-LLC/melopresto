# Jammer Shujaa — Natural Language Specification

**Version:** 1.0 (Competition NLSpec) **Date:** 27 February 2026 **Status:** Historical Android competition specification; not an implementation authority after the 2026-08-21 strategy revision. **Purpose:** Preserve the earlier prototype requirements and holdout-validation design. Before implementation, this document must be rewritten for the iOS/Android phone instrument and macOS/Windows companion architecture, Community Packs, and the Choral-first funnel.

---

## 1. Product Identity

**Jammer Shujaa** is an Android music game app. The name derives from Swahili: *shujaa* = hero (plural *mashujaa*; cf. Kenya's Mashujaa Day). The app is a rhythm game in the Guitar Hero tradition, but built on the MeloPresto (MeloPresto Music System) framework. Where Guitar Hero mapped all music to five colored buttons and five screen lanes, Jammer Shujaa uses a real isomorphic instrument and a real music staff. Nothing is dumbed down. The player learns real music while playing a game.

---

## 2. Core Concept

The game works as follows. Notes scroll across a music staff from right to left. When a note reaches a vertical hit zone near the left edge, the player must press the correct button on a separate touch-screen instrument (called a "jammer") at the correct time. Points are awarded for pitch accuracy and timing accuracy. The player holds buttons for the duration of each note. A streak of correct notes increases a score multiplier.

The instrument is not a toy. It is a full modal-synthesis engine running on a phone, with an isomorphic button layout, motion-sensor expression, and tunable temperament. A phone running the instrument is functionally a real digital musical instrument.

---

## 3. Single App, Three Runtime Modes

Jammer Shujaa is a single APK with three runtime modes. Every installed copy of the app can run in any mode.

### 3.1 GamePlayer Mode

The phone becomes the song-bound game instrument. The screen displays a full-screen isomorphic button-field in the WHOBAWI eye-shaped layout. The phone's audio engine produces instrument sound via modal synthesis. The phone's accelerometer and gyroscope provide expressive control. There is no game UI on this screen — no score, no staff, no menus. The player's fingers cover the screen; visual game feedback would be invisible and useless.

GamePlayer Mode is tied to a connected Staff Mode song session. Staff Mode chooses the song, sends the preset/key/mode/tuning/game-flow commands, and receives the player's note events for scoring.

### 3.2 Staff Mode

The phone (or a cast target) becomes the game display. The screen shows the scrolling music staff, score, streak counter, multiplier, and all game UI. There is no button-field and no instrument sound. Staff Mode exists solely to serve a connected GamePlayer Mode device. It has no standalone gameplay purpose.

### 3.3 Instrument Mode

The phone becomes a free-play jammer. The default Instrument Mode screen looks just like GamePlayer Mode: a full-screen WHOBAWI button-field with the same synthesis engine, touch behavior, Dynamic Tonality controls, and graceful hardware degradation. The difference is that Instrument Mode is not tied to a song, Staff Mode device, score, countdown, hit zone, or game clock. A jammist can noodle, practice, jam, test sounds, or simply play the instrument with one phone.

### 3.4 Rationale

One screen cannot serve both purposes. The button-field requires the full touchscreen for multitouch input. The staff requires the full screen for readability. Cramming both onto one display is not acceptable.

Instrument Mode is the one-phone case: it uses the button-field screen only, because there is no scrolling staff and no scored song session.

---

## 4. Display Configurations

The app supports one one-phone free-play configuration plus two scored-game configurations.

### 4.1 Configuration 0 — One Phone Instrument

One jammist opens Jammer Shujaa and chooses Instrument Mode. No second phone, cast target, song, score, or Staff Mode display is required. This is the default path when the user is alone with only one phone.

### 4.2 Configuration 1 — Two Phones

Two people each install Jammer Shujaa on their phones. They connect over WiFi or Bluetooth. One phone enters GamePlayer Mode; the other enters Staff Mode. They take turns — between songs, the phones swap roles so the other person plays.

### 4.3 Configuration 2 — Phone Plus Cast

One phone runs GamePlayer Mode. The Staff Mode display is cast to a Chromecast or Miracast-compatible TV, monitor, or tablet using Android's Presentation API. The phone renders the button-field locally while sending completely different visual content (the scrolling staff and game UI) to the cast target. Multiple people take turns on the same phone; the cast screen shows the staff for everyone.

### 4.4 Constraints

Configurations 1 and 2 require a GamePlayer Mode device. No player, no scored game. Staff Mode never runs without a connected GamePlayer Mode device. Configuration 0 is the exception because Instrument Mode is not a scored game session and has no Staff Mode dependency.

---

## 5. Player Profiles and Turn-Taking

The app tracks multiple player profiles. Each profile has a name and an optional avatar. Between songs (or between attempts at the same song), players swap who holds the GamePlayer Mode phone. The Staff Mode screen shows a "Next Player" prompt between turns. The incoming player selects their profile before the next song begins.

Each player's scores, star ratings, streaks, and song history are tracked independently. A per-song leaderboard ranks all players who have played that song on this device pair.

---

## 6. The Embedded Instrument Engine

### 6.1 Graceful Degradation

Instrument Mode and GamePlayer Mode include a modal synthesis engine that degrades gracefully to match hardware capability. On high-end devices (Tier 4), the engine is functionally complete, with no degradation. On the cheapest targeted devices (Tier 1), the engine runs with fewer partials, no velocity sensitivity, no aftertouch, and no motion expression — but the button-field geometry, the 1/2/3-notes-per-finger mechanic, and Dynamic Tonality are identical at every tier.

The app detects hardware at startup — RAM, CPU features, sensor inventory — and selects the appropriate tier automatically.

| Capability | Tier 1 (512 MB / A7) | Tier 2 (1 GB / A53) | Tier 3 (2 GB / A53) | Tier 4 (3 GB+ / gyro) |
|---|---|---|---|---|
| Synthesis | Modal, 9 partials | Modal, 16 partials | Modal, 24–32 partials | Modal, 32 partials |
| Dynamic Tonality | Full | Full | Full | Full |
| 1/2/3 notes per finger | Yes | Yes | Yes | Yes |
| Velocity | None (fixed) | Touch-area approx. | Touch-area approx. | Touch-area approx. |
| Aftertouch | None | None | Touch-area delta | Touch-area delta |
| Polyphony | 3–4 voices | 4–6 voices | 8+ voices | 8+ voices |
| Motion expression | None | Accel tilt (2–3 DOF) | Accel tilt (3 DOF) | Full 6-DOF (accel + gyro) |

### 6.2 Synthesis

The engine uses modal synthesis at every tier. A sampled instrument sound is analyzed into partials. Each partial is resynthesized by a biquad resonant bandpass filter. Frequencies are calculated from a tuning lattice defined by a generator interval (default 700 cents, range 686–720 cents on the syntonic continuum) and a period (default 1200 cents). The number of partials per voice scales with hardware: 9 at Tier 1, up to 32 at Tier 4. Nine biquad filters at 48 kHz require approximately 432,000 multiply-accumulate operations per second — less than 0.1% of a Cortex-A7 core — so even the cheapest phone can run modal synthesis. This eliminates any need for a non-modal fallback and keeps Dynamic Tonality functional at every tier.

### 6.3 Button-Field

The WHOBAWI layout is an eye-shaped hexagonal isomorphic button-field. Moving an interval or interval pattern across the field preserves its shape (interval-shape invariance). Changing the Reference Pitch or syntonic tuning preserves the note-buttons for a given passage (note invariance).

A single fingertip must be able to play 1, 2, or 3 notes depending on finger placement relative to button boundaries. This is a non-negotiable requirement at every hardware tier. It is achieved through button sizing (calibrated to finger width) and hit-detection geometry applied to the touch coordinate and touch radius — it requires only a capacitive touchscreen reporting position and contact area, which every Android 8+ phone provides.

Each button lights up on press.

### 6.4 Motion Sensors

Where available, the phone's sensors are mapped to expressive parameters. This capability degrades gracefully:

- **No sensors used (Tier 1):** Motion does not affect musical expression.
- **Accelerometer only (Tiers 2–3):** Tilt-based expression. Default mappings: tilt forward/back controls pitch bend; tilt left/right controls vibrato depth. These mappings are user-configurable.
- **Accelerometer + gyroscope (Tier 4):** Same tilt defaults as Tiers 2–3; additional rotation-based mappings are user-configurable, defaulting to "no effect."

On phones without a gyroscope (the vast majority of budget devices), rotation-based expression is simply unavailable.

### 6.5 Dynamic Tonality Parameters

Available at all tiers. The engine exposes the following real-time parameters:

- **Generator** (cents): the generating interval of the tuning lattice. Default 700¢. Range 686–720¢ for the syntonic continuum.
- **Period** (cents): the interval of equivalence. Default 1200¢ (octave).
- **Tone Diamond position**: a 2D control surface. X-axis controls timbre matching (how well partial frequencies align with the tuning). Y-axis controls intonation (how close the tuning is to just intonation for the current chord).
- **Primeness, Conicality, Richness**: timbral shaping parameters that control the relative amplitudes of partials grouped by prime-limit relationships.

### 6.6 Audio Requirements

- Primary API: AAudio (Android 8.1+) via the Oboe library (Tiers 3–4).
- Fallback: OpenSL ES (Android 8.0+) (Tiers 1–2, and as fallback on all tiers).
- Sample rate: 48 kHz.
- Buffer size: 128 samples (2.67 ms) on Tiers 3–4; 256–512 samples on Tiers 1–2 for stability.
- Latency targets: less than 10 ms touch-to-sound on AAudio (Tiers 3–4); less than 20 ms on OpenSL ES (Tier 2); less than 30 ms on OpenSL ES (Tier 1). Higher latency is acceptable on Tier 1 (up to 50 ms) given the hardware constraints.

---

## 7. The Scrolling Staff (Staff Mode Display)

### 7.1 Layout

The staff is a MeloPresto Staff rendered horizontally, scrolling right to left. At the left edge: the crescent clef, scale dots, and tonic indicator. A glowing vertical line near the left edge marks the hit zone. Note-indicators approach from the right.

### 7.2 Note Rendering

Note-indicators are displayed as piano-roll bars, not traditional notation. Each note-indicator is a horizontal rectangle. Its left edge marks the onset; its right edge marks the release. Its vertical position on the staff corresponds to its pitch. Its length is proportional to its duration. This is immediately intuitive: hold the button for as long as the bar is wide.

Diatonic (natural) note-indicators have smooth top and bottom edges. Sharp note-indicators have a sawtooth edge on top (smooth on the bottom). Flat note-indicators have a sawtooth edge on the bottom (smooth on top). The sawtooth teeth must be no less than one-third the height of the natural note-indicator's bar, and must fit within that bar height (not add extra height). This makes sharps and flats instantly distinguishable at a glance.

### 7.3 Visual Feedback

When the player hits a note:
- Perfect (within 30 ms): gold flash.
- Great (within 60 ms): white flash.
- Good (within 100 ms): gray flash.
- Miss (beyond 100 ms, or wrong note): red X and a distinctive "missed note" sound effect.

### 7.4 Supplementary UI

A thin top bar shows: current player name, score, streak counter, multiplier indicator, song progress. A thin bottom bar shows: song title, difficulty level, current tempo. These bars occupy no more than 15% of the screen combined. The remaining 85%+ is the scrolling staff.

### 7.5 Beat and Measure Markers

Thin vertical lines appear on the staff at beat intervals. Thicker lines appear at barlines. These help the player feel the rhythmic pulse.

### 7.6 Key and Mode Changes

Songs at Easy difficulty must include no key changes.

At Medium difficulty and above, if a song includes a key change, the staff announces the upcoming key change with a visual cue (e.g., a text overlay showing the new key, approaching from the right like a note-indicator). The player must perform the key-change gesture on the jammer at the correct time and to the correct key. If the player fails to perform the gesture (or performs it to the wrong key), it counts as a miss — and all subsequent notes are likely to be missed too, because the button-field is now in the wrong key. This strongly encourages the player to learn the key-change gesture. A brief instructional video demonstrating the key-change gesture should be accessible from the Practice Mode UI.

The key change is performed by the player, not sent automatically by Staff Mode. Staff Mode announces what key change is needed and when; the player executes it.

---

## 8. Scoring

### 8.1 Timing Windows

| Window | Tolerance | Base Points |
|--------|-----------|-------------|
| Perfect | ±30 ms | 100% |
| Great | ±60 ms | 75% |
| Good | ±100 ms | 50% |
| Miss | >100 ms or wrong pitch | 0% |

### 8.2 Duration Bonus

Holding a note for its full duration awards a bonus equal to 50% of the note's base points. Releasing early forfeits the bonus proportionally.

### 8.3 Streak Multiplier

Consecutive Perfect or Great hits without a miss build a streak. The multiplier escalates: 10+ consecutive = 2×; 30+ = 3×; 50+ = 4×. A miss resets the multiplier to 1×.

### 8.4 Star Rating

At song end, the total score maps to a 1–5 star rating. Thresholds are expressed as a percentage of the theoretical maximum score for that song at that difficulty level. Stars are awarded at 20%, 40%, 60%, 80%, and 95% of maximum.

---

## 9. Difficulty Levels

Four levels. Each is a filtered view of the same underlying note transcription.

| Level | Content |
|-------|---------|
| Easy | Melody only, simplified rhythm (quantized to eighth notes minimum), narrow pitch range (one octave), no chromatic notes, no key changes |
| Medium | Full melody rhythm, wider pitch range (two octaves), some passing tones, key changes where present |
| Hard | Full melody + harmony notes, full pitch range, ornaments and chromatic notes |
| Expert | Complete arrangement: melody + chords + bass, all notes, demanding timing. Requires two synchronized Jimmys in GamePlayer Mode (one per hand, left hand mirrored), enabling pianist-style two-handed play |

Expert contains the full transcription. Lower levels are derived by algorithmic thinning. Easy removes everything except the essential melody contour.

Expert difficulty is a qualitatively different experience from Easy/Medium/Hard. A complete arrangement with melody, chords, and bass simultaneously is not playable on a single jammer. Expert mode requires two phones in GamePlayer Mode (one per hand, the left-hand jammer displaying a mirrored button-field), connected to a single Staff Mode display. This is analogous to a pianist's two hands, a concertinist's two ends, or a bandoneonist's left and right manuals.

The Staff Mode display shows all Expert notes on the same single scrolling staff — there is no separation into "left hand" and "right hand" streams. As in piano performance, the division of labor between hands is the performer's choice, not the notation's. The `.melosong` file requires no hand-assignment metadata; the Expert array is simply a denser set of notes. Scoring accepts a correct note from any connected GamePlayer Mode device — it does not track which jammer played it.

---

## 10. Game Modes

### 10.1 Instrument Mode

One jammist, one phone, no required song. The phone behaves as a free-play jammer: full-screen button-field, live synthesis, Dynamic Tonality, presets, sensors where available, and no score or Staff Mode dependency. The default Instrument Mode screen is visually identical to GamePlayer Mode except that it is not tied to a song session. This is the mode for noodling, practicing, jamming, sound testing, and playing alone.

### 10.2 GamePlayer Mode

Standard scored song gameplay. One player uses a GamePlayer Mode jammer while a Staff Mode phone or cast display shows the scrolling staff, score, streaks, and game UI. Friends take turns between songs.

### 10.3 Practice Mode

The player can slow the song to any tempo between 50% and 100%. No scoring. Missed notes are highlighted in red after each pass. The player can set loop markers to repeat a section. A note-by-note mode advances the staff one note at a time, waiting for the player to play correctly before proceeding.

### 10.4 Performance Mode

No scrolling staff. The backing audio plays and the player performs from memory or improvises. Scoring is based on how well the performance matches the transcription, with tolerance for creative variation.

---

## 11. Audio System

### 11.1 Backing Track

During gameplay, a backing track plays in sync with the scrolling staff. The source depends on the song format:

- **Audio-backed songs (Tier 2 song format):** The original audio recording (OGG file) plays as the backing track.
- **Notes-only songs (Tier 1 song format):** The backing track is synthesized on-the-fly from the Expert note array using the device's modal synthesis engine. The sound quality depends on the hardware tier (9–32 partials), but gameplay is identical.

In Configuration 1, the Staff Mode device plays the backing track. In Configuration 2, the GamePlayer Mode phone plays the backing track locally (because the cast target may have perceptible audio latency).

### 11.2 Mixing Options

Four modes:
- **Full mix**: original recording at full volume, instrument plays on top.
- **Melody muted**: original with melody ducked or removed, instrument replaces melody.
- **Karaoke**: backing track only, instrument is the lead.
- **Instrument only**: no backing track, instrument alone.

Melody removal uses AI-based source separation and does not need to be perfect.

### 11.3 Synchronization

Staff scroll position is driven by the audio clock, not a separate timer. If audio stutters, the scroll stutters with it. They must never drift apart. Maximum allowable drift: 10 ms target, 20 ms acceptable.

In Configuration 1, the Staff Mode device plays the backing track and drives the scroll clock. It sends timing sync messages to the GamePlayer Mode device to align instrument output with the backing track.

In Configuration 2, the GamePlayer Mode phone drives both the backing-track audio and the cast display's scroll position via the Presentation API. Cast display latency of 50–100 ms is acceptable for the visual staff — the audio path stays entirely on the GamePlayer Mode phone, so cast lag does not affect gameplay timing.

---

## 12. Song Format

### 12.1 File Type

Songs are `.melosong` files — JSON containers bundling metadata and note transcriptions at all four difficulty levels, with an **optional** audio file reference. Two tiers:

- **Tier 1 (notes only):** No audio file. Backing track synthesized from Expert note array at playback. File size: 10–50 KB. Default for storage-constrained devices.
- **Tier 2 (notes + audio):** References an accompanying OGG audio file. File size: 3–5 MB including audio. Richer experience.

The app handles both transparently: if the audio file is present, play it; if absent, synthesize.

### 12.2 Metadata Fields

Each song file contains: format version, unique song ID, title, artist, duration in milliseconds, tempo in BPM, time signature, key, mode, temperament, generator value in cents, audio filename, SHA-256 hash of the audio file, creation date, creator username, license, and transcription provenance (method, source app, version, whether human-reviewed).

### 12.3 Note Fields

Each note contains: onset time in milliseconds from song start, duration in milliseconds, MeloPresto canonical note-class name (`Fe` through `Ty`), octave number, and velocity (0–127). Apps render those names through SDK note-label packs.

### 12.4 Difficulty Arrays

The file contains four arrays of notes, one per difficulty level. Expert is the complete transcription. Lower levels are algorithmically derived subsets.

---

## 13. Song Creation Pipeline

### 13.1 Purpose

Users create and share their own songs from audio recordings. This is a core differentiator — not just a curated library, but user-generated content.

### 13.2 Pipeline Steps

1. **Audio input**: user provides MP3, OGG, WAV, FLAC, or records from the microphone.
2. **Source separation**: AI-based separation isolates the melody from the mix, producing a clean melody track and a backing track.
3. **Pitch detection**: pitch-tracking extracts the melody's pitch contour from the separated track.
4. **Note segmentation**: the pitch contour is segmented into discrete notes with onset times, durations, and pitches.
5. **Pitch-to-name mapping**: detected pitches are mapped to MeloPresto canonical note-class names based on the detected or user-specified key and mode, then rendered through the selected note-label pack.
6. **Tempo and beat detection**: beat-tracking extracts tempo and beat grid. Notes are optionally quantized.
7. **Difficulty generation**: the Expert array is algorithmically thinned to produce Hard, Medium, and Easy arrays.
8. **Packaging**: note arrays, metadata, and audio reference are bundled into a `.melosong` file.

### 13.3 Where It Runs

Source separation is computationally intensive and runs in the cloud by default. Pitch detection and note segmentation are lightweight enough for on-device processing. A hybrid architecture is acceptable: upload audio, receive a `.melosong` file.

### 13.4 User Review

After auto-transcription, the user can review and edit the result in a visual editor that displays piano-roll note bars on the MeloPresto Staff synchronized with audio playback. The user can add, delete, move, and resize notes, adjust key/mode/tempo, and regenerate difficulty levels.

### 13.5 Sharing

Users share `.melosong` files via Bluetooth, messaging apps, email, or direct file transfer.

---

## 14. Communication Protocol

### 14.1 Roles

Staff Mode is the controller: it drives song selection, scoring, and game flow. GamePlayer Mode is the instrument: it plays notes and streams performance events.

### 14.2 Staff Mode → GamePlayer Mode Commands

- `LOAD_PRESET`: configure the instrument engine with a specific sound, key, mode, and tuning for the upcoming song.
- `GAME_START`: signal the instrument to enter game mode.
- `GAME_END`: signal game over, return to normal state.
- `SET_KEY`, `SET_MODE`: change key or mode mid-song (for songs with modulations).
- `SET_TEMPO`: change playback tempo (for Practice mode).
- `PLAYER_SWITCH`: notify that a new player profile is active.
- `TIMING_SYNC`: periodic clock synchronization.

### 14.3 GamePlayer Mode → Staff Mode Events

- `NOTE_ON`: a button was pressed. Includes canonical note-class name, octave, velocity, timestamp.
- `NOTE_OFF`: a button was released. Includes canonical note-class name, octave, timestamp.
- `KEY_CHANGE`: the player performed a key-change gesture.
- `SENSOR_STATE`: periodic sensor data for expressive parameter display (optional).

### 14.4 Transport

Primary: UDP over local WiFi. Fallback: Bluetooth RFCOMM. Discovery: mDNS.

### 14.5 Role Discovery

When two Jammer Shujaa instances discover each other on the network, both display a role-selection screen: "I'm the Player" / "I'm the Screen." One user taps Player, the other taps Screen. If both tap Player, the app prompts them to resolve.

Between songs, either user can tap "Swap Roles." The devices exchange modes. The swap completes in under 2 seconds.

### 14.6 Cast Discovery

When a GamePlayer Mode device detects a Chromecast or Miracast-compatible display, it offers to cast Staff Mode to it. On confirmation, the phone enters GamePlayer Mode locally and renders Staff Mode on the cast target. Song selection and all game UI appear on the cast screen.

---

## 15. Platform Requirements

Jammer Shujaa has a unified Hardware/OS Minimum (HOSM). Every Android 8+ phone can run Instrument Mode, GamePlayer Mode, and Staff Mode. The reference HOSM device is the **Safaricom Neon Kicka 4** (August 2018).

| Requirement | HOSM (Neon Kicka 4) | Recommended |
|-------------|---------|-------------|
| Android version | 8.1 (API 27) | 10+ |
| Screen size | 4.0 inches | 6+ inches |
| RAM | 512 MB (Android Go) | 2 GB+ |
| SoC | MT6580M, 4× Cortex-A7 | Cortex-A53+ with NEON |
| Network | WiFi b/g/n + Bluetooth 4.0 | WiFi |
| Storage | 4 GB total | 16 GB+ |
| Touchscreen | Capacitive (required) | Same |
| Sensors | 3-axis accelerometer | + gyroscope (for Tier 4 expression) |
| App size (excluding songs) | <50 MB | <80 MB |

The gyroscope is not required. It enables Tier 4 expression (rotation-based controls) but no budget phone under ~$130 sold in Africa includes one. Tiers 1–3 use accelerometer-only or no motion expression.

---

## 16. Performance Targets

| Metric | Target | Acceptable |
|--------|--------|------------|
| Staff rendering frame rate | 60 fps | 30 fps |
| Audio-to-visual sync drift | <10 ms | <20 ms |
| Note event latency (Player → Staff) | <30 ms | <50 ms |
| Touch-to-sound (Tiers 3–4, AAudio) | <10 ms | <15 ms |
| Touch-to-sound (Tier 2, OpenSL ES) | <20 ms | <30 ms |
| Touch-to-sound (Tier 1, OpenSL ES) | <30 ms | <50 ms |
| Song load time (notes only) | <1 s | <2 s |
| Song load time (with audio) | <3 s | <5 s |
| Role swap time | <2 s | <3 s |
| Cast setup time | <5 s | <8 s |
| Auto-transcription (cloud) | <60 s per song | <120 s per song |

---

## 17. UI/UX Principles

1. **Game-first aesthetic.** Bold colors, particle effects for streaks, satisfying visual feedback. This is a game, not a textbook.
2. **Dark theme.** Matches the instrument's performance screen.
3. **Responsive to small screens.** The MeloPresto Staff must be readable on a 4.0-inch phone (the HOSM screen size). Vertical zoom adjusts to screen size and song pitch range.
4. **Accessibility.** Colorblind-safe palette for hit feedback. Haptic feedback option for beat pulses.
5. **Social by default.** Turn-taking, player profiles, and leaderboards are front and center.
6. **Minimal during gameplay.** During active play, the Staff Mode screen shows the staff and thin status bars. No modal dialogs, no menus, no distractions.
7. **GamePlayer Mode and Instrument Mode show nothing but the button-field during play.** No score, no staff, no chrome. The player's fingers cover the screen; any UI would be invisible.

---

## 18. Home Screen

On launch, before connecting to another device or cast target, the app shows:

- Player profiles list with "Add Player."
- Instrument Mode: "Play Instrument" or equivalent primary action that opens the full-screen free-play jammer immediately.
- Connect options: "Find a Screen" (search for Staff Mode or cast target) / "Be the Screen" (enter Staff Mode, wait for GamePlayer Mode connection).
- Song library: browse, search, manage `.melosong` files.
- Create Song: launch the auto-transcription pipeline.
- Settings: network, audio, display, finger-width calibration.

---

## 19. Results Screen

After a song ends (shown on Staff Mode):

- Star rating with animation.
- Score breakdown: Perfect / Great / Good / Miss counts.
- Longest streak.
- Percentage of notes hit.
- Comparison to this player's previous best on this song.
- Per-song leaderboard showing all players.
- Buttons: "Retry," "Next Song," "Switch Player."

---

## 20. Behavioral Invariants

These invariants must hold at all times. They are not implementation suggestions — they are hard constraints.

1. **One screen, one purpose.** GamePlayer Mode and Instrument Mode never display game UI (score, staff, menus) during play. Staff Mode never displays the button-field. There is no hybrid mode.
2. **Note invariance.** The same song uses the same note-buttons when the game changes its Reference Pitch.
3. **Tuning invariance.** The same song can be played in any tuning on the syntonic continuum. Changing the generator value does not change the performance button layout, lattice note identities, or finger patterns. It does continuously transform MeloPresto Staff isotones so vertical distance remains proportional to tuned pitch.
4. **Isomorphic correspondence.** Every unique pitch has exactly one staff position and exactly one button position. The geometric relationship between two notes on the staff mirrors the geometric relationship between their buttons on the instrument.
5. **No standalone Staff Mode.** Staff Mode does not function without a connected GamePlayer Mode device. If the GamePlayer Mode device disconnects during gameplay, the game pauses and prompts for reconnection.
6. **Standalone Instrument Mode.** Instrument Mode must function with exactly one phone, no Staff Mode display, no song, no score, and no network connection. It is the default mode for a lone jammist who just wants to play.
7. **Audio-scroll lock.** In scored song gameplay, the staff scroll position is always derived from the audio clock. They never drift independently.
8. **Profile isolation.** Each player profile's scores, ratings, and history are stored independently. One player's session never modifies another player's data.
9. **Graceful degradation, not feature removal.** The engine adapts to hardware capability. Partial count, velocity sensitivity, aftertouch, polyphony, and motion expression scale with the device. But the button-field geometry, the 1/2/3-notes-per-finger mechanic, Dynamic Tonality, and all game-relevant behavior are identical at every tier. A kid with a $35 phone and a kid with a $150 phone play the same game with the same scoring — only the sound richness differs.
10. **Symmetric role capability.** Every installed copy of the app can run in Instrument Mode, GamePlayer Mode, or Staff Mode. There is no "player edition" or "screen edition."
11. **Sub-second feedback.** From the moment the player presses a button, they must hear the instrument sound within the latency target for their hardware tier (10 ms on AAudio, 20 ms on Tier 2 OpenSL ES, 30 ms on Tier 1 OpenSL ES). During scored song gameplay, the Staff Mode screen must show hit feedback within 50 ms.

---

## 21. What This Spec Does Not Include

This specification intentionally omits:

- **User scenarios and acceptance tests.** These are maintained as holdout validation and are not provided to the implementing agent.
- **Implementation architecture.** The spec describes behavior, not code structure. The implementing agent chooses languages, frameworks, libraries, and architecture.
- **Visual design assets.** Colors, fonts, icons, and animations are the implementing agent's responsibility, subject to the principles in §17.
- **Future extensions.** Multiplayer beyond turn-taking, community song library, video recording, and deeper MeloPresto Learn integration are out of scope for this version.
- **Server infrastructure.** The cloud transcription endpoint API is not specified here. The app must support cloud transcription, but the server is a separate deliverable.
- **Specific ML models.** The spec requires source separation, pitch detection, and beat tracking capabilities but does not mandate specific models or libraries.

---

## 22. Glossary

| Term | Definition |
|------|-----------|
| jammer | A phone running the MeloPresto instrument engine. Also the informal name for the MeloPresto Jammer app. |
| MeloPresto | MeloPresto Music System. The framework underlying all MeloPresto Suite apps. |
| MeloPresto Suite | The family of four MeloPresto apps: MeloPresto Jammer, MeloPresto Sound, MeloPresto Learn, Jammer Shujaa. |
| Instrument Mode | One-phone free-play mode: full-screen button-field, live synthesis, no song session, no score, and no Staff Mode requirement. |
| GamePlayer Mode | Song-bound game-instrument mode for scored song gameplay: full-screen button-field streaming performance events to Staff Mode for scoring. |
| Staff Mode | Song-game display mode: scrolling MeloPresto Staff, score, streak, multiplier, and game UI. |
| WHOBAWI | The eye-shaped isomorphic button layout used on the instrument. |
| Isomorphic | Having the same geometric shape for the same musical interval everywhere on the layout. |
| Tonic solfa | A naming system for pitches relative to the tonic: Do, Re, Mi, Fa, So, La, Ti (and chromatic variants). |
| Modal synthesis | Sound synthesis by resynthesizing analyzed partials through resonant bandpass filters. |
| Dynamic Tonality | A framework for real-time coordinated control of tuning, timbre, and notation. |
| Generator | The repeating interval that generates a tuning lattice. For 12-tone Western music, approximately 700 cents (M5 in MeloPresto nomenclature). |
| Syntonic continuum | The range of generator values (686–720 cents) over which familiar Western tuning systems lie. |
| Tone Diamond | A 2D control surface for timbre-matching and intonation. |
| `.melosong` | The song file format: JSON container with metadata, note arrays per difficulty level, and optional audio file reference. |
| HOSM | Hardware/OS Minimum. The lowest-spec device the app must run on: Safaricom Neon Kicka 4 (512 MB RAM, Cortex-A7, 4.0" screen, Android 8.1 Go). |
| Tier 1–4 | Hardware capability tiers determining synthesis richness and expressive controls. Tier 1 (512 MB) to Tier 4 (3 GB+ with gyroscope). |
| Hit zone | The vertical line on the scrolling staff where notes must be played. |
| Piano-roll bars | Horizontal rectangles representing notes, with length proportional to duration. |
| Streak | Consecutive Perfect or Great hits without a miss. |
| Player profile | A per-user identity tracking scores, ratings, and history across turn-taking sessions. |
| Role swap | Switching which phone is in GamePlayer Mode and which is in Staff Mode. |
| Presentation API | Android API for rendering different content on a phone screen vs. a connected external display. |

---

*End of specification. Holdout user scenarios are maintained separately and are not included in this document.*
