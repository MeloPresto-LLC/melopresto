<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# Phase 3 profiles, discovery, cache, and selection evidence

Phase 3 adds versioned receiver-profile data under `sdk/realtime-export/profiles`, strict Rust deserialization and semantic validation, a public JSON Schema, per-fact profile application, protocol-neutral discovery request/reply state, a JiMS-native description responder model, a firmware-and-route-sensitive capability cache, deterministic selection of all eight output results, and a controller that defers destination or mode replacement while any matched voice remains active.

Five built-in profiles are currently evidence-linked: FluidSynth 2, the JiMS-modified MuseScore 4 checkout, Surge XT 1, JS80P 4, and SuperCollider 3. No profile exists for the standard MuseScore application under `/Applications`. Profile facts are not certification: built-in facts have profile-backed confidence and remain weaker than a current receiver report or successful probe. Applied audio behavior is verified later.

The SuperCollider profile carries four direct `/n_set` maps for arousal, Blue Axis, motion-vibrato intensity, and tremolo intensity. These are product-maintained data, not executable adapters. Mode selection and the compatibility report consume the same validated map objects, and tests require every reported control to identify that map version.

Discovery replies commit only when request identifier, endpoint identity, firmware, route, completeness, requested fact set, provenance, and value presence all validate. Wrong-request, wrong-endpoint, partial, omitted, duplicate, and unrequested facts do not mutate capabilities. A timeout records unknown probe evidence but cannot erase a confirmed built-in fact. A changed firmware or route misses the cache by construction.

Every built-in profile defaults to chord-preserving basic MIDI and `omit_new_note` voice exhaustion. Monophonic residual bend and explicit voice stealing remain separate explicit profile choices. User-profile facts acquire manual-override precedence.

Verification passed: the exact gate `capabilities_merge_with_provenance_and_select_one_stable_mode`; 11 profile/discovery/selection tests; JSON Schema validation of all five built-in profiles; every native and legacy mode branch plus unavailable behavior; the 27-member workspace suite; architecture and dependency checks; cargo-deny; and split readiness. Wire encoding for MIDI Capability Inquiry, MIDI endpoint discovery, Universal System Exclusive identity, and OSCQuery remains assigned to the pure MIDI and OSC codec phases.

No file was intentionally deleted.
