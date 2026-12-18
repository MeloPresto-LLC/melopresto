<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Event Dossier: Grieg, Lyric Pieces Op. 68 No. 6 "Valse mélancolique" — the #VII/bII chain (mm. 60–68 and 132–140)

**Date:** 2026-08-05. **Workstream:** `TiMS_to_JiMS` (the conversion of TiMS — the traditional Roman-numeral notation JiMS replaces — into JiMS, this project's chord-naming system). **Piece:** `grieg_lyric_pieces/op68n06` (Grieg, "Valse mélancolique") in the Distant Listening Corpus published by DCML (the Digital and Cognitive Musicology Lab). **Scope:** 14 unnamed residue chords, failure class `tonal_event_unresolved` (the chord's name is blocked on a ruling about a claimed temporary key), at measure numbers 60, 62, 64, 66, 68 and the note-identical parallel repeat at 132, 134, 136, 138, 140. Evidence source: `./Temp/data-chain-audit/detail.json` (the data-chain audit's per-chord verdicts) and the corpus note tables; all frame tests below were computed on 2026-08-05 with `interpret_harmony_row` (the adapter function that measures a published row in a chosen key frame) from `tools/tims_to_jims/dcml.py` (the DCML adapter).

## Staff facts

The piece's global key is G minor; the whole passage carries local key `VI` (the sixth degree of G minor), an E-flat-major region. The annotation applies chords to `#VII` (sharp seven of E-flat, a claimed D-sharp-major micro-region) and then to `bII` (flat two of E-flat, an F-flat-major Neapolitan region). Terms used below: "machine expansion" is the note set the label arithmetic produces; "staff strict" is every spelled note class sounding inside the chord's annotated span in the corpus note table; "chain verdict" is the data-chain audit's comparison of the two (`enharmonic_divergence` = same sounding pitch classes, different spelling; `expansion_contradicts_score` = the expansion's pitch classes are not what sounds; `member_outside_span` = the expansion's notes sound only near, not in, the span); "repaired surface" is the audit's member-by-member rebuild from staff evidence — exact keep / enharmonic respell / semitone-neighbor substitution (the member-repair form adopted in the Medtner Op. 42 No. 1 ruling) — per the repair logic documented in `research/tims_to_jims/reports/data-chain-audit.md` (the data-chain audit report).

| mm | Label | Machine expansion (root, bass) | Staff strict (in-span spellings) | Chain verdict | Strict-repaired surface |
|---|---|---|---|---|---|
| 60 = 132 | `viio43/#VII` (applied diminished 4/3) | G#·B·C##·E# (root C##, bass G#) | B·D·E#·G# | enharmonic_divergence | G#·B·D·E# (C## respelled D) |
| 62 = 134 @0 | `I6(b6)/#VII` (tonic 6-3 with flat 6) | D#·F##·B (bass F##) | D·F#·A# — a D-augmented triad | expansion_contradicts_score | F#·A#·D (all three semitone-substituted) |
| 62 = 134 @1/2 | `I6/#VII` (tonic 6-3) | D#·F##·A# (bass F##) | F#·A#·C#·D#·E# | expansion_contradicts_score | F#·A#·D# (two semitone-substituted) |
| 64 = 136 | `vii%43/#VII` (applied half-diminished 4/3) | G#·B#·C##·E# (root C##, bass G#) | G#·B·D#·E# — an E#-half-diminished set | expansion_contradicts_score | G#·B·D#·E# (two semitone-substituted) |
| 66 = 138 @0 | `I6(6)/#VII` (tonic 6-3 with added 6) | D#·F##·B# (bass F##) | D#·F#·A# | expansion_contradicts_score | blocked (`pc_absent`: one member's pitch class never sounds) |
| 66 = 138 @1/2 | `I6/#VII` | D#·F##·A# (bass F##) | C·C#·Db·D·Eb·F#·A# (dense chromatic run) | member_outside_span | blocked (`needs_alignment_rule`: members sound only near the span) |
| 68 = 140 | `viio43/bII` (applied diminished 4/3) | Eb·Gb·Bbb·Dbb (root Eb, bass Bbb) | G·Bb·Db·Fb — a semitone above the expansion | expansion_contradicts_score | blocked (`needs_alignment_rule`) |

Key staff observations, each one line.

- Only the two `viio43/#VII` chords (mm. 60, 132 — the applied diminished 4/3 openers) are pitch-class-true to the score; their divergence is spelling only (written C##, sounding D).
- The claimed "tonic" chords of the #VII region sound a chromatic semitone BELOW the label's D-sharp-major arithmetic: at mm. 62/134 the span sounds a D-augmented triad (D·F#·A#), not D#·F##·B.
- The closing `viio43/bII` chords (mm. 68, 140) sound G·Bb·Db·Fb, a chromatic semitone ABOVE the label's E-flat-diminished-seventh arithmetic (Eb·Gb·Bbb·Dbb).
- The alternation of diminished-seventh sets with an augmented/major triad a semitone off the labeled root is the texture the literature calls omnibus-type linear chromaticism (a voice-leading wedge schema), not plain applied-dominant syntax.
- The one-quarterbeat-widened repair window (one quarter-note beat on each side; the adopted alignment evidence-rule's window) blocks 12 of 14 chords on `ambiguous_spelling`/`ambiguous_neighbor` — the passage is too chromatically dense for unique nearby spellings — so alignment repair adds nothing here.

## Declared analysis

The annotator's declared reading, one line per fact.

- Global key `g` (G minor); local key `VI` (E-flat major) throughout the surveyed mm. 54–72 span and the parallel repeat; the passage sits inside the B section of the waltz.
- Boundary evidence before the residue: mm. 54–58 (rows 59–62 of `op68n06.harmonies.tsv`, the harmony table) carry the same figures applied to `#VI` (a C-sharp-major micro-region: `I6/#VI`, `vii%43/#VI`, `I6(6)/#VI`); those chords are not in the unnamed residue — they already carry names via previously adopted inference mechanisms recorded in `work-failure-audit.md` (the coverage report).
- The residue then walks the same figure-pair down: `/#VII` (D-sharp region, mm. 60–66) then `/bII` (F-flat region, m. 68), i.e. the annotation itself descends by semitone: C# region → D#-as-written region → Fb region.
- Boundary evidence after the residue: mm. 70–72 continue `I6(b6)/bII`, `I6/bII`, `I6(6)/bII` (also not in this residue), then the A section returns.
- The annotation is by the corpus's Grieg subcorpus annotator; no independent published analysis of this piece names these measures (see Published testimony).

## Candidate frames tested

Every candidate frame was run on all 14 chords; the acceptance test is SPAN-COHERENCE (a frame is credible only if every chord in the passage names in bounds under it). Frames: "declared" = E-flat major as annotated; "+12"/"−12" = the declared tonic shifted twelve stack-of-fifths positions sharpward/flatward (the enharmonic comma; +12 measures the written notes as if respelled twelve positions flatward, −12 sharpward); "applied-target" = each chord measured from the key its own label applies to (`/#VII` → D-sharp major, which is identical to the +12 frame; `/bII` → F-flat major). Surfaces: "orig" = machine expansion; "repair" = strict staff-repaired surface where the audit verdicts allow one. Shorthand: FX = the refusal `legacy-source-field-crossing-changes-lattice-intervals` (the chord's notes cross the 21-class note field, the seven naturals plus seven sharps plus seven flats JiMS names within); NSM = `InsufficientInterpretation` (no reviewed owner shape mapping for the label's chromatic function); blk = surface not buildable (blocker in parentheses).

| mm | Label | declared orig | declared repair | +12 orig | +12 repair | −12 orig | −12 repair | applied-target orig |
|---|---|---|---|---|---|---|---|---|
| 60 = 132 | `viio43/#VII` | FX | FX | `Ti:m3³/Fa` | NSM | FX | FX | `Ti:m3³/Fa` |
| 62 = 134 @0 | `I6(b6)/#VII` | FX | FX | `Do3+Le/Mi` | `De:Do3+Si/Me` | FX | FX | `Do3+Le/Mi` |
| 62 = 134 @1/2 | `I6/#VII` | FX | FX | `Do5/Mi` | `Do+Me,5/Me` | FX | FX | `Do5/Mi` |
| 64 = 136 | `vii%43/#VII` | FX | FX | `Ti7/Fa` | `Do:Ti+Di,4,6/Fa` | FX | FX | `Ti7/Fa` |
| 66 = 138 @0 | `I6(6)/#VII` | FX | blk (pc_absent) | `Do3+6/Mi` | blk | FX | blk | `Do3+6/Mi` |
| 66 = 138 @1/2 | `I6/#VII` | FX | blk (needs_alignment) | `Do5/Mi` | blk | FX | blk | `Do5/Mi` |
| 68 = 140 | `viio43/bII` | FX | blk (needs_alignment) | FX | blk | `Ty:m3³/Fi` | blk | `Ti:m3³/Fa` |

Span-coherence tally per candidate (named / 14): declared orig 0; declared repair 0; +12 orig 12; +12 repair 6; −12 orig 2; −12 repair 0; **applied-target orig 14 — the only span-coherent candidate**.

Reading the winner honestly, one line per point.

- The applied-target frame names all 14 because it simply measures each label from the key the label itself asserts: `Ti:m3³/Fa` is a C-double-sharp-rooted stack of minor thirds (fully diminished seventh) over G-sharp = exactly `viio43` of D-sharp; `Do5/Mi` is the D-sharp tonic triad in 6-3 position = `I6`; `Do3+Le/Mi` adds the flat six (written B) = `I6(b6)`; the m. 68 `Ti:m3³/Fa` in the F-flat frame is the E-flat diminished 4/3 = `viio43/bII`.
- That coherence therefore validates the annotation's internal arithmetic, NOT the score: for 12 of the 14 chords the surface being named is pitch-class-false or unverified against the staff (10 `expansion_contradicts_score`, 2 `member_outside_span`); only mm. 60/132 name a pitch-class-true surface under it.
- The renotation candidates fail: the +12 frame with score-true (repaired) surfaces — the "written sharp, meant flat" reading — names only 6 of 14; the declared frame with repaired surfaces names 0 of 14; so the span-coherent enharmonic re-notation inference (project decision 1a of 2026-08-05, which requires the whole passage to spell coherently in the respelled frame) does not apply.
- the `?@notelist` documented-nonfunctional name (the documented-nonfunctional `?@` name, admissible only with published expert testimony for the specific non-function) is unavailable: the literature is verified silent on this piece (see below), so its positive-evidence bar cannot be met.

## Published testimony

All citations are from the two in-repo reports; identifiers as recorded there.

- `research/tims_to_jims/reports/expert-literature-adjudication.md` (the five-work expert-literature adjudication, 2026-08-05), Grieg section: Schjelderup-Ebbe's *A Study of Grieg's Harmony* (1953) is verified silent on this piece (exhaustive full-text search via the National Library of Norway's open interface); Benestad & Schjelderup-Ebbe (1990 ed., p. 357) dismiss the piece as salon fare; Kreft's *Griegs Harmonik* (2000) names no Op. 68 piece at heading level.
- Same report, same section: the two documented late-Grieg mechanisms that fit are (i) omnibus-schema deformation in chromatic B-sections (Bjørnar Utne-Reitan, "Schematic Deformation," *Music Analysis* 40/2, 2021, on the sibling Op. 62 No. 2 with the same `vii%43`-chain texture) and (ii) sharp-side renotation of flat-side goals (Ryan Weber, International Grieg Society paper, 2009, on Op. 33 No. 3); "Nothing supports a genuine leading-tone tonicization."
- Same report, summary table row "Grieg, Op. 68 No. 6": strength graded "Circumstantial, converging against genuine #VII tonicization" — i.e. the only span-coherent computational frame (the applied-target reading) is precisely the reading the literature weighs against, and the two readings the literature favors are the ones the computation cannot make span-coherent.
- `research/tims_to_jims/reports/phase2-literature-sweep.md` (the second-phase targeted sweep) contains no entry for this piece; its only Grieg row is Liten fugl (a different piece).

## Recommended ruling

The evidence is genuinely underdetermined: the machine-coherent frame contradicts the score, the score-coherent surfaces name in no frame, and the literature is silent on the piece while leaning against the one frame that works. Evidence grade: **owner_judgment** (evidence underdetermines; no source-established or span-coherent-inference ruling is honestly available).

1. How should the 14 Grieg `#VII`/`bII` chords be ruled?

   a. **Park it (recommended).** Log the event as owner_judgment-pending with this dossier as the evidence record; the 14 stay honest refusals. Trade-off: coverage stays 14 lower, but no name asserts either a tonicization the literature doubts or a surface the score contradicts; the passage waits for either a score-level omnibus/linear naming mechanism or an owner call.
   b. **Adopt the applied-target names for the two pitch-class-true chords only** (mm. 60 and 132, `viio43/#VII` → `Ti:m3³/Fa`, the C-double-sharp diminished 4/3 over G-sharp). Trade-off: gains 2 names whose sounding content the score confirms (spelling divergence only), at the cost of naming a passage piecemeal under a frame whose other 12 members are score-contradicted — span-coherence as a principle is given up.
   c. **Adopt all 14 applied-target names** (the table's applied-target column). Trade-off: full mechanical coverage and fidelity to the annotator's arithmetic, but 12 of 14 names would assert surfaces the data-chain audit proved false or unverified against the score — this crosses the project's no-placeholder/no-false-surface line and would need an explicit owner override of the audit's authority.
   d. **Rule the passage renotated flat-side** (+12 frame with repaired surfaces). Trade-off: matches Weber's renotation mechanism in spirit, but only 6 of 14 name (2 further refuse on missing shape mappings, 6 surfaces are unbuildable), so it fails its own span-coherence test and cannot be adopted as stated.
