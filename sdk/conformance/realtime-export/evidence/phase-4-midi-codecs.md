<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->

# Phase 4 MIDI codec and receiver evidence

## Result

Gate 4, `midi_modes_are_disjoint_ordered_bounded_and_independently_decodable`, passes. The `jims-midi` crate remains a pure codec: it owns no device, operating-system MIDI port, socket, wait, or Kernel pitch calculation.

## Implemented data structures

- MIDI 1 basic projection implements the canonical lattice formula, explicit transposition, clean range omission, the chord-preserving quantized policy, and a separately named monophonic residual-bend policy.
- MIDI Polyphonic Expression setup emits the lower-zone member count, per-member pitch-bend range, and Registered Parameter Number nulling; each note emits pitch and initial expression before Note On, releases the same member, recenters pitch, omits on exhaustion, and never steals implicitly.
- MIDI Tuning Standard support emits and decodes real-time Single Note Tuning Change and emits and checksum-validates the 128-note Bulk Tuning Dump at the standard 14-bit fractional resolution.
- Legacy MIDI 2 uses ordinary per-note pitch and Note On/Off Universal MIDI Packets with no JiMS accidental-bank meaning and no manufacturer-specific attribute.
- Native MIDI 2 uses the five JiMS accidental channels, manufacturer-specific Attribute Type `0x01`, recyclable 16-bit wire slots, complete checksum-protected `DtTuningUpdate`, `NoteStart`, and `ExpressionSnapshot` System Exclusive 8 structures, and the frozen seven-, four-, and three-packet maxima.
- Production native MIDI 2 construction rejects a missing identity and rejects the research identities `0x007D` and `0x007C`; development tests inject `0x007D` explicitly.
- MIDI Capability Inquiry support covers discovery and discovery reply, Profile inquiry/reply/enable/disable messages, Property Exchange capability inquiry/reply, MCoded7 binary data, chunked Property Exchange Set structures, bounded ordered reassembly, and timeout discard.
- The variable-sized `DtDefinition` Property Exchange body carries every exact definition field, the complete fingerprint, and CRC-32/ISO-HDLC; decoding reconstructs the domain object and recomputes its fingerprint.
- The reference receiver stages System Exclusive 8 input, commits only a complete current tuning with a matching definition fingerprint, rejects conflicting same-revision data, requires complete note identity before native Note On, pairs the same wire slot on Note Off, and clears partial, voice, expression, and tuning state on reconnect or definition replacement.
- Recovery is a bounded state machine: disconnect reset, discovery, Profile enable, definition request, complete-state request, ready, three configured retries, then unavailable.

## Executed Rust evidence

- `cargo test -p jims-midi --locked`: 12 integration tests passed, with no failed unit or documentation tests.
- `cargo test -p jims-midi --test midi_contract midi_modes_are_disjoint_ordered_bounded_and_independently_decodable --locked -- --exact`: the exact Gate 4 test passed.
- `cargo clippy -p jims-midi --all-targets --locked -- -D warnings`: passed.
- The inverse sweep covers every emittable `(n_per,n_gen)` point for `n_per` from -12 through 12 and the complete JiMS generator scope -17 through 17. MIDI 1 proves its narrow 12-class inverse and explicitly returns `InverseUndefined` for the wider enharmonic domain.
- The malformed-input test drives every public MIDI 1, MIDI 2, MIDI-CI, MCoded7, native payload, and Universal MIDI Packet decoder with 512 deterministic variable-length pseudo-random cases and requires no panic or state publication.
- Directed faults cover missing, duplicate, reordered, incomplete, checksum-damaged, queue-overflowing, stale, conflicting-same-revision, timed-out, capacity-exhausting, unmatched-release, and reconnect input. Property Exchange chunk loss, duplicate, reorder, capacity, and timeout use the same discard-whole rule.

## Independent FOSS decode evidence

- The separately maintained `midicci` probe decoded the exact two-packet System Exclusive 8 vector to `007d004a01000211223344556677`.
- The independently maintained C99 `midi2` probe decoded the same two packets to the same 14 bytes. Its eight executables at commit `841f711234b29a4b9140a36b618061110440534d` were rerun and all 406 tests passed, including MIDI 2 Channel Voice, System Exclusive 8, MIDI-CI discovery, Profile Configuration, Property Exchange, chunking, dispatch, and malformed-stream behavior.
- Installed FluidSynth 2.6.0 loaded from `/opt/homebrew/lib/libfluidsynth.dylib` accepted the exact real-time Single Note Tuning Change body `7f7f0802020145452000` in parser dry-run mode with `result=0` and `handled=1`.
- The FluidSynth implementation embedded in the required JiMS-modified MuseScore checkout is at `~/Developer/JiMS/GitHub/musescore-jims/src/framework/audio/thirdparty/fluidsynth/fluidsynth-2.3.3`; its parser independently documents and implements Bulk Dump, Single Note, banked, and one- and two-byte octave families. No standard `/Applications/MuseScore 4.app` binary was opened or used.

## Claim boundary

These results prove pure encoding, bounded state, independent standard-envelope decode, installed FluidSynth MTS parser acceptance, and JiMS reference-receiver self-consistency. They do not yet claim operating-system transport, audible synthesis, MIDI 2 applied-synth behavior, third-party JiMS-native adoption, or certification; those remain in the platform and receiver phases.
