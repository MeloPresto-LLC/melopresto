<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Tonal-Event Evidence-Enrichment Plan

## Objective

Enrich every unresolved Distant Listening Corpus tonal event with aligned score notes, cadential destination, bass and melody tonal-center behavior, repeated-form parallels, and an independent tonal estimate before changing any continuing JiMS state or reconverting its chords.

## Evidence hierarchy

The published persistent timeline remains primary evidence. A source-notated applied target establishes that an event exists but does not establish modulation. Score evidence measures duration-weighted support for the parent and target diatonic pitch sets plus tonic, dominant, and subdominant support in all parts, the sounding bass, and the sounding melody. A source cadence establishes its destination only when the analyzed root and bass both reach the parent or target tonic. The independent comparator is the pinned `music21` Krumhansl–Schmuckler tonal-profile estimator run on the post-event score window. Repeated-form evidence compares exact transposition-invariant sequences of numeral, chord form, figured bass, alterations, applied target, and cadence across occurrences; literal repeat signs merely replay the same written evidence and cannot count as an independent decision.

## Decision oracle

A score-supported return to the parent may resolve an unresolved event as a tonicization when at least four quarterbeats and eight note-quarterbeats of post-event score evidence favor the parent, the independent estimator also selects the parent, and no source-established repeated-form parallel favors the target or conflicts. An unnotated modulation receives evidence support only when the source cadence closes on the target tonic, the same minimum post-event evidence favors the target, the independent estimator selects the target, and no source-established repeated-form parallel favors the parent or conflicts. Duration alone never decides either result.

Evidence support for modulation is not permission to change state until the event's musical start and end are established. A target-supported event with unresolved boundaries remains authoritatively `tonicization_or_unnotated_modulation`, stores `unnotated_modulation_supported_by_score` separately, and does not alter the Reference Pitch-coordinate or mode timeline. Every chord in an exact source span or inferred boundary range must carry both the authoritative nature and the evidence-supported nature.

## Falsification and verification

The rule fails if it changes a source-established event, promotes an event from duration alone, treats repeated written measures as an independent vote, asserts modulation despite a parent or conflicting form parallel, changes state without complete boundaries, or produces a false modulation in the frozen source-return calibration sample. The verification ladder is pure-function tests, complete-corpus extraction, source-established calibration, restricted-authority validation, compression regeneration, the broad Python suite, REUSE Software licensing, split readiness, GitHub Actions continuous integration, and owner manual acceptance.

## Non-goals

This phase does not enlarge the JiMS button field, change JiMStaff, invent tuning evidence, train an artificial-intelligence model, or force every TiMS ambiguity into a binary answer.
