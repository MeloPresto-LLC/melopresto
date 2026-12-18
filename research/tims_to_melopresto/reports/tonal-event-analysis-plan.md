<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Corpus-Wide Tonal-Event Analysis Plan

## Objective

Derive a complete tonal-event interpretation for every Distant Listening Corpus harmony row before converting any chord to JiMS. A tonal event is a contiguous passage interpreted relative to one tonal center and mode; it may be a persistent region, a temporary tonicization nested inside that region, a preparation for a modulation, or an event whose nature remains unresolved.

## Required representation

Every harmony row must belong to exactly one persistent region carrying the source-derived tonic spelling, JiMS mode, and implied generator-axis spelling coordinate for Re0. Every persistent region after the first must state whether its onset changes that coordinate, mode, or both. Applied passages must be nested within their persistent region and must state their target tonal center and mode, source-annotated start and end, inferred boundary ranges, evidence for return or persistence, and tonal-nature status.

The model must distinguish the source-annotated event span from the inferred boundary range. TiMS evidence may establish that an applied passage exists without establishing its exact musical onset, ending, or whether it is a tonicization or an unnotated modulation.

## Inference hierarchy

An explicit change in the published `localkey` establishes a persistent region and therefore a JiMS Reference Pitch or mode timeline event. A contiguous applied-target annotation establishes a nested target event but does not by itself establish a modulation. Adoption of the same target by the following persistent region establishes a modulation preparation. Independent return evidence from chord-member compatibility supports tonicization. Cadence or phrase closure without return evidence leaves tonicization versus unnotated modulation unresolved. Duration alone never decides the event type.

Chord-member compatibility is measured against the seven pitch classes of the parent and target modes. It is evidence about the likely span of a tonal event, not ground truth. Boundary ranges expand only through adjacent rows at least as compatible with the target as with the parent, and stop at a phrase boundary, a conflicting applied target, a persistent-region boundary, or a row that favors the parent.

## Pass/fail oracle

The analysis fails if any harmony row lacks a persistent event, belongs to multiple persistent events, or refers to an applied event outside its parent region. It fails if a persistent state change lacks an explicit Re0-coordinate/mode change type, if an applied passage is promoted to modulation solely by length, or if an exact inferred boundary is reported where the evidence supports only a range. It also fails if the 340 boundary chords receive special segmentation logic; they may be inspected only as a regression subset after the corpus-wide event authority is generated.

## Verification ladder

The narrow verifier tests exhaustive row coverage, persistent change typing, nesting, return-supported tonicization, ambiguity preservation, and boundary-range construction. The corpus verifier checks all pieces and reports coverage and invariant violations. The contextual conversion rerun compares chord outcomes under the event authority without silently replacing unresolved events. The broad Python suite, restricted-authority validator, diff check, REUSE Software licensing check, JiMS split-readiness gate, GitHub Actions continuous integration, and owner manual acceptance complete the verification ladder.

## Non-goals

This phase does not change JiMStaff, invent tuning modulations, train an artificial-intelligence model, or claim that deterministic pitch-class compatibility can resolve every TiMS ambiguity. Unresolved tonal events are valid research results and must remain explicit.
