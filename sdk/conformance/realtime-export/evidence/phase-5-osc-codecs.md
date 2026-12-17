<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Phase 5 OSC codec and receiver evidence

## Result

Gate 5, `osc_native_state_commits_whole_and_legacy_maps_drive_receivers_directly`, passes. The `jims-osc` crate remains a pure codec and state-machine library: it owns no operating-system socket, wait, device, or Kernel pitch calculation.

## Implemented data structures

- The strict Open Sound Control (OSC) 1.0 packet model supports only the standard 32-bit integer, 32-bit floating-point number, text string, and byte-array argument types used by the JiMS contract. It validates addresses, type strings, padding, lengths, and UTF-8 text, and rejects unsupported bundles or nonstandard argument types.
- Fixed-capacity datagrams and queues make oversize output and backpressure explicit instead of allocating an unbounded transport backlog.
- Native JiMS OSC version 1 occupies `/jims/v1`. A tuning-state message contains the entire exact Dynamic Tonality definition, current tuning, revision, sequence, and fingerprint. The decoder reconstructs the domain object, recomputes the fingerprint, and publishes no partial state.
- Native note messages carry a recyclable wire-voice slot, the period-and-generator lattice position, playing strength, tuning revision, and final sounding frequency. Note termination names the same wire slot. Per-player addresses are limited to `/jims/v1/player_01` through `/jims/v1/player_99`, and the generator coordinate is limited to the JiMS scope of -17 through 17.
- Native expression messages carry all four current JiMS continuous values together: arousal, Blue Axis, motion-vibrato intensity, and tremolo intensity.
- The reference receiver commits only a complete tuning state with a valid fingerprint, rejects older or conflicting same-revision state, identifies revision gaps caused by User Datagram Protocol loss, matches note starts and ends, bounds active voices, and clears all state on reconnect before requesting a refresh.
- The product-maintained SuperCollider legacy map sends final sounding frequency directly through `/s_new`, all four JiMS continuous values directly through `/n_set`, and voice termination directly through `/n_free`. There is no separate adapter process to write, install, or maintain.
- The legacy-expression pacer has a configured maximum update rate and change threshold, coalesces intermediate updates, retains the newest pending value, and exposes its sent and coalesced counters.
- The OSCQuery host-information object and namespace tree advertise transport, port, access permission, argument types, and one range entry for every argument. Validation requires the complete JiMS native tuning, note, expression, and diagnostic namespace.

## Executed Rust evidence

- `cargo test -p jims-osc --locked`: 10 integration tests passed, with no failed unit or documentation tests.
- `cargo test -p jims-osc --locked osc_native_state_commits_whole_and_legacy_maps_drive_receivers_directly -- --exact`: the exact Gate 5 test passed.
- `cargo clippy -p jims-osc --all-targets --locked -- -D warnings`: passed.
- Native tuning state round-trips through raw OSC bytes and back to a domain snapshot. The test declares and checks OSC's 32-bit floating-point quantization while requiring all exact definition fields and the fingerprint to remain unchanged.
- Directed User Datagram Protocol faults cover loss, duplication, reordering, conflicting same-revision state, truncation, capacity exhaustion, unmatched release, queue backpressure, and reconnect. A later complete state heals a missing revision; incomplete input never changes published state.
- The malformed-input test checks invalid address forms, every truncation of a valid packet, damaged padding, and 512 deterministic variable-length byte strings through both packet and OSCQuery decoders without panic or state publication.

## Independent FOSS evidence

- Installed SuperCollider 3.14.1 independently decoded the exact packet used by the first OSC contract test. It reported address `/jims/proof`, type string `,ifs`, and values `[42, 0.625, phase-zero]` over User Datagram Protocol port 57130. The Rust test requires the same bytes and independently decodes them back to the same data structure.
- The OSCQuery structures follow the independently maintained Vidvox OSCQuery Proposal at local source commit `e3d8e3b91020c617f47fd88de157a1fe053e0583`: endpoint type strings omit OSC's leading comma, access 0 means no direct value access for containers, access 1 means readable endpoint data, and the range array has one entry for every argument type.
- Installed ossia score 3.8.2 and the local libossia source at commit `cd4f31a1549ed64664fcb27a27cb344e6cbccb0d` remain the independent OSCQuery receiver targets for the later platform-and-receiver phase.

## Claim boundary

These results prove pure OSC packet encoding and inverse decoding, complete-state commit semantics, bounded reference-receiver behavior, standards-shaped OSCQuery metadata, and direct legacy SuperCollider message construction. They do not yet claim operating-system transport timing, audible SuperCollider synthesis, live ossia namespace discovery, third-party JiMS-native adoption, or network certification; those remain in the platform and receiver phases.
