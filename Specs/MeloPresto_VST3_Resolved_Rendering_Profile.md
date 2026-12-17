# MeloPresto VST3 Resolved Rendering Profile, version 1

**Status:** Ratified normative specification, 2026-08-21. Jim Plamondon explicitly selected the focused-review-and-ratify option and directed that the specification be merged.

**Scope:** This document defines the minimum MeloPresto extension by which a Virtual Studio Technology 3 (VST3) host supplies a capable software instrument or effect with Kernel-resolved fundamental pitches and partial destinations while also supplying each note's `nPer` (signed period coordinate) and `nGen` (signed generator coordinate). It fills the versioned host-profile contract required by `API-008` (conforming VST3 transport only) in `Code_Architecture_Rules.md`.

The key words **MUST**, **MUST NOT**, **REQUIRED**, **SHOULD**, **SHOULD NOT**, and **MAY** describe requirement strength in this document. “Must” means necessary for conformance; “should” means recommended unless a documented reason justifies another behavior; “may” means optional.

## 1. Purpose and governing invariant

Dynamic Tonality (DT) means that tuning and pitched timbre change together under the current rank-2 temperament and tuning. A *partial* is one numbered pitched component of a note's spectrum; partial 1 is the fundamental, while partials 2 through N are higher components. A *partial map* assigns each numbered partial to its current MeloPresto target frequency relative to the fundamental.

The host-side MeloPresto Kernel is the sole authority for resolving MeloPresto musical state into rendering numbers. The plug-in MUST render the supplied numbers and MUST NOT independently reinterpret `nPer`, `nGen`, a Musical Instrument Digital Interface (MIDI) key, a temperament name, or a duplicated tuning formula as an alternate rendering authority.

Every conforming note therefore carries two parallel descriptions:

- **Operational rendering instructions:** the exact target fundamental and the active resolved partial table. These values determine sound.
- **MeloPresto semantic identity:** `nPer`, `nGen`, and the unique VST3 note identifier. These values preserve note identity, chord membership, provenance, diagnostics, and future MeloPresto-aware behavior.

If the descriptions disagree, the resolved rendering instructions remain authoritative for sound, the plug-in MUST report a profile-consistency diagnostic, and a certification run MUST fail. A plug-in MUST NOT silently substitute a locally recomputed pitch or partial map.

## 2. What this profile does not replace

This profile is the software compatibility boundary required by `ARCH-014` (VST3 is the primary MeloPresto software-synth boundary), `ARCH-015` (MeloPresto applications share a general VST3 host), and `ARCH-016` (DT is optional for ordinary VST3 plug-ins). It does not replace the lattice-state protocol used by fully DT-native hardware or future certified synth interfaces. A native implementation may receive richer MeloPresto state and perform Kernel calculations internally; a version-1 resolved-rendering plug-in does not need to do so.

An ordinary VST3 plug-in that does not advertise this profile remains an ordinary usable VST3 plug-in. Ordinary VST3 support does not imply MeloPresto resolved-rendering support or certification.

## 3. Logical data model

### 3.1 Resolved partial profile

One active resolved partial profile applies to all voices at a given sample position.

| Field | Type and unit | Requirement |
|---|---|---|
| `profileVersion` | Unsigned integer; version 1 | REQUIRED and immutable for the plug-in instance. |
| `revision` | Session-local unsigned integer from 1 through 16,777,215 | REQUIRED; strictly increases within one activated processing session. |
| `maxPartial` | Unsigned integer from 2 through 64 | REQUIRED capability declared by the plug-in. |
| `enabled[p]` | Boolean for each partial `p` from 2 through 64 | REQUIRED; false means that the current Kernel partial map does not define that partial for this profile. |
| `targetLog2Ratio[p]` | Dimensionless base-2 logarithm of `targetFrequency[p] / fundamentalFrequency`, within `[-8,+8]` | REQUIRED for every enabled partial not greater than `maxPartial`. |
| `entryCount` | Unsigned integer from 0 through 63 | REQUIRED; equals the number of true `enabled[p]` values. |

Partial 1 is implicit: it is always enabled and has `targetLog2Ratio[1] = 0`. The host MUST resolve Tone Diamond blending, temperament mapping, generator width, period width, and any other MeloPresto partial-placement policy before producing `targetLog2Ratio[p]`. The plug-in MUST NOT apply those operations again.

The frequency destination for enabled partial `p` of voice `v` is `targetFrequency[v,p] = fundamentalFrequency[v] × 2^(targetLog2Ratio[p])`. The table is independent of note register. A plug-in MAY omit a destination at or above its current Nyquist frequency, meaning half the audio sample rate, without changing the active profile.

Version 1 addresses partials 2 through 64 because 64 is the current MeloPresto Kernel spectral ceiling. A future extension above 64 requires a new profile version; it MUST NOT reinterpret version-1 fields.

### 3.2 Per-note resolved voice

| Field | Type and unit | Requirement |
|---|---|---|
| `noteId` | Non-negative signed 32-bit VST3 note identifier | REQUIRED, unique among active notes, and used unchanged by Note On, Note Expression, updates, and Note Off. |
| `sampleOffset` | Non-negative sample position inside the current processing block | REQUIRED on every event. |
| `fundamentalFrequency` | Positive finite hertz value | REQUIRED and authoritative for the voice's sounding fundamental. Hertz is the unit of cycles per second. |
| `nPer` | Signed integer period coordinate | REQUIRED and associated with `noteId`. |
| `nGen` | Signed integer generator coordinate | REQUIRED and associated with `noteId`. |
| `velocity` | Normalized VST3 Note On velocity in `[0,1]` | REQUIRED for the intended performance, but not interpreted as a MeloPresto tuning fact. |

`nPer` and `nGen` identify a MeloPresto lattice point measured from Re0. They are not pitches. Pitch bends and other continuous pitch expression change `fundamentalFrequency` without changing the note's `nPer` or `nGen`.

## 4. Required VST3 facilities

The profile uses only ordinary released VST3 facilities:

- An input event bus carrying Note On, Note Off, the standard tuning Note Expression, and the two MeloPresto custom Note Expressions.
- `INoteExpressionController` for capability discovery and Note Expression descriptions.
- Host-to-processor parameter queues in `ProcessData.inputParameterChanges` for staging and atomically committing the resolved partial profile.
- Sample offsets carried by VST3 events and parameter points.

The profile MUST NOT require a MeloPresto-only process-context member, linked-engine call, app-only function, undocumented message, raw pointer exchange, file, socket, or other side channel. VST3 `DataEvent` is not used because its released data type is MIDI System Exclusive data, not an arbitrary MeloPresto payload. Inter-component `IMessage` communication inside a plug-in MAY be used internally but is not part of the host contract.

## 5. Capability discovery

A plug-in advertises version-1 support only when all of the following are true on the same VST3 input event bus and channel:

1. It exposes the standard VST3 tuning Note Expression type.
2. It exposes `melo.note.nPer`, custom Note Expression type identifier 100000, with the exact discrete-step description generated in `sdk/conformance/melo_lattice_note_expression_v1.json`.
3. It exposes `melo.note.nGen`, custom Note Expression type identifier 100001, with the exact discrete-step description generated in `sdk/conformance/melo_lattice_note_expression_v1.json`.
4. It exposes every global parameter in §6 with the specified identifier, flags, range, and normalization.
5. Its read-only `profileVersion` parameter reports 1 and its read-only `maxPartial` parameter reports at least 2.

The host MUST inspect the advertised interfaces and fields. It MUST NOT infer support from the plug-in name, vendor, category, filename, editor, preset, or prior successful use.

A plug-in may expose the profile on some event-bus channels and not others. The host MUST query and route by the actual bus and channel on which the capability is advertised.

## 6. Global partial-profile parameter binding

All parameter identifiers are within VST3's plug-in parameter range. Capability parameters use `kIsReadOnly`. Host-written profile parameters use `kNoFlags`: they are not user automation controls, not read-only, and not hidden from the host. All transmitted parameter values are normalized doubles in `[0,1]`, as required by VST3.

| Parameter | Identifier | Plain value | VST3 description |
|---|---:|---|---|
| `melo.rr.profileVersion` | `0x4A532000` | Integer 0–255; value 1 required | Read-only, `stepCount = 255`. |
| `melo.rr.maxPartial` | `0x4A532001` | Integer 1–64 | Read-only, `stepCount = 63`; plain value is `1 + round(normalized × 63)`. |
| `melo.rr.stageRevision` | `0x4A532002` | Integer 0–16,777,215 | Host-written, `stepCount = 16,777,215`; zero means no staged revision. |
| `melo.rr.entryCount` | `0x4A532003` | Integer 0–63 | Host-written, `stepCount = 63`. |
| `melo.rr.commitRevision` | `0x4A532004` | Integer 0–16,777,215 | Host-written, `stepCount = 16,777,215`; zero means no commit. |
| `melo.rr.enabledMask0` | `0x4A532010` | Sixteen-bit mask for partials 2–17 | Host-written, `stepCount = 65,535`. Bit 0 represents partial 2. |
| `melo.rr.enabledMask1` | `0x4A532011` | Sixteen-bit mask for partials 18–33 | Host-written, `stepCount = 65,535`. Bit 0 represents partial 18. |
| `melo.rr.enabledMask2` | `0x4A532012` | Sixteen-bit mask for partials 34–49 | Host-written, `stepCount = 65,535`. Bit 0 represents partial 34. |
| `melo.rr.enabledMask3` | `0x4A532013` | Fifteen-bit mask for partials 50–64 | Host-written, `stepCount = 65,535`. Bit 0 represents partial 50; bit 15 MUST be zero. |
| `melo.rr.targetLog2Ratio[p]` | `0x4A532100 + p`, for `p = 2..64` | Continuous value `r` in `[-8,+8]` | Host-written, `stepCount = 0`; `normalized = (r + 8) / 16`, and `r = 16 × normalized − 8`. |

Integer parameters other than `maxPartial` use `normalized = plain / stepCount` and `plain = round(normalized × stepCount)`. The plug-in MUST reject non-finite values, normalized values outside `[0,1]`, non-integral discrete values beyond a tolerance of `1×10^-6` step, a nonzero reserved mask bit, an enabled partial above `maxPartial`, or a non-finite decoded target ratio.

## 7. Atomic profile transaction

VST3 parameter queues are independently ordered by sample offset but do not define a cross-queue transaction. Version 1 therefore uses an explicit three-phase transaction and never depends on the iteration order of separate parameter queues.

1. **Begin:** In a dedicated processing call, the host sends only a new nonzero `stageRevision`. The plug-in resets a pending bank for that revision and leaves the active bank unchanged.
2. **Populate:** In one or more later processing calls, the host sends all four enabled masks, `entryCount`, and every target ratio whose enabled bit is true. The plug-in records which required fields were explicitly received after Begin. The host MUST send an enabled target even when its numerical value equals the previous revision.
3. **Commit:** In a later processing call, the host sends only the matching `commitRevision` at sample offset `S`. The plug-in validates the complete pending bank and atomically makes it active at `S`. All voices sounding at `S` adopt the new destinations together.

The host MUST NOT send a Note On, Note Off, or Note Expression at the same sample offset as Commit. The old profile governs samples before `S`; the new profile governs sample `S` and later samples. A new note requiring the committed profile may start at `S + 1` or later.

At instantiation, activation, project load, playback start, seek, or recovery from a dropped configuration update, the host MUST complete Begin and Populate, then flush Commit through a processing call before sending a MeloPresto-profile Note On. A zero-audio processing call is permitted for this flush. A host MUST resend a complete profile rather than assume that plug-in state contains the current MeloPresto state.

Commit fails atomically if the staged revision is absent or stale, the commit number does not match, any required field was not explicitly populated, `entryCount` does not equal the enabled-bit population count, or any field is invalid. On failure the previous active profile remains unchanged and the plug-in reports a diagnostic outside the real-time audio callback.

Revision 0 is reserved. Revisions increase monotonically within one activated session. Before exhausting 16,777,215, the host MUST drain active voices, deactivate and reactivate the processing session, and restart at revision 1; wraparound inside an activated session is forbidden.

## 8. Exact per-note event binding

### 8.1 Initial fundamental

VST3 Note On expresses pitch as an integer `pitch` from 0 through 127 plus a floating-point `tuning` offset in cents. For a target `fundamentalFrequency`, the host chooses the in-range `pitch` that minimizes the magnitude of the residual and sends `tuning = 1200 × log2(fundamentalFrequency / 440) − 100 × (pitch − 69)` cents. The plug-in reconstructs `fundamentalFrequency = 440 × 2^((100 × (pitch − 69) + tuning) / 1200)` hertz.

This pitch-number formula exists only at the required VST3 transport boundary. It MUST NOT become an internal MeloPresto pitch authority. The host's Kernel-derived hertz value remains the source value from which the VST3 pair is encoded.

### 8.2 Lattice identity

The host sends one Note On with a non-negative unique `noteId`, followed at the same sample offset by one `melo.note.nPer` Note Expression and one `melo.note.nGen` Note Expression carrying that same `noteId`. VST3 requires Note Expressions to occur after their Note On, so this order is normative within the sorted event list.

Version 1 transports `nPer` over the Kernel range `[-64,+63]` as `normalized = (nPer + 64) / 127`, with `stepCount = 127`, and transports `nGen` over `[-17,+17]` as `normalized = (nGen + 17) / 34`, with `stepCount = 34`. The generated fixture remains the machine-readable authority for every permitted coordinate, default, flag, and rejection case.

The plug-in stages the Note On at that offset and begins the voice only after both MeloPresto expressions have arrived. It decodes both expressions through the generated `sdk/conformance/melo_lattice_note_expression_v1.json` authority. A missing member of the pair, an out-of-range value, a non-discrete normalized value, a negative or duplicate active `noteId`, an expression before Note On, or a mismatched `noteId` makes that note nonconforming. A MeloPresto-required plug-in produces no attack for the invalid note; a dual-mode plug-in MAY render it through its explicitly documented ordinary-VST3 mode but MUST report that the note was not MeloPresto-rendered.

The two MeloPresto Note Expressions use the `kIsOneShot` and `kIsAbsolute` flags. They remain constant for the lifetime of the note, including pitch bends and resolved partial-profile changes.

### 8.3 Sustained-note pitch changes

For a new Kernel-resolved fundamental while a note is active, the host sends the standard VST3 tuning Note Expression with the active `noteId` and a sample offset. Its VST3 plain value is the signed change from the Note On reference in semitones, within `[-120,+120]`; `normalized = plain / 240 + 0.5`. The plug-in applies the new fundamental and every enabled partial destination to that voice at the event's sample offset, using a click-free glide consistent with §10.

If a profile Commit and a sustained-note pitch change must occur conceptually together, the host commits the profile at offset `S` and sends the pitch update at `S + 1`. The one-sample serialization removes undefined cross-list ordering without producing a perceptible timing split.

### 8.4 Note Off and lifecycle

Note Off MUST carry the same `noteId` used by Note On. Stop, seek, deactivation, panic, project unload, and routing changes MUST release or drain every tracked note identifier. A note identifier MUST NOT be reused until its prior Note Off has been processed and the plug-in's bounded release/steal policy permits reuse.

Overlapping unisons are independent because their `noteId` values differ even when `pitch`, `tuning`, `nPer`, and `nGen` are identical.

## 9. Minimum plug-in rendering work

A conforming instrument MUST perform the following work per active voice before irreversible voice mixing:

1. Place the voice's fundamental at the supplied `fundamentalFrequency`.
2. Associate every pitched source component it claims to support with a partial number `p`. Partial `p` means the component that the untempered patch identifies as its `p`th harmonic-role component, regardless of its current modulation or detuning.
3. Center that component on `fundamentalFrequency × 2^(targetLog2Ratio[p])` whenever partial `p` is enabled.
4. Preserve the component's existing amplitude envelope, phase continuity, intentional modulation, stereo placement, and relative subvoice detuning around that center unless the patch explicitly defines a profile-aware transformation.
5. Preserve attacks, noise, breath, percussion, and other non-pitched residual material rather than forcing it onto partial destinations.
6. Smooth coefficient or oscillator changes, suppress aliasing above the Nyquist frequency, and avoid audio-thread allocation, locks, blocking, file access, or logging.
7. Apply a committed profile revision to every sounding voice at the same effective sample and complete the audible transition within the applicable MeloPresto retune-latency limit.

The host does not send source-partial amplitudes. The plug-in already owns its patch, envelopes, modulation, and energy distribution; those remain part of its sonic identity. This profile specifies the centers of pitched spectral energy, not a standardized tone color.

No particular Digital Signal Processing (DSP) algorithm is required. An additive, modal, wavetable, subtractive, sampling, physical-modeling, or neural instrument may conform if its measurable output conforms. A synth that cannot address the pitched components of a patch MUST declare that patch unsupported rather than claim that post-mix spectral guessing is equivalent.

Any nonlinear, frequency-shifting, unison, chorus, or other later stage that creates new pitched spectral energy can break alignment. A fully conforming patch MUST either apply such a stage before the final profile-aware placement, make that stage profile-aware, or disable it. Linear gain, panning, filtering, delay, and reverberation MAY follow when they do not move pitched spectral centers outside the conformance tolerance.

## 10. Transition and audio-quality behavior

Fundamentals and enabled partial centers MUST be within ±1 cent of their resolved targets in steady state. A live fundamental or profile change MUST settle every claimed partial within 10 milliseconds, must preserve active note identities, and must produce no dropout. These limits inherit the provisional MeloPresto DT performance requirements and may be tightened by a later certification revision without changing the transport encoding.

A plug-in MUST preserve phase continuity across ordinary profile changes. It MUST NOT reset an oscillator, envelope, sample position, or random generator merely because a profile revision changed. Where a target crosses the Nyquist frequency, the component MUST fade in or out smoothly rather than appear or disappear in one sample.

Realtime and offline rendering MUST apply identical event and transaction semantics. Different audio-block partitions of the same sample-timestamped input MUST produce equivalent resolved pitch and partial trajectories within the declared numerical tolerance.

## 11. Instrument and effect conformance classes

### 11.1 Resolved-rendering instrument

A resolved-rendering instrument performs §9 while voices are still separate. This is the normative full-conformance class and is eligible for behavioral certification after passing §13.

### 11.2 Resolved-rendering effect

A VST3 effect MAY advertise the same event and parameter profile on an event input bus while also receiving audio. The host may duplicate the exact Note On, Note Expression, Note Off, and profile stream sent to the upstream instrument without modifying that instrument.

An effect operating on mixed audio can conform only for a declared source class whose voices and partials it can separate reliably. It MUST publish its supported source constraints, such as stable pitched harmonic components, maximum polyphony, allowed modulation, and allowed upstream effects. It MUST NOT claim universal conversion of arbitrary third-party VST3 audio, because mixed nonlinear, noisy, modulated, or coincident energy may not retain enough information to identify its originating voice and partial.

Effect conformance therefore means “meets §13 for every declared compatible source and patch,” not “works for every VST3 instrument.” An effect's unsupported-source bypass or refusal MUST be explicit and must not corrupt the dry signal.

## 12. State, failure, and fallback

The host is authoritative for the active profile. Plug-in preset or component state MUST NOT override a subsequently delivered host profile. On activation or playback restart, the plug-in has no valid MeloPresto profile until a complete transaction commits.

A MeloPresto-required plug-in remains silent for new notes until a valid profile is active. A dual-mode plug-in MAY use ordinary VST3 behavior before profile activation, but it MUST expose that state and MUST NOT label the resulting audio as MeloPresto-rendered.

Profile validation, diagnostics, and user-interface notification occur outside the real-time audio callback. The callback uses bounded preallocated state and an atomic active/pending handoff. A malformed pending transaction never damages the current active bank.

If the host loses or reorders configuration state, it drains notes when necessary and resends a complete Begin–Populate–Commit transaction. Neither side attempts to infer missing values from audio, note numbers, a prior project, or a partial transaction.

## 13. Required conformance vectors

An implementation MUST pass the following symbolic, transport, acoustic, and lifecycle vectors. The tracked executable fixtures may expand these cases but must not weaken them.

### 13.1 Positive transport vector

Use profile revision 17 with only partials 2, 3, and 5 enabled. `enabledMask0` has plain value 11, the other masks are zero, and `entryCount` is 3. Use target ratios 1, 19/12, and 7/3 respectively, producing normalized values 0.5625, 0.5989583333333334, and 0.6458333333333334.

After a separate Begin call and Populate call, Commit revision 17. At a later sample, send these two simultaneous notes:

| Voice | VST3 encoding | MeloPresto identity | Required result |
|---|---|---|---|
| Re0 reference voice | `noteId = 42`, `pitch = 69`, `tuning = 0`, `velocity = 0.75` | `nPer = 0`, normalized `64/127`; `nGen = 0`, normalized `17/34` | Fundamental 440 hertz; partial centers at `440 × 2^1`, `440 × 2^(19/12)`, and `440 × 2^(7/3)`. |
| One-generator voice | `noteId = 43`, `pitch = 76`, `tuning ≈ +1.955000865` cents, `velocity = 0.75` | `nPer = -1`, normalized `63/127`; `nGen = +1`, normalized `18/34` | Fundamental 660 hertz; the same three target ratios applied independently to this voice. |

The two notes MUST remain independently addressable through Note Off and sustained-note tuning changes. Their coincident or nearby partials MUST NOT cause note-identity loss.

### 13.2 Required negative vectors

| Vector | Required behavior |
|---|---|
| Commit without Begin | Reject Commit; retain the prior active profile. |
| Commit with one enabled target absent | Reject Commit; retain the prior active profile. |
| `entryCount` inconsistent with masks | Reject Commit; retain the prior active profile. |
| Enabled partial above `maxPartial` | Reject Commit; retain the prior active profile. |
| Mask 3 reserved bit set | Reject Commit; retain the prior active profile. |
| Note On before any valid Commit | MeloPresto-required mode remains silent; dual mode labels ordinary fallback. |
| `noteId = -1` or duplicate active identifier | Reject MeloPresto rendering for that note. |
| Only `nPer` or only `nGen` supplied | Treat the note as having no MeloPresto identity; do not invent the missing coordinate. |
| Note Expression preceding its Note On | Reject the expression and the incomplete MeloPresto note. |
| Commit and note event at the same sample offset | Mark the host stream nonconforming; no implementation may rely on cross-list order. |
| Stale or repeated revision | Reject without changing the active profile. |
| Non-finite pitch, ratio, or normalized value | Reject the affected note or pending profile without contaminating active voices. |
| Stop, seek, or deactivate with notes active | Produce matched bounded releases or a documented panic drain; leave no stuck identifier. |

### 13.3 Required acoustic vectors

The acoustic suite MUST include single notes, major and minor triads, overlapping unisons, at least 24 generator widths distributed across the supported range, a sustained tuning sweep, a simultaneous profile change across a chord, cold first notes, releases, and block sizes that move every event across block boundaries.

For every claimed partial, the suite compares predicted target frequency and measured spectral center and requires ±1-cent steady-state accuracy. It also compares the MeloPresto-on render against an otherwise identical MeloPresto-off render after excluding only the intended partial-frequency relocations. The magnitude-domain 95th-percentile Timbre Gap outside permitted moves MUST be no greater than 1%, fundamental level difference MUST be no greater than 0.25 decibels, and there MUST be no new click, dropout, stuck note, or phase discontinuity. A decibel is a logarithmic measure of level ratio.

For effects, the matrix runs every declared compatible source and patch plus adversarial unsupported sources. Unsupported inputs must be explicitly bypassed or refused; they do not become passing cases by being omitted.

## 14. Conformance and certification boundary

Transport conformance requires the Steinberg VST3 validator, a MeloPresto headless host, inspection of advertised Note Expressions and parameters, all positive and negative vectors, and offline/realtime equivalence. Acoustic conformance requires independent frequency and residual-energy measurement rather than trusting a plug-in's symbolic trace.

Behavioral conformance does not grant a trademark, badge, registry entry, or certification right. Those rights remain outside this technical profile under `API-005` (no marks granted by an Application Programming Interface) and `API-009` (DT certification is behavioral and optional), plus the applicable MeloPresto licensing rules.

Manual by-ear acceptance remains a final gate after automated evidence. Green transport and spectral tests do not establish that attacks, transitions, or releases sound acceptable to a listener.

## 15. Security and resource limits

The host validates every plain and normalized value before enqueueing it. The plug-in validates again before staging or committing. Fixed version-1 bounds permit preallocation: at most one active and one pending 63-entry partial bank are required.

No profile field is executable code, a path, a network locator, or an allocation request. A plug-in MUST cap voices, partials, events, and pending transactions at declared limits and MUST recover deterministically from excess input.

## 16. Normative local authorities and primary VST3 references

The MeloPresto encoding authorities are `Code_Architecture_Rules.md`, especially `ARCH-014` through `ARCH-016` and `API-008` through `API-009`; the generated `sdk/conformance/melo_lattice_note_expression_v1.json`; and the live MeloPresto Kernel functions that resolve fundamental pitch and the active partial map. If a hand-written example disagrees with a generated MeloPresto conformance fixture, the generated fixture wins and this specification must be corrected.

The VST3 binding is grounded in Steinberg's primary documentation: [NoteOnEvent](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/structSteinberg_1_1Vst_1_1NoteOnEvent.html), [NoteExpressionValueEvent](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/structSteinberg_1_1Vst_1_1NoteExpressionValueEvent.html), [the Note Expression type identifiers and custom interval](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/ivstnoteexpression_8h.html), [INoteExpressionController](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/classSteinberg_1_1Vst_1_1INoteExpressionController.html), [ParameterInfo](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/structSteinberg_1_1Vst_1_1ParameterInfo.html), [Parameters and Automation](https://steinbergmedia.github.io/vst3_dev_portal/pages/Technical%2BDocumentation/Parameters%2BAutomation/Index.html), and [ProcessData](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/structSteinberg_1_1Vst_1_1ProcessData.html).
