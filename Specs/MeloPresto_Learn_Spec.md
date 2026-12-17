# MeloPresto Learn Courseware and Reference Client Specification

**Version:** 0.2 (Desktop companion strategy revision) **Date:** 21 August 2026

**Naming revision:** 7 September 2026, applying the current MeloPresto naming decisions. **Author:** Jim Plamondon / Claude (Anthropic)

---

## 1. Overview & Vision

MeloPresto Learn is the proposed category for first- and third-party MeloPresto Certified lessons and courseware. This document retains the reference learning-client requirements developed for that category; it does not establish a separately named standalone Learn application. References below to a running app describe that reference client.

**MeloPresto Music System**, or **MeloPresto**, is the system created by Jim Plamondon. Public product and concept names use the full MeloPresto brand followed by a separate descriptor; `Nomenclature.md` defines the current naming architecture.

### 1.1 What MeloPresto Learn Is

The reference learning client provides a macOS and Windows guided-learning experience driven by the iOS or Android MeloPresto phone instrument. It is the educational component of the **MeloPresto Suite**, sharing the Dynamic Tonality framework, MeloPresto formats, and Community Pack system:

1. **MeloPresto Jammer** (aka "jammer") — the free iOS and Android performance instrument. *Specified separately.*
2. **MeloPresto Sound** — the sampling/analysis app. Converts recordings of physical instruments into `.melosound` files. *Specified separately.*
3. **MeloPresto Learn** — the lessons/courseware category and its reference learning client. *This specification.*
4. **Jammer Shujaa** — the Rocksmith/Guitar Hero-style performance-game experience within the desktop companion, using the real MeloPresto Staff and real phone-based jammer. *Specified separately.*

MeloPresto Learn's goal is to take a musical novice and produce a knowledgeable music-maker in under a year — redefining what "knowledgeable music-maker" means, just as Guido d'Arezzo redefined what "competent singer" meant a thousand years ago. A learner completing the MeloPresto Apprenticeship becomes a MeloPresto Journeyman through MeloPresto certification, as defined in `Nomenclature.md` §1.

### 1.2 The Guido d'Arezzo Analogy

Nearly a thousand years ago, Guido d'Arezzo developed new technology (the staff and solmisation) and new pedagogy (the hymn *Ut queant laxis* and the exercise *Alme rector*) that enabled him to turn novices into proficient sight-singers in one year — an efficiency improvement of at least 5:1 compared to earlier methods. MeloPresto Learn imagines extending Guido's core innovations to enable "sight-reading music theory," with the potential to increase the rate at which students become proficient music theorists by a similar factor.

### 1.3 The Presumed Law

MeloPresto Learn's design rests on one presumed law:

> **Students can learn music theory fastest when the internal consistency of music's intervallic relationships is maximally exposed.**

MeloPresto maximizes this exposure by combining four mutually isomorphic technologies — the isomorphic button-field, tonic solfa, the chromatic staff, and the tonnetz — into a single coherent system where every representation reinforces every other.

### 1.4 Phone-and-desktop architecture

The reference learning client runs on macOS or Windows while the learner plays the full-screen MeloPresto Jammer on an iOS or Android phone. Separating the surfaces keeps the phone available as the instrument and gives notation, lesson instructions, feedback, video, and interactive visualizations the larger desktop display.

The devices communicate through a consumer-ready low-latency transport selected during product design. MeloPresto Learn directs the learning session; MeloPresto Jammer remains the instrument. Existing local-network developer bridges are evidence, not a predetermined consumer architecture.

### 1.5 What It Does That Nothing Else Can

MeloPresto Learn combines five properties that no existing music education system offers simultaneously:

- **Interval-shape invariance.** An interval, sequence, or combination keeps its shape when moved on the button-field or tonnetz.
- **Note invariance.** An exercise uses the same note-buttons when its Reference Pitch or syntonic tuning changes.
- **Embodied theory.** The isomorphism between button-field, staff, and tonnetz means that finger patterns on the instrument directly correspond to visual patterns in the notation and geometric patterns in tonal space. Theory is learned through touch, sight, and hearing simultaneously.
- **Implicit learning.** Like Guido's method, MeloPresto Learn teaches through structured exposure rather than abstract rules. Students internalize the grammar of tonal music the way children learn language — by doing, not by memorizing.
- **Direct access to late-Romantic chromatic music.** Per `Theory.md` §2.3, the embedded tonnetz on the MeloPresto button-field exposes Neo-Riemannian PLR transformations as literal edge-reflections of triadic triangles. The chromatic-modulation logic that confuses most music students — Wagner's *Tristan*, Liszt, Mahler, late Schubert — becomes geometrically obvious as paths through hexatonic and octatonic cycles on the button-field. MeloPresto Learn students can be performing PL-cycles before they learn the algebra to describe them. This is MeloPresto's structural argument for *democratizing* the deepest harmonic territory of the Western canon: making it accessible to teenagers in Nairobi or Lagos on terms that bypass conventional music-theory gatekeeping. Combined with the cross-cultural reach of the syntonic-VTR-as-world-music-substrate (`Theory.md` §3.6), this positions MeloPresto Learn as a tool of *equalization* across both Western canon and global tonal traditions, not as one-directional Western export.

### 1.6 Target User

The initial audience is Global-North learners and educators reached through niche communities. Players of monophonic band and orchestral instruments who want to learn music theory are the first target. They are a market rather than a single community, so they are served by MeloPresto's own AP Music Theory–compatible courseware, not by a Community Pack (see `Plans/AP_Music_Theory_Gap_Analysis.md`). Choral educators using movable Do are the second target and the first community, served by the first Community Pack. Community Packs adapt MeloPresto Learn’s lessons, sounds, notation, assessment, repertoire, and teaching resources to each community. The launch product supports macOS and Windows together and accepts the iOS or Android phone instrument.

### 1.7 Relationship to Prior Work

MeloPresto Learn implements the educational framework described in:

- Plamondon, Milne, & Sethares, "Sight-Reading Music Theory: A Thought Experiment on Improving Pedagogical Efficiency," unpublished manuscript, 2009; submitted to the *Journal of Music Theory Pedagogy* and not accepted. (The foundational manuscript describing MeloPresto as a thought experiment.)
- US Patent Application US 2008/0072738 A1, "Isomorphic Solfa Music Notation and Keyboard," Plamondon & Gorow, 2008. (The patent describing the original MeloPresto Staff, crescent clef, scale dots, tonic indicator, pointed noteheads, and isomorphic transposing keyboard; the current glyph system in §3.3 supersedes the patent figures.)
- Plamondon, "The ThumMusic System," Thumtronics, 2009. (An earlier system description.)

MeloPresto Learn is the first attempt to implement these ideas as shipping software.

---

## 2. Platform requirements

### 2.1 Minimum Hardware

| Requirement | Launch requirement |
|---|---|
| Desktop operating system | Supported current macOS and Windows release ranges, defined before implementation freeze |
| Display | Desktop or laptop display suitable for notation, video, feedback, and course navigation |
| Instrument | Paired iOS or Android phone running MeloPresto Jammer |
| Connection | Consumer-ready local or direct low-latency transport with clear recovery behavior |
| Storage | Sufficient for the application and installed Community Packs |

### 2.2 Instrument device

MeloPresto Learn requires an iOS or Android device running MeloPresto Jammer. The supported transport and pairing experience must work consistently across all four launch combinations.

---

## 3. The Four MeloPresto Isomorphisms

MeloPresto achieves its pedagogical power by exploiting the mutual isomorphism of four music-representation technologies. Each exposes the same underlying structure — the rank-2 temperament lattice — through a different sensory channel. MeloPresto Learn displays and coordinates all four.

### 3.1 Isomorphic Button-Field (on the jammer)

The Wicki-Hayden isomorphic pitch-layout displayed on the MeloPresto Jammer's touchscreen. Any given interval's button-field shape is the same everywhere — pressing any two buttons that have the same geometric relationship sounds the same musical interval. Therefore, any given sequence or combination of musical intervals (a scale, a melody, a chord, a chord progression) has the same shape within a key and across all keys. The button-field is transpositionally invariant.

MeloPresto Learn does not display the button-field itself (that is the jammer's job), but it must understand the button-field's geometry in order to provide fingering guidance and to interpret performance events received from the jammer.

### 3.2 Tonic Solfa

MeloPresto uses **movable Do with a La-based minor**. The absolute pitch associated with a given canonical note-class name changes with every key, but the tonal relationships among the notes are the same in every key (i.e., are invariant). `CanonicalNoteClassName` gives a unique name to each of the 35 MeloPresto note classes:

| Double-flat | Flat | Natural | Sharp | Double-sharp |
|---|---|---|---|---|
| Du | De | Do | Di | Dy |
| Ru | Ra | Re | Ri | Ry |
| Mu | Me | Mi | My | Mw |
| Fu | Fe | Fa | Fi | Fy |
| Su | Se | So | Si | Sy |
| Lu | Le | La | Li | Ly |
| Tu | Te | Ti | Ty | Tw |

Several names are novel to MeloPresto. They name flat, sharp, double-flat, and double-sharp note classes that are enharmonically equivalent to diatonic notes in 12-edo but are distinct positions in MeloPresto's 35-class model. This distinction matters when exploring non-12-edo tunings.

MeloPresto names modes after their tonics: "Do-mode" (= "major"), "Re-mode," "Mi-mode," "Fa-mode," "So-mode," "La-mode" (= "natural minor"), "Ti-mode." This makes the naming system modular — "[scale name] [tonic]-mode" describes any mode of any scale (e.g., "diatonic La-mode," "double harmonic Re-mode") — and replaces the conventional Greek mode names, which MeloPresto rejects as opaque (per `Nomenclature.md` §3 / Vocabulary discipline).

### 3.3 MeloPresto Staff (Chromatic Staff with Tonic Solfa)

The **MeloPresto Staff** combines tonic solfa with tuning-responsive notation. MeloPresto notes retain their identities on the two-dimensional note-lattice centred on Re0; interval widths in cents are derived from the current period and generator, and the same tuned interval has the same vertical displacement. The notation is key-independent except for the pitch indication attached to the tonic indicator.

Historical chromatic-staff designs include Roualle de Boisgelou’s, described from a manuscript extract in Rousseau’s *Dictionnaire de musique* (Paris edition dated 1768), art. “Système,” pp. 467–474. An earlier chromatic staff appears in Johann Mattheson’s *Kleine General-Baß-Schule* (Hamburg, 1735), pp. 122–123, credited there to an unnamed doctor of medicine. These historical antecedents do not define MeloPresto’s note-lattice or its tuning-dependent interval widths.

It differs from the traditional grand staff in several ways:

- **Tuning-responsive equal-interval spacing.** Equal-sized tuned intervals are represented by equal-sized vertical displacements, regardless of key or transposition. Staff locations are horizontal isotones derived from the active period and generator, so they move continuously as tuning changes.
- **Staff locations.** On MeloPresto Staff, lines and the spaces between them both count as staff locations (unlike MeloPresto Sequencer, where only the lanes between lines count). In 12-edo this places Do, Re, and Mi on successive staff lines, Fa on the space above the Mi-line, and So, La, and Ti on successively higher spaces; drawn lines therefore fall every 200 cents, seven per octave counting both bounding Do-lines.
- **Drawn staff lines (canonical, owner ruling 2026-08-14): the N-limit scaffold.** Solid red Do-lines are drawn at the period boundaries (the 2-limit octaves). Between them, dashed full-width lines are drawn at exact Just Intonation ratios, colored by prime limit: 3-limit (9/8, 4/3, 3/2) in violet; 5-limit (5/4, 5/3, 15/8) in green; the 7-limit septimal Blue Notes (7/6, 7/5, 7/4) in blue; and the 11-limit undecimal pole of the Blue Axis (11/9, 11/8, 11/6) in light blue. Every line is a tuning-independent ratio fact: the staff stays constant while noteheads migrate as the tuning changes, every diatonic note of the syntonic scale sits on a line, and chromatic notes fall visibly between lines. The 7- and 11-limit lines are gated by their Valid Tuning Ranges (VTRs), derived in the Kernel from the order-consistency criterion of Milne, Sethares & Plamondon, "Tuning continua and keyboard layouts" section 3, with the syntonic mappings 7 to +10 generators and 11 to -13 generators: they all hide at exactly 12-edo (whose closed 12-note chain conflates every extended mapping) and light up as the tuning moves toward quarter-comma meantone, where the +10 mapping renders 7/4 almost exactly. This scaffold belongs to the static timbre paradigm (fixed harmonic timbres with Just Intonation consonance targets; see Wikipedia's Dynamic Tonality article) and is canonical within the syntonic diatonic VTR of 686-720 cents. Communities whose instruments use strongly inharmonic spectra may create different staff-line, sound, and lesson resources through Community Packs based on their own musical claims and evidence. When the N-limit set is switched off, the earlier first-approximation rendering (red Do-lines plus one dashed yellow mid-period line at 600 cents) remains the fallback. The red octave lines nod to Guido d'Arezzo's colored lines, applied differently.
- **Crescent clef.** A crescent-shaped clef symbol replaces the treble and bass clefs. It is built from an octave-tall outer oval (1200 cents tall, 1600 cents wide, outline at the Do-line pen width, top and bottom overlying the two Do-lines) and an inner circle of diameter 1200 cents; deleting the right-hand halves closes the left semi-ellipse and left semicircle into a crescent, filled white and stroked black, whose tips lie on — and hence point to — the Do-lines, whatever the key, register, scale, or mode. The full-width difference (1600 − 1200 = 400 cents) is two 200-cent waist gaps, each equal to the 12-edo line-to-line spacing — the clef is built from the staff's own lower-level geometry. The time signature may be kerned leftward into the concave space between the crescent's tips.
- **Scale dots.** A stack of dots at the far left of the staff indicates which notes are in the current scale. Every displayed scale-dot label is the full note name, including its structural octave subscript, in the selected naming tradition. Repeated octaves have distinct names; coincident notes retain all their full names. These identities follow the Kernel’s lattice numbering and do not change when the Reference Pitch or tuning changes. Scale dots are not a separate glyph family: each dot reuses the notehead of its member's accidental class, normalized to 100 cents tall so adjacent chromatic locations never collide. White Note members use the platform's hollow (half-note-style) lozenge — black outline, white fill; non-natural members use the solid MeloPresto notehead (triangle or square, in its meaning-bearing orientation), always solid black since they are outside the White Note set by definition. The current tonic is marked by the tonic indicator drawn over its scale dot: a hollow vertex-up square, black outline at a 10-cent pen, transparent fill, 130 cents tall, so the underlying dot remains visible through it. Over a triangle dot the indicator alone shifts one twelfth of the dot height (about 8 cents) toward the triangle's centroid — downward over sharps, upward over flats — while dots and noteheads never move from their pitch-true placement.
- **Tonic indicator.** The tonic indicator marks the current tonic and moves with the mode: Do-mode places it on Do, Re-mode on Re, La-mode on La. MeloPresto is movable-tonic — an indicator fixed at Do would be redundant. Collection placement (e.g., the Diatonic Parallel Minor Notes) is shown by rotating the scale-dot collection, with dots re-evaluating their glyphs as their classes change; mode rotation and collection rotation are distinct, so in the parallel-minor case the indicator remains over Do because the tonic stayed Do, while the dots rotate behind it (per the paper *The Parallel Notes* — a derived result, not a pinned glyph).
- **Shaped noteheads.** Accidental class is shown by notehead shape. Naturals (Fa, Do, So, Re, La, Mi, Ti) use the platform's default notehead — MeloPresto deliberately defines no natural notehead of its own, so unaltered notes render exactly as on a TiMS staff. Sharps (Fi, Di, Si, Ri, Li, My, Ty) are triangles with a vertex pointing up; flats (Fe, De, Se, Ra, Le, Me, Te) are triangles with a vertex pointing down. Double-sharps (Fy, Dy, Sy, Ry, Ly, Mw, Tw) are squares oriented vertex-up; double-flats (Fu, Du, Su, Ru, Lu, Mu, Tu) are squares oriented edge-up. The number of sides minus two expresses distance from the natural set; the upper contour distinguishes sharp from flat. Note that these are two glyphs, not four: one triangle and one square, each roughly the size of the conventional notehead, each used in two orientations (vertex-up sharp-wise, edge-up flat-wise).
- **Key-independent.** A pitch class name (C, Bb, F#, etc.) or frequency can optionally be placed to the left of the tonic indicator, but is preferably left unspecified — the MeloPresto Staff expresses intervallic relationships, not absolute pitch.

MeloPresto Staff is isomorphic with the MeloPresto button-field: the vertical position of a note on the staff corresponds directly to its position on the button-field. What you see on the staff is what your fingers do on the instrument.

### 3.4 tonnetz

The tonnetz (harmonic lattice / Euler lattice) is a map of tonal space that links pitches or chords by M5s and M3s. The axes of the tonnetz can be aligned with the hexagonal axes of the MeloPresto button-field, making the tonnetz a direct geometric representation of the instrument's layout.

The triangles formed by the intersecting axes of fifths, major thirds, and minor thirds enclose the major and minor triads of tonal space. Root movement of chord progressions traces geometric paths across the tonnetz.

MeloPresto Learn displays the tonnetz as an interactive visualization, highlighting the current chord, the current key, and the path of chord progressions. For `.melosong` material, those chord roots, chord tones, and transitions come from the song's `MeloProgression` view (`MeloPresto_Schema.md` §8.1) when present. This exposes the deep structure of harmonic motion in a way that is impossible on the traditional grand staff.

---

## 4. Communication Protocol

### 4.1 Overview

MeloPresto Learn and MeloPresto Jammer communicate over a local network. MeloPresto Learn is the **controller**; MeloPresto Jammer is the **instrument**. The protocol supports the following message types:

### 4.2 MeloPresto Learn → MeloPresto Jammer (Commands)

| Message | Purpose |
|---|---|
| `LOAD_PRESET` | Load a specific `.melopreset` (temperament, MeloPresto Sound, tuning, etc.) |
| `SET_KEY` | Set the current key (tonic note class — the note class onto which the tonic syllable maps) |
| `SET_MODE` | Set the current mode (Do-mode, La-mode, etc.) |
| `SET_TUNING` | Set the generator value (cents) |
| `SET_TEMPERAMENT` | Select a temperament from the factory list |
| `HIGHLIGHT_BUTTONS` | Highlight specific buttons on the jammer's button-field (for guided exercises) |
| `CLEAR_HIGHLIGHTS` | Remove all button highlights |
| `MUTE` | Mute/unmute the jammer's audio output |
| `PING` | Connection keepalive |

### 4.3 MeloPresto Jammer → MeloPresto Learn (Events)

| Message | Purpose |
|---|---|
| `NOTE_ON` | A button was pressed (includes canonical note-class name, octave, velocity, timestamp) |
| `NOTE_OFF` | A button was released (includes canonical note-class name, octave, timestamp) |
| `KEY_CHANGE` | The jammist performed a key-change gesture (includes old and new mode) |
| `TUNING_CHANGE` | The generator or temperament changed |
| `PRESET_LOADED` | Confirms a preset was loaded |
| `PONG` | Connection keepalive response |

### 4.4 Transport

- **Primary:** UDP over local WiFi. Low latency, connectionless. Messages are small (<256 bytes) and idempotent where possible.
- **Fallback:** Bluetooth RFCOMM. Higher latency but works without WiFi infrastructure.
- **Discovery:** mDNS/Bonjour for WiFi; standard Bluetooth pairing for BLE.
- **Latency target:** <50ms round-trip on WiFi; <100ms on Bluetooth.

### 4.5 Shared File Formats

Both apps read `.melosound` and `.melopreset` files. MeloPresto Learn also uses its own lesson format (`.melolesson`) described in §6.

---

## 5. MeloPresto Staff Renderer

### 5.1 Overview

MeloPresto Learn's most important visual component is the **MeloPresto Staff renderer** — a real-time notation display that renders music in MeloPresto Staff notation as described in the patent (US 2008/0072738 A1) and the 2009 paper.

### 5.2 Staff Layout

The MeloPresto Staff has no globally fixed line count. A finite Moment-of-Symmetry (MOS) scale and its embedding determine the lane identities in a period, while the active period and generator determine each lane's vertical ordinate. The familiar 5-large/2-small diatonic scale and its embedding produce 12 distinct staff locations at 12-edo (lines and the spaces between them both count as locations — see §3.3); identities may coincide at degenerate tunings and separate again as the generator changes. The crescent clef at the left establishes Do.

For non-12-edo tunings (17-edo, 19-edo, 31-edo, etc.), lines are derived rather than inserted into a fixed staff. A scale embedding with 31 lane identities can therefore produce 31 distinct staff locations per period at an appropriate 31-edo tuning, while equal-pitch identities share a location where the tuning makes them coincide. (Drawn lines follow the canonical N-limit scaffold in §3.3 — red Do-lines plus limit-colored, VTR-gated Just Intonation ratio lines — in every tuning; the ledger-line treatment is deferred.)

### 5.3 Real-Time Note Display

During a lesson, the renderer must:

- Display the score (the notes the student should play) scrolling from right to left (or top to bottom, configurable).
- Display the student's actual performance (received as `NOTE_ON`/`NOTE_OFF` events from the jammer) overlaid on the score, with correct notes in one color and errors in another.
- Indicate timing accuracy (early, on-time, late) via horizontal displacement or color coding.

### 5.4 Chord and Progression Display

For chord exercises, the renderer displays:

- Chord symbols in MeloPresto Notation, with the chord degree in the bass written as a `/N` suffix after the full chord description (e.g., "Do5/3" for a diatonic tertian Do triad with the third in the bass; "So7/5" for a dominant 7th chord on So with the 5th in the bass). The earlier prefix-digit form ("3Do", "5So7") is deprecated and is never emitted as part of a valid MeloPresto chord name. An omitted bass designation means root position. Where the top note matters, its degree is written as a `^N` suffix after the bass designation, if any (e.g., "Do5^1" for a root-position Do triad with Do on top, as at the end of a perfect authentic cadence); a top note outside diatonic Qq-mode is written `^Zz`, following the same rule as the bass.
- Root position and inversions shown via solfa-based chord names rather than figured bass or Roman numerals.
- Chord progression paths on the tonnetz (synchronized with the staff display).

### 5.5 Scale Dots and Tonic Indicator

The left edge of the staff always shows:

- Scale dots indicating which notes are in the current scale.
- The tonic indicator (a hollow vertex-up square drawn over the tonic member's scale dot — see §3.3) showing the current mode's tonic.
- When a key change or mode change occurs, the scale dots animate to their new positions.

---

## 6. Lesson System

### 6.1 Pedagogical Approach

MeloPresto Learn uses **implicit learning** — structured exposure that builds understanding through doing, not through memorizing abstract rules. The approach follows the "Sight-Reading Music Theory" framework:

- Students learn musical structures by playing them, seeing them on the MeloPresto Staff, and seeing their geometric relationships on the tonnetz — simultaneously.
- The isomorphism between button-field, staff, and tonnetz means that one physical experience (playing a chord) is automatically reinforced by two visual experiences (seeing it on the staff and on the tonnetz).
- No Greek mode names, no Roman numeral analysis, no figured bass, no key signatures. Everything is expressed in tonic solfa and geometric relationships.

### 6.2 Lesson Progression

Lessons progress through a structured sequence. The exact curriculum is a separate design document, but the app must support the following lesson types:

**Level 1: Single Notes**
- Finding and playing individual solfa notes on the button-field.
- Reading single notes on the MeloPresto Staff and playing them.
- Identifying intervals by their button-field shape and staff distance.

**Level 2: Scales and Modes**
- Playing diatonic scales in Do-mode (major) and La-mode (natural minor).
- Mode changes: same scale, different tonic (Do-mode → La-mode, etc.).
- Chromatic notes: introducing Ra, Me, Se, Le, Te and Ri, Fi, Si, Li, Di.

**Level 3: Chords**
- Diatonic triads: building them by shape on the button-field.
- The tonnetz visualization: seeing how triads tile tonal space.
- Inversions and voicings.

**Level 4: Chord Progressions**
- Common diatonic progressions (I–IV–V–I, ii–V–I, I–vi–IV–V, etc.) expressed in solfa (Do–Fa–So–Do, etc.).
- Seeing root movement as geometric paths on the tonnetz.
- Playing chord progressions from MeloPresto Staff notation.

**Level 5: Key Changes and Modulation**
- Transposing a melody to a different key (same interval shape, different starting button).
- Mode changes during a piece.
- Modulation: moving to a related key (up an M5, down an M5).

**Level 6: Dynamic Tonality**
- Exploring tuning: sliding the generator from 12-edo through meantone to 19-edo.
- Hearing consonance change as timbre tracks (or doesn't track) the tuning.
- Tuning progressions: automated tuning changes over a chord sequence.
- Temperament modulation.

**Level 7: Improvisation**
- Playing over chord progressions with increasing freedom.
- Call-and-response exercises.
- Free improvisation with real-time scoring feedback.

### 6.3 Lesson File Format (`.melolesson`)

Each lesson is a JSON file containing:

```json
{
  "lesson_id": "L3-04-diatonic-triads",
  "title": "Building Diatonic Triads",
  "level": 3,
  "sequence": 4,
  "preset": "default-meantone.melopreset",
  "tempo_bpm": 80,
  "time_signature": [4, 4],
  "instructions": [
    { "type": "text", "content": "Play the Do triad: Do, Mi, So." },
    { "type": "highlight", "buttons": ["Do", "Mi", "So"] },
    { "type": "play_along", "score": "..." },
    { "type": "tonnetz_highlight", "chord": "Do" }
  ],
  "scoring": {
    "pitch_accuracy": true,
    "timing_accuracy": true,
    "timing_tolerance_ms": 200
  }
}
```

### 6.4 Scoring and Feedback

After each exercise, MeloPresto Learn provides:

- **Pitch accuracy:** percentage of correct notes.
- **Timing accuracy:** percentage of notes within the timing tolerance.
- **Streak:** longest consecutive run of correct notes.
- **Visual replay:** the student's performance overlaid on the target score, with errors highlighted.
- **tonnetz replay:** the chord progression path the student actually played, compared to the target path.

Progress is stored locally and optionally synced to a cloud account.

---

## 7. tonnetz Visualizer

### 7.1 Overview

The tonnetz is displayed as an interactive 2D map of tonal space, aligned with the MeloPresto button-field's hexagonal geometry. It is one of the four isomorphic components and is central to MeloPresto Learn's pedagogical approach.

### 7.2 Display

- Nodes represent pitch classes, labeled from the selected SDK note-label pack.
- Axes of M5s, M3s, and m3s are drawn as colored lines (red for M5s, blue for M3s, green for m3s — matching the 2009 paper's conventions).
- Triangles formed by intersecting axes enclose major triads (upward-pointing) and minor triads (downward-pointing).
- The current chord is highlighted.
- Root movement during a chord progression is animated as a path across the tonnetz, using `MeloProgression` data from `.melosong` material when present.

### 7.3 Interactive Features

- Tap a node to hear the pitch.
- Tap a triad triangle to hear the chord.
- Drag across the tonnetz to hear a chord progression.
- Zoom in/out to see more or less of tonal space.
- Toggle among SDK note-label packs, such as canonical solfa and relative Western letters.
- Toggle between Do-mode and La-mode highlighting.

---

## 8. UI/UX Design

### 8.1 Screen Layout

MeloPresto Learn's screen is divided into two main areas:

**Top half (or left half in landscape): MeloPresto Staff**
- The scrolling notation display showing the current lesson's score and the student's real-time performance.
- Scale dots and crescent clef on the left edge.

**Bottom half (or right half in landscape): tonnetz / Instructions**
- Switchable between the tonnetz visualizer and the lesson instruction panel.
- During play-along exercises, the tonnetz is shown.
- During instruction steps, text and diagrams are shown.

### 8.2 Design Principles

1. **The staff is always visible.** The MeloPresto Staff is the primary display; it never disappears during a lesson.
2. **Dark theme by default.** Matches the jammer's dark performance screen; reduces eye strain.
3. **Large, readable notation.** The MeloPresto Staff must use the desktop display effectively and remain legible at supported window sizes.
4. **Minimal chrome.** No unnecessary menus or controls during a lesson. The student's attention should be on the staff and the instrument, not on the app.
5. **Accessibility.** High-contrast mode. TalkBack labels. Scalable text (90%–180%).

### 8.3 Navigation

- **Home screen:** Lesson list, organized by level. Progress indicators (stars, checkmarks, percentages).
- **Lesson screen:** Instructions → Play-along → Scoring → Next lesson.
- **Practice mode:** Free play with the MeloPresto Staff and tonnetz active but no scoring. The student can explore.
- **Settings:** Network configuration (find jammer), display preferences, tuning preferences.

---

## 9. Instrument connection and pairing

The mDNS flow below records the earlier local prototype. The production transport must support iOS-to-macOS, iOS-to-Windows, Android-to-macOS, and Android-to-Windows with a consistent user experience, measurable latency, clear consent, and reliable recovery.

### 9.1 Discovery

On first launch, MeloPresto Learn scans the local network for a MeloPresto Jammer instance broadcasting its availability via mDNS (service type `_melostrument._tcp`). The student selects their jammer from the list of discovered devices. The pairing is saved for future sessions.

### 9.2 Connection Lifecycle

1. MeloPresto Learn sends a `CONNECT` request to the jammer.
2. The jammer displays a confirmation prompt (to prevent unauthorized control).
3. Upon acceptance, the jammer enters **lesson-ready mode** and begins streaming performance events to MeloPresto Learn.
4. MeloPresto Learn sends `LOAD_PRESET` to configure the jammer for the current lesson.
5. During the lesson, MeloPresto Learn sends commands and receives events.
6. At lesson end, MeloPresto Learn sends `DISCONNECT`. The jammer returns to standalone Performance mode.

### 9.3 Offline Mode

If no jammer is available, MeloPresto Learn can run in **demonstration mode**: the MeloPresto Staff and tonnetz are fully functional, but there is no live instrument input. The student can tap notes directly on the MeloPresto Staff or tonnetz to hear them (using a built-in simple synth), but cannot do play-along exercises. This mode is useful for studying notation and theory without an instrument.

---

## 10. Content & Curriculum

### 10.1 Community Pack lessons

MeloPresto Learn supplies the lesson engine and the free introductory path for an active niche. Lessons, courses, assessments, sounds, notation behavior, and repertoire are primarily distributed through Community Packs. The first comparatively complete Choral Pack establishes the initial learning sequence and creator exemplar; the core application does not commit MeloPresto to a universal 100-lesson curriculum.

### 10.2 Lesson Authoring

An open `.melolesson` format (§6.3) allows third-party lesson creation. A companion web-based lesson editor is a future extension.

### 10.3 Song Library

Rights-cleared songs may be included in MeloPresto-created or third-party Community Packs. They are tagged by the musical, pedagogical, rights, attribution, and technical fields required by the Pack. MeloPresto does not impose one centrally curated cultural catalogue.

### 10.4 Localization

Lesson text and instructions must support localization. Initial launch languages follow the first Global-North community products; later Community Packs can add localized or tradition-specific labels and content. Interchange data uses structural note identities while applications and Packs select appropriate display labels.

---

## 11. Performance Requirements

| Metric | Target | Acceptable |
|---|---|---|
| Staff rendering frame rate | 60 fps | 30 fps |
| Note event display latency (from jammer) | <50 ms | <100 ms |
| Lesson load time | <2 s | <5 s |
| App launch to lesson ready | <5 s | <10 s |
| Storage (app + factory content) | <50 MB | <100 MB |
| RAM usage during lesson | <150 MB | <250 MB |

---

## 12. Future Extensions

### 12.1 AI-Assisted Feedback

- Real-time analysis of the student's playing patterns to identify weak areas.
- Adaptive lesson sequencing: the app adjusts difficulty based on performance.
- Personalized practice recommendations.

### 12.2 Ensemble Lessons

- Multiple jammers connected to one MeloPresto Learn instance.
- Part assignments: melody, chords, bass line.
- Ensemble scoring: how well did the group play together?

### 12.3 Community Content

- User-created lessons shared via a cloud repository.
- Teacher accounts that can assign lessons to students and track progress.
- Leaderboards and achievements (optional, culture-sensitive).

### 12.4 Advanced Notation Features

- Multi-voice notation (melody + accompaniment on the same staff).
- MeloPresto chord symbols with key-independent notation.
- Score export to PDF (in MeloPresto Staff notation).
- Import from MusicXML (automatic conversion to MeloPresto Staff notation).

---

## 13. Terminology

| Term | Definition |
|---|---|
| **MeloPresto** | MeloPresto Music System — the educational framework combining four mutually reinforcing technologies. |
| **MeloPresto Staff** | The chromatic staff with tonic solfa labels, crescent clef, scale dots, and tonic indicator. |
| **MeloPresto Learn** | The lessons/courseware category; this document specifies a reference learning client for it. |
| **MeloPresto Jammer / jammer** | The performance instrument app. Runs on a separate device. |
| **MeloPresto Sound** | A `.melosound` file containing the extracted partials and noise profile of a sampled instrument. Also the name of the app that creates them. |
| **jammist** | A person who plays a jammer. |
| **Do-mode** | The diatonic mode whose tonic is Do; conventionally called "major." Brightness rank 2 of 7. |
| **La-mode** | The diatonic mode whose tonic is La; conventionally called "natural minor." Brightness rank 5 of 7. |
| **Crescent clef** | The MeloPresto Staff's clef symbol. Its horns always point to Do. |
| **Scale dots** | Dots on the left edge of the MeloPresto Staff indicating which notes are in the current scale. |
| **Tonic indicator** | A hollow vertex-up square (130 cents tall, 10-cent pen, transparent fill) drawn over the scale dot of the current mode's tonic; it moves with the tonic. See §3.3. |
| **tonnetz** | The harmonic lattice — a 2D map of tonal space linking pitches by fifths and thirds. |
| **Interval-shape invariance** | See [Nomenclature](../Nomenclature.md#interval-shape-invariance-and-note-invariance). |
| **Note invariance** | See [Nomenclature](../Nomenclature.md#interval-shape-invariance-and-note-invariance). |

---

## 14. References

1. d'Arezzo, G., 1032, Letter to Michael. In Pesce, D., 1999, *Guido d'Arezzo's Regule rithmice, Prologus in antiphonarium, and Epistola ad Michahelem: A Critical Text and Translation*, The Institute of Mediaeval Music. ISBN: 978-1896926186.
2. Plamondon, J., Milne, A. J., and Sethares, W. A., "Sight-Reading Music Theory: A Thought Experiment on Improving Pedagogical Efficiency," unpublished manuscript, 2009; submitted to the *Journal of Music Theory Pedagogy* and not accepted.
3. US Patent Application US 2008/0072738 A1, "Isomorphic Solfa Music Notation and Keyboard," Plamondon, J. L. and Gorow, R. F., published March 27, 2008.
4. Milne, A., Sethares, W. A., and Plamondon, J., "Isomorphic Controllers and Dynamic Tuning: Invariant Fingering over a Tuning Continuum," *Computer Music Journal*, Winter 2007, Vol. 31, No. 4, Pages 15–32.
5. Milne, A., Sethares, W. A., and Plamondon, J., "Tuning Continua and Keyboard Layouts," *Journal of Mathematics and Music*, Spring 2008.
6. Plamondon, J., Milne, A., and Sethares, W. A., "Dynamic Tonality: Extending the Framework of Tonality into the 21st Century," Proc. of the Annual Conference of the South Central Chapter of the College Music Society, 2009.
