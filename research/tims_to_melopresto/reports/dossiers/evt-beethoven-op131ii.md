<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Event Dossier: Beethoven, String Quartet Op. 131, movement 2 — the `viio7/ii` family (mm. 61–62 and 134–135)

**Date:** 2026-08-05. **Workstream:** `TiMS_to_JiMS` (the conversion of TiMS — the traditional Roman-numeral notation JiMS replaces — into JiMS, this project's chord-naming system). **Piece:** `ABC/n14op131_02` (Beethoven, Op. 131 No. 14, second movement) in the Distant Listening Corpus published by DCML (the Digital and Cognitive Musicology Lab); the movement was annotated by corpus co-author Markus Neuwirth. **Scope:** 5 unnamed residue chords, failure class `tonal_event_unresolved` (blocked on a ruling about a claimed temporary key), all labeled `viio7/ii` (the applied diminished seventh of the second degree): m. 61 at onset 3/8, m. 62 at onset 3/8 (exposition, local key `V` = A major within the global D major), and m. 134 at onset 3/8, m. 135 at onsets 0 and 3/8 (recapitulation, local key `I` = D major). Evidence source: `./Temp/data-chain-audit/detail.json` (the data-chain audit's per-chord verdicts); frame tests computed 2026-08-05 with `interpret_harmony_row` (the adapter function that measures a published row in a chosen key frame) from `tools/tims_to_jims/dcml.py` (the DCML adapter).

## Staff facts

Terms: "machine expansion" is the note set the label arithmetic produces; "staff strict" is every spelled note class sounding inside the chord's annotated span in the corpus note table; "wide adds" lists what the one-quarterbeat-widened window (one quarter-note beat on each side) adds; "MIDI" is the Musical Instrument Digital Interface note number of the lowest sounding note; the chain verdict `expansion_contradicts_score` means the expansion's pitch classes are not what sounds.

| mm@onset | Local key | Machine expansion (root, bass) | Staff strict | Wide adds | Lowest note | Chain verdict |
|---|---|---|---|---|---|---|
| 61@3/8 | `V` (A major) | A·C·Eb·Gb (root A, bass A) | G·C#·A# | D·A·E·B·F# | A# (MIDI 46) | expansion_contradicts_score |
| 62@3/8 | `V` (A major) | A·C·Eb·Gb (root A, bass A) | G·E·F#·C#·A# | D·B | F# (MIDI 54) | expansion_contradicts_score |
| 134@3/8 | `I` (D major) | D·F·Ab·Cb (root D, bass D) | C·F#·D# | G·D·E·B | D# (MIDI 39) | expansion_contradicts_score |
| 135@0 | `I` (D major) | D·F·Ab·Cb (root D, bass D) | E·B·F#·D# | C·G | D# (MIDI 39) | expansion_contradicts_score |
| 135@3/8 | `I` (D major) | D·F·Ab·Cb (root D, bass D) | C·D# | G·A·E·B·F# | D# (MIDI 75) | expansion_contradicts_score |

Key staff observations, each one line.

- The score sounds the A-sharp-diminished-seventh family A#·C#·E·G in the exposition (all four classes in-span at m. 62; three of four at m. 61 with E adjacent) and the corresponding D#·F#·A·C family in the recapitulation (D#·F#·C attested in-span; the family's A appears in the adjacent window of m. 135@3/8), confirming `research/tims_to_jims/reports/phase2-literature-sweep.md` (the second-phase targeted literature sweep), which verified the sounding content against the corpus note files.
- The machine expansion is uniformly one chromatic semitone flat of the score: A·C·Eb·Gb versus sounding A#·C#·E·G, and D·F·Ab·Cb versus sounding D#·F#·A·C — every member, the root, and the bass sit seven stack-of-fifths positions flat, i.e. the expansion built the diminished seventh on the UNRAISED seventh degree of the tonicized key (A natural in B minor, D natural in E minor) instead of on its raised leading tone (A-sharp, D-sharp): the applied sharpening was dropped by label arithmetic.
- In-corpus control: the neighboring applied chord `V43/ii` at m. 62 onset 0 (row 114 of the harmony table) expanded correctly (C#·E·F#·A#, the F-sharp dominant 4/3 of B minor) and names `La:So7/Mi` — the bug is specific to the applied-diminished arithmetic, not to the `/ii` designation.
- Data flag: the sibling triad `viio/ii` at m. 135 onset 5/8 (row 246) shares the same corrupted arithmetic (D·F·Ab) and currently carries the name `Do:Ti5` (root D natural) — a name built on the score-contradicted surface; it is not in the residue but should be re-audited under whatever ruling this dossier receives.
- The lowest sounding notes of the spans are the sounding roots A# / D# (except m. 62, where the cello line's F# passes below), corroborating the raised-root hearing.

## Declared analysis

- Exposition: mm. 59–63 sit in local key `V` (A major); the two residue chords are neighbor chords inside an I–ii oscillation (`I`, `ii`, `viio7/ii`, `ii` at m. 61; `V43/ii`, `viio7/ii` at m. 62), resolving to `ii` at m. 63 and then back to `I` — a micro-tonicization of ii (B minor), not a modulation.
- Recapitulation: mm. 132–136 sit in local key `I` (D major); the same figure recurs a fifth lower (`I`, `ii`, `viio7/ii`, `ii` at m. 134; `viio7/ii` twice at m. 135 plus the `viio/ii` triad), resolving to `ii` (E minor) at m. 136 and moving subdominant-ward (`IV` at m. 136 onset 1/4).
- The annotator (corpus co-author Neuwirth) thus reads exactly what the score sounds: applied leading-tone sevenths of ii; only the published expansion arithmetic contradicts him.

## Candidate frames tested

Frames: "declared" = the annotated local key (A major / D major); "+12"/"−12" = the local tonic shifted twelve stack-of-fifths positions sharpward/flatward (the enharmonic comma); "applied-ii" = the tonicized second degree as frame (B minor for the exposition, E minor for the recapitulation, per the frame-override mechanism of tonicization-frame re-centering, project decision 2a of 2026-08-05). Surfaces: "orig" = machine expansion; "strict repair" = the audit's member-by-member staff repair (buildable only at m. 62; blocked elsewhere by `pc_absent` — the machine pitch class never sounds — or ambiguity); "corrected expansion" = the diagnostic surface with the dropped sharpening restored (every member, root, and bass moved +7 stack-of-fifths positions to the sounding A#·C#·E·G / D#·F#·A·C). Shorthand: FX = the refusal `legacy-source-field-crossing-changes-lattice-intervals` (notes cross the 21-class note field, the seven naturals plus seven sharps plus seven flats JiMS names within); blk = surface not buildable.

| mm@onset | declared orig | declared strict repair | declared corrected | +12 orig | −12 orig | applied-ii orig | applied-ii corrected |
|---|---|---|---|---|---|---|---|
| 61@3/8 | FX | blk | `Di:m3³` | FX | `Ty:m3³` | `So:m3³` | `Si:m3³` |
| 62@3/8 | FX | `Di:Ti5+6` | `Di:m3³` | FX | `Ty:m3³` | `So:m3³` | `Si:m3³` |
| 134@3/8 | FX | blk | `Di:m3³` | FX | `Ty:m3³` | `So:m3³` | `Si:m3³` |
| 135@0 | FX | blk | `Di:m3³` | FX | `Ty:m3³` | `So:m3³` | `Si:m3³` |
| 135@3/8 | FX | blk | `Di:m3³` | FX | `Ty:m3³` | `So:m3³` | `Si:m3³` |

Span-coherence tally per candidate (named / 5): declared orig 0; declared strict repair 1; declared corrected expansion 5; +12 orig 0; −12 orig 5; applied-ii orig 5; applied-ii corrected expansion 5. Four candidates are span-coherent — but they divide sharply on pitch-class truth.

Reading the results honestly, one line per point.

- Two span-coherent candidates are traps: "−12 orig" (`Ty:m3³` — the false A-natural/D-natural-rooted surface measured from an absurd double-flat frame) and "applied-ii orig" (`So:m3³` — the same false surface, whose root So is A natural measured in B minor) name the machine expansion the audit proved score-contradicted; span-coherence without pitch-class truth is not evidence.
- The two candidates that are span-coherent AND score-true both use the corrected expansion: `Di:m3³` in the declared frame (analytical root Di, sharp-Do — A-sharp in the A-major frame, D-sharp in the D-major frame — on m3³, the symmetric stack of three minor thirds, the fully diminished seventh) and `Si:m3³` in the applied-ii frame (root Si, sharp-So — the raised leading tone A-sharp of B minor, D-sharp of E minor).
- The corrected members sit at stack-of-fifths positions +7, +4, +1, −2 relative to the declared local tonic — comfortably inside the 21-class note field — so once the expansion is repaired, no field is crossed, no frame shift is required, and the "temporary key" question this event was blocked on dissolves.
- The lone strict-repair name `Di:Ti5+6` (m. 62: A#·C#·E·F#, with the sounding melody note F-sharp substituted where the machine's G-flat-class member never sounds in-span) is a texture surface, not the chord the label asserts; it corroborates the A-sharp root but is inferior to the corrected expansion as a canonical name.
- The one-quarterbeat-widened (aligned) repair variant was also tested and blocks on all five chords (`pc_absent` or `ambiguous_neighbor`): the machine's false pitch classes never sound even nearby, so no alignment window can rescue the uncorrected expansion.

## Published testimony

All citations are from the in-repo reports; identifiers as recorded there.

- `research/tims_to_jims/reports/phase2-literature-sweep.md` (the second-phase targeted literature sweep), table row "Beethoven, Op. 131/ii mm. 61-62, 134-135," graded "Suggestive-convergent": Tovey 1927 and Mason 1947 name m. 60; five experts (with Radcliffe, Helm, Steinberg) read cadence-evading drift — homeward in the exposition, subdominant-ward in the recapitulation — "compatible with the annotator's (corpus co-author Neuwirth's) micro-tonicization of ii, incompatible with a structural modulation."
- Same row: "Corpus note files confirm the score sounds A-sharp-C-sharp-E-G: the flat-side expansion is label arithmetic dropping the applied-chord transposition" — independently re-verified by this dossier's staff windows above.
- Same report, synthesis section meta-finding: "the Beethoven Op. 131 movement was annotated by corpus co-author Markus Neuwirth — for these, label and literature are not independent witnesses"; the score evidence (note files), however, IS independent of both, and it is the score that convicts the expansion and acquits the label.
- Precedent in kind: the Medtner Op. 42 No. 1 ruling (in `research/tims_to_jims/reports/expert-literature-adjudication.md`, the five-work adjudication) already established score authority over label arithmetic for exactly this bug shape — a machine expansion a chromatic semitone off the note table.

## Recommended ruling

The score, the annotator's reading, and five published experts converge; the defect is a mechanical expansion bug with an in-corpus control proving the label family itself expands correctly elsewhere. Evidence grade: **source_established** (independent score evidence plus convergent literature; the annotator's label is corroborated, not merely trusted).

1. How should the five `viio7/ii` chords be named?

   a. **Adopt the corrected expansion and name in the declared frame: `Di:m3³` for all five (recommended).** Record per-chord adjudication entries citing the phase-2 sweep row (score-sounding confirmation) and the expansion-bug finding, restore the dropped sharpening (+7 stack-of-fifths on members, root, and bass), and emit the symmetric name with the published root preserved via the analytical-root operator. Trade-off: touches the converter's data-repair path for one bug class, but requires no tonal-event ruling at all (the corrected surface is in-field in the declared frame), stays consistent with the Medtner score-over-arithmetic precedent, and asserts nothing the score does not sound.
   b. **Adopt the corrected expansion but name via tonicization-frame re-centering in the applied-ii frame: `Si:m3³`.** Trade-off: the name additionally asserts the ii micro-tonicization as an established tonal event (the experts do support it), but re-centering exists for chords that cross the note field and these corrected surfaces do not — the extra assertion buys nothing and couples the name to a tonal-event ruling that option (a) shows is unnecessary.
   c. **Adopt only the m. 62 staff-repair name `Di:Ti5+6` and park the other four.** Trade-off: zero data repair, but it canonizes a texture surface (melody F-sharp as a chord member) for one chord of a uniform five-chord family and leaves the family split for no evidential reason.
   d. **Park it.** Trade-off: honest but unwarranted — this is the strongest-evidenced of the three pilot events, and parking it would leave five chords refused over an arithmetic bug the corpus's own note files disprove.

Follow-up regardless of choice, one line each.

- Re-audit row 246 (`viio/ii` triad, m. 135 onset 5/8), whose current name `Do:Ti5` rests on the same dropped-sharpening arithmetic and is a chromatic semitone flat of the score.
- Sweep the corpus for other `viio7/x` / `viio/x` expansions built on the unraised degree (the m. 62 `V43/ii` control shows dominant-family applied chords are unaffected) — the same bug may hide behind other refusals or, worse, behind already-emitted names.
- Log the expansion inconsistency as a tracked upstream annotation question in the existing fork-and-flag channel, per the standing deferral (no upstream submission), as was done for Medtner.
