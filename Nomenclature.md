# MeloPresto Nomenclature

*Living document. Started 1 May 2026.* *Canonical source for MeloPresto terminology. When in doubt, this file wins; specs and code should be conformed to it.*

For foundational structural and mathematical claims (the "why"), see [MeloPresto Theory](https://melopresto.com/papers/theory/).

*For historical/conceptual narrative, see `DT_Synthesis.md`.*

**Force.** Every section of this document is marked with the force of what it states. *System*: a fact or a name of the MeloPresto Music System; two certified applications, or two certified lessons, that disagreed about it could not both be right. *House*: how MeloPresto LLC's own applications and documents speak and are designed; others may do otherwise. *Preference*: the founder's own reasons and tastes; nothing has to agree with them to conform. A subsection, paragraph, list item or table row marked otherwise overrides its section.

---

## 0. Discipline

### 0.1 Foundational principles

*Force: House.*

**Coherence.** A musical relationship carries over from one task to another, such as naming, reading, playing or transposing an interval.

**Simplicity.** How briefly the rules for a specified task can be stated, including all exceptions.

**Elegance.** One simple rule explains several relationships or serves several purposes while preserving the distinctions the music requires.

**Transparency.** The way we represent a musical relationship makes it apparent to the musician.

**Kolmogorov complexity.** The length of the shortest program that produces a specified result in a fixed universal programming language.

See [What Makes a Music System Coherent?](https://melopresto.com/papers/coherence/) for examples, comparisons with TiMS and ways to measure simplicity. For the proposed correspondence between the button-field and the brain’s representation of tonal relationships, see *MeloPresto Theory*, §1.1.

### 0.2 Tactical discipline

*Force: House.*

#### 0.2.1 Occam's Razor

Use the fewest rules and terms that preserve every distinction the musician needs.

#### 0.2.2 Maximum meaning density in user-facing labels

All user-visible labels in MeloPresto Suite surfaces use plain-language terms in the MeloPresto musician's locale, or numeric quantities with clear units. Tempo: "BPM: 92," not "♩=92." Dynamics: "loud" (in locale), not "f." Tempo curves: "slowing to BPM: 60," not "rit." Articulation: "short," not "staccato." A MeloPresto musician should never need a decoder ring to read a MeloPresto Suite display.

The Italian musical vocabulary (rit., accel., rubato, pp, mf, sforzando, fermata, marcato, …) was a printing-era export protocol that let a Venice score be playable in Stuttgart. In a digital, locale-aware world it has no place on user-facing surfaces. Replace each term with the underlying property, rendered directly when possible (bar opacity for velocity, leading-edge flare for emphasis, faded right edge for hold-open) and labeled in the local language when a label is needed.

The line: specialized vocabulary stays *only* when it names a structural concept the MeloPresto musician composes / performs / improvises *with*. Solfa syllables, mode names, interval names, lattice coords — those carry real density and survive. Performance-instruction shorthand doesn't and goes.

Internal technical terms (P8, M5, VTR, edo, NoteName, NoteClass, schema field IDs) are different — they live in MeloPresto docs and code, where precision-for-implementers matters more than novice-readability. Those stay.

#### 0.2.3 One concept, one word — and vice versa

Each MeloPresto technical term names exactly one concept; each concept has exactly one canonical MeloPresto term. Specs, code, comments, identifiers, and user-facing strings must use the canonical term and reserve it for its defined sense.

When two related-but-distinct concepts share a borrowed term in conventional vocabulary (e.g., "shear" and "offset" both colloquially describing row-staggering on a hex grid; "octave" as both an interval and a range of notes), MeloPresto picks separate words for each concept and pins each one in this document. The conventional collisions are not preserved.

When in doubt, define the term here first, then use it consistently everywhere else. If you find yourself reaching for a synonym to vary your prose, don't — pick the canonical term and stay with it. Variety obscures structure; consistency reveals it.

#### 0.2.4 Progressive disclosure

*Force: System.*

**Progressive disclosure** is the canonical MeloPresto term for revealing partial truths one at a time: teaching the first, true, simple ideas of a complex topic first, then adding more ideas later, with no "unlearning". It is a first-class concept in MeloPresto-based pedagogy. MeloPresto surfaces should expose the simplest useful truth first while preserving the deeper structure needed for later levels. This discipline applies across MeloPresto, not only to harmony: file formats, lessons, displays, notation, naming, tuning, rhythm, performance guidance, and analysis.

Progressive disclosure is not permission to encode falsehoods. The underlying model should keep the richer structure, provenance, uncertainty, and alternate valid readings where they matter; user-facing or level-facing views choose how much of that structure to reveal at a given moment. The practice advances MeloPresto's mission by letting beginners act knowledgeably now without trapping advanced MeloPresto musicians inside beginner simplifications later.

A canonical example is the English spelling rule “i before e, except after c, or when sounding like a in neighbor and weigh.” It has three levels of disclosure: first, “i before e” helps with *believe*; next, “except after c” adds *receive*; finally, the long-a exception adds *neighbor* and *weigh*. Each level helps the learner spell more words correctly without having to learn all the exceptions at once.

For Western-music entry pedagogy, MeloPresto may begin in 12-edo (the tuning that divides the octave into 12 equal steps) without mentioning tuning at all, begin with the diatonic scale so interval names can be introduced from the outset, introduce the chromatic scale later, and introduce tunings other than 12-edo later still. The beginner-facing sequence is deliberately partial; the underlying MeloPresto model remains capable of representing the more complete tuning, scale, chromatic, and cross-tuning structure when the MeloPresto musician is ready.

#### 0.2.5 De jure and de facto standards

*Force: House.*

**De jure** means *by law*: established through a law or other formal rule. **De facto** means *by practice*: established through actual use, regardless of formal status. MeloPresto materials use these terms consistently when describing standards. State the relevant domain and period, and distinguish formal adoption from prevalence in practice; an official standard can be voluntary, and actual practice can differ from it.

### 0.3 Self-application

*Force: House.*

The discipline applies recursively to itself. *Discipline*, *rule*, *convention*, and *principle* are not interchangeable in MeloPresto docs: **discipline** is the practice of holding terms and design choices to the foundational principles; **rule** is a specific instance of the discipline; **convention** is a discipline applied to formatting or labeling; **principle** is a structural claim about why a rule or convention is correct. Foundational principles (§0.1) name the *why*; tactical rules (§0.2) name the *how*; conventions live in the body of this document where they apply.

---

## 1. The System

*Force: System.*

| Term | Definition | Source |
|---|---|---|
| **MeloPresto** | *[House]* MeloPresto Music System. The full MeloPresto brand precedes public product and system-concept descriptors. | MeloPresto naming standard |
| **TiMS** | *[House]* The West's **T**raditional **i**ncoherent **M**usic **S**ystem: conventional Western staff notation and the music theory built on it. The lowercase **i** means *incoherent*. For the comparison, see [§0.1](#01-foundational-principles). MeloPresto is a replacement for TiMS, not a pathway into it. | MeloPresto naming standard |
| **Smarten-up** | *[House]* To expose the elegant deep structure of tonality by stripping away anything that is not isomorphic with it. The MeloPresto Music System always smartens-up; it never dumbs-down. | MeloPresto house style |
| **MeloPresto Nomenclature** | The set of names serving playing, analysis and teaching in the MeloPresto Music System, as defined in this document. Call it the MeloPresto Nomenclature, not a "set of names". | MeloPresto naming standard |
| **MeloPresto's Coherent UI** | The MeloPresto Music System's novel collection of UI (User Interface) components, which displays and controls musical information in a single, unified, synergistic whole rather than as an accretion of random cruft. "Coherent UI" is always capitalized. For how its parts are aligned, see "Align" in §6. | MeloPresto naming standard |
| **Coherent Naming** | The naming aspect of MeloPresto's Coherent UI. Always capitalized. | MeloPresto naming standard |
| **Coherent Geometry** | The geometry aspect of MeloPresto's Coherent UI. Always capitalized. | MeloPresto naming standard |
| **MeloPresto Suite** | *[House]* The family of MeloPresto applications and related offerings. A descriptor does not itself establish a separate application or trademark. | MeloPresto naming standard |
| **MeloPresto Jammer** | *[House]* MeloPresto LLC's free and open source jammer app. It is the instrument-only application. A device running the application is a jammer when used as the musical instrument. | MeloPresto naming standard |
| **jammer** | Any musical instrument or app that enables the display and control of musical information via a Wicki-Hayden button-field. The "MeloPresto™ Jammer" app is a free and open source jammer app from MeloPresto LLC. The generic noun is lower case: "jammer", not "Jammer". The theory, notation, nomenclature and overall system use MeloPresto followed by the appropriate descriptor. | MeloPresto naming standard |
| **jammist** | A person playing a jammer. This word does not label every learner, composer or user of the system. | MeloPresto naming standard |
| **MeloPresto Sound** | *[House]* The sampling/analysis app. Produces `.melosound` files. | MeloPresto Jammer Spec §1.4 |
| **MeloPresto DT_Synth** | *[House]* MeloPresto's free and open source Dynamic Tonality synth. Do not call it "MeloPresto Synth". | MeloPresto naming standard |
| **MeloPresto Real-Time Data Exchange Format** | That which is documented, with sample code, in the MeloPresto SDK's (Software Development Kit's) description of MeloPresto's real-time data exchange formats. | MeloPresto naming standard |
| **Connect tab** | *[House]* The app tab that holds the MIDI (Musical Instrument Digital Interface) and connection controls. Do not call it the "MIDI tab". | MeloPresto naming standard |
| **MeloPresto Learn** | *[House]* The likely category for first- and third-party MeloPresto Certified lessons and courseware; not necessarily one standalone application. | MeloPresto naming standard |
| **MeloPresto Core Lessons** | *[House]* MeloPresto LLC's free lessons, within MeloPresto Learn. They are designed to help novices reach competence radically faster, although true mastery will always take a lifetime. MeloPresto Journeyman certification marks completion of the Apprenticeship. Advisory Council members' own lessons build on or replace the Core Lessons. | MeloPresto naming standard |
| **MeloPresto Woodshed** | *[House]* The free and open source, blues-based, AI (Artificial Intelligence)-assisted lesson-delivery app in the MeloPresto Suite, and the app that is the center of study, practice, and play within the MeloPresto Music System. In jazz, a "woodshed" is the safe, quiet place where a musician practices in private before taking what was learned on stage. Its name is aligned with MeloPresto Jammer, MeloPresto Score, and MeloPresto DT_Synth. The app is always named MeloPresto Woodshed and is never called bare "Woodshed", because MeloPresto is the sole trademark. | MeloPresto naming standard |
| **`.meloscore`** | File format: a native MeloPresto Score document. Reuses the MuseScore ZIP score-container machinery, including its established internal score XML, style, image and settings members. A notation-editor document, distinct from the structured timed-note `.melosong` format. Existing `.mscz` and `.mscx` remain interoperable formats. | MeloPresto Score application identity |
| **`.melosong`** | File format: a song — an authored composition or a captured performance. JSON canonical (optional CBOR binary). Used by MeloPresto Woodshed, MeloPresto Jammer, and MeloPresto Learn for any timed-note content. The same file carries authored compositions, captured performances, improvisations over a frame, and composition templates, with pedagogical use determined by which fields are populated. | MeloPresto Woodshed Spec §7; `MeloPresto_Schema.md` |
| **Canonical Scholarly MeloPresto Song Arrangement** | The maximum-level `.melosong` arrangement for a musical work: the compact performance data plus the fullest available harmonic interpretation, source evidence, competing claims, provenance, rights flags, and audit history. It is the canonical derivation source for lower-level arrangements of the same work, not necessarily the only legitimate arrangement in the ecosystem. | `MeloPresto_Schema.md` §8.1 |
| **Leveled MeloPresto Song Arrangement** | A smaller `.melosong` arrangement derived from a Canonical Scholarly MeloPresto Song Arrangement and optimized for a declared learner or performer level. It carries the selected defensible interpretation path, the metadata needed to play and teach that level offline, and a derivation link back to the canonical scholarly source instead of embedding the full scholarly claim graph. | `MeloPresto_Schema.md` §8.1 |
| **MeloPresto Progression** | The extractable harmonic progression of a `.melosong`: chord roots, chord tones, harmonic transitions, and any analysis metadata needed to render harmonic motion on the tonnetz or teach the song's theory. It is not necessarily a separate track; it is the canonical harmonic view integrated into the song structure and aligned to the song's own timing and section boundaries. | (new) |
| **`.melosound`** | File format: a MeloPresto instrument sound — the spectral / partial / noise-profile data needed to drive modal synthesis. JSON envelope with base64-embedded SDIF spectral data; single file, no sidecar (per §0.2.1 — sidecar is the wrong pattern for 1:1 binary-plus-metadata). | MeloPresto Jammer Spec §8.3 |
| **`.melopreset`** | File format: a complete snapshot of a jammer's state — references a `.melosound` plus tuning, timbre, envelope, and motion mapping. JSON. | MeloPresto Jammer Spec §8.2 |
| **`.melolesson`** | File format: a MeloPresto Learn lesson — typed sections (theory, perform, improvise, compose, analyze) with prompts and references to `.melosong` files used as exercise material. JSON. | MeloPresto Learn Spec §6.3 |
| **`.meloprofile`** | File format: a MeloPresto musician's profile — identity, settings, scores, and history across all four progression tracks (theory, perform, improvise, compose). JSON. The durable record of a MeloPresto musician's evolving musicianship. | (new) |
| **`.melopkg`** | File format: a MeloPresto bundle — zip container with a `manifest.json` declaring the bundle's `type` (course, plugin, song-pack, sound-pack, theme, locale-pack, …). One bundle format, many bundle uses. | (new — bundle scope still under discussion) |

### Musical stages and research role

*Force: System.*

| Term | Definition | Source |
|---|---|---|
| **Novice** | Someone who may have taken lessons in singing or on a monophonic instrument (one that sounds one note at a time), but does not understand how music works well enough to compose, improvise, or perform their own music. | MeloPresto naming standard |
| **MeloPresto Apprentice** | Someone who was a Novice and is now on the way to becoming a MeloPresto Journeyman through the MeloPresto Music System's Apprentice-phase materials. | MeloPresto naming standard |
| **MeloPresto Journeyman** | Someone certified by MeloPresto as having completed the Apprenticeship, such that they can be expected to add value to a mixed ensemble of like-minded musicians by composing, improvising, and performing music within the MeloPresto Music System. Third-party lessons make it easy for MeloPresto Journeymen to use MeloPresto's uniquely simple exposure of Dynamic Tonality to explore the music of other genres, eras, and cultures. | MeloPresto naming standard |
| **MeloPresto Master** | A former MeloPresto Journeyman whose masterwork has been certified as such by MeloPresto. MeloPresto Masters deserve heightened respect and deference from the MeloPresto Community and are expected to contribute selflessly to it. | MeloPresto naming standard |
| **MeloPresto Researcher** | Someone—expected but not required to be a MeloPresto Master—who actively seeks to advance the State of the Art in music-making through any means. Composers, improvisers, and performers do so by creating works of art that transcend what was thought possible; scientists by systematic research that creates new falsifiable understanding of the world when seen through the lens provided by MeloPresto; and entrepreneurs by creating goods, services, or business models that reduce costs, accelerate learning, increase success rates, or broaden access. | MeloPresto naming standard |

**Monophonic.** A "monophonic" instrument is one which — like the human voice and the trumpet — is generally used to play one note at a time. Do not write "single-line" for this sense.

### Learning, courseware and community

*Force: House.*

| Term | Definition | Source |
|---|---|---|
| **The MeloPresto Method** | The method of instruction used by MeloPresto Certified courseware within the MeloPresto Music System. | MeloPresto naming standard |
| **Koster Effect** | Learning delivers so much intrinsic fun that the student chooses to binge-study, thereby minimizing calendar-time-to-competence. | MeloPresto naming standard |
| **Stairway to competence** | Progressive learning as a stairway of small competence steps, climbed so rapidly that they engage the Koster Effect. See also "Progressive disclosure" in §0.2.4. | MeloPresto naming standard |
| **Levels** | MeloPresto's inter-related levels of (1) a song's danceability, (2) the complexity of a song's musical arrangement, and (3) the performance skill needed to (a) dance and/or (b) play that song. | MeloPresto naming standard |
| **Community-enabling design** | MeloPresto's community-oriented design approach. Do not call it "Smule-like". | MeloPresto naming standard |
| **Blues Family Tree** | The family tree of blues-derived genres, whose root is the Blues. | MeloPresto naming standard |
| **BLib** | MeloPresto's copyright-free library of historical blues recordings. | MeloPresto naming standard |

### File-extension naming convention

The canonical filename extensions are **.meloscore, .melosong, .melosound, .melopreset, .melolesson, .meloprofile and .melopkg**. Song examples, lesson consumers and the sound library use the new filenames; sound-library payloads use .melosound directly, with JSON (JavaScript Object Notation) contents. Preset, lesson-container, profile and package suffixes also name the specified formats; this statement does not claim that all corresponding applications or readers are implemented. MeloPresto Score registers .meloscore as its own native document type; registration of the other formats belongs to their implementing applications. Use lowercase extensions. Existing data-field names and transport media-type identifiers remain their established contracts.

### Public and internal naming convention

*Force: House.*

Every public product and system concept uses the full **MeloPresto [descriptor]** pattern: **MeloPresto Staff**, **MeloPresto Theory**, **MeloPresto Notation**, **MeloPresto Sound** and corresponding descriptions. **MeloPresto Score** names the notation application; **MeloPresto Notation** names the notation system. Do not coin public MeloStaff, MeloTheory, MeloScore or other shortened compound brands.

Write the name as **MeloPresto™** followed by its descriptor: MeloPresto™ Music System, MeloPresto™ Theory, MeloPresto™ Notation. Include the ™ religiously on first use: the first time the name appears in a public page or document, it carries the ™. Do not write MeloPresto® until the mark is registered; a preliminary registration is not sufficient to use the ® sign.

**MeloPresto Jammer** is MeloPresto LLC's own jammer app, the instrument-only application. **MeloPresto Learn** is likely a category of first- and third-party **MeloPresto Certified** lessons and courseware. **MeloPresto Woodshed** is the title of the app that is the center of study, practice, and play.

A **jammer** is any musical instrument or app that enables the display and control of musical information via a Wicki-Hayden button-field; **jammist** means only the player of a jammer. Use lowercase for the generic nouns, with plurals **jammers** and **jammists**. Describe other participants by their actual roles, such as learner, composer or teacher. Retired names appear only as historical evidence, never as current alternatives.

Internal implementation identifiers may use `melo_note`, `meloNote`, `MeloNote` and equivalent language conventions when the MeloPresto distinction is useful. A MeloPresto note is a point on MeloPresto Theory's two-dimensional lattice. Internal abbreviated identifiers do not establish abbreviated public brands.

The public mark-placement pattern puts the mark after MeloPresto and before the descriptor. Plain names here omit trademark symbols. This convention does not assert registration status or create separate legal entities, product trademarks or certification rights; the applicable trademark and licensing records govern those matters.

---

## 2. Solfa (Movable Do)

*Force: System.*

MeloPresto uses **tonic solfa with movable Do**; its full name is **Movable Do with a La-based minor**. Note-class names are key-independent; what shifts with key is which absolute pitch each name plays. A jammer, whether an application or a physical device, supports on-demand electronic transposition by design. Changing the Reference Pitch associated with Re₀ changes every note’s pitch mapping; Re₀ itself remains the same note. The seven naturals span seven consecutive positions in the stack of fifths.

Applying MeloPresto notation to fixed-pitch acoustic instruments is deferred. The patent’s fixed-concert embodiment remains historical design material, not current implementation authority.

### Names, not syllables

The MeloPresto Music System names note-classes using extended two-letter tonic solfa syllables, which MeloPresto calls "names", not "syllables".

### Solfa systems

- **Movable Do with a La-based minor.** The solfa system MeloPresto uses. It is neither Fixed Do nor Do-Based Minor.
- **Do-Based Minor.** A form of Movable Do in which the tonic of all modes is Do (the opposite of La-Based Minor). MeloPresto does not support it in version 1, but expects to support it in version 2.
- **Fixed Do.** An alternative set of names for pitches, in which Do = C no matter what the key or tonic. The MeloPresto Music System does not support Fixed Do in version 1, and does not expect to support it until version 3 at the earliest. Call it "Fixed Do", not a "pitch-class-based fallback".

### Note-class vs. label

The 35 stack-of-fifths positions in the MeloPresto scope (M5 ∈ [−17, +17]) are **note-classes**, meaning language-neutral abstract identities. The term parallels "pitch class" from conventional music theory, but in MeloPresto the abstract identity is structural: a lattice equivalence class of *notes*, not of *pitches*. Notes are structural, pitches are perceptual, and the equivalence is octave equivalence over the lattice; see MeloPresto Theory [§1.1](https://melopresto.com/papers/theory/#11-the-vector-is-the-interval-the-name-is-a-label). The labels below ("Fa", "Do", "So", and so on) are the English movable-Do rendering of those note-classes; they are the canonical MeloPresto labels but not the only ones. Equivalent renderings exist in other traditions and the libraries support them via locales:

*[House]* - **English / Italian movable Do**: Fa, Do, So, Re, La, Mi, Ti (the canonical MeloPresto labels — used throughout this document and the specs).
- **Hindustani sargam**: Sa, Re, Ga, Ma, Pa, Dha, Ni (in scale order; stack-of-fifths order is Ma, Sa, Pa, Re, Dha, Ga, Ni).
- **Western fixed-Do letters**: F, C, G, D, A, E, B (in stack-of-fifths order, when Do = C).
- **Slendro**: Ji, Ro, Lu, Ma, Nem for Do, Re, Mi, So, La (the Indonesian slendro number names ji 1, ro 2, lu 3, ma 5, nem 6); every other note-class keeps its canonical label, except La double-flat, which is Lo. The [Slendro label pack](sdk/notation/note-labels/packs/slendro.json) is the mapping authority.
- **Other traditions** (Chinese gongche 工尺, French solfège with "Sol/Si", etc.) plug in as additional locales.

The note-class is the underlying identity; the label is the localized display. MeloPresto Jammer, MeloPresto Learn, and MeloPresto Woodshed must all support label localization so the system is usable by Kenyan, Indian, Chinese, and other-language students without rewriting the music theory.

**Note-class name (Xx).** The name of a note-class in a naming tradition. It names the note-class and all of its notes, not one note, and maps one-to-one to nGenerators (the number of major fifths (M5) from Re, counted positively sharpward and negatively flatward). A note name (XxN) adds the octave number and names one note.

### Naturals (7)

| Name | Stack-of-fifths position relative to Re | In C major |
|---|---|---|
| Fa | −3 | F |
| Do | −2 | C |
| So | −1 | G |
| Re |  0 | D |
| La | +1 | A |
| Mi | +2 | E |
| Ti | +3 | B |

### Sharps (one stack-of-fifths step right of a natural)

| Name | Of natural | In C major |
|---|---|---|
| Fi | Fa | F♯ |
| Di | Do | C♯ |
| Si | So | G♯ |
| Ri | Re | D♯ |
| Li | La | A♯ |
| **My** | Mi (novel — Mi♯) | E♯ |
| **Ty** | Ti (novel — Ti♯; coined on the My precedent — the y-vowel where the i-vowel sharp would collide with an existing name. The entity named is the locale-invariant note-class at chain +10; **Ty** is that class's EN_MOVABLE_DO label, and every locale labels this same class with its own name. This restores the §5 one-name-one-note bijection **for the EN_MOVABLE_DO locale**, which the former double assignment of "Di" to both chain +5 and chain +10 broke.) | B♯ |

### Flats (one stack-of-fifths step left of a natural)

| Name | Of natural | In C major |
|---|---|---|
| Te | Ti | B♭ |
| Me | Mi | E♭ |
| Le | La | A♭ |
| Ra | Re | D♭ |
| Se | So | G♭ |
| **De** | Do (novel — Do♭) | C♭ |
| **Fe** | Fa (novel — Fa♭) | F♭ |

Names in **bold** are MeloPresto-novel — they name flat/sharp notes that are enharmonically equivalent to diatonic notes in 12-edo but are distinct pitches in other syntonic tunings. (See MeloPresto Theory [§1.2](https://melopresto.com/papers/theory/#12-enharmonic-equivalence-is-a-12-edo-artifact-not-a-melopresto-concept) for why "enharmonic equivalence" is itself a 12-edo artifact, not a MeloPresto concept.)

### Double-sharps and double-flats

The outer fourteen names complete the `31NoteClassNames` contract and extend the vocabulary to five seven-note sets.

| Double-flat | Of natural | In C major | Double-sharp | Of natural | In C major |
|---|---|---|---|---|---|
| Fu | Fa | F♭♭ | Fy | Fa | F♯♯ |
| Du | Do | C♭♭ | Dy | Do | C♯♯ |
| Su | So | G♭♭ | Sy | So | G♯♯ |
| Ru | Re | D♭♭ | Ry | Re | D♯♯ |
| Lu | La | A♭♭ | Ly | La | A♯♯ |
| Mu | Mi | E♭♭ | **Mw** | Mi | E♯♯ |
| Tu | Ti | B♭♭ | **Tw** | Ti | B♯♯ |

The `u` ending identifies double flats. The `y` ending identifies double sharps except where `My` and `Ty` are already assigned to single sharps; those two names use `Mw` and `Tw`. Note identity supports the complete range even when a particular button-field layout exposes only an inner subset.

---

## 3. Scales and Modes

*Force: System.*

### Invariant

**Invariant** means unchanging despite changes to octave, key, tuning and the like. Its opposites are *variant*, *varies* and *variable*. Do not write "fixed" for this sense: to musicians, "fixed" suggests fixed Do.

### Scale

In MeloPresto, a scale is (1) a cyclic sequence of interval vectors summing to P8. (2) The well-formed scales of Diatonic Set Theory (N = 5, 7, 12, 17, 19…) are the exact cases where that cycle's derived NoteClasses form a contiguous N-note section of the Stack of Fifths with at most two step sizes (L and s) and no half-finished gaps. The cycle is the scale's structural identity; the choice of starting position in the cycle is the *mode*; the NoteClasses the scale traces are *derived* by anchoring the cycle at a chosen NoteClass and walking it.

*[House]* **Display convention on the MeloPresto button-field:** every scale displayed includes Re (M5 = 0), and is balanced around Re as centrally as possible — exactly centered for odd cardinalities (5, 7, 17, 19, 21), one extra position on one side for even cardinalities (12, 22). This reflects the MeloPresto button-field's central-column convention and the diatonic-set-theory symmetry that the MeloPresto layout embodies.

A scale is invariant under tuning (within the syntonic VTR), transposition, octave displacement, and absolute-pitch anchor; only its sounding cents-realization changes. The same diatonic cycle plays as Western diatonic in 12-edo, as near-just diatonic in ¼-comma meantone, and as Thai/West African equiheptatonic in 7-edo — all with the same note-button pattern on the MeloPresto button-field (note invariance).

See MeloPresto Theory [§4.1](https://melopresto.com/papers/theory/#41-a-scale-is-a-cyclic-sequence-of-interval-vectors) for the structure of a scale and [§4.5](https://melopresto.com/papers/theory/#45-tuning-examples-and-cross-cultural-comparison), Table 8, for examples of tunings in cents across musical traditions.

*[House]* **Pseudo-scale:** a scale invented to avoid teaching one or more non-scalar concepts. TiMS names and drills it as a scale, but a given body of music does not use it as one. Examples include the Harmonic Minor and Melodic Minor "scales", which avoid teaching the rules that rebuild minor-mode cadences toward Do-mode (the rules of Ionian-ization), and the Blues "scale", which avoids teaching the expressive bending of the Blue Notes, whose pitches do not coincide with those of 12-edo. "Harmonic minor", "melodic minor" and their modes are pseudo-scales of one kind: each is a mode's notes with a rule applied, and the added notes sound only while that rule is in force. The six-note "blues scale" is a pseudo-scale of a second kind: its added note is a bend written down as a note. Teach the concepts, not "Harmonic Minor scales" or "Melodic Minor scales".

*[House]* **Rare scale:** a scale that a given body of music seldom uses. A scale can be a rare scale in one body of music and a common scale in another.

### TiMS scale inventory and chord-book example

TiMS contains a total of **2,048 scales**, as detailed in the twelve volumes of [*The Universal Encyclopedia of Scales*](https://mdecks.com/theuniversalencyclopediaofscales.phtml). This is the count MeloPresto uses when stating how many scales TiMS has.

Alfred Music advertises **over 100,000 chords** for Don Latarski's 404-page [*The Ultimate Guitar Chord Big Book*](https://www.alfred.com/products/the-ultimate-guitar-chord-big-book-00-0229b). The publisher describes movable guitar chord fingerings that can be played in all twelve keys. This is a chord-book claim, not a count of distinct harmonic chord types or a total number of chords in TiMS.

### The Re₀-Centered Diatonic Scale and canonical diatonic names

The diatonic scale is a cycle of intervals, and that cycle can be placed starting from any note on the lattice (any combination of P8s and M5s). Its **canonical placement** puts the scale's center on the lattice origin (0, 0), which is invariantly named `Re₀`. This placement is the **Re₀-Centered Diatonic Scale**: the seven stack-of-fifths positions M5 ∈ [−3, +3], `{Fa, Do, So, Re, La, Mi, Ti}`. A placement other than the canonical one translates the scale along Re₀'s Stack of Fifths (the lattice points (0, M5)); no note moves. The placement is identified by its diatonic center, the note on that stack at the translated scale's center (for example, the Diatonic Parallel Minor Notes, the scale translated three fifths flatward, are centered on `Fa₋₂`, and the Diatonic Parallel Major Notes, the scale translated three fifths sharpward, are centered on `Ti₁`).

**Re₀-Centered** is the term for whatever is centered on Re₀. Always write the 0 as a subscript, and never write "Re-Centered". In all MeloPresto materials, the octave number of a note name is a subscript.

The Re₀-Centered Diatonic Scale is the source of nearly all canonical names in MeloPresto:

- **Note names.** The White Notes name invariant lattice locations. Every other note name (Te, Fi, Ra, …) extends the same stack of fifths.
- **Mode names.** Do-mode, Re-mode, … each name an invariant interval cycle. A mode can be started on any invariant lattice position, and each such position has an invariant note name `XxN`.
- **Chord-shape names.** For a chord shape, `XxN` names Xx-mode's diatonic stack of thirds from Xx through degree N (an odd degree from 3 to 13); its interval stack defines the shape. For example, `Do5` is Do-mode's stack through its fifth: Do–Mi is M3; Mi–So is m3. Thus its interval stack is M3–m3. Applied to Do-mode—the default—that produces Do–Mi–So. A chord shape can be started on any invariant note; the chord is written with that note before a colon (for example, `Fa:Re5`). The terms of a chord name are defined under "Chord names" in §4.

These invariances are **not relative to pitch**. The Reference Pitch is an independent variable (see "A key has four components" below).

These canonical names apply everywhere the diatonic scale is applied, including every placement of the scale other than the Re₀-Centered one. Example: in Do-mode's parallel minor, the diatonic scale is placed three fifths flatward (the Diatonic Parallel Minor Notes, below). In that placement Do is the tonic of diatonic La-mode, so the mode is La-mode started on Do, and Do's diatonic triad is named **`Do:La5`**. Likewise, in La-mode's parallel major, the diatonic scale is placed three fifths sharpward (the Diatonic Parallel Major Notes, below). In that placement La is the tonic of diatonic Do-mode, so the mode is Do-mode started on La, and La's diatonic triad is named **`La:Do5`**.

### The piece's scale

**The piece's scale** is the scale (an interval cycle) whose anchoring the piece's scale dots show: the scale of the whole piece, apart from tonicizations and modulations. The term distinguishes the scale of the whole piece from **the mode of the current chord**, which is the frame in which the current chord is read: the mode of the chord's shape root (*The MeloPresto Chord-Naming System* §1.2).

### Diatonic collections: White Notes, Parallel Minor Notes and Parallel Major Notes

The **White Notes** are defined to be the Re₀-Centered Diatonic Scale (with the vertical Re-line as its line of horizontal symmetry): `{Do, Re, Mi, Fa, So, La, Ti}`. Translating the same interval cycle three fifths along the stack of fifths, with one tonic held, gives two further named diatonic collections. Note names stay White-relative in every placement.

- The **Diatonic Parallel Minor Notes** are the diatonic scale translated three fifths flatward with Do held as tonic: `{Le, Te, Do, Re, Me, Fa, So}`. White Do occupies this collection's La position, so the mode is La-mode started on Do. This is the parallel minor of Do-mode.
- The **Diatonic Parallel Major Notes** are the diatonic scale translated three fifths sharpward with La held as tonic: `{Re, La, Mi, Ti, Fi, Di, Si}`. White La occupies this collection's Do position, so the mode is Do-mode started on La. This is the parallel major of La-mode.

The word "Diatonic" is optional: **Parallel Minor Notes** and **Parallel Major Notes** name the same two collections.

The White Notes, the Parallel Minor Notes and the Parallel Major Notes are three NoteClass collections generated by one diatonic scale structure. Neither the Parallel Minor Notes nor the Parallel Major Notes is a new scale type, altered interval stack, tuning, or donor key. Their native modes and chord stacks are the same structural objects as the White Notes' at a different lattice placement.

The **Parallel Notes** are the six notes outside the White Notes that enter as the diatonic scale is translated one fifth at a time with the tonic held:

- The **flatward Parallel Notes** are Te, Me and Le. They enter, in that order, at translations of one, two and three fifths flatward with Do held.
- The **sharpward Parallel Notes** are Fi, Di and Si. They enter, in that order, at translations of one, two and three fifths sharpward with La held.

No White Note is a Parallel Note. The Parallel Notes are not a diatonic collection, and neither are the three flatward Parallel Notes or the three sharpward Parallel Notes by themselves: the Parallel Minor Notes are the three flatward Parallel Notes plus four White Notes (Do, Re, Fa, So), and the Parallel Major Notes are the three sharpward Parallel Notes plus four White Notes (Re, La, Mi, Ti).

**The Thirteen Notes** are the White Notes plus three non-white notes on either side along the stack of fifths: `{Le, Me, Te, Fa, Do, So, Re, La, Mi, Ti, Fi, Di, Si}`. The three on the flatward side are the flatward Parallel Notes, and the three on the sharpward side are the sharpward Parallel Notes.

The name "Grey Notes", formerly used for the Diatonic Parallel Minor Notes, is retired. The retired name meant the seven-note collection, so its replacement is "Diatonic Parallel Minor Notes", never "Parallel Notes".

A MeloPresto Staff scale-dot change during a modulation into or out of the Parallel Minor Notes is canonical behavior: the dot collection rotates and each dot re-evaluates its glyph — hollow platform notehead when it lands on a White Note, solid MeloPresto notehead otherwise — while the tonic indicator marks the current tonic. The Kernel derives this (`melo-staff`) from the collection's placement, and derives the Parallel Major Notes the same way, with the tonic indicator on La; see `Specs/MeloPresto_Learn_Spec.md` §3.3.

### Modes

MeloPresto names modes after their **tonic note** (the solfa syllable that is the tonic), in the form `Xx-mode`. A mode is a *rotation of a scale's cycle*; the seven modes of the diatonic scale are its seven rotations.

The notation “Yy:Xx-mode” means “the diatonic interval cycle of Xx-mode, applied to the note Yy.” For example, `Do:La-mode` applies La-mode’s interval cycle to Do as tonic.

| MeloPresto name | Tonic M5 | Brightness rank (1 = brightest) | Conventional shorthand |
|---|---|---|---|
| Fa-mode | −3 | 1 | — |
| Do-mode | −2 | 2 | "major" |
| So-mode | −1 | 3 | — |
| Re-mode |  0 | 4 | — |
| La-mode | +1 | 5 | "natural minor" |
| Mi-mode | +2 | 6 | — |
| Ti-mode | +3 | 7 | — |

The brightness order is exactly the stack-of-fifths order of the tonic notes (Fa → Do → So → Re → La → Mi → Ti). Each step darker = +1 M5 in tonic position = one scale degree flattened (in the order 4, 7, 3, 6, 2, 5).

MeloPresto de-emphasizes the major/minor framing as the primary mode taxonomy. All seven modes are first-class.

#### Vocabulary discipline: the Greek mode names only in parentheses

*Force: System.*

MeloPresto does not use the conventional Greek mode names — *Lydian, Ionian, Mixolydian, Dorian, Aeolian, Phrygian, Locrian* — anywhere in its documentation, code, comments, identifiers, or user-facing labels, except in parentheses as a gloss. They are pointlessly obscure: the names give no hint of which solfa syllable is the tonic, of brightness order, or of any structural property. They require memorization in a context where the MeloPresto native names (`Xx-mode`) directly encode the structural fact "the tonic is the *Xx*-th solfa syllable" — and from that, everything else (brightness rank, scale-degree pattern, parallel-mode comparisons) follows compositionally.

Use **Fa-mode, Do-mode, So-mode, Re-mode, La-mode, Mi-mode, Ti-mode** in all contexts. The "major" and "natural minor" shorthand is admissible as a *parenthetical* convenience for readers familiar with the Western tradition (Do-mode = "major"; La-mode = "natural minor"), but the MeloPresto name is always primary. A Greek mode name is admissible in the same way: in parentheses after the MeloPresto name, as a gloss for readers who know it (Re-mode = "Dorian"). This restriction governs mode names only: in the collection names Parallel Minor Notes and Parallel Major Notes, "Minor" and "Major" are part of the MeloPresto name and need no parentheses. In this document the Greek names appear only in this subsection, as the explicit list of names MeloPresto rejects — same exception clause as the parallel discipline against "semitone / whole tone / tritone" (see `Libraries.md` §1.3).

This is also a generative-naming win: `[scale name] [tonic]-mode` describes any mode of any scale (e.g., "diatonic La-mode," "double harmonic Re-mode," "harmonic minor Mi-mode"). The Greek names exist only for the diatonic scale's modes; they don't extend to any other scale family. The MeloPresto naming convention does.

### A key has four components

In MeloPresto, a **key** is defined by four components:

- **Scale** — (1) a cyclic sequence of interval vectors summing to P8 (for example, the diatonic scale), together with its placement on the note-lattice. (2) The well-formed scales of Diatonic Set Theory (N = 5, 7, 12, 17, 19…) are the exact cases where that cycle's derived NoteClasses form a contiguous N-note section of the Stack of Fifths with at most two step sizes (L and s) and no half-finished gaps.
- **Mode** — the starting position in the scale's cycle, named `Xx-mode` (for example, Do-mode or La-mode).
- **Reference Pitch** — the pitch assigned to `Re₀`, the lattice origin (0, 0).
- **Tuning** — the active period and generator, which determine the size of every interval.

Every note `XxN` has an invariant lattice position. Its pitch is calculated, not assigned: it follows from the note's lattice position, the Reference Pitch and the tuning. (See `Libraries.md`'s `dt-tuning` crate for the type-system encoding: `tuning.pitch_of(note, reference) → Pitch`.) Changing the Reference Pitch changes the pitch of every note in lock-step; no note moves on the lattice, the button-field or the tonnetz.

TiMS underspecifies "key". A conventional key name such as "C major" states one pitch class and one mode. It leaves the scale implicit (diatonic) and the tuning implicit (usually 12-edo), and its tonic is a pitch class rather than a sounding pitch. Much confusion about keys follows from that underspecification. Even with all four components named, the task that TiMS calls **key-finding** remains hard; it is, more precisely, **mode-finding**: identifying the tonic and the mode from the music.

#### User controls

*Force: House.*

The user sets the key through controls for each component. In the current applications, two of these controls are presented as a pair:

- **Tonic syllable** — which solfa syllable is the tonic of the active mode (Do for Do-mode, La for La-mode, Re for Re-mode, …). Purely structural; picks the mode.
- **Tonic PitchClass** — the absolute-pitch class with which the tonic syllable is identified for this performance (e.g., Do = C, La = A, Re = D). Combined with the tonic syllable and the active tuning, this determines the Reference Pitch.

A note on terminology: "PitchClass" here is in the conventional music-theory sense — an absolute-pitch label like C, F♯, B♭ — rendered in the active locale (WESTERN_LETTER, EN_MOVABLE_DO, HI_SARGAM, …). It is *distinct* from MeloPresto's structural **NoteClass** (per §2 above), which is the M5-coord-based lattice equivalence class — locale-neutral, tuning-independent, and MeloPresto-internal. PitchClass is what the user picks at the UI ("the tonic should be C"); NoteClass is what the lattice carries internally. The mapping between them depends on the active tuning.

A note on precision: the tonic actually *plays a note*, not a PitchClass. A PitchClass is an octave-equivalence-class — it spans every octave of human hearing and has no single sounding pitch. What the Tonic PitchClass control fixes is the *identification* "tonic syllable ⇆ PitchClass"; the actual sounding pitch of any tonic note in any specific octave is *calculated* from the Reference Pitch, the tuning, and the vector from the lattice origin to the played lattice point.

Examples (each with all four components, and the conventional key-name shorthand):

- Diatonic scale (Re₀-Centered), Do-mode, Reference Pitch such that Do sounds C, 12-edo → **C major**.
- Diatonic scale (Re₀-Centered), La-mode, Reference Pitch such that La sounds A, 12-edo → **A natural minor**. Same notes as C major, same Reference Pitch; only the mode differs.
- Diatonic scale (Re₀-Centered), Re-mode, Reference Pitch such that Re sounds D, 12-edo → **Re-mode on D**. Same notes and Reference Pitch as C major; tonic on Re.
- Diatonic scale (Re₀-Centered), Do-mode, Reference Pitch such that Do sounds G, 12-edo → **G major**. Only the Reference Pitch differs from C major; every note's pitch changes in lock-step.
- Diatonic scale placed three fifths flatward (the Diatonic Parallel Minor Notes), La-mode started on Do, Reference Pitch such that Do sounds C, 12-edo → **C natural minor**, the parallel minor of C major. Only the scale's placement and the mode differ from C major; the Reference Pitch is unchanged. MeloPresto's design supports a Do-based minor; version 1 implements only La-based minor.
- Diatonic scale placed three fifths sharpward (the Diatonic Parallel Major Notes), Do-mode started on La, Reference Pitch such that La sounds A, 12-edo → **A major**, the parallel major of A natural minor. Only the scale's placement and the mode differ from A natural minor; the Reference Pitch is unchanged.

---

## 4. Intervals (Myhill's Property)

*Force: System.*

The diatonic scale satisfies **Myhill's Property**: every generic interval (count of scale steps) has exactly two specific sizes — *except* the unison and octave, which have a single size. MeloPresto interval names follow directly from this:

- The unison and octave are **perfect** (P1, P8) — they have only one size.
- Every other diatonic interval is **major** (the larger size) or **minor** (the smaller size).
- **Augmented** and **diminished** are the *chromatic* sizes — augmented is one chromatic semitone larger than major; diminished is one chromatic semitone smaller than minor. These names cover the cases that arise when at least one endpoint is outside the diatonic seven naturals.

The unison has two chromatic forms. The **augmented unison** (A1) has the interval vector (−4, 7). The **diminished unison** (d1 = P1 − A1) has the opposite interval vector (4, −7).

A **compound** interval is a simple interval plus one octave (P8). It keeps the simple interval's quality letter, and its number is the simple interval's number plus 7: m2 + P8 = m9, M4 + P8 = M11, M6 + P8 = M13. Likewise, A1 + P8 = A8 (the augmented octave) and d1 + P8 = d8 (the diminished octave).

A **doubly augmented** interval is an augmented interval plus A1, written AA; a **doubly diminished** interval is a diminished interval less A1, written dd.

**d2** is the diminished second: m2 − A1, the interval vector (7, −12). It rises where M5 is narrower than 700¢, has no size in 12-edo, and falls where M5 is wider. **−d2** is the same interval taken the other way: A1 − m2.

So minor / major name the two *diatonic* sizes of each generic interval; diminished / augmented name the two *chromatic* sizes. Together with perfect for the singletons (P1, P8), the doubly augmented and doubly diminished intervals and the compound intervals above, this exhausts the MeloPresto interval nomenclature.

### Translation table (diatonic intervals)

| Conventional | MeloPresto | Semitones (12-edo) |
|---|---|---|
| Perfect unison (P1) | P1 | 0 |
| Minor 2nd (m2) | m2 | 1 |
| Major 2nd (M2) | M2 | 2 |
| Minor 3rd (m3) | m3 | 3 |
| Major 3rd (M3) | M3 | 4 |
| **Perfect 4th (P4)** | **m4** | 5 |
| **Augmented 4th (A4)** | **M4** | 6 |
| **Diminished 5th (d5)** | **m5** | 6 |
| **Perfect 5th (P5)** | **M5** | 7 |
| Minor 6th (m6) | m6 | 8 |
| Major 6th (M6) | M6 | 9 |
| Minor 7th (m7) | m7 | 10 |
| Major 7th (M7) | M7 | 11 |
| Perfect octave (P8) | P8 | 12 |

Bold rows identify the fourths and fifths whose names differ between TiMS and MeloPresto. In MeloPresto, the narrower diatonic interval of each pair is minor and the wider one is major.

Note: the conventional names in the first column are glosses only. In particular, MeloPresto's own **d5** symbol denotes a different, chromatically-altered interval (diminished = minor lowered by A1, per the rule above), not the m5 that conventional theory's "d5" translates to here.

### Canonical (P8, M5) vectors for the diatonic intervals

The vector *is* the interval (see MeloPresto Theory [§1.1](https://melopresto.com/papers/theory/#11-the-vector-is-the-interval-the-name-is-a-label)). Each diatonic interval corresponds to a unique (P8, M5) lattice vector, going up:

| Interval | (P8, M5) | 12-edo sem |
|---|---|---|
| P1 | (0, 0) | 0 |
| m2 | (3, −5) | 1 |
| M2 | (−1, +2) | 2 |
| m3 | (2, −3) | 3 |
| M3 | (−2, +4) | 4 |
| m4 | (1, −1) | 5 |
| M4 | (−3, +6) | 6 |
| m5 | (4, −6) | 6 |
| M5 | (0, +1) | 7 |
| m6 | (3, −4) | 8 |
| M6 | (−1, +3) | 9 |
| m7 | (2, −2) | 10 |
| M7 | (−2, +5) | 11 |
| P8 | (1, 0) | 12 |

The M4 and m5 rows — same 12-edo semitone count, different lattice vectors — make the 12-edo enharmonic collision visible. In any non-12-edo syntonic tuning, M4 and m5 are audibly distinct. (See MeloPresto Theory [§1.2](https://melopresto.com/papers/theory/#12-enharmonic-equivalence-is-a-12-edo-artifact-not-a-melopresto-concept).)

### 12-edo-isms to avoid

*Force: House.*

The following terms have continuously variable sizes across the syntonic temperament's tuning continuum and should not be used as if they had invariant values:

| 12-edo-ism | MeloPresto replacement | Why |
|---|---|---|
| Whole tone | M2 | M2 = 200¢ in 12-edo, ~193¢ in quarter-comma meantone, ~204¢ in Pythagorean. |
| Semitone | m2 | m2 = 100¢ in 12-edo, ~117¢ in quarter-comma meantone, ~90¢ in Pythagorean. |
| Tritone | M4 *or* m5 (they are distinct in non-12-edo) | M4 and m5 collide at a single 6-semitone pitch only in 12-edo. In quarter-comma meantone they differ by ~41¢; in Pythagorean by ~23¢. Per MeloPresto Theory [§1.2](https://melopresto.com/papers/theory/#12-enharmonic-equivalence-is-a-12-edo-artifact-not-a-melopresto-concept), they are different intervals regardless of how they sound. |

The word "tritone" specifically suggests a single interval where there are two — keeping the conventional vocabulary obscures the distinction the MeloPresto framework needs.

### Interval-stacks, arrow-stacks and Circles of Nths

- **Interval-stack.** An interval-stack is a stack of intervals that can be applied to a starting note. An interval-stack, per se, has no starting note.
- **Interval-arrow.** An interval-arrow is a single arrow that embodies one interval, used for building and labeling.
- **Arrow-stack.** An arrow-stack is an interval-stack with one arrow embodying each interval, which may be started on any MeloPresto note. Most arrow-stacks show (a) a complete or partial Circle of Nths in a given scale and mode, (b) a named chord, which is a chord shape started on a note, or (c) an arbitrary interval-stack applied to a named note.
- **Circle of Nths.** A Circle of Nths is the circle-diagram made by stepping through a scale's generic Nths (e.g., seconds, thirds, fifths, etc.) in Nths order until the cycle returns to its starting note-class.
- **Diatonic Circle of Seconds.** The circular arrangement of the seven diatonic note-classes in ascending step order, used to compare modes by their step pattern.
- **Chord progression families.** Groupings of chord progressions, such as ii–V–I and I–IV–V, that share the same cycle of intervals (including mirror images thereof).

### Chord names

A chord name is written `[!][Rr@][Yy:]shape`. *The MeloPresto Chord-Naming System* states the rules; these are its terms, and no other word is used for any of them.

- **Chord shape** (**shape**, inside a chord name's rules). A named interval-stack. A tertian chord shape is `Xx[N][+tail][/bass]`. A stack of identical intervals is `m3ᴺ` or `M3ᴺ`, with an optional bass.
- **Canonical stack.** The interval-stack of diatonic thirds read clockwise from a White Note on the diatonic Circle of Thirds. Each White Note has one.
- **Shape root (Xx).** The White Note whose canonical stack a tertian chord shape uses. Every degree and every interval of a chord shape is read from the shape root, never from the application base and never from the analytical root.
- **Numeral (N).** The odd degree, 3 to 13, after which the canonical stack is cut: the highest degree the chord reaches by stacked thirds without a gap.
- **Tail.** The part of a tertian chord shape after `+`: the notes that the cut stack does not hold. Each **tail element** is a degree of the shape root's mode or, for a note outside that mode, the name of the interval from the shape root. The tail never holds the degree N+2, which only the numeral names: `Do9`, never `Do7+9`.
- **Bass.** The part of a chord shape after `/`: the lowest-sounding note-class, written as a degree of the shape root's mode or, for a note outside that mode, as the name of the interval from the shape root. A stack of identical intervals has no shape root; its bass is the name of the interval from the first note of the stack.
- **Application base (Yy).** The note on which a chord shape is started. It is written before the colon, and is omitted when it is the shape root. The whole chord shape, with its tail and its bass, is applied to it as one unit.
- **Analytical root (Rr).** The root that harmonic context establishes for a chord. It is written before `@` when it differs from the application base. It changes no degree, no interval and no note.
- **Silent-root marker (`!`).** The first character of a chord name whose analytical root does not sound.
- **Category 1, category 2.** A category-1 chord name has a tertian chord shape. A category-2 chord name has a stack of identical intervals as its chord shape.
- **`?@notelist` name.** The name of a chord for which a function and a root were looked for and none was established: `?@` and then the chord's notes, the bass first.

---

## 5. The Lattice

*Force: System.*

MeloPresto music lives on a **rank-2 lattice** of pitches, with two basis vectors:

- **P8** — the perfect octave (12 semitones in 12-edo; always 1200¢ by definition since the octave is the tempering period).
- **M5** — the major fifth (the generator of the syntonic temperament; 7 semitones in 12-edo, ~696.6¢ in quarter-comma meantone, 702¢ in Pythagorean).

A button at lattice coordinate `(a, b)` is `a` octaves and `b` major fifths away from the lattice origin.

In MeloPresto, a note is defined by its lattice position [P8s, M5s], from which its sounding pitch is derived when combined with the Reference Pitch of [0, 0], the current tuning, the current pitch-bend, etc. A note is not defined by its frequency.

**[P8s, M5s]** is the form for lattice coordinates in body text, as opposed to MEI (Music Encoding Initiative) code. Do not write `[n-per, n-gen]` in body text. P8s and M5s are the correct variable names for the syntonic temperament. The `[n_per, n_gen]` variation is more general, supporting temperaments other than the syntonic. MeloPresto is expected to support non-syntonic tunings in version 2 or perhaps version 3.

### Origin convention

**Re sits at the origin `(0, 0)`** of the lattice naming convention. The other six naturals occupy `M5 ∈ [−3, +3]`; single sharps occupy `M5 ∈ [+4, +10]`; single flats occupy `M5 ∈ [−10, −4]`; double sharps occupy `M5 ∈ [+11, +17]`; and double flats occupy `M5 ∈ [−17, −11]`. The lattice naming vocabulary therefore contains 35 positions per octave-equivalence class.

### Non-toroidal

The lattice is **not** a torus. It does not wrap modulo 12. Different lattice positions are distinct notes with distinct names — see MeloPresto Theory [§1.2](https://melopresto.com/papers/theory/#12-enharmonic-equivalence-is-a-12-edo-artifact-not-a-melopresto-concept) for the full argument and [§1.3](https://melopresto.com/papers/theory/#13-the-topology-of-the-tuning-continuum) for what *does* happen topologically as the generator sweeps the syntonic VTR (cylinder generically, torus at every N-edo).

### Naming follows from M5 alone

A button's solfa name is determined by its M5 coordinate via the stack of fifths from Re. The P8 coordinate participates in the *octave classification* (see below) but does not affect the syllable.

**Stack of fifths:** the note-classes in the order of their M5 coordinate, each one M5 above the one before it: … Le, Me, Te, Fa, Do, So, Re, La, Mi, Ti, Fi, Di, Si … Re is at 0. A note-class's position on the stack of fifths is its M5 coordinate.

**Re₀'s Stack of Fifths:** the stack of fifths that contains Re₀, as shown in the canonical geometry of the MeloPresto button-field. Capitalize "Stack of Fifths" when it names this one specifically; write "stack of fifths" in lower case for the general term.

### Octaves: two senses, plus the numbering rule

The word "octave" carries two distinct meanings in MeloPresto, both formal:

1. **Octave as an interval.** The lattice vector `P8 = (1, 0)`. Always exactly 1200 cents wide (in this version of MeloPresto — pure 2:1, the tempering period of the syntonic temperament).

2. **Octave as a range of notes.** The seven naturals plus their sharps and flats lying between one Do and the next higher Do. Octaves *as ranges* get integer numbers.

**The numbering rule:** *Octave n is the range of notes that includes the Re at lattice `(n, 0)`.* Equivalently, octave n runs from the Do at lattice `(n+1, −2)` (inclusive) up to the Do at lattice `(n+2, −2)` (exclusive). Tonics change with mode selection; the lattice origin and therefore the octave numbering do not.

**Mapping a lattice point to its octave number.** The octave of any lattice point `(P8, M5)` is computed structurally:

```
octave(P8, M5) = P8 + offset(M5)
where offset(M5) = floor((700·M5 + 200) / 1200)
```

The 700 and 200 are the canonical syntonic-regular values for M5 and M2 respectively. MeloPresto applies this structural register rule across the complete `M5 ∈ [−17, +17]` vocabulary; continuous tuning changes may move a rendered pitch across a staff boundary without changing its structural octave identity.

**Worked examples:**

| Lattice point | Solfa | offset(M5) | Octave |
|---|---|---|---|
| `(0, 0)` | Re | 0 | 0 |
| `(1, −2)` | Do (bottom of octave 0) | −1 | 0 |
| `(0, +1)` | La | 0 | 0 |
| `(−1, +3)` | Ti (top of octave 0's naturals) | +1 | 0 |
| `(−3, +5)` | Di (Do♯ between Do and Re of octave 0) | +3 | 0 |
| `(5, −9)` | De (Do♭, just below Do of octave 0) | −6 | −1 |

The last row captures the subtle case: **De (Do♭) is always in the octave below Do.** A De's pitch sits structurally just below the Do it is the flat of, so it falls into the lower-numbered octave even though its raw P8 lattice coordinate may be large.

### Note names

A **note name** is the canonical human-readable identifier of a single note: a note-class name followed by its octave number rendered as a Unicode subscript. Examples in EN_MOVABLE_DO: **Re₀**, **Do₀**, **Mi₃**, **De₋₁**, **Di₂**.

Every displayed scale-dot label on a MeloPresto staff is a full note name, including its structural octave number. For example, adjacent octave boundaries are labeled Do₀ and Do₁. Coincident notes retain their separate full names: at 5-edo, Ti₀ and Do₁ may share a pitch but remain distinct notes. Key changes and tuning changes do not renumber a given lattice note.

Every note in the MeloPresto scope (M5 ∈ [−17, +17]) has exactly one note name in any given locale, and every well-formed note name in a given locale identifies exactly one note. The bijection follows from the lattice math: a note name carries a NoteClass, which fixes M5, and an OctaveNumber `n`; the lattice P8 is recovered as `P8 = n − offset(M5)`. Spelling is substance because the note name preserves the lattice coordinate without information loss. Conventional music theory's enharmonic respelling loses this lattice information; see MeloPresto Theory [§1.2](https://melopresto.com/papers/theory/#12-enharmonic-equivalence-is-a-12-edo-artifact-not-a-melopresto-concept).

The displayed string depends on the selected naming tradition. English movable-Do Re₀ is le₀ in Jale and D₀ in Western letter naming when Re is anchored to D. The octave subscript identifies the same structural octave in each rendering. Save the structured note-class and octave, or the lattice coordinate, when exchanging data across naming traditions; the rendered string is a display value.

| Lattice point | English movable-Do | Western letters, Re=D | Jale |
|---|---|---|---|
| `(0, 0)` | Re₀ | D₀ | le₀ |
| `(1, −2)` | Do₀ | C₀ | ja₀ |
| `(−1, +3)` | Ti₀ | B₀ | wa₀ |
| `(5, −9)` | De₋₁ | C♭₋₁ | ju₋₁ |
| `(−3, +5)` | Di₀ | C♯₀ | je₀ |

The [Jale label pack](sdk/notation/note-labels/packs/jale-german.json) is the implemented mapping authority. Its double-accidental syllables extend the historical Jale vowel pattern for MeloPresto's 35 note-classes; they are identified as a MeloPresto extension rather than a claim about the historical inventory.

---

## 6. The Syntonic Temperament

*Force: System.*

**Syntonic temperament**, as used in MeloPresto, is the rank-2 temperament (two independent generating intervals) defined by its period, generator and ordered comma sequence: **81/80, the syntonic comma; 126/125, the starling comma; and 385/384, the keenanisma**. A comma is an interval identified with unison by the temperament. These successive entries supply the 5-, 7- and 11-limit mappings, where the limit names the largest prime factor involved. The period is the octave and the generator is the tempered fifth. Tunings within the syntonic temperament's valid tuning range share the same lattice structure and the same isomorphic note-layouts. Tunings include:

| Tuning | Generator (M5) |
|---|---|
| 7-edo | 685.7¢ |
| 19-edo | 694.7¢ |
| Quarter-comma meantone | 696.6¢ |
| 12-edo | 700.0¢ |
| Pythagorean | 702.0¢ |
| 5-edo | 720.0¢ |

**N-edo** names the tuning that divides the octave into N equal steps, as in 12-edo, 19-edo and 31-edo. *edo* stands for *equal division of the octave*. It is written in lower case, joined to the number by a hyphen. N-edo is MeloPresto's standard term, and certified materials must use it. MeloPresto's own text does not write N-tet, N-TET, N-ET or "N-tone equal temperament" for such a tuning: in MeloPresto a temperament is a mapping, such as the syntonic temperament, and an N-edo is one tuning of a temperament, so the word *temperament* names only the first. Cited sources use other terms, and not consistently. A quotation or a citation keeps the term its source uses.

The implemented syntonic generator control spans approximately **686¢ to 720¢** at a 1200¢ period. A valid tuning range (VTR) must specify the interval-order requirements it preserves; see the discussion below.

The term "syntonic temperament" predates MeloPresto; see the X System (2006) and *Tuning Continua and Keyboard Layouts* (Milne, Sethares & Plamondon, 2008) for the foundational treatment.

### What "syntonic temperament" means structurally

A regular temperament is defined by which lattice vector each partial of the harmonic series is identified with. Syntonic specifically:

- **2nd partial** (2/1, octave) → P8 = (1, 0) — the period α.
- **3rd partial** (3/2, fifth) → M5 = (0, +1) — the generator β.
- **5th partial** (5/4, reduced by two octaves) → **(−2, +4)**.
- **7th partial** (7/4, reduced by two octaves) → **(−5, +10)**.
- **11th partial** (11/8, reduced by three octaves) → **(+8, −13)**.

The first entry tempers out the **syntonic comma 81/80**; the starling comma and keenanisma complete the adopted mapping through the 11-limit. Tempering means *deeming equal*: in the syntonic temperament, the lattice vector (−2, +4) IS the just major third 5/4. This propagates to all 5-limit ratios via lattice arithmetic — see MeloPresto Theory [§3.2](https://melopresto.com/papers/theory/#32-syntonic-temperament-5th-partial-m3), Table 6, for the mapping (4/3, 9/8, 6/5, 5/3, 8/5, 15/8, 16/15, …).

### Interval-shape invariance and note invariance

**Interval-shape invariance:** each unique tonal interval — and therefore each unique sequence and/or combination of such intervals — has the same shape on the MeloPresto button-field, within and across every octave, key, and tuning of the syntonic temperament. MeloPresto’s tonnetz has the same property.

Each unique interval, mode, chord, and melody has a unique geometric shape on the jammer's isomorphic button-field, and keeps that invariant shape within and across every octave, key, and tuning of the syntonic temperament.

For example, `So7` represents So-mode’s diatonic stack of thirds up through the 7th degree: M3–m3–m3. That exact same chord-shape can be applied to Re, as `Re:So7`, because `So7`’s **stack of intervals** retains its shape wherever it is applied to MeloPresto’s button-field.

**Note invariance** is playing identical note-button patterns — not just identical interval patterns! — across all octaves, keys, and tunings of the syntonic temperament. For example, when played on its default root So, the `So7` interval stack uses the same note-button pattern across those changes: So–Ti–Re–Fa. Applied to Re, as `Re:So7`, the same stack gives Re–Fi–La–Do. Applying the `So7` stack to Re preserves `So7`’s shape (interval-shape invariance) but changes its notes. That’s the *whole point* of the `Re:So7` chord name: it lets us apply the diatonic `So7` chord-shape — which Apprentices will soon have played a bajillion times, and hence internalized — to another root.

**Dynamic Tonality** is enabled by MeloPresto and is not required by it. It is an optional capability of a synthesizer: the tuning can change while notes sound, and the partials of the timbre stay spectrally aligned with the notes of the tuning.

*[House]* **Align** has two senses in MeloPresto, and each has its own rule:

- *[House]* **Spectral alignment** is the relation between a timbre's partials and a tuning's notes. For this relation write *align*, *aligned* and *alignment*, never *match*.
- *[House]* **Structural alignment** is the relation between the parts of MeloPresto's Coherent UI and the deep structure of tonal music. The MeloPresto Music System's Coherent UI exposes the deep structure of tonal music through the UI's button-field, its tonnetz, and its staff, which are all perfectly aligned with that deep structure and therefore with each other. State the alignment with the deep structure first; do not write only that the button-field is "aligned directly with the tonnetz and staff".

The spectral rule governs only partials and notes, and the structural rule governs only the Coherent UI. Neither one restricts the other, and neither changes the geometric use of "aligns" in the definition of "Shear" in §7. Where the context leaves the sense in doubt, write "spectrally aligned" or "structurally aligned".

Dynamic Tonality adds spectral alignment to the button-field's interval-shape invariance and note invariance. See MeloPresto Theory [§3.6](https://melopresto.com/papers/theory/#36-the-partial-to-vector-partial-to-mode-isomorphism-and-what-dynamic-tonality-adds).

The definitions of interval-shape invariance and note invariance apply within the syntonic temperament. Across temperaments, the lattice mapping of a harmonic ratio can change; for example, 5/4 is M3 in syntonic and d4 in schismatic.

### Bends and the Blue Axis

- **Pitch Bend.** A bend of all sounding notes up or down within a specified interval range.
- **Blue Bend.** A bend of only the sounding Blue Notes (Me, Fi, and Te), within a specified ratio-range, while leaving any other sounding notes unbent.
- **Tuning Bend.** A bend of the current width of the generator (M5) within a specified range, which bends the pitches of all sounding notes (notes sharpward of Re in one direction, flatward in the other). Write that a Tuning Bend "changes the width of the M5", not that it "shifts the fifths".
- **Blue Axis.** The mechanism of stable background notes with flexible foreground (solo) notes. The Blue Axis control enables the three "foreground" notes Me, Fi, and Te to be bent within a documented range of blue-note bends, while holding the other sounding "background" notes stable. This allows both the stable background notes and the bent foreground notes to be played on one button-field at the same time, whereas Pitch Bend bends all sounding notes indiscriminately. Write "Blue Axis", not "Blues Axis".

### Temperaments and VTR width

*[House]* Version 1 of MeloPresto supports the **syntonic temperament only**. The other rank-2 regular temperaments of [2032, a modal synthesizer](https://www.dynamictonality.com/2032.htm) (hanson, magic, mavila, srutal, dbl-meantone) are intended for later versions.

The **valid tuning range (VTR)** depends on the specified intervals whose ordering must remain intact. MeloPresto carries the complete syntonic comma sequence through the 11-limit while its implemented generator control spans approximately 686¢–720¢ at a 1200¢ period. A larger set of ordering requirements can narrow a particular range; the comma sequence alone does not establish such a restriction. Harmonic-timbre consonance limits and dynamically aligned modal spectra must be distinguished. See MeloPresto Theory [§3.4](https://melopresto.com/papers/theory/#34-the-complete-syntonic-mapping-and-valid-tuning-ranges).

*[House]* The other rank-2 temperaments on the same (P8, M5) lattice — schismatic / Helmholtz (5th partial → d4, tempering the schisma 32805/32768), magic, hanson, mavila, srutal, porcupine — are **for later versions**, each with its own generator, VTR, and partial map. Bohlen-Pierce uses a different period (3/1 instead of 2/1) and so is a separate, still later question. Per-temperament behavior — each preset rendered with its own temperament + generator — is the 2032 way and is the implementation target for those versions.

---

## 7. The Button-Field

*Force: System.*

| Term | Definition |
|---|---|
| **Note-button** | A button that controls the sounding of a single note. A button-field is an arrangement of note-buttons. The controls that play the notes of a MeloPresto instrument or application are note-buttons, not keys. Reserve the word "button" for note-buttons whenever possible, and name any other press-operated control by its function (for example, a switch). |
| **Key, keyboard (reserved words)** | *[House]* "Key" has two meanings and no other: a musical key (see "A key has four components" in §3), and a key of a piano-style keyboard or of a computer keyboard. "Keyboard" means only a piano-style keyboard or a computer keyboard. A MeloPresto instrument has a button-field of note-buttons; do not write "key", "key field" or "keyboard" for them. |
| **Wicki-Hayden** | The note layout used by the MeloPresto button-field. M2 along the row; M5 up-and-right; m4 up-and-left; P8 two rows straight up. MeloPresto chooses Wicki-Hayden over other isomorphic layouts because it **exposes the hierarchical nesting of well-formed scales geometrically and kinesthetically**: pentatonic ⊂ diatonic ⊂ chromatic ⊂ Pythagorean ⊂ … all share the same stack-of-fifths axis, so the same finger-target serves the same scale degree across every nested cardinality. See MeloPresto Theory [§5.5](https://melopresto.com/papers/theory/#55-wicki-haydens-geometric-and-kinesthetic-exposition-of-nesting). |
| **WHOBAWI** | *[House]* "Wicki-Hayden-Optimized Button-Arrangement, With Inversions." The eye-shaped button geometry from patent WO2006050575A1, Figure 27. The four extensions point along the M5 and m4 axes, leaving empty space toward the M2 and m3 neighbors. |
| **Diatonic button** | A button whose lattice M5 is in [−3, +3]. Visually light. There are seven distinct diatonic-natural names (Fa, Do, So, Re, La, Mi, Ti). |
| **Chromatic button** | Any button outside the diatonic range. Visually dark. |
| **Tonic button** | Whichever button matches the current mode's tonic note (Do for Do-mode, La for La-mode, etc.). Visually outlined. |
| **Offset (button-field)** | The horizontal stagger between adjacent rows of a hex button-field — half a button-width per row in standard hex packing. Offset is the *geometric* requirement of hex tessellation; it does not align the button-field to any external display. **Playable surfaces** — the MeloPresto Jammer's WHOBAWI button-field and MeloPresto Woodshed's on-screen QWERTY-row button widget — are *offset* but **not** sheared. The two terms are not synonyms. |
| **Shear (button-field)** | A specific geometric transformation — applied along with rotation — that aligns each button's vertical center with the MeloPresto Sequencer staff lane of the pitch that button plays. A button-field is sheared only when it visually connects to a MeloPresto staff (piano-roll notation), so that the player can read straight horizontally from button-center to staff-lane to scrolling note-indicator. The sheared-button-field-with-emanating-note-lines idiom is from Milne & Prechtl, *Hex Player: A Virtual Musical Controller*. Reserve "shear" for this aligned-to-staff case; for everything else, use "offset." |

---

## 8. The MeloPresto Staff

*Force: System.*

| Term | Definition |
|---|---|
| **MeloPresto staff** | The chromatic staff with tonic solfa labels, crescent clef, scale dots, tonic indicator, and shaped noteheads, as specified in `Specs/MeloPresto_Learn_Spec.md` §3.3. Historical origin: US Patent Application 2008/0072738 A1 (Plamondon & Gorow); the current glyph system supersedes the patent figures. |
| **Crescent clef** | The MeloPresto staff's clef symbol. Its horns always point to Do, in any key, register, scale, or mode. The Crescent Clef has two variants, distinguished by their horizontal width; "Wide Crescent Clef" is prettier but takes up a lot of horizontal space, whereas the "Narrow Crescent Clef" is uglier but takes up much less horizontal space. |
| **Wide Crescent Clef** | The wider variant of the Crescent Clef. **Wide Clef** is its accepted short form. |
| **Narrow Crescent Clef** | The narrower variant of the Crescent Clef and the Alpha default in MeloPresto Score. **Narrow Clef** is its accepted short form. |
| **Scale dots** | Stacked dots at the left of the staff indicating which notes are in the current scale. |
| **Tonic indicator** | A hollow vertex-up square (black outline at a 10-cent pen, transparent fill, 130 cents tall against 100-cent scale dots) drawn over the scale dot of the current mode's tonic, which it moves with; over a triangle dot the ring alone shifts one twelfth of the dot height toward the triangle's centroid. |
| **Tonic pitch indicators** | The pitch-name labels adjacent to the tonic indicator in the scale-dot stack to the left of the MeloPresto Staff's crescent clef. Do not call them "tonic indicators": the tonic indicator is the hollow square defined above. |
| **Tonic ambit** (`tonic-ambit`) | How the melody of a work or section ranges relative to its tonic. A melody is **tonic-centered** when it reaches well below and well above a tonic in roughly comparable measure. The balance may be quite uneven. The tonic need not be the midpoint, and no particular span is required. **Tonic-bounded** means every other case. Such a melody often lies mainly between successive tonics and may extend beyond either or both. Staff extent independently covers the written notes. |
| **Shaped noteheads** | Notation for accidental class. Naturals use the platform's conventional notehead (MeloPresto defines none). Sharps and flats share one equilateral triangle, vertex-up and vertex-down respectively; double-sharps and double-flats share one square, vertex-up and edge-up respectively. Sides minus two expresses distance from the natural set; the upper contour (point vs edge) distinguishes sharp-wise from flat-wise. Scale dots reuse these same heads at 100-cent height, hollow for White Note members, solid otherwise. |
| **Lyre tablature** | The string-line notation that preceded Guido's staff. Do not call it "lute tablature" or "letter notation". |

---

## 9. The tonnetz

*Force: System.*

| Term | Definition |
|---|---|
| **tonnetz** | The harmonic note network whose triangular regions represent major and minor triads. It is linked by major-third and fifth relationships. |
| **Triad triangle** | A three-button triangular region of the tonnetz enclosing the three notes of a major or minor triad. Upward-pointing = major; downward-pointing = minor. |

The tonnetz is *embedded as an index-2 sub-lattice of the MeloPresto button-field* (see MeloPresto Theory [§2.1](https://melopresto.com/papers/theory/#21-the-construction) for the construction and proof). Every MeloPresto button-field therefore contains the tonnetz; a "Show tonnetz" overlay can render it without a separate panel.

---

## 10. Open Questions

1. **Spec consistency sweep.** Specs to update:
   - **MeloPresto Jammer Spec** — heavy use of "P5"/"P4" in §5.2 (WHOBAWI button geometry).
   - **MeloPresto Learn Spec** — "perfect fifths" in §3.4 and §7.2 (tonnetz section).
   - **MeloPresto Woodshed NLSpec** — "perfect fifth" in §22 glossary (Generator entry).
   - All specs likely also use "whole tone", "semitone", "tritone" as if they had invariant sizes. Those are 12-edo-isms; in the syntonic continuum they have continuously variable sizes and should be named M2, m2, and M4-or-m5 respectively.

## 11. Historical decisions

Superseded decisions are preserved in [the historical nomenclature record](History/Nomenclature/Decisions_before_20260908.md). Current definitions above govern implementation.
