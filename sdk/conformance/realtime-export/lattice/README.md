<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
# Per-note lattice metadata in external synth transports

The native MIDI (Musical Instrument Digital Interface) 2 port adapter sends each note's exact signed `nPer` and `nGen` coordinates in an additional SysEx7 (System Exclusive, 7-bit data) message when the source note event contains a lattice identity. Sound messages retain their order and values. The coordinate pair is immutable during a note's life, so it is sent once at note start; held tuning and global expression continue through their existing controls. Missing source identity produces no invented coordinates.

The external VST3 (Virtual Studio Technology 3) and CLAP (CLever Audio Plug-in) replay hosts in this directory forward the same payload to unchanged plug-ins. They are offline conformance tools, not the Jammer's plug-in hosting implementation. The VST3 and CLAP MIDI 1 replay inputs combine captured sound messages with source note identities in a sidecar. `attach_lattice.py` verifies every start's capture time, channel and key and uses the shared Rust encoder to attach that identity. It never recovers a lattice position from a rounded key number. The native MIDI 2 CLAP input comes directly from the production Jammer adapter through `midi2_port_capture`.

## Wire contract, version 1

**Private research only:** manufacturer byte `0x7D` is the MIDI Association's non-commercial research identifier. The full `MeloPrestoL` prefix distinguishes this prototype's payload from other local experiments; it is not a registered global namespace. A public release must replace this identity with an assigned manufacturer identifier. See the [MIDI Association's SysEx identifier policy](https://midi.org/new-midi-association-sysex-id-policies-as-of-oct-15-2025).

The complete message is 49 bytes. All bytes between F0 and F7 are below 128. Integer chunks are least-significant first, seven bits per byte; unused high bits must be zero. Signed coordinates use the exact 32-bit two's-complement bit pattern, without scaling or clipping.

| Byte offset | Contents |
| --- | --- |
| 0 | F0 |
| 1 | 7D, private research identifier |
| 2–12 | ASCII `MeloPrestoL` |
| 13 | Version 1 |
| 14, 15, 16 | Group, channel, key (zero-based; ranges 0–15, 0–15, 0–127) |
| 17–26 | Nonzero source voice token, unsigned 64 bits |
| 27–36 | Source note-start event sequence, unsigned 64 bits |
| 37–41 | `nPer`, signed 32 bits |
| 42–46 | `nGen`, signed 32 bits |
| 47 | Checksum: sum of bytes 1 through 47 modulo 128 equals zero |
| 48 | F7 |

The metadata applies to the immediately preceding note-on at the stated wire address, before another note-on. Ordinary pitch and control messages may intervene. The next note-off for that instance ends the association. Voice token and sequence distinguish subsequent reuse; for simultaneous instances sharing an address, a receiving host must retain note-on ordering and its own instance identifiers. VST3 uses the associated event's note ID; the source voice token is not a globally allocated VST3 note ID. The native MIDI 2 adapter already allocates different channel/key addresses for simultaneous same-key notes.

The Rust encoder and strict decoder are in `melo-midi::LatticeMetadata`. This is a transport contract, not a Kernel musical rule. The pair is one message so partial or corrupt data can be refused atomically. The existing MIDI 1 app output, MeloPresto Support route, Score custom note expressions, and receiving synthesizers are unchanged.

## Standard containers

- Native MIDI 2 uses eight type-3 SysEx7 UMP (Universal MIDI Packet) packets for the 47 interior bytes, alongside the unchanged type-4 channel-voice packets. This is native UMP data transport, not conversion of sound events to MIDI 1. See Microsoft's [UMP format primer](https://microsoft.github.io/MIDI/kb/ump-data-format-primer/).
- VST3 uses [`DataEvent::kMidiSysEx`](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/structSteinberg_1_1Vst_1_1DataEvent.html), with the complete message at the associated note-on's sample offset. The host retains payload storage until `process` returns. Unknown custom note-expression identifiers are not sent to third-party plug-ins because those identifiers belong to each receiver's declared expression set.
- CLAP MIDI 1 replay uses `CLAP_EVENT_MIDI_SYSEX`; native MIDI 2 replay preserves every UMP word in `CLAP_EVENT_MIDI2`. The input port must advertise the corresponding dialect. Payload storage remains valid through `process`. See the [CLAP event definitions](https://github.com/free-audio/clap/blob/main/include/clap/events.h).

The payload is optional metadata, not an assignable sound controller. Unmodified synths need not interpret it. The receipt files establish that the plug-in retrieved the complete event through its input callback; they do not establish storage, interpretation, or musical use inside the synth.

## Reproduction

Run Python with the MeloPresto workspace `.venv`. From `Libraries/melo`, build the codec command and production capture example with `cargo build --offline -p melo-midi --example lattice_metadata -p melopresto-jammer-engine --example midi2_port_capture`. The codec command takes `group channel key voice sequence nPer nGen` and prints the full SysEx7 payload. The production example reads timed source note/state records on standard input, including optional `lattice: [nPer,nGen]` on note starts, and emits native UMP words. Its input frequencies must already be resolved by the Kernel.

Configure this directory with CMake, supplying `MELO_VST3_SDK` and `MELO_CLAP_SDK` paths to the pinned SDKs (software development kits), then build. On a Mac using Command Line Tools, the pinned Steinberg build also needs environment `XCODE_VERSION=15.0` and CMake argument `-DXCODE_VERSION=15.0`. The produced executables are `vst3_lattice_replay` and `clap_lattice_replay`.

For MIDI 1 replay, run `attach_lattice.py capture.txt identities.json path/to/lattice_metadata output.txt`. The sidecar is an array in source note-start order; every row requires `time`, `channel`, `key`, `voice`, `sequence`, `nPer` and `nGen`. Its coordinates and voice/sequence must come from the source events. This offline join is not a live phone transport.

Run the VST3 host with `plugin.vst3 output.txt audio.f32`; optional `--set-param ID=NORMALIZED` selects a normal exposed patch control. The host preserves the previously proven sound-event scheduling, including serialization of coincident controller events. Metadata stays co-timed with its note and adds no timing shift. Run the CLAP host with `plugin.clap output-directory 0 bytes output.txt`, or `plugin.clap output-directory 0 ump production.ump` for native MIDI 2. Optional `ID=VALUE` arguments set ordinary patch parameters.

Each host records only events returned by input-list callbacks actually invoked by the plug-in. `verify_receipts.py receipts.txt expected.json` independently checks the checksum, signed coordinates, source token, sequence, address and same-frame note association. Expected rows require `group`, `channel`, `key`, `voice`, `sequence`, `nPer` and `nGen`. For the four-note VST3 fixture, source tokens deliberately equal host note IDs. The verifier is fixture-specific, including that equality and one source stream per receipt file. Run its fault-injection suite with `python -m unittest discover -s sdk/conformance/realtime-export/lattice -p 'test_*.py'` from the repository root. Missing, truncated, corrupt, wrongly associated or wrong-coordinate metadata must fail.

For sensory regression, render the same patch and sound stream with and without metadata. Compare exact audio where the synth is deterministic; otherwise repeat the metadata-free control and check expected pitches, split held notes, timing, finite unclipped samples and the release tail. Hash receiving plug-in binaries before and after. Do not change receiving synth code to make this test pass.
