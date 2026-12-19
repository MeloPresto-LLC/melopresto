<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Event Dossier: Liszt, Venezia e Napoli Tarantella — the sharp-degree planing verticals (mm. 317–330)

**Piece:** `liszt_pelerinage/162.03_Tarantella_da_Guillaume_Louis_Cottrau._Presto_e_canzone_napolitana` (Liszt, Venezia e Napoli, Tarantella) in the Distant Listening Corpus published by DCML (the Digital and Cognitive Musicology Lab). **Scope:** 13 unnamed residue chords, failure class `scale_or_unnotated_tonal_event_review` (per-semitone verticals of harmonized runs awaiting review), at measure numbers 317, 318, 319, 322, 323, 326, 327, 328, 329, 330 — the labels `#I6`, `#I64`, `#II64`, `#IV64` (sharp-degree triads in 6-3 or 6-4 position). These are the residue remainder of the same passage whose three pillar-adjacent verticals at mm. 316, 320, 324 already carry `?@notelist` documented-nonfunctional names (admissible on published expert testimony of non-function). Evidence source: data-chain audit per-chord verdicts; frame tests computed with `interpret_harmony_row` (the adapter function that measures a published row in a chosen key frame) from `tools/tims_to_melo/dcml.py` (the DCML adapter).

## Staff facts

The passage's local key claim is `ii/VI` (F minor: the second degree of E-flat major, itself the sixth degree of the global G-minor tonic). The 13 chords are eighth-note steps inside harmonized chromatic runs; the corpus annotates one vertical per semitone. Terms: "machine expansion" is the note set the label arithmetic produces; "staff strict" is every spelled note class sounding inside the chord's annotated span in the corpus note table; the chain verdict `member_outside_span` means the expansion's notes sound only within one quarterbeat (one quarter-note beat) of the span, not inside it; `expansion_contradicts_score` means at least one expansion pitch class does not sound even nearby. The 13 rows collapse into three families with identical content per family.

| Family (count) | mm@onset | Machine expansion (root, bass) | Staff strict (in-span spellings) | Chain verdict |
|---|---|---|---|---|
| `#I6` / `#I64` (6) | 317@0, 319@3/8, 322@1/8, 323@1/8, 326@3/8, 330@3/8 | F#·A#·C# (root F#; bass A# in the 6, C# in the 64) | E·G#·B — the E-major neighbor vertical | member_outside_span (all members sound within one eighth) |
| `#II64` (5) | 318@1/8, 319@1/8, 322@3/8, 327@1/8, 330@1/8 | D#·G#·B# (root G#, bass D#) | F#·A#·C# — a neighboring run vertical | member_outside_span (322@3/8: expansion_contradicts_score, its B# never sounds even nearby) |
| `#IV64` (2) | 328@0, 329@1/4 | B·D#·F# (root B, bass F#) | A·C#·E — the A-major neighbor vertical | member_outside_span |

Key staff observations, each one line.

- No labeled surface sounds inside its own span: every strict span holds a neighboring vertical of the same run, and the labeled notes sit within one eighth note — the class's defining per-semitone transliteration misalignment.
- The strict staff-repair (exact keep / enharmonic respell / semitone-neighbor substitution) is therefore blocked for all 13 (`needs_alignment_rule`), and the adopted one-quarterbeat alignment evidence-rule admits a unique spelling for only 2 of 13 (317@0 and 319@3/8); the other 11 block on `ambiguous_spelling` or `pc_absent` because the widened window of a chromatic run contains both spellings or misses a pitch class.
- Off-field members (notes beyond the 21-class note field, the seven naturals plus seven sharps plus seven flats JiMS names within, measured from the F-minor local tonic): every one of the 13 has at least one — A-sharp in the `#I` family, D-sharp and B-sharp in `#II`, D-sharp in `#IV` — which is exactly why they refused while their natural-degree siblings named.

## Declared analysis

- Global key `g` (G minor); local key `ii/VI` (F minor) across mm. 313–331, handing off at m. 332 to local key `#VI` (the raised-submediant region of G minor), which the expert report reads as the descent "landing on the dominant region of the global G tonic."
- The runs are strung between a chromatically descending pillar-chain of major triads (G → F-sharp → F → E → D-sharp → D per the expert report), each pillar carrying a `(b64)` vertical at its arrival: `ii(b64)` at m. 316, `I(b64)` at m. 320, `#VI(b64)` at m. 324 (rows 468, 479, 490 of the harmony table).
- Those three pillar verticals already carry adopted `?@notelist` documented-nonfunctional names `?@TiMiSe`, `?@LaReFe`, `?@FiTiRa` (based on genus-level published testimony satisfying rule 17's positive-evidence bar) with two published-literature adjudication records each (Fankhauser 2024; Baker 2005) in `research/tims_to_melopresto/adjudications.json` (the identifier-first adjudication store).
- Verification of the name mechanics: each adopted name is derivable from the row's written members alone (e.g. `?@TiMiSe` at m. 316 = written members at native stack-of-fifths positions +3, +2, −8 = syllables Ti, Mi, Se), confirming the form needs only an in-field written surface plus an adopted adjudication.
- The expert report counts "sixteen refused chords" in this passage: the 3 adopted pillar verticals plus these 13 — the initial adjudication covered the three in-field pillar chords, leaving the 13 off-field ones open.
- The sharp-degree labels' natural-degree siblings inside the same runs (`II64`, `III64`, `IV64`, `V64`, `VII64`, and even `#III64`, `#V64`) are not in the unnamed residue — they carry names through previously adopted mechanisms recorded in `work-failure-audit.md` (the coverage report) — so the residue is precisely the sharp-degree verticals whose written arithmetic crosses the note field.

## Candidate frames tested

Frames: "declared" = F minor as annotated; "+12"/"−12" = the local tonic shifted twelve stack-of-fifths positions sharpward/flatward (the enharmonic comma; +12 measures the written notes as if respelled twelve positions flatward). Surfaces: "orig" = machine expansion; "strict repair" = staff-repaired surface (blocked for all 13, so that column is uniform); "aligned repair" = the one-quarterbeat-widened repair. Shorthand: FX = the refusal `legacy-source-field-crossing-changes-lattice-intervals` (notes cross the 21-class field); NSM = `InsufficientInterpretation` (no reviewed shape mapping exists for the chromatic function — here the sharp-2 major triad); blk = surface not buildable.

| Family (count) | declared orig | declared strict repair | declared aligned repair | +12 orig | +12 aligned repair | −12 orig |
|---|---|---|---|---|---|---|
| `#I6` / `#I64` (6) | FX | blk (needs_alignment) | blk ×4; FX ×2 (317@0, 319@3/8 build but still cross the field) | `Te:Do5/Re` (the 6) and `Te:Do5/Fa` (the 64s) | named ×2 (same names); blk ×4 | FX |
| `#II64` (5) | FX | blk (needs_alignment) | blk (ambiguous or pc_absent) | NSM | blk | FX |
| `#IV64` (2) | FX | blk (needs_alignment) | blk (ambiguous_spelling) | `Me:Fa5/Te` | blk | FX |

Span-coherence tally per candidate (named / 13): declared orig 0; declared strict repair 0; declared aligned repair 0; +12 orig 8; +12 strict repair 0; +12 aligned repair 2; −12 orig 0; −12 repairs 0. **No candidate is span-coherent.**

Reading the results honestly, one line per point.

- The best frame (+12 with the machine surface) names only 8 of 13: the 5 `#II64` chords refuse on a missing reviewed shape mapping (NSM) independent of any frame, so no frame shift can ever complete this passage without also adding a new reviewed shape mapping.
- Even the 8 "+12" names are doubly inferred: they measure the written F-sharp/B-major surfaces from an E-sharp-minor frame (the mechanical +12 of F minor — musically outlandish), and those surfaces sound only near, never in, their spans.
- The two aligned-repair names merely reproduce the same +12 names for the two chords whose widened windows had unique spellings; eleven do not.
- Conclusion of the computational test: no frame names this passage coherently, which is precisely the condition under which extending the `?@notelist` documented-nonfunctional name (the documented-nonfunctional name) to the 13 becomes the legitimate candidate ruling.
- The mechanical wrinkle: `research/tims_to_jims/downstream-interpretation-contract.md` (the downstream interpretation contract) specifies that the converter "refuses" the `?@` form "when the exact surface crosses the 21-class note field" — and all 13 written surfaces do cross it in the declared frame (unlike the three adopted pillar verticals, which are in-field); this is the same wall as Chopin Op. 24 No. 4 m. 4, the rule's flagship pending case, blocked on the deferred Out-of-Bounds note field.

## Published testimony

All citations are from the two in-repo reports and the adjudication store; identifiers as recorded there.

- `research/tims_to_jims/reports/expert-literature-adjudication.md` (the five-work expert-literature adjudication, 2026-08-05), Liszt section: no accessible source reads these measures, but the genus is well-established — chromatically sliding parallel triads as voice-leading planing without chord-level function (R. Larry Todd, *19th-Century Music* 1988; James Baker, *Journal of Music Theory* 1990 and *Cambridge Companion to Liszt* 2005; Gabriel Fankhauser, "Displaced Cadential Six-Four Chords," *Intégral* 37, 2024; the *Akkordrückung* — "chord-shoving" — category in Gárdonyi & Nordhoff, *Harmonik*, 1990).
- Same report, disposition line: "non-functional planing spans inside a functional descent — supporting a linear/no-chord-level-root disposition, not applied chords and not enharmonic renotation" — i.e. the testimony argues directly against both the applied-key and the ±12 renotation frames tested above, and the computation agrees (none is span-coherent).
- `research/tims_to_melopresto/adjudications.json` (the identifier-first adjudication store): the per-chord record pattern already adopted for m. 316 — `adj:liszt-tarantella-m316:fankhauser-2024` (URL `https://theory.esm.rochester.edu/integral/37-2024/fankhauser/`), `adj:liszt-tarantella-m316:baker-2005` (Cambridge Companion URL), and `adj:liszt-tarantella-m316:rule17-adopted` — is the exact template the 13 replicate, one trio of records per chord.
- Genus-level published testimony satisfies rule 17's positive-evidence bar for this passage's planing verticals; the 13 candidates are more of the same passage, same texture, same sources.

## Recommended disposition

The evidence for non-function is source-established (the same convergent genus testimony already accepted for the three pillar verticals); the only open matter at the time of this dossier was mechanical — the 13 written surfaces crossed the 21-class note field, which `?@notelist` initially refused. Evidence grade: **source_established** for the non-function disposition itself.

1. Should the `?@notelist` documented-nonfunctional name be extended to the 13 sharp-degree planing verticals, and how should the field-crossing block be handled?

   a. **Adopt the adjudication now, defer emission until the note field widens (recommended).** Record per-chord adjudication trios (Fankhauser 2024 + Baker 2005 + adopted record, mirroring the m. 316 template) for all 13, to be emitted automatically once the extended note field lands (alongside the Chopin Op. 24 No. 4 m. 4 flagship). Trade-off: coverage does not rise immediately, but the evidence is locked in once and no contract line is bent.
   b. **Adopt the adjudication and emit immediately in a respelled frame.** The +12-flatward respelling puts all 13 surfaces in-field, so `?@`-names could be formed immediately. Trade-off: immediate coverage, but the emitted note-lists would assert flat-side spellings the score does not contain, the testimony explicitly rejects enharmonic renotation for this passage, and the field-crossing refusal would have to be waived — three contract costs for 13 names.
   c. **Defer entirely.** No adjudication records until the extended field exists. Trade-off: nothing to maintain, but the identical evidence must be re-examined later, and the 13 stay mislabeled as unresolved tonal events when the tonal-event question (is there a real temporary key here?) is in fact answered — no.
