<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# MeloPresto Real-Time Export — Data-Structure Contract

**Status:** implementation contract, 2026-08-19. This file is generated from `tools/realtime_export/implementation_contract.py`; edit the generator, not this output.

The contract uses data structures rather than transport-specific classes. Structure owners define meaning and validation. Pure MIDI and Open Sound Control (OSC) codecs serialize validated values but do not own devices, sockets, discovery, or pitch arithmetic.

## CapabilityProvenance

**Kind:** enum. **Owner:** melo-realtime-session. **Canonical id:** `ENUM-CAPABILITY-PROVENANCE`.

Every capability fact carries its own evidence origin; one source never replaces the whole capability record.

| Allowed value |
|---|
| `ManualOverride` |
| `ReceiverReport` |
| `ProbeObserved` |
| `BuiltInProfile` |
| `ConservativeAssumption` |

## CapabilityKnowledge

**Kind:** enum. **Owner:** melo-realtime-session. **Canonical id:** `ENUM-CAPABILITY-STATUS`.

Silence or timeout means unknown, never unsupported and never supported.

| Allowed value |
|---|
| `Confirmed` |
| `Unknown` |

## ExportDiagnosticCode

**Kind:** enum. **Owner:** melo-realtime-export. **Canonical id:** `ENUM-DIAGNOSTIC-CODE`.

Diagnostics are stable machine-readable results; protocols may encode them but may not invent a second meaning.

| Allowed value |
|---|
| `AccidentalBankOverflow` |
| `CapabilityUnknown` |
| `ConfigurationFailed` |
| `ConflictingGlobalPitchBend` |
| `FingerprintMismatch` |
| `IncompleteSnapshot` |
| `IntegrityMismatch` |
| `InverseUndefined` |
| `LatticeOutOfScope` |
| `ModeUnavailable` |
| `NonstandardTypeTag` |
| `NoteOutOfRange` |
| `OrganizationIdentityMissing` |
| `PrimeLimitOutOfDomain` |
| `QueueOverflow` |
| `SnapshotFieldOutOfRange` |
| `SnapshotSequenceGap` |
| `StaleRevision` |
| `TransportDisconnected` |
| `UnknownMessageVersion` |
| `UnmatchedNoteOff` |
| `UnsupportedControl` |
| `VoiceCapacityExhausted` |

## LegacyMidi1BasicPolicy

**Kind:** enum. **Owner:** melo-realtime-session. **Canonical id:** `ENUM-LEGACY-BASIC-POLICY`.

Basic MIDI exposes chord-preserving quantization and monophonic residual bend as separate honest policies.

| Allowed value |
|---|
| `PolyphonicQuantized` |
| `MonophonicResidualBend` |

## OutputModeName

**Kind:** enum. **Owner:** melo-api. **Canonical id:** `ENUM-OUTPUT-MODE`.

Exactly one explicit output mode is selected for one destination at a time.

| Allowed value |
|---|
| `NativeMidi2` |
| `LegacyMidi2` |
| `LegacyMidi1Mpe` |
| `LegacyMidi1Mts` |
| `LegacyMidi1Basic` |
| `NativeOsc` |
| `LegacyOscMapped` |
| `Vst3TuningExpression` |
| `Vst3NoteOnTuning` |
| `ClapTuningExpression` |
| `MtsEspMaster` |
| `Unavailable` |

## ReceiverCategoryKind

**Kind:** enum. **Owner:** melo-realtime-session. **Canonical id:** `ENUM-RECEIVER-CATEGORY`.

A receiver either implements the MeloPresto native contract or it does not; uncertainty belongs to capability knowledge, not to a third receiver category.

| Allowed value |
|---|
| `MeloCompatible` |
| `Legacy` |

## SchedulerLane

**Kind:** enum. **Owner:** melo-realtime-export. **Canonical id:** `ENUM-SCHEDULER-LANE`.

Life-cycle, continuous, and configuration work use separately bounded queues with different loss rules.

| Allowed value |
|---|
| `LifeCycle` |
| `Continuous` |
| `Configuration` |

## capabilities_merge_per_fact

**Kind:** invariant. **Owner:** melo-realtime-session. **Canonical id:** `INV-CAPABILITY-MERGE`.

Capability facts merge separately in the order manual override, current receiver report or successful probe, matching built-in profile, then conservative assumption; a timeout cannot erase stronger evidence.

## complete_snapshot_commit

**Kind:** invariant. **Owner:** melo-realtime-export. **Canonical id:** `INV-COMPLETE-SNAPSHOT`.

A receiver exposes a new Dynamic Tonality snapshot only after its version, revision, fingerprint, definition, tuning, and integrity checks all pass; partial state never becomes current.

## configuration_off_hot_path

**Kind:** invariant. **Owner:** melo-realtime-export. **Canonical id:** `INV-CONFIG-OFF-HOT-PATH`.

Discovery, profiles, setup, acknowledgements, retry, and refresh run outside the real-time note path.

## continuous_latest_value_wins

**Kind:** invariant. **Owner:** melo-realtime-export. **Canonical id:** `INV-CONTINUOUS-LATEST-WINS`.

Continuous values use bounded latest-value slots, unchanged-value suppression, declared pacing, and explicit coalesced or dropped counters.

## hot_path_never_allocates_or_blocks

**Kind:** invariant. **Owner:** melo-realtime-export. **Canonical id:** `INV-HOT-PATH-NO-ALLOCATE-BLOCK`.

Note and continuous-event processing performs no heap allocation, lock wait, device discovery, file access, or network wait.

## legacy_projection_reports_every_loss

**Kind:** invariant. **Owner:** melo-realtime-session. **Canonical id:** `INV-LEGACY-REPORT`.

Every altered, quantized, omitted, unsupported, or rate-limited MeloPresto value appears in the compatibility report generated from the same selected profile and control map.

## life_cycle_capacity_is_reserved

**Kind:** invariant. **Owner:** melo-realtime-export. **Canonical id:** `INV-LIFECYCLE-RESERVED`.

Matched Note Off, panic, all-sound-off, and required recovery cannot be dropped or starved by note starts, continuous data, or configuration traffic.

## mode_and_destination_stable_while_notes_are_active

**Kind:** invariant. **Owner:** melo-realtime-session. **Canonical id:** `INV-MODE-STABLE-WHILE-ACTIVE`.

A requested destination or mode change drains matched releases and bounded reset before activating a newly configured encoder.

## voice_stealing_is_never_implicit

**Kind:** invariant. **Owner:** melo-realtime-export. **Canonical id:** `INV-NO-IMPLICIT-VOICE-STEAL`.

When no MIDI Polyphonic Expression member channel is free, the default is to omit the new note with a diagnostic; voice stealing requires an explicit profile policy and matched release.

## note_start_is_one_ordered_operation

**Kind:** invariant. **Owner:** melo-realtime-export. **Canonical id:** `INV-ORDERED-NOTE-START`.

Required pitch and expression initialization precede the corresponding Note On and remain ordered with it as one start operation.

## codecs_are_pure_and_pitch_arithmetic_free

**Kind:** invariant. **Owner:** melo-midi and melo-osc. **Canonical id:** `INV-PURE-CODECS`.

Protocol codecs accept validated final frequency and identity, perform no device or socket input/output, and never duplicate Kernel pitch arithmetic.

## discovery_timeout_means_unknown

**Kind:** invariant. **Owner:** melo-realtime-session. **Canonical id:** `INV-TIMEOUT-UNKNOWN`.

A discovery timeout records unknown capability and its evidence; it never silently selects native behavior or erases profile or manual evidence.

## CapabilityStatus

**Kind:** structure. **Owner:** melo-realtime-session. **Canonical id:** `STRUCT-CAPABILITY-STATUS`.

One capability fact with its own knowledge and provenance; this is not a whole-device replacement record.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `knowledge` | `CapabilityKnowledge` | yes | not_applicable | Whether the individual fact is confirmed or unknown. |
| `value` | `Option<CapabilityValue>` | no | not_applicable | The reported or inferred value when known. |
| `provenance` | `CapabilityProvenance` | yes | not_applicable | The evidence origin for this individual fact. |
| `observed_at` | `Option<MonotonicTime>` | no | nanoseconds | Local observation time for expiry and reconnect handling. |

## CompatibilityReport

**Kind:** structure. **Owner:** melo-realtime-session. **Canonical id:** `STRUCT-COMPATIBILITY-REPORT`.

The report makes every loss and unsupported behavior visible and is generated from the same validated profile and map used for output.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `report_id` | `ReportId` | yes | not_applicable | Stable reference used by the selected output mode. |
| `endpoint` | `EndpointIdentity` | yes | not_applicable | Receiver, firmware, route, and profile identity. |
| `selected_mode` | `OutputModeName` | yes | not_applicable | The mode whose behavior this report describes. |
| `pitch_error` | `PitchErrorSummary` | yes | cents | Per-note and maximum pitch error, including omissions. |
| `control_results` | `Vec<ControlCompatibility>` | yes | not_applicable | Mapping or omission and evidence for every MeloPresto expression value. |
| `queue_results` | `QueueCounters` | yes | not_applicable | Coalesced, dropped, rejected, and protected-release counts. |
| `setup` | `SetupSummary` | yes | not_applicable | Required receiver configuration and successful or failed probes. |
| `fallback` | `Option<OutputModeName>` | no | not_applicable | Honest lower mode when the selected mode becomes unavailable. |

## DtDefinition

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-DT-DEFINITION`.

The complete MeloPresto and Dynamic Tonality temperament definition is encoded with exact 11-limit-capable monzos in addition to its informative name.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `informative_name` | `String` | yes | not_applicable | Human-readable temperament name; never the identity by itself. |
| `prime_basis` | `[u8; 5]` | yes | prime numbers 2,3,5,7,11 | Ordered prime basis used by every monzo. |
| `period_monzo` | `[i32; 5]` | yes | not_applicable | Exact period interval as prime exponents. |
| `generator_monzo` | `[i32; 5]` | yes | not_applicable | Exact generator interval as prime exponents. |
| `comma_monzos` | `Vec<[i32; 5]>` | yes | not_applicable | Ordered exact comma sequence defining the temperament. |
| `subgroup_basis_monzos` | `Vec<[i32; 5]>` | yes | not_applicable | Exact subgroup basis when narrower than the full prime limit. |
| `canonical_mapping` | `String` | yes | not_applicable | Readable canonical integer mapping or matrix syntax. |
| `prime_limit` | `u8` | yes | prime limit | Highest supported prime for this definition. |

## DtSnapshot

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-DT-SNAPSHOT`.

Definition and current tuning travel together as one validated revision even when a transport sends their fields by different mechanisms.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `schema_version` | `u16` | yes | not_applicable | Native data-structure version. |
| `revision` | `u64` | yes | not_applicable | Monotonic complete-state revision. |
| `definition` | `DtDefinition` | yes | not_applicable | Exact temperament definition. |
| `tuning` | `DtTuning` | yes | not_applicable | Current continuously variable tuning. |
| `fingerprint` | `TemperamentFingerprint` | yes | not_applicable | Recomputed identity of the definition. |
| `effective_sequence` | `u64` | yes | not_applicable | First performance-event sequence that uses this snapshot. |

## DtTuning

**Kind:** structure. **Owner:** dt-tuning. **Canonical id:** `STRUCT-DT-TUNING`.

The current tuning contains swept numeric values only; it does not redefine temperament identity.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `period_cents` | `f64` | yes | cents | Current width of the period interval. |
| `generator_cents` | `f64` | yes | cents | Current width of the generator interval. |
| `reference_tone_hz` | `f64` | yes | hertz | Current movable reference frequency. |
| `tone_diamond_x` | `f32` | yes | percent | Current Tone Diamond horizontal coordinate. |
| `tone_diamond_y` | `f32` | yes | percent | Current Tone Diamond vertical coordinate. |

## ExportDiagnostic

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-EXPORT-DIAGNOSTIC`.

Diagnostics expose omissions, uncertainty, loss, recovery, and invalid input without substituting an incorrect sound.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `sequence` | `u64` | yes | not_applicable | Performance or configuration sequence associated with the result. |
| `code` | `ExportDiagnosticCode` | yes | not_applicable | Stable machine-readable diagnostic. |
| `severity` | `DiagnosticSeverity` | yes | not_applicable | Information, warning, or error. |
| `detail` | `String` | yes | not_applicable | Human-readable context without changing the code meaning. |
| `voice_id` | `Option<VoiceId>` | no | not_applicable | Affected voice when the result is per-note. |
| `report_id` | `Option<ReportId>` | no | not_applicable | Related compatibility report when applicable. |

## ExportEvent

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-EXPORT-EVENT`.

One protocol-neutral event is the only input to every projector; no projector is derived from another wire representation.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `sequence` | `u64` | yes | not_applicable | Monotonic event sequence. |
| `kind` | `ExportEventKind` | yes | not_applicable | Note start, note end, expression, snapshot, reset, or panic. |
| `voice_id` | `Option<VoiceId>` | no | not_applicable | Opaque voice identity for matched note life cycle. |
| `lattice` | `Option<LatticePoint>` | no | not_applicable | Exact note identity when the event is per-note. |
| `sounding_pitch` | `Option<SoundingPitch>` | no | not_applicable | Kernel-validated final pitch for a note. |
| `strength` | `Option<f32>` | no | 0 through 1 | Normalized note strength when applicable. |
| `expression` | `Option<ExpressionSnapshot>` | no | not_applicable | One existing motion/expression snapshot. |
| `snapshot_revision` | `u64` | yes | not_applicable | Complete Dynamic Tonality snapshot used by this event. |

## ExportState

**Kind:** structure. **Owner:** melo-realtime-export, melo-midi, melo-osc, and platform transport. **Canonical id:** `STRUCT-EXPORT-STATE`.

State ownership is split by domain, codec, and platform transport while preserving one observable export state.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `phase` | `ExportPhase` | yes | not_applicable | Inactive, configuring, active, draining, recovering, or unavailable. |
| `active_snapshot` | `Option<DtSnapshot>` | no | not_applicable | Last fully committed snapshot. |
| `pending_snapshot` | `Option<DtSnapshot>` | no | not_applicable | Complete staged snapshot awaiting validation or acknowledgement. |
| `mode` | `OutputMode` | yes | not_applicable | Current immutable selected mode. |
| `active_voices` | `BoundedVoiceTable` | yes | not_applicable | Matched notes and allocated protocol resources. |
| `last_expression` | `ExpressionSnapshot` | yes | not_applicable | Last emitted continuous semantic values. |
| `lane_state` | `[LaneState; 3]` | yes | not_applicable | Bounded state and counters for the three scheduler lanes. |
| `recovery` | `RecoveryState` | yes | not_applicable | Reconnect, reset, and complete-refresh progress. |

## ExpressionSnapshot

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-EXPRESSION-SNAPSHOT`.

The exporter snapshots the four existing semantic motion values exactly once and never reinterprets raw sensors.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `arousal` | `f32` | yes | normalized -1 through 1 | Existing phone-motion arousal semantic value. |
| `blue_axis` | `f32` | yes | normalized -1 through 1 | Existing Blue Axis semantic value. |
| `motion_vibrato_intensity` | `f32` | yes | normalized 0 through 1 | Existing motion-vibrato intensity. |
| `tremolo_intensity` | `f32` | yes | normalized 0 through 1 | Existing tremolo intensity. |

## LatticePoint

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-LATTICE-POINT`.

The exact rank-2 note identity from which every external projection is derived.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `n_per` | `i32` | yes | not_applicable | Signed period coordinate. |
| `n_gen` | `i32` | yes | not_applicable | Signed generator coordinate. |

## LegacyControlMap

**Kind:** structure. **Owner:** melo-realtime-session. **Canonical id:** `STRUCT-LEGACY-CONTROL-MAP`.

A product-maintained data map translates MeloPresto semantics directly into one legacy receiver's documented controls; it is not an installed executable adapter.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `map_version` | `u32` | yes | not_applicable | Version of this receiver-specific data map. |
| `source_semantic` | `ExpressionSemantic` | yes | not_applicable | MeloPresto meaning being projected. |
| `scope` | `ControlScope` | yes | not_applicable | Per-note or global application. |
| `destination` | `ControlDestination` | yes | not_applicable | MIDI control or OSC address and argument position. |
| `source_range` | `NumericRange` | yes | not_applicable | Accepted MeloPresto range. |
| `target_range` | `NumericRange` | yes | not_applicable | Receiver range. |
| `invert` | `bool` | yes | not_applicable | Whether the mapping reverses direction. |
| `dead_zone` | `f32` | yes | not_applicable | Neutral region around the source resting value. |
| `curve` | `ControlCurve` | yes | not_applicable | Declared linear or shaped transformation. |
| `smoothing` | `SmoothingPolicy` | yes | not_applicable | Time-domain smoothing applied before pacing. |
| `preferred_rate` | `f32` | yes | updates per second | Preferred receiver update frequency. |
| `maximum_rate` | `f32` | yes | updates per second | Hard receiver update ceiling. |
| `unchanged_threshold` | `f32` | yes | not_applicable | Minimum source change that emits an update. |
| `neutral_value` | `f32` | yes | not_applicable | Value restored during reset or disconnect. |
| `required_capability` | `CapabilityPredicate` | yes | not_applicable | Capability that must be confirmed before use. |

## OutputCapabilities

**Kind:** structure. **Owner:** melo-realtime-session. **Canonical id:** `STRUCT-OUTPUT-CAPABILITIES`.

Capabilities preserve confirmed and unknown facts with provenance instead of pretending one handshake describes every receiver feature.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `endpoint` | `EndpointIdentity` | yes | not_applicable | Stable device, firmware, transport, and route identity. |
| `bidirectional` | `CapabilityStatus` | yes | not_applicable | Whether discovery replies can return on this route. |
| `protocols` | `CapabilityMap` | yes | not_applicable | Confirmed or unknown MIDI 1, MIDI 2, and OSC facilities. |
| `profiles` | `CapabilityMap` | yes | not_applicable | MIDI Capability Inquiry profiles and properties. |
| `microtuning` | `CapabilityMap` | yes | not_applicable | MPE, MIDI Tuning Standard, per-note pitch, and native MeloPresto facilities. |
| `controls` | `CapabilityMap` | yes | not_applicable | Supported controls or OSC addresses, types, ranges, and units. |
| `resolution` | `CapabilityMap` | yes | not_applicable | Nominal and effective value precision. |
| `pacing` | `CapabilityMap` | yes | not_applicable | Update rate, minimum spacing, burst, and overload behavior. |
| `ordering` | `CapabilityMap` | yes | not_applicable | Observed or guaranteed delivery and ordering properties. |
| `cache_key` | `CapabilityCacheKey` | yes | not_applicable | Endpoint and firmware key that invalidates stale evidence. |

## OutputMode

**Kind:** structure. **Owner:** melo-realtime-session. **Canonical id:** `STRUCT-OUTPUT-MODE`.

Mode selection is explicit, stable while notes are active, and linked to its report.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `name` | `OutputModeName` | yes | not_applicable | One of the eight explicit modes. |
| `category` | `ReceiverCategory` | yes | not_applicable | Native MeloPresto-compatible or legacy receiver. |
| `selected_profile` | `Option<ProfileId>` | no | not_applicable | Profile or built-in map that justifies the mode. |
| `reason` | `String` | yes | not_applicable | Evidence-backed selection explanation. |
| `confidence` | `SelectionConfidence` | yes | not_applicable | Confirmed, profile-backed, manually forced, or unavailable. |
| `report_id` | `ReportId` | yes | not_applicable | Compatibility report generated from the same evidence. |

## ReceiverCategory

**Kind:** structure. **Owner:** melo-realtime-session. **Canonical id:** `STRUCT-RECEIVER-CATEGORY`.

Receiver category is separate from whether individual capabilities are known.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `kind` | `ReceiverCategoryKind` | yes | not_applicable | MeloCompatible or Legacy only. |

## SchedulerPolicy

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-SCHEDULER-POLICY`.

The three bounded lanes and their pacing are explicit configuration, not hidden queue behavior.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `life_cycle_capacity` | `usize` | yes | events | Reserved bounded capacity for releases and recovery. |
| `continuous_slots` | `usize` | yes | slots | Fixed latest-value slots by semantic and voice. |
| `configuration_capacity` | `usize` | yes | operations | Bounded off-path setup and discovery work. |
| `reserved_release_capacity` | `usize` | yes | events | Life-cycle slots that note starts cannot consume. |
| `preferred_rate` | `f32` | yes | updates per second | Normal continuous update frequency. |
| `maximum_rate` | `f32` | yes | updates per second | Hard continuous update ceiling. |
| `minimum_spacing` | `u64` | yes | nanoseconds | Minimum spacing between applicable messages. |
| `maximum_burst` | `u16` | yes | messages | Largest permitted continuous burst. |
| `unchanged_threshold` | `f32` | yes | not_applicable | Minimum semantic change that schedules output. |

## SoundingPitch

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-SOUNDING-PITCH`.

Codecs receive the final pitch as a frequency, never the ingredients needed to recalculate it. How a protocol states that frequency, such as a note number and an offset, is that protocol's codec's arithmetic.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `frequency_hz` | `f64` | yes | hertz | Kernel-validated final sounding frequency. |

## TemperamentFingerprint

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-TEMPERAMENT-FINGERPRINT`.

The fingerprint identifies the exact definition independently of its human-readable name and is recomputed on receipt.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `algorithm_version` | `u16` | yes | not_applicable | Canonicalization and digest algorithm version. |
| `canonical_identity` | `String` | yes | not_applicable | Readable canonical monzo, subgroup, comma, and mapping representation. |
| `sha256` | `[u8; 32]` | yes | 256 bits | Digest of the canonical identity. |

## VoiceId

**Kind:** structure. **Owner:** melo-realtime-export. **Canonical id:** `STRUCT-VOICE-ID`.

An opaque identifier pairs one note start with exactly one release without reusing note number or channel as identity.

| Field | Type | Required | Units | Meaning |
|---|---|---|---|---|
| `token` | `NonZeroU64` | yes | not_applicable | Opaque life-cycle identity with no musical or wire meaning. |

## Cross-structure rules

Every `ExportEvent` originates from Kernel facts. Every output mode references one `CompatibilityReport`. Every legacy mapping used for output is the same `LegacyControlMap` used to produce that report. A new `DtSnapshot` becomes active only after complete validation. Lifecycle messages cannot be starved by continuous or configuration traffic. Mode and destination remain stable while notes are active.
