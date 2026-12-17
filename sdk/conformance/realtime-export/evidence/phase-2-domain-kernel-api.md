<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# Phase 2 domain, Kernel, expression, and API evidence

Phase 2 completed on 2026-08-19. The implementation adds the MPL-2.0 protocol-neutral `jims-realtime-export` domain, captures Kernel facts before protocol projection, and exposes Apache-2.0 data-transfer objects and capability/report structures through `jims-api`.

The red receipt was a new domain integration test that failed to compile because `DtDefinition`, `DtSnapshot`, `DtTuning`, `ExportEvent`, `ExpressionSnapshot`, `ExportScheduler`, `ExportState`, `LatticePoint`, `SchedulerPolicy`, `SoundingPitch`, and `VoiceId` did not exist. The API integration test separately failed because no protocol-neutral event methods or data-transfer objects existed.

The Kernel note-start seam now returns its existing Dynamic Tonality trace together with the actual final frequency after Blue Axis application. The public API constructs the export event from that returned frequency and lattice point; it does not repeat Blue Axis or pitch arithmetic. Motion export reads the Kernel’s existing arousal, Blue Axis, motion-vibrato, and tremolo semantic values once. The two motion intensity getters derive from existing Kernel working state rather than introducing new stored authority.

The domain tests cover the full signed 32-bit lattice coordinate edges, bit-exact preservation of accepted frequencies, invalid and non-finite values, canonical 11-limit mapping syntax, a fixed independently calculated SHA-256 fingerprint, wrong fingerprint rejection, complete snapshot staging, stale revisions, event gaps and duplicates, matched note start/end identity, bounded voice exhaustion without stealing, reserved release capacity, continuous-value coalescing and unchanged suppression, fixed-storage policy mismatch, and absence of blocking primitives in the protocol-neutral source.

The generated implementation contract initially used the same name for an enum and a structure twice. The generator now distinguishes `CapabilityKnowledge` from `CapabilityStatus` and `ReceiverCategoryKind` from `ReceiverCategory`; the canonical checker rejects any future cross-kind collision. `SchedulerPolicy` now explicitly includes its release-reserved capacity.

Verification passed: the exact gate `kernel_emits_protocol_neutral_events_without_duplicate_pitch_or_motion_authority`; 11 `jims-realtime-export` domain tests; six real-time API/Kernel integration tests; 66 canonical checker tests; the 27-member workspace test suite; the architecture checker; cargo-deny; and REUSE. Focused `jims-realtime-export` clippy passed with warnings denied. The broader changed-API clippy pass also passed when allowing the pre-existing `too_many_arguments` lint on the older tuning-snapshot method; no new lint was allowed.

No device, socket, file, discovery wait, or protocol encoder was added to the hot path. No file was intentionally deleted.
