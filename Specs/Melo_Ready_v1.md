# Melo-Ready version 1 — complete input for version-5 Melo-MusicXML

Status: implementation contract, 15 September 2026; schema and general converter not implemented by this document. This specification replaces the version-4 transport assumptions in the 14 September research definition for new construction. Historical corpus outputs remain evidence. The dependency is the coordinated version-5 Kernel, MusicXML and Score reference contract, currently proposed in Kernel pull request 531, MusicXML pull request 26 and Score pull request 54. Construction must verify integration and compatible revisions before enabling version-5 output.

Melo-Ready consists of a preserved standard MusicXML score plus exact-time musical interpretation, selected conversion settings, a complete-work modulation-candidate history and decision evidence. The shared final converter can derive complete Melo-MusicXML without inventing a missing musical decision. MEI (Music Encoding Initiative) may accompany the input or output as extended evidence; MEI packaging adds no architectural layer.

## One selected reading

Melo-MusicXML must encode one coherent chosen reading, and MeloPresto Score must render the chosen reading without requiring students to resolve expert disagreement. Melo-Ready and MEI may preserve multiple candidates and low confidence. Every output-affecting scope must nevertheless identify exactly one selected operational decision. Uncertainty describes evidence strength; uncertainty cannot act as a missing key, mode, chord or tuning value.

The musical-analysis tools select interpretations in Layer 2. The Kernel and shared naming path derive canonical identities, tonic-ambit, extents, chord names and indicators in Layer 3. No adapter duplicates canonical pitch or naming arithmetic.

### Tonic ambit

A melody is **tonic-centered** when it reaches well below and well above a tonic in roughly comparable measure. The balance may be quite uneven. The tonic need not be the midpoint, and no particular span is required. **Tonic-bounded** means every other case. Such a melody often lies mainly between successive tonics and may extend beyond either or both.

In Beethoven’s *Bitten*, the melody ranges from E4 to F♯5. Only one note rises above E5, so the melody is tonic-bounded. In Chaminade’s *Souhait*, the melody reaches down to B3 and up to E5 around A4. Both sides are substantial, so the melody is tonic-centered.

The Kernel estimates the category for the designated melody relative to the selected tonic. Each supplied melody note contributes its squared distance in cents on its side of a candidate tonic. Notes on that tonic contribute zero. If both sides contribute and the smaller sum is at least one ninth of the larger for any tonic register, the estimate is tonic-centered. Otherwise it is tonic-bounded. This threefold allowance in root-mean-square reach is an adjustable musical judgment in the estimator. It sets no pitch limit. Repeated notes contribute separately. Duration selects the governing tonal state in songwide analysis and does not weight individual notes in this estimate.

The saved value describes the melody. Each staff still fits all its own notes. An omitted optional field means no judgment was supplied. It carries no third musical meaning.

## Package and coordinate contract

Use a directory containing `score.musicxml`, `melo-ready.json` and optionally `evidence.mei`. `melo-ready.json` uses JSON (JavaScript Object Notation), schema identifier `melopresto.melo-ready.v1`, and the fields below. Implementation adds `Specs/schemas/melo-ready-v1.schema.json`; the schema does not exist merely because this specification names the schema. Relative artifact paths resolve inside the package; external artifacts use explicit resource references and digests. Reject paths escaping the package when importing local package members.

Every resource record contains `id`, `role`, `uri`, `sha256`, and a source or producer identity. SHA-256 means the Secure Hash Algorithm producing a 256-bit content digest. The standard MusicXML digest binds all analytical anchors. Preserve the original input bytes separately when extraction, correction or score assembly produces `score.musicxml`.

Every time value is a reduced rational pair of signed `numerator` and positive `denominator`, measured in whole notes from the beginning of the supplied notated work. Time zero includes a pickup measure's beginning; the first complete measure does not reset time. Positive-duration spans use inclusive start and exclusive end. MusicXML divisions, corpus measures, quarter-note positions and recording seconds require explicit coordinate maps; no adapter equates unlike units. Grace-note order uses an explicit event-order field beside the principal time; grace notes must not acquire invented normal durations.

Use written-score coordinates as canonical. Preserve repeats, endings and jumps in MusicXML and a separate occurrence map when performed-order evidence repeats written events. If two performed occurrences require different adopted notation, create an explicit unfolded derivative with origin links before final conversion. Never attach incompatible governing states to the same written event silently.

Identifiers bind actual work, movement, edition, part, voice, measure and note occurrences. A lattice coordinate is not an occurrence identifier. Preserve existing identifiers where valid; record deterministic assigned identifiers where input identifiers are absent. Unpitched events retain explicit unpitched status rather than invented lattice pitches.

## Required fields

| Field | Shape and authority | Required validation |
|---|---|---|
| `schema`, `work`, `resources` | Exact schema identifier; work/movement/edition IDs, title, complete-work or excerpt coverage; resource records for source, standard score and supplied analysis | Required identity, digests and coverage; no claim of recovered full accompaniment from chord-only data |
| `anchors` | Stable occurrence IDs and exact part/voice/measure/time mapping; source coordinate, repeat-occurrence and edition/transposition maps | All selected decisions and notes resolve; score changes invalidate affected anchors |
| `reference_timeline` | Exactly one spelled `initial_pitch` binding Re0, followed by exact-time `relative_key_changes` carrying signed `n_per` and `n_gen` intervals and decision IDs | Initial pitch contains step A–G, integer alteration and octave; Middle C = C4. Positive strictly increasing change times; nonzero intervals; shared timeline across Melo staves |
| `configurations` | Exact-time scale, ordered interval cycle, collection, mode, generator/period tuning and embedding inputs, using the version-5 reference-free Kernel configuration vocabulary | Complete coverage of pitched music; no duplicated absolute reference; validate shared configuration equality except fields the canonical transport explicitly permits per staff |
| `tuning_trajectories` | Explicit empty list for no automation, otherwise exact scoped segments, endpoint widths, interpolation and control points accepted by the Kernel | Distinguish target tuning from source recording tuning; preserve same-time tuning/key-change semantics |
| `roles` | Source part/voice identities, designated melody note occurrences, explicit jammer staff assignment and unpitched-event treatment | Preserve source instrument metadata as evidence; target notation remains jammer notation; never assume soprano for an arbitrary source |
| `harmonies` | Exact spans with selected analytical root, construction/function/application context, selected members/additions/omissions, source-declared bass, observed sounding-note references and decision IDs | Distinguish bass from root, observed membership from inferred structure, and structural chord labels from every passing note; explicit no-chord spans |
| `tonal_candidates` | Candidate IDs and intervals, separate reference/collection/mode hypotheses, source and evidence IDs, opening context and complete-work/excerpt status | Preserve candidates before adjudication, including rejected candidates and uncertain opening context |
| `candidate_stack` | Root context, frame IDs, candidate/excursion links, ordered push/pop/return/revision events, intermediate return targets, open excursions at work end | General last-in/first-out candidate tracking across the whole work; no maximum depth of two, invented home return or automatic assertion of harmonic hierarchy |
| `decisions` | Decision ID, dimension, scope, candidate IDs, selected candidate or explicit composed operational outcome, evidence status, supporting/contradicting sources, reason, confidence, policy/version and revision dependencies | Exactly one output selection per decision scope; no confidence-only result; re-evaluate dependent decisions after revisions |
| `derivation_policy` | Kernel/naming contract versions; designated melody and scope; selected tonic-ambit and extent derivation policies; explicit spelling and source-pitch treatment | Kernel-owned deterministic derivations; distinguish duration-dominant tonic-ambit reference from the stack's opening context |
| `provenance` | Source/tool/model versions, parameters, evidence links, responsible producer, input/output digests, policy revision, associated MEI identity | Reproduce deterministic conversion from a frozen decision record; source predictions never masquerade as performed observations |

Each decision that changes the governing tonal state binds an evaluated source context, evaluated destination context, exact time and revision. The final reference/configuration timeline must equal the evaluated transitions after all retrospective changes. A decision to retain the current state remains an explicit selected outcome and keeps the rejected alternative in evidence.

Nested readings may share a source time, including zero. Candidate array order records the source's outer-to-inner interpretation order without inventing intermediate note times. Candidate times are nondecreasing; selected governing-state times remain strictly increasing, with exactly one opening state. Revision invalidation follows candidate order, including later candidates at the same time. A nested source tonicization can therefore push a candidate frame while an explicit non-adoption decision retains the governing state.

An edited score requires a complete replacement analysis against the edited source. The package-level [revision binder](../tools/musicxml_to_melo/ANALYSIS_REVISIONS.md) validates both work revisions, preserves the previous manifest and declared artifacts as digest-bound evidence, and carries only the replacement's selected operational analysis into the shared writer. Earlier candidates and disagreements remain available in the archived package. A tuning-only correction follows the same path. The binder never silently transfers old analytical choices onto changed source occurrences.

The ordered stack records contextual excursions; the stack does not alone decide whether an event is a modulation. Track reference pitch, collection and mode separately. A relative mode change must not manufacture a reference-pitch interval. Later evidence may promote an earlier ambiguous step when the later confirmed step moves farther from the opening context, under Jim's consistency requirement. The policy must define the distance comparison explicitly before using the consistency requirement; stack depth is not a substitute distance measure.

## Version-5 reference authority

The version-5 MusicXML contract serializes one composition-wide `reference-timeline` and reference-free staff configuration. The sole absolute reference binds Re0 to a spelled pitch. Later key changes are authored relative lattice intervals; later absolute pitches, cached frequencies, MIDI (Musical Instrument Digital Interface) numbers and arrow directions do not become reference authority. Current tuning determines the sounding displacement of every cumulative interval. Coincident sound in a selected tuning does not erase a nonzero structural interval.

Layer 3 maps the package reference fields to version-5 XML (Extensible Markup Language) carriers, delegates cumulative interval and pitch calculations to the Kernel, and derives visible indicators. Layer 2 supplies enough original spelling and structural context to establish the chosen intervals. A historical numeric reference cannot recover missing spelling by itself. If original standard notation supplies sufficient spelling, Layer 2 records the adopted reconstruction and evidence; Layer 3 must not invent a reconstruction while serializing.

Version-5 staff states preserve scale, collection, mode, tuning, embedding, extent and optional tonic-ambit. Whole-work analysis and selected melody supply the Kernel's derivation inputs. General conversion must support explicit 12-edo (the tuning that divides the octave into 12 equal steps) and quarter-comma meantone; the conformance suite also exercises 7-edo and 5-edo to detect accidental dependence on 12-tone equivalence. Continuous tuning remains conditional on source/configuration directives.

The existing `mei-melo` reference converter still documents version-4 carriers. Updating native Score's MEI path does not automatically update the separate `mei-melo` profile. The implementation must update the profile, schema source, field inventory, generators and parity checks together for version-5 references and candidate-stack evidence.

## Readiness and publication

The boundary validator checks identity, exact alignment, coverage, selected musical outcomes, stack/timeline consistency and Kernel-valid settings. Missing source notation blocks a complete-score claim, but a declared lead-sheet profile may remain valid when actual supplied melody and harmony satisfy the profile. A missing implementation capability creates a named development failure rather than an empty student score or a required student choice.

The converter writes the final score and receipt atomically only after all required derivations succeed. A failed run preserves source evidence and diagnostics and cannot replace a prior valid output. Final validation checks version-5 schema, semantic parity, expected conventional-content preservation, native Score save/reload and automatic visible-notation inspection. XML validity alone does not prove correct notation. Associated MEI records preserve alternatives, the chosen outcome and the final score digest; alternatives never control rendering or playback.

## Sources and lineage

The owner conversation through 15 September 2026 governs the three layers, jammer scope, complete analysis, work-wide candidate stack, student-facing final decisions and no bulk regeneration. The source-grounded research lives at `~/Developer/MeloPresto/Plans/Research/Source_to_Melo_Toolchain_20260914_Codex/`; the catalog is historical evidence, not a competing version-5 contract.

Primary implementation references: `tools/musicxml_to_melo/preanalyzed_satb.py`, `tools/musicxml_to_melo/DECISION_CONTRACT.md`, `tools/tims_to_melo/rock.py`, `Libraries/melo/crates/melo-staff/src/reference.rs` and `request_v3.rs` in the version-5 candidate, and `schema/REFERENCE_V5.md` in the MusicXML candidate. Existing versus proposed files must remain distinct in every execution report.

## Continuous-tuning decisions

Each tuning segment requires a selected `tuning` decision, a target staff, exact start/end times, finite generator widths and either linear interpolation or two normalized cubic control points. The common boundary requires the same curve on every staff sharing the composition configuration. The Kernel rejects overlapping curves, discontinuous starts and contradictory discrete tuning. The final endpoint governs until another curve or an explicit later tuning change applies. Exact source times remain rational; the Kernel alone evaluates interpolation and sounding pitch.

The final writer emits the existing version-5 tuning-trajectory carrier and preserves every original source element. The writer increases MusicXML divisions temporarily when a selected curve duration needs finer timing. Source occurrences and durations must compare exactly after emission. Generated chord observations retain onset sounding frequency and express structural pitch in the harmony's governing reference. Continuous automation during a held note requires the Score playback path in addition to onset evaluation.

## Silent spans and finite reuse

A staff may provide `empty_span_range` with source-declared lower/upper MIDI (Musical Instrument Digital Interface) keys and an optional vocal role. The canonical Kernel uses the existing range-centre rule only when a selected state span contains no sounding source notes. The source role describes preserved source metadata; every target staff still uses jammer notation. Without an explicit source range, the complete converter retains the selected empty extent. Adapters must bind any imported catalog to a hashed package resource.

The final receipt includes exact Kernel-derived conventional spellings for every staff extent boundary. MEI evidence may use the bound receipt when silence or a held note across a reference change prevents a direct boundary-to-note join. MEI must verify the state time and structural endpoints before using a receipt projection.

### Melody-and-harmony excerpts

The shared selected-analysis builder accepts explicit `coverage: excerpt` and `profile: lead-sheet`. The modulation history must retain `complete_work: false` and must not infer a home context from an excerpt boundary. Hooktheory/Sheet Sage normalization uses music21 to produce standard notation from the supplied melody, rests and meter. An independent check rejoins every tied segment to the exact source attack, duration and octave-sensitive pitch. The converter creates no accompaniment notes from analytical chord members.

The source register follows [Sheet Sage's published `iter_hooktheory` convention](https://github.com/chrisdonahue/sheetsage/blob/bbdd7b7b6a5fb845828f82790acdceb03a197779/sheetsage/data.py): source octave zero uses conventional octave four. The existing MeloPresto Hooktheory reader chooses conventional enharmonic spellings; the evidence retains the original pitch classes, relative octaves, inferred spellings and alternatives. Source analytical membership and inversion remain separate from the observed melody. An interval without a supplied harmony explicitly selects no chord label, including a melodic pickup; the interval does not falsely claim that the melody is silent. The finite route currently requires quarter-note source beat units. The release-selection receipt binds the original release digest and exact excerpt key to the copied excerpt.

The finite runner accepts an optional cache directory. A cache identity binds the explicit pilot, selected policy, source digests, actual converter and Kernel sources, validation schemas and runtime. Native normalization also binds the Score executable and source-range catalog. Reuse checks every cached file; changed inputs or damaged entries require fresh conversion. The runner never selects a corpus wildcard.
