# Jammer Shujaa App Specification

**Version:** 0.4 (Desktop companion strategy revision) **Date:** 21 August 2026 **Author:** Jim Plamondon / Claude (Anthropic)

---

## 1. Overview & Vision

**MeloPresto Music System**, or **MeloPresto**, was created by James Lee "Jim" Plamondon, a dual citizen of the USA and Australia. The product and courseware surfaces in the MeloPresto Suite — MeloPresto Jammer, MeloPresto Sound, MeloPresto Learn, and Jammer Shujaa — are built on the MeloPresto framework.

### 1.1 What Jammer Shujaa Is

Jammer Shujaa is the macOS and Windows performance-game experience driven by the iOS or Android MeloPresto phone instrument. Like Guitar Hero or Rocksmith, notes move toward the player, who must play the right note at the right time and hold it for the right duration. Unlike a simplified five-button game controller, Jammer Shujaa uses the **real MeloPresto Staff** and the **real jammer button-field**, so game practice transfers directly to the instrument.

Jammer Shujaa is a standalone app in the **MeloPresto Suite** — a family of four apps:

1. **MeloPresto Jammer** (aka "jammer") — the performance app. *Specified separately.*
2. **MeloPresto Sound** — the sampling/analysis app. *Specified separately.*
3. **MeloPresto Learn** — the music education app. *Specified separately.*
4. **Jammer Shujaa** — the music game app. *This specification.*

### 1.2 Single App, Three Runtime Modes

Jammer Shujaa is part of the initial four-platform product: the free phone instrument supplies the playing surface and the desktop supplies the game, notation, course, and performance display. Community Packs supply niche-specific songs, sounds, lessons, notation behavior, and assessment.

The Guitar Hero franchise  games each used two separate, simultaneous user interfaces to facilitate gameplay:

1. **Controller**: A dedicated guitar-like toy that the player used to control note-playing
2. **Staff**: A display of the game's scrolling piano-roll notation and other gameplay information on a TV/monitor.

The Jammer Shujaa app must also provide similar controller and staff user interfaces for scored song gameplay. However, both will be built into the same Jammer Shujaa app, as separate modes. The app must also support a one-phone free-play mode for the jammist who is alone and has no second screen available:

**GamePlayer Mode** — the phone becomes the song-bound game instrument. The screen displays the full-screen isomorphic button-field (the WHOBAWI eye-shaped layout described in the MeloPresto Jammer spec), with the button-field's virtual buttons sized to match that particular player's game-measured fingertip size. The phone's audio engine produces the instrument sound via modal synthesis using the Dynamic Tonality (the MeloPresto Synth). On higher-end phones, motion sensors provide additional expression. The engine degrades gracefully to match hardware capability (see §2.2) — from 32-partial synthesis with full 6-DOF expression on high-end devices, down to 9-partial synthesis with no expression on the cheapest devices — but the button-field geometry, the 1/2/3-notes-per-finger mechanic, and Dynamic Tonality are identical at every tier. GamePlayer Mode is tied to a Staff Mode song session: it receives the song preset, key, mode, tempo, and game-state commands from Staff Mode, and streams performance events back for scoring.

**Staff Mode** — the phone (or cast target) becomes the game display. The screen shows the scrolling MeloPresto Staff, score, streak counter, game UI, and all visual feedback. No button-field, no instrument sound. Staff Mode exists solely to serve a player — it has no standalone use without a connected GamePlayer Mode device.

**Instrument Mode** — the phone becomes a free-play jammer. The default Instrument Mode screen looks just like GamePlayer Mode: a full-screen WHOBAWI button-field with the same synthesis engine, touch behavior, Dynamic Tonality controls, and graceful degradation. The difference is that Instrument Mode is not tied to a song, Staff Mode device, score, countdown, hit zone, or game clock. A jammist can noodle, practice, jam, test sounds, or simply play the instrument with one phone.

Each screen serves one mode. The button-field occupies the entire GamePlayer Mode and Instrument Mode screen (the player's fingers obscure it anyway). The staff occupies the entire Staff Mode screen. There is no hybrid mode that crams the staff and button-field onto one display.

### 1.3 Display Configurations

Jammer Shujaa supports one one-phone free-play configuration plus two scored-game display configurations:

**Configuration 0: One phone, Instrument Mode.** A jammist opens Jammer Shujaa, taps Instrument Mode, and plays freely. No second phone, cast target, song, score, or Staff Mode device is required. This is the default path when the user is alone with only one phone.

**Configuration 1: Two phones, same app.** Two kids each install Jammer Shujaa. They connect their phones via WiFi or Bluetooth (the app determines which has lower latency and choose that connection). One phone enters GamePlayer Mode (full-screen button-field); the other enters Staff Mode (scrolling MeloPresto Staff + game UI). They take turns — when it's the other kid's turn, the phones swap roles. This is how Guitar Hero worked socially (friends taking turns), except Jammer Shujaa requires only two phones running the same free app instead of a TV + console + plastic guitar.

**Configuration 2: Phone + cast.** One phone in GamePlayer Mode, with the Staff Mode display cast to any Chromecast or Miracast-compatible TV, monitor, or tablet via Android's `Presentation` API. The phone renders the button-field locally while sending completely different content (the scrolling staff and game UI) to the cast target. Multiple players take turns on the same phone; the cast screen shows the staff for everyone watching.

Configurations 1 and 2 require a GamePlayer Mode device. No player, no scored game. Staff Mode never runs standalone. Instrument Mode is the one-phone exception: it is not a scored game session and requires no Staff Mode device.

### 1.4 Player Profiles and Turn-Taking

The app tracks multiple **player profiles** so that friends taking turns on the same pair of devices get individual score tracking:

- Each player creates a profile (name, optional avatar) on first play.
- Between songs (or between attempts at the same song), players swap who holds the GamePlayer Mode phone.
- The Staff Mode device (or cast screen) shows a "Next Player" prompt between turns. The incoming player selects their profile before the next song begins.
- Each player's scores, star ratings, streaks, and song history are tracked separately.
- A per-song leaderboard shows all players who have played that song on this device, ranked by score.

### 1.5 The Guitar Hero Comparison

| Feature | Guitar Hero | Jammer Shujaa |
|---|---|---|
| Equipment needed | TV + console + plastic guitar | One phone for Instrument Mode; two phones (same free app) or one phone + cast-compatible screen for scored song gameplay |
| Controller | 5-button plastic guitar | jammer app (full isomorphic button-field with embedded synth engine) |
| Note positions | 5 lanes (all notes collapsed) | Full MeloPresto Staff (every note has a unique position) |
| Note scrolling | Top-to-bottom lanes | Right-to-left MeloPresto Staff (piano-roll style note durations) |
| Scoring | Button, onset, and duration accuracy | Same scroring |
| Educational value | Minimal (5 buttons ≠ real guitar) | High (real notation, real instrument, real theory) |
| Key/transposition | Not applicable | Same interval shapes and, when the Reference Pitch changes, the same note-buttons |
| Tuning | Fixed | Any tuning on the syntonic continuum |
| Song creation | Studio-produced tracks only | Users create songs from audio recordings via auto-transcription |
| Multiplayer | Pass the controller | Pass the phone; individual scores tracked per player profile |

### 1.6 What It Does That Nothing Else Can

- **Real notation.** The scrolling display is a real MeloPresto Staff, not a dumbed-down 5-lane track. Players learn to read music as they play.
- **Real instrument.** The embedded jammer engine is a real musical instrument with full expressive capability, not a 5-button toy. Players build real performance skills.
- **Real theory.** The isomorphism between MeloPresto Staff and button-field means that spatial patterns on screen correspond directly to finger patterns on the instrument. Music theory is absorbed implicitly.
- **User-created content.** Anyone can feed an audio recording into the auto-transcription pipeline and produce a playable Jammer Shujaa song. No studio production required.
- **Any key, any tuning.** The same song uses the same note-buttons when its Reference Pitch or syntonic tuning changes (note invariance).
- **Zero-friction adoption.** One free app. One phone is enough to play the instrument in Instrument Mode; two phones (or one phone + a TV) unlock scored song gameplay. No console, no peripheral, no second app to install. The lowest possible barrier to entry for a real-instrument music game.

### 1.7 Target User

Global-North learners, casual music gamers, educators, and aspiring jammists reached through specific musical communities. The initial Choral implementation and later creator-led Packs determine the content and teaching context rather than a single universal catalogue.

### 1.8 Release Strategy

Jammer Shujaa launches as part of the coordinated iOS, Android, macOS, and Windows experience. Community-focused videos lead to the free phone instrument and a free introductory course. The course uses the desktop learning and game experience and leads to a paid continuation or Community Pack. Choral is the first company-built exemplar; later niches can be served by independent creators using the same platform and MeloPresto Store.

---

## 2. Platform requirements

The launch game runs on macOS and Windows and is driven by MeloPresto Jammer on iOS or Android. The Android phone hardware profile below continues to govern the instrument-side implementation where applicable. References in later sections to an Android-only combined application, a second phone, or casting describe the earlier prototype architecture and must not override the four-platform launch architecture; they require reconciliation before implementation.

### 2.1 Hardware/OS Minimum (HOSM)

Jammer Shujaa has a single, unified HOSM. Every Android 8+ phone can run Instrument Mode, GamePlayer Mode, and Staff Mode. The app detects hardware capabilities at startup and degrades gracefully — the gameplay and free-play instrument behavior are identical on every device; only the sound richness and expressive controls scale with hardware.

**HOSM Reference Device: Safaricom Neon Kicka 4** (August 2018).

| Requirement | HOSM (Neon Kicka 4) | Recommended |
|---|---|---|
| Android version | 8.1 (API 27) | 10+ |
| Screen size | 4.0" | 6"+ or tablet |
| RAM | 512 MB (Android Go) | 2 GB+ |
| SoC | MT6580M, 4× Cortex-A7 @ 1.3 GHz | Cortex-A53+ with NEON |
| Storage | 4 GB | 16 GB+ |
| Sensors | 3-axis accelerometer | + gyroscope (for full expression) |
| Network | WiFi b/g/n + Bluetooth 4.0 | WiFi (lower latency) |
| Touchscreen | Capacitive (required) | Same |

### 2.2 Graceful Degradation (Instrument Mode and GamePlayer Mode)

Instrument Mode and GamePlayer Mode adapt to the hardware they find. The button-field geometry — including the absolute requirement that a single fingertip can play 1, 2, or 3 notes depending on finger placement — is identical at every tier. Dynamic Tonality (adjustable generator, period, Tone Diamond) is available at every tier because the tuning lattice calculation is independent of partial count. Only the sound richness and expressive controls scale.

| Capability | Tier 1 (512 MB / A7) | Tier 2 (1 GB / A53) | Tier 3 (2 GB / A53) | Tier 4 (3 GB+ / gyro) |
|---|---|---|---|---|
| **Reference device** | Neon Kicka 4 (~$35) | Nokia 1 (~$65) | Redmi 6A (~$130) | Redmi 6 (~$150) |
| **Synthesis** | Modal, 9 partials | Modal, 16 partials | Modal, 24–32 partials | Modal, 32 partials |
| **Dynamic Tonality** | Full | Full | Full | Full |
| **1/2/3 notes per finger** | Yes | Yes | Yes | Yes |
| **Velocity** | None (fixed) | Touch-area approx. | Touch-area approx. | Touch-area approx. |
| **Aftertouch** | None | None | Touch-area delta | Touch-area delta |
| **Polyphony** | 3–4 voices | 4–6 voices | 8+ voices | 8+ voices |
| **Motion expression** | None | Accel tilt (2–3 DOF) | Accel tilt (3 DOF) | Full 6-DOF (accel + gyro) |
| **Audio API** | OpenSL ES | OpenSL ES | AAudio preferred | AAudio preferred |

**Tier selection is automatic.** The app probes available RAM, CPU features (NEON support), and sensor inventory at startup, then selects the highest tier the hardware supports. No user configuration is needed. Players on the Neon Kicka 4 and Redmi 6 see the same staff, play the same notes, and are scored the same way. Only the sound and expressiveness differ.

**Why 9 partials at Tier 1:** Modal synthesis with 9 biquad resonant bandpass filters (the "Synth O' Nine Filters" configuration) has been demonstrated to produce viable instrument timbres. Nine biquads at 48 kHz require ~432,000 multiply-accumulate operations per second — less than 0.1% of a single Cortex-A7 core's throughput. Even the cheapest phone can run modal synthesis. This eliminates any need for a non-modal fallback (e.g., Android's built-in Sonivox/MIDI engine), keeping Dynamic Tonality functional at every tier.

**Gyroscope is Tier 4 only.** The gyroscope enables rotation-based expression (e.g., wrist rotation → tremolo rate). On phones without a gyroscope (Tiers 1–3), rotation-mapped parameters hold default values or are reassigned to accelerometer-derived inputs. This is graceful degradation, not a missing feature — tilt-based expression via accelerometer (the most intuitive expression mapping) is available from Tier 2 upward.

### 2.3 Audio Subsystem (Instrument Mode and GamePlayer Mode)

Instrument Mode and GamePlayer Mode use the same audio subsystem as the standalone MeloPresto Jammer (see MeloPresto Jammer Spec §2.2), scaled to hardware capability:

- **Primary API:** AAudio (Android 8.1+) via Google's Oboe library (Tiers 3–4).
- **Fallback:** OpenSL ES (Android 8.0+) (Tiers 1–2, and as fallback on all tiers).
- **Sample rate:** 48 kHz.
- **Buffer size:** 128 samples (2.67 ms) on Tiers 3–4. 256–512 samples on Tiers 1–2 for stability.
- **Latency targets:**

| Tier | Audio API | Touch-to-sound target | Touch-to-sound acceptable |
|---|---|---|---|
| 1 (512 MB / A7) | OpenSL ES | <30 ms | <50 ms |
| 2 (1 GB / A53) | OpenSL ES | <20 ms | <30 ms |
| 3 (2 GB / A53) | AAudio | <10 ms | <15 ms |
| 4 (3 GB+ / gyro) | AAudio | <10 ms | <15 ms |

**Audio output routing (Instrument Mode as a standalone instrument).** The synth's output follows the active iOS or Android audio route, so a jammer can be a self-contained instrument or connect to headphones, an interface, a speaker, an amplifier, or a public-address system through the outputs supported by the device. This is the audio counterpart to the MIDI/OSC *controller* path (`Specs/MeloPresto_RealTime_Export_Spec.md`; transport is explicitly out of that specification's scope, see its §11). Notes:

- The jack carries **headphone-level** stereo, not true line level — fine into aux-ins, powered speakers, and amps; a cheap DI or the device volume trims it for a mixer/PA.
- **USB-C audio** (or a USB-C→3.5 mm dongle) is the fallback on jack-less devices; the concept is *analog audio out*, of which the 3.5 mm jack is the realization on the HOSM floor (see `Specs/Target_Hardware.md`, Audio output).
- On these older phones the jack and USB-C are separate ports, so the device can **charge while playing** — relevant for long sessions and gigs.
- Latency: analog out is instantaneous; Bluetooth's 100–300 ms is unusable for real-time play, so wired-out plus the AAudio low-latency path (above) is the playable configuration.

### 2.4 Casting Requirements (Configuration 2)

- Android `Presentation` API (available since API 17, well below the Android 8 minimum).
- `DisplayManager` for detecting connected displays.
- Chromecast: requires Google Cast SDK and a Cast-compatible receiver device.
- Miracast: native Android screen projection via `MediaRouter`.
- **Latency:** Staff Mode rendering on the cast target does not require sub-10ms sync. The cast display is visual guidance — the audio path stays entirely on the GamePlayer Mode phone. Cast latency of 50–100 ms is acceptable for the scrolling staff.

---

## 3. Embedded MeloPresto Jammer Engine

### 3.1 Overview

Jammer Shujaa embeds the **MeloPresto Jammer engine** for both Instrument Mode and GamePlayer Mode. On high-end hardware (Tier 4), the engine is functionally complete, with no degradation. On the cheapest targeted devices (Tier 1), the engine degrades gracefully: fewer partials, reduced polyphony, and no motion expression — but the button-field geometry, the 1/2/3-notes-per-finger mechanic, Dynamic Tonality, and all game-relevant behavior remain identical.

### 3.2 Shared Codebase

The embedded engine shares its codebase with the standalone MeloPresto Jammer. Both apps compile the same C/C++ audio engine (with compile-time or runtime tier selection), the same touch-input system, the same temperament engine, and the same sensor-processing pipeline (where sensors are available). The difference is the host app: the standalone MeloPresto Jammer wraps the engine with its own Settings UI and preset manager; Jammer Shujaa wraps the same engine with Instrument Mode free play plus the game's song-selection, scoring, and Staff Mode networking.

### 3.3 What Instrument Mode and GamePlayer Mode Include

From the MeloPresto Jammer spec, scaled per tier (see §2.2):

- Modal synthesis engine with lattice-point pooling (MeloPresto Jammer Spec §4) — 9 partials at Tier 1, up to 32 at Tier 4
- WHOBAWI eye-shaped button-field with finger-width calibration (§5) — all tiers, including the non-negotiable 1/2/3 notes per fingertip
- Dynamic Tonality parameters: generator, period, Tone Diamond, P/C/R (§6) — all tiers
- Motion-sensor integration (§7) — none at Tier 1 (motion does not affect expression); accelerometer tilt at Tiers 2–3 (default: forward/back = pitch bend, left/right = vibrato depth, user-configurable); same tilt defaults plus user-configurable rotation-based mappings (defaulting to "no effect") at Tier 4 (gyroscope required)
- MeloPresto Sound and preset support: `.melosound` and `.melopreset` file formats (§8)
- Shift Mode via volume-down button (§8.6), including key-change gesture
- Performance Mode screen: buttons only, no chrome (§9.1)

### 3.4 Game-Specific Engine Extensions

In addition to the standard MeloPresto Jammer engine, GamePlayer Mode adds:

- **Network event streaming:** Streams `NOTE_ON`, `NOTE_OFF`, `KEY_CHANGE`, and other performance events to the connected Staff Mode device for real-time scoring.
- **Preset loading from song files:** When a `.melosong` song specifies a MeloPresto Sound, key, mode, and tuning, the engine loads these automatically at song start.
- **Game mode indicator:** A subtle visual cue on the button-field (e.g., a thin colored border) indicates that the jammer is in game mode and connected to a Staff Mode device. This disappears during gameplay to avoid distraction.

Instrument Mode does not require these game-specific extensions. It may load sounds and presets, but those choices are made by the jammist rather than by a Staff Mode song session. Instrument Mode does not stream performance events for scoring unless a future recording, lesson, or sharing feature explicitly requests them.

---

## 4. Gameplay

### 4.1 Core Loop

1. **Song selection.** On the Staff Mode device, the player picks a song from the library and a difficulty level.
2. **Player selection.** The incoming player selects their profile (or creates a new one).
3. **Countdown.** A 3-2-1 countdown syncs the player. Staff Mode sends `LOAD_PRESET` to the GamePlayer Mode device to configure the correct MeloPresto Sound, key, and tuning.
4. **Scrolling playfield.** The MeloPresto Staff scrolls from right to left on the Staff Mode screen. Notes approach a "hit zone" (a vertical line near the left edge). The player must press the correct button on the GamePlayer Mode phone at the moment each note crosses the hit zone.
5. **Note duration.** Notes are rendered as horizontal bars (piano-roll style) whose length represents duration. The player must hold the button for the full duration to get full points. This is the one feature Guitar Hero got right — it is intuitive and visually clear.
6. **Audio playback.** The original audio recording plays in sync with the scrolling staff (from the Staff Mode device's speaker or the cast target's speakers). The GamePlayer Mode phone's jammer sound plays on top of (or instead of) the original melody, depending on the game mode.
7. **Scoring.** Points are awarded for pitch accuracy and timing accuracy. A streak multiplier rewards consecutive correct notes.
8. **Song end.** Final score, star rating (1–5 stars), and performance statistics, attributed to the current player profile.
9. **Next turn.** "Next Player" prompt. Players swap the GamePlayer Mode phone. The new player selects their profile and picks a song.

### 4.2 Difficulty Levels

| Level | Description |
|---|---|
| **Easy** | Melody only, simplified rhythm (longer notes, fewer sixteenths), narrow pitch range (one octave), no key changes |
| **Medium** | Full melody rhythm, wider pitch range (two octaves), some passing tones, key changes where present |
| **Hard** | Full melody + harmony notes, full pitch range, ornaments and chromatic notes |
| **Expert** | Complete arrangement (melody + chords + bass), all notes, demanding timing. Requires two synchronized Jimmys (one per hand, left hand mirrored) |

Higher difficulty levels include more notes from the original transcription. Easy mode selectively thins the note stream to the essential melody.

**Expert difficulty** is qualitatively different from Easy/Medium/Hard. A complete arrangement with melody, chords, and bass simultaneously is not playable on a single jammer. Expert mode requires two phones in GamePlayer Mode — one per hand, with the left-hand jammer displaying a mirrored button-field — connected to a single Staff Mode display. This is analogous to a pianist's two hands, a concertinist's two ends, or a bandoneonist's left and right manuals.

The Staff Mode display shows all Expert notes on the same single scrolling staff — there is no separation into "left hand" and "right hand" streams. As in piano performance, the division of labor between hands is the performer's choice, not the notation's. The `.melosong` file requires no hand-assignment metadata; the Expert array is simply a denser set of notes. Scoring accepts a correct note from any connected GamePlayer Mode device — it does not track which jammer played it.

### 4.3 Hit Zones and Scoring

| Timing Window | Points | Visual Feedback |
|---|---|---|
| Perfect (±30 ms) | 100% | Gold flash |
| Great (±60 ms) | 75% | White flash |
| Good (±100 ms) | 50% | Gray flash |
| Miss (>100 ms or wrong note) | 0% | Red X + "missed note" sound effect |

**Streak multiplier:** 10+ consecutive Perfect/Great notes = 2x multiplier; 30+ = 3x; 50+ = 4x. A miss resets the multiplier.

**Note duration scoring:** Holding a note for its full duration awards a bonus equal to 50% of the note's base points. Releasing early forfeits the bonus proportionally.

### 4.4 Game Modes

**Instrument Mode:** One jammist, one phone, no required song. The phone behaves as a free-play jammer: full-screen button-field, live synthesis, Dynamic Tonality, presets, sensors where available, and no score or Staff Mode dependency. The default Instrument Mode screen is visually identical to GamePlayer Mode except that it is not tied to a song session and does not show a game-connection indicator. This is the mode for noodling, practicing, jamming, sound testing, and playing alone.

**GamePlayer Mode:** One player, one GamePlayer Mode jammer, and one Staff Mode display (second phone or cast target). This is the standard scored song-game experience. Friends take turns between songs.

**Practice Mode:** Slow down the song to 50%, 75%, or any tempo. No scoring. Notes that are missed are highlighted so the player can study them. Looping: repeat a section until mastered.

**Performance Mode:** No scrolling staff — the audio plays and the player performs from memory (or improvises). Scored on how well the player matches the original transcription, with tolerance for creative variation.

---

## 5. Scrolling MeloPresto Staff Display (Staff Mode)

### 5.1 Layout

The scrolling playfield is a MeloPresto Staff rendered horizontally, scrolling right-to-left on the Staff Mode screen:

- **Left edge:** Crescent clef, scale dots, and tonic indicator (as specified in `MeloPresto_Learn_Spec.md` §3.3).
- **Hit zone:** A glowing vertical line near the left edge where notes must be played.
- **Approaching note-indicators:** Note-indicators scroll in from the right. Each note-indicator is a horizontal bar at the correct vertical position on the MeloPresto Staff, with length proportional to duration (piano-roll style).
- **Sharp/flat rendering:** Diatonic (natural) note-indicators have smooth top and bottom edges. Sharp note-indicators have a sawtooth edge on top (smooth on the bottom). Flat note-indicators have a sawtooth edge on the bottom (smooth on top). Sawtooth teeth must be no less than one-third the height of the natural note-indicator's bar, and must fit within that bar height (not add extra height). Chord tones in Expert mode are stacked vertically.

### 5.2 Note Duration Rendering

Unlike traditional staff notation (which uses noteheads, stems, and flags), Jammer Shujaa uses **piano-roll style bars** for note-indicator duration. Each note-indicator is a horizontal rectangle:

- Left edge = note onset (must align with the hit zone at the correct moment).
- Right edge = note release.
- Height = one chromatic staff position.
- Length = proportional to duration in time.

This is immediately intuitive — you hold the button for as long as the bar is wide. No need to learn dotted half notes, tied eighths, or any other traditional duration symbols.

### 5.3 Rests and Gaps

Rests are simply empty space on the staff — no note-indicators scrolling through the hit zone. The player lifts their fingers.

### 5.4 Key Changes and Mode Changes

Songs at Easy difficulty must include no key changes.

At Medium difficulty and above, if the transcription includes a key change or mode change:

- The staff announces the upcoming key change with a visual cue (e.g., a text overlay showing the new key, approaching from the right like a note-indicator).
- The **player** must perform the key-change gesture on the jammer at the correct time and to the correct key. The key change is not applied automatically.
- If the player fails to perform the gesture (or performs it to the wrong key), it counts as a miss — and all subsequent notes are likely to be missed too, because the button-field is now in the wrong key. This strongly encourages the player to learn the key-change gesture.
- On successful key change, the scale dots and tonic indicator animate to their new positions.
- A brief instructional video demonstrating the key-change gesture should be accessible from the Practice Mode UI.

### 5.5 Tempo and Time Signature

- The scroll speed is determined by the song's tempo (BPM). Faster songs scroll faster.
- Beat markers (thin vertical lines) appear on the staff at regular beat intervals to help the player feel the pulse.
- Measure markers (thicker vertical lines) appear at barlines.

---

## 6. Audio System

### 6.1 Audio Playback

During gameplay, a backing track plays in sync with the scrolling staff, and the GamePlayer Mode phone's jammer engine provides the live performance audio on top of it.

The backing track source depends on the song format (see §7.1):

- **Audio-backed songs (Tier 2 song format):** The original audio recording (OGG file) plays as the backing track. This provides the richest experience — the player hears the real song.
- **Notes-only songs (Tier 1 song format):** The backing track is synthesized on-the-fly from the Expert-level note array using the device's modal synthesis engine. The sound quality depends on the device's hardware tier (9–32 partials), but the gameplay is identical. This requires no audio file and saves ~3–5 MB per song.

In Configuration 1 (two phones), the Staff Mode device plays the backing track (whether from audio file or synthesized from notes) and drives the scroll clock. In Configuration 2 (phone + cast), the GamePlayer Mode phone plays the backing track locally alongside the jammer sound, since the cast target may have perceptible audio latency. The cast screen shows only the visual staff display.

### 6.2 Audio Mixing Options

| Mode | Backing Track | jammer Sound |
|---|---|---|
| **Full mix** | Original recording at full volume | jammer plays on top (additive) |
| **Melody muted** | Original with melody removed/ducked | jammer replaces the melody |
| **Karaoke** | Backing track only (no lead instrument) | jammer is the lead |
| **jammer only** | Silent backing | jammer only — pure performance |

Melody removal can be approximate (using AI-based source separation) — it does not need to be perfect. The game is about playing along, not about pristine audio production.

### 6.3 Sync

Audio playback and staff scrolling must be tightly synchronized. The scroll position is driven by the audio clock, not by a separate timer. If audio stutters, the scroll stutters with it — they must never drift apart.

In Configuration 1 (two phones), the Staff Mode device plays the backing track and drives the scroll clock. The GamePlayer Mode device receives timing sync messages to align its jammer audio output with the backing track.

In Configuration 2 (phone + cast), the GamePlayer Mode phone drives both the backing-track audio and the cast display's scroll position. The `Presentation` API renders the staff on the cast target; the audio plays locally on the phone.

---

## 7. Song Format (`.melosong`)

### 7.1 Overview

Each Jammer Shujaa song is a `.melosong` file — a JSON container bundling the metadata and the note transcription, with an **optional** reference to an audio file. Songs come in two tiers:

- **Tier 1 (notes only):** The `.melosong` file contains only note arrays and metadata. No audio file. The backing track is synthesized from the Expert note array at playback time. File size: ~10–50 KB. This is the default for storage-constrained devices (e.g., the 4 GB Neon Kicka 4).
- **Tier 2 (notes + audio):** The `.melosong` file references an accompanying OGG audio file (the original recording or a produced backing track). File size: 3–5 MB including audio. This provides a richer experience on devices with more storage.

The app handles both tiers transparently: if the audio file is present, play it; if absent, synthesize the backing from the note data.

The same musical work may have multiple `.melosong` arrangements: Level 1, Level 2, Level 3, and maximum-level scholarly versions can coexist. A lower-level arrangement is allowed to be much smaller than the maximum-level file because it carries only the selected defensible interpretation path needed for its declared player level; it must still link back to the Canonical Scholarly MeloPresto Song Arrangement defined in `MeloPresto_Schema.md` §8.1. Only the maximum-level scholarly arrangement is expected to carry the full background claim graph, source evidence, competing interpretations, provenance, rights flags, and audit history.

### 7.2 Format

```json
{
  "format_version": 1,
  "song_id": "uuid-here",
  "title": "Song Title",
  "artist": "Artist Name",
  "duration_ms": 210000,
  "tempo_bpm": 120,
  "time_signature": [4, 4],
  "key": "C",
  "mode": "Do",
  "temperament": "syntonic",
  "generator_cents": 700,
  "audio_file": "song-title.ogg",
  "audio_file_optional": true,
  "audio_hash": "sha256-of-audio-file",
  "difficulty_levels": {
    "easy": { "notes": [...] },
    "medium": { "notes": [...] },
    "hard": { "notes": [...] },
    "expert": { "notes": [...] }
  },
  "transcription": {
    "method": "auto",
    "source_app": "MeloPresto Sound",
    "version": "1.0",
    "reviewed": false
  },
  "license": "CC-BY-4.0",
  "created_by": "username",
  "created_date": "2026-02-27"
}
```

### 7.3 Note Format

Each note in a difficulty level's note array:

```json
{
  "onset_ms": 1500,
  "duration_ms": 500,
  "canonical_note_class_name": "Mi",
  "octave": 5,
  "velocity": 80
}
```

- `onset_ms`: milliseconds from song start when the note should be played.
- `duration_ms`: how long the note should be held.
- `canonical_note_class_name`: the MeloPresto canonical note-class name (`Fe`, `De`, `Se`, `Ra`, `Le`, `Me`, `Te`, `Fa`, `Do`, `So`, `Re`, `La`, `Mi`, `Ti`, `Fi`, `Di`, `Si`, `Ri`, `Li`, `My`, `Ty`). Localized display names are chosen by the app from SDK note-label packs.
- `octave`: octave number.
- `velocity`: suggested loudness (0–127, MIDI convention).

### 7.4 Difficulty Level Generation

The Expert level contains the complete transcription. Lower difficulty levels are derived from Expert by algorithmic thinning:

- **Hard:** Remove ornamental notes (grace notes, passing tones). Keep melody + harmony.
- **Medium:** Remove harmony. Keep melody only, full rhythm.
- **Easy:** Simplify rhythm (quantize to eighth notes minimum), reduce pitch range to one octave, remove chromatic notes.

This thinning can be done automatically, with optional manual refinement.

---

## 8. Song Creation Pipeline

### 8.1 Overview

A core differentiator of Jammer Shujaa is that **users can create and share their own songs** from audio recordings. This is the "YouTube of music games" — anyone can contribute content.

### 8.2 Auto-Transcription Pipeline

The pipeline takes an audio recording and produces a `.melosong` file:

1. **Audio input.** The user provides an audio file (MP3, OGG, WAV, FLAC, or records directly from the microphone).
2. **Source separation.** AI-based source separation (e.g., Demucs or similar) isolates the melody/lead instrument from the mix. This produces a clean melody track for transcription and a backing track for gameplay audio.
3. **Pitch detection.** Pitch-tracking algorithms (e.g., CREPE, pYIN, or similar) extract the melody's pitch contour from the separated melody track.
4. **Note segmentation.** The pitch contour is segmented into discrete notes with onset times, durations, and pitches.
5. **Pitch-to-name mapping.** Detected pitches are mapped to MeloPresto canonical note-class names based on the detected (or user-specified) key and mode, then rendered through the selected note-label pack.
6. **Tempo and beat detection.** Beat-tracking algorithms extract the tempo and beat grid. Notes are optionally quantized to the beat grid.
7. **Difficulty level generation.** The Expert note array is algorithmically thinned to produce Hard, Medium, and Easy arrays (see §7.4).
8. **Packaging.** The note arrays, metadata, and audio file reference are bundled into a `.melosong` file.

### 8.3 Where Transcription Runs

The auto-transcription pipeline is computationally intensive (especially source separation). Options:

- **Cloud service (default):** Upload the audio file, receive a `.melosong` file back. The preferred option for phone users with limited compute power. Pitch detection and note segmentation are lightweight enough for on-device processing; source separation and advanced polyphonic transcription are offloaded to the cloud.
- **On-device (high-end):** Run locally on phones with sufficient processing power (6GB+ RAM, modern SoC). Melody-only transcription (without source separation) is feasible on mid-range devices.
- **Desktop/web tool:** A companion web app or desktop tool for power users who want more control.

### 8.4 User Review and Editing

Auto-transcription is imperfect. After the pipeline runs, the user can review and edit the transcription:

- A visual editor displays the piano-roll note bars on the MeloPresto Staff, synchronized with the audio playback.
- The user can add, delete, move, and resize notes.
- The user can adjust key, mode, and tempo.
- The user can manually assign difficulty levels or regenerate them from the edited Expert track.

### 8.5 Sharing

Users can share `.melosong` files:

- **Direct sharing:** Bluetooth, messaging apps, email, file transfer.
- **Community library:** A cloud-hosted repository where users upload and browse songs (future extension — see §11).

Copyright note: users are responsible for ensuring they have the right to share audio recordings. The app should display a clear notice about copyright. Instrumental covers, original compositions, and Creative Commons–licensed recordings are encouraged.

---

## 9. Communication Protocol

### 9.1 Overview

The GamePlayer Mode device and Staff Mode device communicate over a local network. Staff Mode is the **controller** (it drives song selection, scoring, and game flow); GamePlayer Mode is the **instrument** (it plays notes and streams performance events).

This is the same architectural relationship as MeloPresto Learn → MeloPresto Jammer (see MeloPresto Learn Spec §4), with additional game-specific messages.

### 9.2 Staff Mode → GamePlayer Mode (Commands)

All commands from MeloPresto Learn Spec §4.2, plus:

| Message | Purpose |
|---|---|
| `GAME_START` | Signals the jammer to enter game mode (optional visual cue on button-field) |
| `GAME_END` | Signals game over; jammer returns to normal state |
| `SET_TEMPO` | Set the playback tempo (for Practice mode slow-down) |
| `PLAYER_SWITCH` | Notify GamePlayer Mode that a new player profile is active (for per-player tracking) |

### 9.3 GamePlayer Mode → Staff Mode (Events)

All events from MeloPresto Learn Spec §4.3. No additional game-specific events are needed — `NOTE_ON`, `NOTE_OFF`, `KEY_CHANGE`, etc. are sufficient for scoring.

### 9.4 Transport

Same as MeloPresto Learn: UDP over local WiFi (primary), Bluetooth RFCOMM (fallback), mDNS discovery.

### 9.5 Role Discovery and Mode Switching

When two Jammer Shujaa instances discover each other on the local network:

1. Both devices display a role-selection screen: "I'm the Player" / "I'm the Screen."
2. One user taps "Player," the other taps "Screen." (If both tap "Player," the app prompts them to resolve.)
3. The GamePlayer Mode device starts the embedded MeloPresto Jammer engine and begins streaming performance events.
4. The Staff Mode device displays the song library and game UI.
5. **Swapping roles:** Between songs, either user can tap a "Swap Roles" button. The devices exchange roles — the former GamePlayer Mode device switches to Staff Mode, and vice versa. The swap takes <2 seconds (the engine shuts down on one device and starts on the other).

### 9.6 Cast Mode Discovery

When the GamePlayer Mode device detects a Chromecast or Miracast-compatible display (via `DisplayManager` or Google Cast SDK):

1. The app offers to cast Staff Mode to the detected display.
2. On confirmation, the phone enters GamePlayer Mode locally and renders Staff Mode on the cast target via the `Presentation` API.
3. No second phone is needed. Song selection, player switching, and all game UI appear on the cast screen.
4. The GamePlayer Mode phone shows the full-screen button-field and nothing else.

---

## 10. UI/UX Design

### 10.1 Home Screen

On launch, before connecting to another device or cast target:

- **Player profiles:** List of profiles on this device, with "Add Player" option.
- **Instrument Mode:** "Play Instrument" or equivalent primary action that opens the full-screen free-play jammer immediately.
- **Connect:** "Find a Screen" (search for another Jammer Shujaa in Staff Mode or a cast target) / "Be the Screen" (enter Staff Mode and wait for a GamePlayer Mode connection).
- **Song library:** Browse, search, and manage `.melosong` files (available from Home and Staff Mode; Instrument Mode may load sounds/presets but is not song-bound by default).
- **Create Song:** Launch the song creation pipeline (§8).
- **Settings:** Network, audio, display, finger-width calibration.

### 10.2 Staff Mode Screen Layout During Gameplay

The gameplay screen is dominated by the scrolling MeloPresto Staff:

- **Top bar (thin):** Current player name, score, streak counter, multiplier indicator, song progress bar.
- **Main area (85%+ of screen):** The scrolling MeloPresto Staff with approaching notes and the hit zone.
- **Bottom bar (thin):** Song title, difficulty level, current tempo.

During gameplay, the UI is as minimal as possible. The player's eyes should be on the approaching notes, not on menus.

### 10.3 GamePlayer Mode Screen During Gameplay

Full-screen WHOBAWI button-field. No score, no staff, no chrome. Identical to MeloPresto Jammer's Performance Mode (MeloPresto Jammer Spec §9.1). A subtle thin border (e.g., 2dp colored line at screen edge) indicates active game connection; this disappears once gameplay begins.

### 10.4 Instrument Mode Screen

Full-screen WHOBAWI button-field. No score, no staff, no song clock, no hit feedback, no countdown, and no connection requirement. By default it looks like GamePlayer Mode without the game-connection border. Settings, preset selection, key/mode/tuning controls, and exit/navigation are accessed through the same Shift-mode or minimal edge gesture conventions used by MeloPresto Jammer so the performance surface remains uncluttered.

### 10.5 Song Selection Screen (Staff Mode)

- Song library with cover art, title, artist, difficulty indicators, and best score/star rating per player.
- Filter by difficulty, genre, key, mode, tempo.
- Search.
- "Create New" button → launches the song creation pipeline (§8).
- Current player profile shown; "Switch Player" button for turn-taking.

### 10.6 Results Screen (Staff Mode)

After a song ends:

- Star rating (1–5 stars) with animation.
- Score breakdown: Perfect / Great / Good / Miss counts.
- Longest streak.
- Percentage of notes hit.
- Comparison to this player's previous best.
- Per-song leaderboard showing all players who've played this song on these devices.
- "Retry," "Next Song," "Switch Player" buttons.

### 10.7 Practice Mode UI (Staff Mode)

- Speed slider (50%–100% tempo).
- Loop markers: drag to select a section to loop.
- Note-by-note mode: staff advances one note at a time, waiting for the player to play correctly before proceeding.
- Missed-note highlighting: notes the player missed are shown in red after each pass.

### 10.8 Design Principles

1. **Game-first aesthetic.** Bold colors, particle effects for streaks, satisfying visual feedback. This is a game, not a textbook.
2. **Dark theme.** Matches the jammer's performance screen.
3. **Responsive to small screens.** The MeloPresto Staff must be readable on a 4.0" phone (the HOSM screen size). Vertical zoom (number of octaves visible) adjusts to screen size and song pitch range.
4. **Accessibility.** Colorblind-safe palette for hit feedback. Haptic feedback option on the GamePlayer Mode phone for beat pulses.
5. **Social by default.** Turn-taking, player profiles, and leaderboards are front-and-center, not buried in menus.

---

## 11. Future Extensions

### 11.1 Multiplayer

Multiple GamePlayer Mode devices connected to one Staff Mode instance:

- **Duet mode:** Two players play different parts (melody + bass, or melody + chords). Each player sees their own note stream and is scored independently.
- **Battle mode:** Two players play the same part simultaneously. Higher score wins.
- **Band mode:** 3–4 players with assigned parts (melody, chords, bass, percussion). Ensemble scoring.

### 11.2 Community Song Library

A cloud-hosted repository of user-created `.melosong` files:

- Upload, browse, search, rate, and download songs.
- Curated playlists by genre, difficulty, cultural origin.
- Moderation system for copyright compliance.
- Leaderboards per song (global, not just local).

### 11.3 AI-Enhanced Transcription

- Improved source separation for multi-instrument isolation (chords, bass line, percussion).
- Genre-aware transcription (different algorithms for vocal melodies vs. instrumental solos).
- User correction feedback loop: corrections made by users improve the transcription model over time.

### 11.4 Dynamic Tonality Gameplay

- Songs that include tuning changes (tuning progressions, temperament modulations) as gameplay events.
- The player must perform tuning bends or temperament changes as part of the game.
- Advanced difficulty level: "DT Expert."

### 11.5 Video Integration

- Record gameplay video (split-screen: MeloPresto Staff + player's hands on the jammer) for sharing on social media.
- Watch other players' replays.

### 11.6 MeloPresto Learn Integration

- MeloPresto Learn can recommend Jammer Shujaa songs that reinforce specific lessons (e.g., "You just learned La-mode — try playing 'Greensleeves' in Jammer Shujaa!").
- Progress in Jammer Shujaa contributes to MeloPresto Learn's tracking of the student's overall musical development.
- Since Jammer Shujaa's embedded engine is a full jammer, a future update could allow MeloPresto Learn to connect directly to a Jammer Shujaa instance in GamePlayer Mode — eliminating the need for the standalone MeloPresto Jammer app entirely for education purposes.

---

## 12. Performance Requirements

| Metric | Target | Acceptable |
|---|---|---|
| Staff rendering frame rate (Staff Mode) | 60 fps | 30 fps |
| Audio-to-visual sync drift | <10 ms | <20 ms |
| Note event latency (Player → Staff) | <30 ms | <50 ms |
| Touch-to-sound (Tier 3–4, AAudio) | <10 ms | <15 ms |
| Touch-to-sound (Tier 2, OpenSL ES) | <20 ms | <30 ms |
| Touch-to-sound (Tier 1, OpenSL ES) | <30 ms | <50 ms |
| Song load time (Tier 1, notes only) | <1 s | <2 s |
| Song load time (Tier 2+, with audio) | <3 s | <5 s |
| Auto-transcription (cloud) | <60 s per song | <120 s per song |
| Role swap time (Player ↔ Staff) | <2 s | <3 s |
| Cast setup time | <5 s | <8 s |
| App storage (without songs) | <50 MB | <80 MB |

Note: App storage target is lower than previous estimates because Tier 1 devices (4 GB total storage) need maximum free space for songs. The synthesis engine with 9–32 partials is compact; the main storage cost is factory MeloPresto Sounds and presets.

---

## 13. Terminology

| Term | Definition |
|---|---|
| **Jammer Shujaa** | This app — the Guitar Hero–style music game built on the MeloPresto framework. Swahili *shujaa* = hero. |
| **Instrument Mode** | The app mode in which one phone becomes a free-play jammer — full-screen button-field, embedded synthesis engine, motion-sensor expression where available, no song session, no score, and no Staff Mode requirement. |
| **GamePlayer Mode** | The song-bound app mode in which the phone becomes the game instrument for scored song gameplay — full-screen button-field, embedded synthesis engine, motion-sensor expression, and performance-event streaming to Staff Mode for scoring. |
| **Staff Mode** | The app mode in which the phone (or cast target) displays the scrolling MeloPresto Staff, score, and game UI. |
| **Configuration 0** | One phone in Instrument Mode — no second phone, cast target, song, or score required. |
| **Configuration 1** | Two phones, same app — one in GamePlayer Mode, one in Staff Mode. |
| **Configuration 2** | One phone in GamePlayer Mode + Staff Mode cast to a Chromecast/Miracast-compatible screen. |
| **Hit zone** | The vertical line on the scrolling MeloPresto Staff where notes must be played. |
| **Piano-roll bars** | Horizontal rectangles representing notes, with length proportional to duration. |
| **Streak** | Consecutive Perfect/Great hits without a miss. |
| **Multiplier** | A score multiplier that increases with streak length. |
| **Player profile** | A per-user identity tracking scores, star ratings, and song history across turn-taking sessions. |
| **`.melosong`** | The song file format containing metadata, note transcriptions, and audio reference. |
| **Auto-transcription** | The pipeline that converts an audio recording into a `.melosong` file. |
| **Source separation** | AI-based isolation of melody from a mixed audio recording. |
| **Role swap** | Switching which phone is in GamePlayer Mode and which is in Staff Mode between turns. |

See also the terminology glossaries in the MeloPresto Jammer and MeloPresto Learn specs.

---

## 14. References

1. *Guitar Hero* (Harmonix / RedOctane, 2005). The game that popularized rhythm-action music gaming.
2. Plamondon, J., Milne, A. J., and Sethares, W. A., "Sight-Reading Music Theory: A Thought Experiment on Improving Pedagogical Efficiency," unpublished manuscript, 2009; submitted to the *Journal of Music Theory Pedagogy* and not accepted.
3. US Patent Application US 2008/0072738 A1, "Isomorphic Solfa Music Notation and Keyboard," Plamondon & Gorow, 2008.
4. Hennequin, R., Khlif, A., Voituret, F., and Moussallam, M., "Spleeter: A Fast and Efficient Music Source Separation Tool," *ISMIR*, 2020. (Representative of AI source separation technology.)
5. Kim, J. W., Salamon, J., Li, P., and Bello, J. P., "CREPE: A Convolutional Representation for Pitch Estimation," *ICASSP*, 2018. (Representative of neural pitch detection.)
6. Android `Presentation` API documentation: https://developer.android.com/reference/android/app/Presentation (Secondary display rendering for Chromecast/Miracast casting.)
