# MeloPresto — Project File

## Project Instructions

### Downloads
- When downloading files for this project, proceed without asking for individual confirmation. Blanket approval has been granted for all project-related downloads.

### Project Context
- **Owner:** James Lee "Jim" Plamondon
- **Project Name:** MeloPresto

### Key Research: Dynamic Tonality & X System
- Jim Plamondon, Andrew "Andy" Milne (Western Sydney University, Australia), and William "Bill" Sethares co-developed the X System (later called Dynamic Tonality) in the early 2000s.

---

## Why MeloPresto — the Thesis

*Added 3 May 2026.*

MeloPresto rests on a single structural claim, with a chain of consequences.

### The structural claim

The MeloPresto button-field is not a *representation* of music theory; it *is* music theory made spatial. The (P8, M5) lattice is the structural skeleton of the syntonic temperament — every interval is a vector, every chord a vector-set, every progression a path, every mode a rotation, every scale a cyclic walk. Putting that lattice on a finger-friendly hex grid means the geometry the music theorist reasons about is the geometry the player's fingers traverse. There is no translation layer between theory and instrument; the medium is the structure.

(See `Theory.md` §1.1 — *the vector is the interval; the name is a label* — for the foundational principle, and §3.6 for the invariances that fall out of it.)

### Continuation, not abstraction

Because the button-field IS the lattice, each form of MeloPresto Notation that derives from it is the same lattice continued into another dimension rather than an abstraction over it. The MeloPresto Sequencer extends the lattice into a time axis: vertical = pitch (= lattice-y), horizontal-left = stack-of-fifths (= lattice-x), horizontal-right = time. The MeloPresto Staff uses the same tuning-responsive pitch axis: its horizontal isotones (lines through equal-pitch lattice points) move continuously as the generator changes. A finite Moment-of-Symmetry (MOS) scale and its embedding select the lane identities to display; identities that coincide at an N-edo (a tuning that divides the octave into N equal steps) share a visible line at that tuning and separate again as tuning moves away. The performance button layout remains physically stable, while its lattice identities correspond directly to the transformed MeloPresto Sequencer and MeloPresto Staff locations.

(See `MeloPresto_Sequencer.md` §12.)

### The downstream stack compounds

Five MeloPresto-specific commitments turn the button-field's structural correctness into a usable instrument:

- **Tonic solfa + electronic transposition.** The current key is always rendered as the same finger pattern in the same place — diatonic notes centered on the white-button column of the field. One pattern, every key, octave, and tuning (within the syntonic temperament's Valid Tuning Range (VTR). (Conventional piano: 24 different finger patterns for 12 major + 12 minor keys, none centered on the keyboard — and no ability to support, on its physical rank-1/1D/linear arrangement of keys, any rank-2/2D/planar tuning system.) See `Nomenclature.md` §3.
- **Locale-pluggable labels.** Same lattice, same fingering, same scales, different rendering: Do/Re/Mi for English-speaking students, Sa/Re/Ga for Hindustani, Western letters for notation-literate musicians, gongche for Chinese students. Structural music theory is locale-invariant; only the surface labels change. See `Nomenclature.md` §2.
- **Tuning-aligned modal synth.** The Dynamic Tonality engine aligns a timbre's partials with the notes of a given tuning. The same note-buttons play the same chord structure across the syntonic VTR (note invariance). The sound’s spectral alignment, rather than the button pattern alone, determines the intervals at which it minimizes sensory dissonance. See MeloPresto Theory §3.6.
- **Motion-sensor expression.** Every smartphone has a 6-axis IMU sitting unused in every pocket. Gesture-mapping it to expression parameters (vibrato depth, timbre brightness, spectral centroid, …) costs nothing in hardware and gives the player the kind of physical-musical responsiveness usually reserved for acoustic instruments.
- **Deployment surface = billions of phones.** No specialized hardware, no MIDI controller, no studio gear. The instrument runs on the device the user already owns.

### The accelerated-learning claim, made operational

The cumulative consequence of these commitments is the MeloPresto hypothesis that musical novices can learn materially faster to *knowledgeably* compose, perform, and improvise their own music. The learning is locale-pluggable, and the instrument runs on ordinary mobile devices. The initial commercial launch targets the Global North on iOS and Android, with the phone driving a macOS and Windows learning and performance experience. Broader geographic and low-cost-device access remain important expansion opportunities, but they do not define the initial market sequence. This is the MeloPresto thesis in compressed form: expose the underlying musical geometry consistently through theory, synthesis, the button-field, staff, sequencer, nomenclature, and pedagogy, then let communities build the resources that serve their own practices.

### Replacement, not a pathway (the MeloPresto–TiMS barrier)

MeloPresto is a **replacement** for TiMS (the West's Traditional incoherent Music System) — staff notation, the piano keyboard, conventional theory pedagogy), **not an alternative pathway *into* it**. MeloPresto therefore does not optimize for — and will not lift a finger to ease — transfer across the MeloPresto↔TiMS barrier: a MeloPresto musician need never read standard staff notation, play a piano-layout instrument, or recode their skills into TiMS terms. The success condition is taking musical novices to *knowledgeable* composing, performing, and improvising **materially faster** than TiMS — starting on the phones already in their pockets and stepping up to dedicated jammers whose expressive range (many simultaneous degrees of freedom × polyphony) exceeds any acoustic instrument and which, through synthesis, can *sound* like any of them. The bet is that MeloPresto musicians come to *outnumber* TiMS-trained players, such that it is TiMS-based musicians who bear the burden of interoperating with MeloPresto musicians. Consequence for evidence: findings about "transfer to standard notation" (e.g. cognitive-load expertise-reversal / negative-transfer) are **out of scope** for MeloPresto; only MeloPresto-internal competence and MeloPresto's own cross-key / cross-tuning invariances bear on it. This is distinct from the *within-MeloPresto* home-tradition → Western crosswalk, which teaches Western musical content on MeloPresto's own surfaces and is unaffected.

### MeloPresto as a platform, ecosystem, and product company

The public naming architecture uses one full brand: **MeloPresto [descriptor]**. The formal system name is **MeloPresto Music System**, shortened to **MeloPresto**. Public products and concepts include MeloPresto Staff, MeloPresto Theory, MeloPresto Notation, MeloPresto Score, MeloPresto Jammer, and MeloPresto Learn; the authoritative distinctions are in `Nomenclature.md` §1.

- **MeloPresto Jammer** is the instrument-only application. A **jammer** is the generic instrument, and a **jammist** is its player; these words do not name the wider system, theory, notation, or every participant.
- **MeloPresto Score** is the notation application; **MeloPresto Notation** names the notation system.
- **MeloPresto Learn** is the proposed category for first- and third-party MeloPresto Certified lessons and courseware. **Jammer Shujaa** retains its current game name.
- **MeloPresto [descriptor]** is the public brand pattern. Short forms such as `melo_note`, `meloNote`, and `MeloNote` are implementation identifiers only, not separate public product brands.
- **MeloPresto compatibility and certification marks** are versioned claims governed by their applicable specifications and tests. Plain names here do not assert completed trademark registration.

Generic device and player categories give independent creators and hardware vendors a common vocabulary. The shared instrument and interfaces let communities develop their own lessons, sounds, notation resources, and repertoire.

The dimensional argument compounds with this ecosystem framing: the (P8, M5) lattice, its invariances, the syntonic temperament’s relationships, and locale-pluggable surface labels are available to anyone building on the system. MeloPresto does not need to understand or serve any community as well as that community can serve itself. Creators and communities make their own claims about tradition, lineage, pedagogy, and authenticity; MeloPresto does not select cultural authorities or arbitrate cultural authenticity.


Everything else in this project is the working-out of that thesis.
