# Phase 1 MIDI 2 native-carrier spike

## Result

System Exclusive 8, abbreviated SysEx8, is the native MIDI 2 carrier for complete JiMS real-time data structures. MIDI Capability Inquiry, abbreviated MIDI-CI, discovers and enables the JiMS contract. MIDI-CI Property Exchange transfers the comparatively slow `DtDefinition` data structure. Ordinary MIDI 2 Channel Voice messages still carry Note On, Note Off, velocity, pitch, and standard expression where they fit. JiMS-defined SysEx8 messages carry complete `DtTuning`, note-start identity, and semantic motion/expression data structures that cannot be represented safely as independent standard messages.

This split preserves the owner's five-channel note design: channel 1 carries naturals, channel 2 flats, channel 3 sharps, channel 4 double flats, and channel 5 double sharps. A receiver never reconstructs the JiMS lattice identity merely from channel and note number; a complete JiMS note-start data structure explicitly supplies the lattice coordinates and final Kernel-computed frequency.

## Candidate comparison

| Candidate | Current standard fit | Completeness and recovery | Decision |
|---|---|---|---|
| MIDI-CI Property Exchange | Designed for discovered properties and configuration; JSON (JavaScript Object Notation) is the default payload and flow control can request retransmission | Acknowledged, chunked, and suitable for the variable-size `DtDefinition`; the normal reply timeout is three seconds | Chosen for slow definition, identity, capability, and configuration data only |
| SysEx8 | Carries small private 8-bit data on Universal MIDI Packet, abbreviated UMP, routes; each UMP carries one mandatory stream identifier plus as many as 13 data bytes | Complete/start/continue/end status, explicit byte counts, one stream without negotiation, whole-structure revision and integrity check, timeout discard, and full refresh | Chosen for complete fast native JiMS data structures |
| Mixed Data Set, abbreviated MDS | Explicitly aimed primarily at large data sets; the standard directs small UMP-only data toward SysEx8 | Chunk headers and identifiers are available but add unnecessary overhead | Rejected for the small and frequent JiMS structures |
| Flex Data | Standard status banks are assigned to setup/performance and text families; the remaining banks are reserved rather than private | No legal JiMS-private status allocation exists | Rejected |
| Assignable Controllers | Each message carries one application-defined 32-bit value and translates to a MIDI 1 Non-Registered Parameter Number | Safe for individually meaningful legacy or mapped controls, but no transaction binds several fields to one revision; delayed old fields can contaminate a newer staged update after packet loss or reordering | Rejected as the authoritative native `DtTuning` carrier; retained for receiver-profile legacy/control mappings |

Property Exchange is not used for swept tuning or expression. Its current rules prefer ordinary MIDI messages when a setting has an ordinary MIDI representation, and its seconds-scale acknowledgement behavior is inappropriate for a real-time stream.

## Frozen SysEx8 envelope

Every JiMS-defined SysEx8 message begins with the standard 16-bit System Exclusive identity, one JiMS-defined device byte, JiMS family byte `0x4A`, and one structure-kind byte. Multi-byte integers and Institute of Electrical and Electronics Engineers 754 floating-point bit patterns use most-significant byte first. Each private payload starts with a 16-bit schema version and ends with CRC-32/ISO-HDLC, a 32-bit error-detecting checksum with polynomial `0x04C11DB7`, reflected input and output, initial value `0xFFFFFFFF`, and final exclusive-or `0xFFFFFFFF`.

The sender uses SysEx8 stream 0 unless UMP Function Block discovery confirms more streams and a later schema explicitly assigns them. It never interleaves JiMS packets inside one JiMS SysEx8 message. A receiver stages bytes until a legal complete message or start/continue/end sequence finishes, then validates byte count, schema, checksum, ranges, revision, and referenced temperament fingerprint before publishing any state. An unexpected status, missing packet, timeout, abort, checksum failure, stale revision, or unknown schema discards the whole candidate structure. A duplicate complete structure with the current revision is harmless. Reconnect clears partial input and requests the complete definition and latest state.

The five initial identity bytes leave eight private bytes in the first UMP and 13 in each continuation UMP. Version 1 uses these bounded structures:

| Structure | Private fields | Maximum SysEx8 UMP count |
|---|---|---|
| `DtTuningUpdate` | schema version `u16`; revision `u64`; full 32-byte temperament SHA-256 (Secure Hash Algorithm 256-bit digest); effective event sequence `u64`; period width `f64`; generator width `f64`; reference frequency `f64`; Tone Diamond x and y as `f32`; checksum `u32` | 7 |
| `NoteStart` | schema version `u16`; event sequence `u64`; recyclable wire voice slot `u16`; `nPer` and `nGen` as signed `i32`; snapshot revision `u64`; final frequency `f64`; strength `f32`; checksum `u32` | 4 |
| `ExpressionSnapshot` | schema version `u16`; event sequence `u64`; wire voice slot `u16`, with `0xFFFF` meaning global; arousal, Blue Axis, motion-vibrato intensity, and tremolo intensity as `f32`; checksum `u32` | 3 |

The wire voice slot is a bounded correlation number and is not the Kernel's opaque `VoiceId`. A slot is not reused until its matching Note Off has been sent and the configured release spacing has elapsed. MIDI 2 Note On and Note Off both carry the same 16-bit slot in Attribute Type `0x01`, meaning manufacturer-specific data. The receiver accepts a Note On in native mode only after a complete valid `NoteStart` for that slot. The standard Note On/Off and per-note pitch messages provide ordinary MIDI behavior; the JiMS structure supplies exact lattice identity, final frequency, and snapshot reference without asking the receiver to duplicate Kernel pitch arithmetic.

## Delivery and ordering rules

MIDI packet delivery is not treated as guaranteed. A successful local write means only that the sender handed bytes to its local transport. The receiver applies no partial SysEx8 message and no tuning update whose revision is older than the current revision. A missing tuning update is healed by a later complete latest-value update; a detected gap also schedules a refresh outside the note path. A missing note-start causes the associated native Note On to be rejected rather than sounded with guessed identity. Note Off, panic, and recovery retain reserved life-cycle capacity and are never displaced by tuning or expression traffic.

## System Exclusive identity constraint

The MIDI Association's policy effective October 15, 2025 says the free `0x7D` identity is for private non-commercial research and cannot appear in a publicly released product. The free public non-commercial `0x7C` identity may support discovery and standardized resources, but it may not identify a manufacturer-defined Profile, SysEx8 message, MDS message, or other custom data. JiMS therefore has no legal hard-coded public fallback identity.

Tests and private prototypes may inject `0x007D` explicitly. Production configuration must inject an identity owned by the JiMS publishing entity. Without one, `NativeMidi2` reports `OrganizationIdentityMissing` and remains unavailable; legacy MIDI 2, MIDI 1, and Open Sound Control remain unaffected. Applying for or purchasing an identity is an external organizational action and is not silently performed by this code execution.

## Independent implementation evidence

The official `M2-104-UM` Universal MIDI Packet and MIDI 2.0 Protocol version 1.1.2 document is preserved at `~/Developer/JiMS/Junk/realtime-export-tools/M2-104-UM_v1-1-2.pdf`, SHA-256 `fc9b043e00600e031028f755c7075541e1e32057c3cbe9197a2a0755f1d69b05`. The current Property Exchange rules are `M2-103-UM` version 1.2, published November 20, 2024. The identity policy is the MIDI Association's “New MIDI Association SysEx Id Policies as of Oct 15, 2025.”

The separately maintained `midicci` library at commit `3c3af1e8f990bca400474ca0ad97c0800d967e78` built successfully as static `umppi` and `midicci` libraries. Its factory encoded the 14-byte probe `007d004a01000211223344556677` into two SysEx8 UMPs, and its retriever decoded exactly the original 14 bytes. The command-line receipt is `~/Developer/JiMS/Junk/realtime-export-tools/midicci_sysex8_probe` with source beside it.

The independently maintained C99 `midi2` library at commit `841f711234b29a4b9140a36b618061110440534d` passed all 406 tests across its eight test executables. Its no-allocation SysEx8 reassembler independently decoded the same two UMPs to exactly `007d004a01000211223344556677`. The command-line receipt is `~/Developer/JiMS/Junk/realtime-export-tools/midi2_c_sysex8_probe` with source beside it.

MIDI 2.0 Workbench at commit `35132a8d8a3d05a20a207ed56cc61c6adeeaec48` did not pass this probe: its multi-packet SysEx8 path returned only `7700`. AM_MIDI2.0Lib at commit `ce304eb2eaf5379a929d23fa64cd76956293c5f1` returned the 14 payload bytes plus one reserved pad byte, `007d004a0100021122334455667700`. These are retained as negative implementation evidence, not counted as known-good decoders for the chosen multi-packet envelope.

## Sources

- MIDI Association and Association of Musical Electronics Industry, `M2-104-UM` Universal MIDI Packet Format and MIDI 2.0 Protocol version 1.1.2: <https://amei-music.github.io/midi2.0-docs/amei-pdf/M2-104-UM_v1-1-2_UMP_and_MIDI_2-0_Protocol_Specification.pdf>
- MIDI Association and Association of Musical Electronics Industry, `M2-103-UM` Common Rules for MIDI-CI Property Exchange version 1.2: <https://amei-music.github.io/midi2.0-docs/amei-pdf/M2-103-UM_v1-2_Common%20Rules_for_MIDI-CI_Property_Exchange.pdf>
- MIDI Association, “New MIDI Association SysEx Id Policies as of Oct 15, 2025”: <https://midi.org/new-midi-association-sysex-id-policies-as-of-oct-15-2025>
- `midicci` source: <https://github.com/atsushieno/midicci>
- `midi2` source: <https://github.com/sauloverissimo/midi2>
- MIDI 2.0 Workbench source: <https://github.com/midi2-dev/MIDI2.0Workbench>
- AM_MIDI2.0Lib source: <https://github.com/midi2-dev/AM_MIDI2.0Lib>
