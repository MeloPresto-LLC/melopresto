# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Render the human-facing real-time export contracts from canonical sources."""

from __future__ import annotations


SPEC = """<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# MeloPresto Real-Time Export Specification

**Status:** implementation contract, 2026-08-19. The generated collections under `Specs/RealTimeExport/data/` are the detailed authority. This document is their human-readable product contract.

## 1. Terms and scope

Musical Instrument Digital Interface (MIDI) is the family of standards used to send notes and performance controls between instruments. MIDI 1.0 is the widely deployed byte protocol. MIDI 2.0 adds higher-resolution messages carried in Universal MIDI Packets (UMPs), which are groups of one to four 32-bit words. Open Sound Control (OSC) is a typed address-and-arguments data format commonly carried over networks.

A MeloPresto-compatible receiver is a synthesizer or instrument modified to understand MeloPresto data structures natively. A legacy receiver is an unmodified synthesizer that understands only standard MIDI behavior or its own documented OSC addresses. Their canonical category names are `MeloCompatible` and `Legacy`.

The Kernel creates one protocol-neutral `ExportEvent` stream. MIDI and OSC encoders derive their output directly from that stream. One wire format is never reverse-engineered to create another wire format. The Kernel's 2032-voice index is never used as a MIDI note number.

## 2. Output modes

Exactly one mode is active for one destination: `NativeMidi2`, `LegacyMidi2`, `LegacyMidi1Mpe`, `LegacyMidi1Mts`, `LegacyMidi1Basic`, `NativeOsc`, `LegacyOscMapped`, `Vst3TuningExpression`, `Vst3NoteOnTuning`, `ClapTuningExpression`, `MtsEspMaster`, or `Unavailable`.

`NativeMidi2` and `NativeOsc` require confirmed MeloPresto support. The five legacy modes use product-maintained receiver profiles and control maps inside MeloPresto; users do not write, install, or maintain adapter programs. `Unavailable` is selected when no honest output mode is supported.

Capability facts are merged separately. A manual override has highest priority, followed by a current receiver report or successful probe, a matching built-in profile, and finally a conservative assumption. Silence or timeout means unknown, never supported or unsupported. A mode stays fixed while notes are active; a requested change first drains matched note endings and required reset messages.

## 3. Shared data structures

`LatticePoint` is the signed integer pair `(n_per, n_gen)` that identifies a MeloPresto note. `VoiceId` is an opaque Kernel lifecycle identity. `SoundingPitch` is the final Kernel-validated frequency. `DtDefinition` is the exact temperament definition. `DtTuning` is the current numeric tuning. `DtSnapshot` binds definition and tuning to a version, revision, fingerprint, and first event sequence. `ExpressionSnapshot` carries the four existing semantic motion values: arousal, Blue Axis, motion-vibrato intensity, and tremolo intensity.

`DtDefinition` carries an informative name plus the exact ordered prime basis `[2,3,5,7,11]`, period monzo, generator monzo, ordered comma monzos, subgroup basis monzos, canonical integer mapping or matrix, and prime limit. A monzo is an integer vector whose entries are exponents of the ordered primes. The informative name is never the identity by itself.

`DtTuning` carries period width in cents, generator width in cents, reference frequency in hertz, and the two Tone Diamond coordinates. The current tuning does not redefine the temperament. The fingerprint is computed from the canonical exact definition, not from its name or current floating-point tuning.

A receiver makes a new `DtSnapshot` current only after its schema version, revision, definition, tuning, fingerprint, ranges, and integrity all validate. It never publishes a partial update. A stale, malformed, incomplete, wrong-fingerprint, or unknown-version structure is rejected as a whole; a later complete structure heals loss.

## 4. Notes and expression

MIDI 1.0 note number is `N1 = 62 + 12*n_per + 7*n_gen`, including the explicitly selected movable-reference transposition where applicable. Values outside 0 through 127 are omitted with a diagnostic; they are never clamped, wrapped, or replaced.

MIDI 2.0 preserves the five MeloPresto accidental banks. The accidental level is `L = floor((n_gen + 3)/7)`, the nominal note number is `N2 = N1 - L`, and levels 0, -1, +1, -2, +2 use the natural, flat, sharp, double-flat, and double-sharp channels. Values outside the configured bank or MIDI's 0-through-127 note range are omitted with a diagnostic.

Every emitted note start has exactly one matched note end. Required pitch and expression initialization precede its Note On message. A sending instrument whose voices are all in use takes a voice that is already releasing, or otherwise its oldest held voice, and sends that held voice's matched note end before the new note start. An encoder or receiver with no free channel for a new note omits the new note with a diagnostic and never steals a voice implicitly.

The four `ExpressionSnapshot` values are captured once from existing MeloPresto semantics. Encoders never reinterpret raw phone sensors. Legacy mappings declare destination, scope, ranges, curve, smoothing, update rate, unchanged-value threshold, neutral value, and required capability. Every omitted, altered, quantized, or rate-limited value appears in the associated `CompatibilityReport`.

## 5. Native MIDI 2

MIDI Capability Inquiry (MIDI-CI) discovers and enables the MeloPresto Profile. MIDI-CI Property Exchange transfers the variable-sized `DtDefinition` at configuration rate. Property Exchange is not used to stream continuously changing tuning or expression.

System Exclusive 8 (SysEx8) is the MIDI 2 data-message format used for each complete fast MeloPresto structure: `DtTuningUpdate`, `NoteStart`, and `ExpressionSnapshot`. Ordinary MIDI 2 Channel Voice messages still carry Note On, Note Off, velocity, pitch, and standard expression. Assignable Controllers remain available for individually meaningful controls and legacy mappings; separate controller values are not the authoritative multi-field tuning structure.

Each MeloPresto SysEx8 payload begins with the configured 16-bit organization identity, one MeloPresto device byte, family byte `0x4A`, and a structure-kind byte. It then carries a big-endian 16-bit schema version, the fixed structure fields, and a CRC-32/ISO-HDLC checksum. CRC-32/ISO-HDLC is the common 32-bit cyclic-redundancy checksum with polynomial `0x04C11DB7`, reflected input and output, initial value `0xFFFFFFFF`, and final exclusive-or `0xFFFFFFFF`.

Integers and IEEE 754 floating-point bit patterns use big-endian byte order. `DtTuningUpdate` occupies at most seven UMPs, `NoteStart` at most four, and `ExpressionSnapshot` at most three. Stream 0 is used unless additional streams have been discovered. MeloPresto structures do not interleave within one SysEx8 message.

Missing, reordered, aborted, timed-out, duplicate, checksum-failing, stale, wrong-fingerprint, or unknown-version input rejects the whole structure. A gap or reconnect requests complete current state. The receiver never combines fields from different revisions.

MIDI 2 Note On and Note Off use manufacturer-specific Attribute Type `0x01` with a recyclable 16-bit wire voice slot. That slot is not the Kernel's `VoiceId`. `NoteStart` carries its wire slot, event sequence, lattice coordinates, snapshot revision, final Kernel frequency, and note strength.

The `NoteStart` event sequence belongs to the complete export-event stream, which also contains note endings and expression events. Consecutive note attacks therefore need strictly increasing, rather than necessarily consecutive, event sequences. The receiver rejects a repeated or decreasing start sequence. The selected transport must detect and recover missing packet sequences before delivering MIDI messages; skipped start-sequence values alone are not evidence of packet loss.

Development tests may inject the private research identity `0x007D`. A public build may not use that identity. Current MIDI Association policy also prevents custom public SysEx8 under free identity `0x007C`; therefore `NativeMidi2` remains unavailable with `OrganizationIdentityMissing` until the MeloPresto publishing entity configures an owned organization identity.

## 6. Native OSC

Native OSC version 1 occupies `/melo/v1/`. One `/melo/v1/tuning/state` message carries one complete readable `DtSnapshot`; separate field setters and opaque application blobs are prohibited.

The tuning-state type tags are `issssssssifffffss`. The arguments, in order, are: schema version as `int32`; revision as a canonical unsigned-decimal string; informative name; prime basis; period monzo; generator monzo; comma-monzo list; subgroup-basis list; canonical mapping; prime limit as `int32`; period cents, generator cents, reference hertz, Tone Diamond X, and Tone Diamond Y as `float32`; effective sequence as a canonical unsigned-decimal string; and the lowercase hexadecimal SHA-256 fingerprint.

Canonical integer strings contain no whitespace except where the grammar explicitly separates rows; signed integers use ordinary base-10 notation with no leading plus or redundant leading zero. A monzo is a comma-separated list in prime-basis order. A list of monzos uses semicolons between monzos. A mapping vector is enclosed in square brackets with comma-separated integers; a matrix is a semicolon-separated list of such rows. Empty subgroup lists use the empty string.

OSC version 1 uses only OSC 1.0 required argument types: `int32`, `float32`, string, and blob. The tuning message needs only `int32`, `float32`, and string. It prohibits `float64`, `int64`, and a future apply time. State is applied on receipt, and cross-player timing smear is a documented version-1 limitation.

A User Datagram Protocol (UDP) route may carry the state only when the complete encoded message fits the route's configured safe datagram size. Otherwise a confirmed stream transport is required or `NativeOsc` is unavailable. UDP loss, duplication, and reordering are handled by whole-state validation and monotonically increasing revisions. Stream ordering comes from the selected transport, not from OSC itself.

Native notes carry lattice coordinates, strength, wire voice slot, and snapshot revision under versioned addresses. Native expression carries the four semantic values under versioned addresses. OSC diagnostics are MeloPresto-defined because OSC itself defines no error response.

## 7. Legacy output

`LegacyMidi2` uses standard MIDI 2 facilities confirmed for the receiver, including per-note pitch and controls where available. `LegacyMidi1Mpe` uses MIDI Polyphonic Expression (MPE), the MIDI 1 extension that assigns notes to member channels for per-note control. It reserves lifecycle capacity and omits a new note when no member channel is available unless a receiver profile explicitly selects bounded voice stealing. The receiver's facts place the pitch bend: after the Note On when `mpe_pitch_bend_follows_note_on` is true, before it otherwise. Measurements of 23 November 2026 found that Dexed 1.1.0 and OB-Xf 1.1 lose a bend that does not follow its Note On, and that Surge XT 1.3.4 accepts either order; when the fact is not known the bend follows the Note On. A new note takes the member channel released longest ago, a Note Off is sent alone so the dying sound keeps its bend, the MPE configuration message is sent only when `mpe_enable` is `configuration_message`, and the bend-range message only when `mpe_pitch_bend_range_settable` is true.

A synthesizer plug-in that an application hosts is a destination with the fact `vst3_note_events`. Its mode is the first of these that its facts support: `Vst3TuningExpression` (the VST3 Note On `tuning` field is zero and the VST3 tuning note expression carries the whole offset with every Note On), `Vst3NoteOnTuning` (the `tuning` field carries the offset; a held note cannot be given a new pitch), `LegacyMidi1Mpe` (the MPE messages are written to the parameters the plug-in maps to MIDI controllers, so this mode also needs the fact `vst3_midi_mapping`, which the host reports when the plug-in maps a parameter to MIDI pitch bend), then `LegacyMidi1Basic` (key numbers alone). The session crate makes this one selection for every application, and the shared projector in `melo-api` (`melo_realtime_projector_prepare`, `melo_realtime_projector_project`) turns each note into the records the host delivers. A matching profile's measured fact outranks a plug-in's own listing of the tuning note expression.

A hosted CLAP (CLever Audio Plug-in) plug-in is a destination with the fact `clap_note_events` or `clap_midi_events`, which the plug-in's note port reports. Its mode is the first of these that its facts support: `ClapTuningExpression` (a CLAP Note On, then a CLAP tuning note expression addressed by note id that carries the whole offset; only a profile says a plug-in follows it), `LegacyMidi1Mpe` (the MPE messages are sent as CLAP MIDI events, formed by the one MIDI 1.0 serializer `melo_realtime_projector_midi1`), then `LegacyMidi1Basic`. The selection also states how the host hands the records over: as the format's own note events, or as MIDI bytes on the note port, which is the case for MPE and for a CLAP note port that takes nothing else. A MIDI port is selected for by the same crate (`select_midi_port`): its facts come from the receiver profile that matches the port's name, and the transport it takes is its own report. A port whose profile confirms MPE is sent `LegacyMidi1Mpe` ("MIDI+MPE Support"); a port with no profile is sent `LegacyMidi1Basic` ("MIDI 1 Only Support"), because nothing is assumed about the synthesizer behind it; the MIDI 2 modes keep their own encoders. Over a cable an app learns a port's name, not the synthesizer behind it, so the user may state the receiver (`select_midi_port_for_receiver`, with a `ReceiverStatement`): "Key numbers alone", "MPE synthesizer", or a receiver profile that describes a receiver behind a MIDI port, one that is no hosted plug-in's profile and confirms MIDI 1.0. The session crate lists these choices and their words (`midi_port_receiver_choices`), so that no app builds the list; the list begins with "The destination's name decides", which states nothing (`ReceiverStatement::Nothing`), so that a user who stated a receiver can let the port's name decide again. What the user states outranks a profile matched by the port's name, because the user is saying what is plugged in now. A stated profile gives the port the facts and mode it gives a port of its own name; a hosted plug-in's profile stated for a port is refused. "Key numbers alone" is sent `LegacyMidi1Basic`. "MPE synthesizer" is sent `LegacyMidi1Mpe` with no measured profile: the sender switches MPE on with the MPE Configuration Message, states the specification's member-channel bend range of 48 twelve-equal steps with Registered Parameter Number 0 on each member channel, and sends each note's pitch bend before its Note On. The facts a user states carry the provenance `ManualOverride`, apart from a measured profile's facts and from what a receiver reports about itself, and the selection's reason begins with what the user stated. The bytes for a port are the shared projector's records passed through the one MIDI 1.0 serializer, so a port and a hosted plug-in on the same route are sent the same messages. MeloPresto Jammer on Android sends them to an Android MIDI port from its engine's note events.

The VST3 build and the CLAP build of one plug-in have separate profiles: measurements of 23 November 2026 found that Surge XT 1.3.4 follows the tuning note expression only in its CLAP build.

A hosted AAP (Audio Plugins For Android) plug-in is an Android service in a process of its own, which a host app binds across processes; it is usually its own installed app, and MeloPresto Synth's ships inside MeloPresto Jammer's package. It is a destination with the fact `aap_midi_ump`: the plug-in has a `midi2` port that takes UMP (Universal MIDI Packets, the MIDI 2 message format), which the plug-in itself reports. Its mode is the first of these that its facts support: `NativeMidi2` (MeloPresto Support), only when a measured profile of category `melo_compatible` confirms `midi2` and `melo_native_midi2`; `LegacyMidi1Mpe`, only when a profile confirms MPE; then `LegacyMidi1Basic`. A `midi2` port is not proof that a plug-in follows MPE or any MIDI 2 per-note pitch message; only a measured profile says that. The selection tells the host to send Universal MIDI Packets: the session crate's `UmpOutput` passes the shared projector's records through the one MIDI 1.0 serializer and writes each message as UMP message type 2, one 32-bit word made by the MIDI codec's `midi1_channel_voice_ump`, in the records' order and with each record's mark that it follows its Note On. An AAP plug-in is known by its Android package and the plug-in identifier the AAP host library lists, joined by `/`, and by the package's version name and version code written `name (code)` (`aap_plugin_endpoint`). Measurements of 23 November 2026 on the 0.9.2 releases of four AAP ports, hosted through the AAP host library 0.12.2, found that Surge XT follows MPE once it has received the configuration message, with a bend range of 4,800 cents and the bend before or after the Note On; that Dexed follows one pitch bend per channel with a range of 2,400 cents and no configuration, and loses a bend that does not follow its Note On; that Odin 2 and OB-Xf have one pitch bend for all their notes and are sent key numbers alone; and that none of the four follows a MIDI 2 per-note pitch message. These differ from the desktop builds of the same synthesizers, so each AAP build has its own profile.

MeloPresto Support is sent to an AAP plug-in by the Kernel's own port, `melo_api::NativeMidi2Port`, on the plug-in's `midi2` port (`select_hosted_plugin_route` names it as its own route, because the shared projector has none for it; every other hosted selection is the projector's). The port's receiver is prepared from the whole stated tuning state, which the specification carries by MIDI-CI (MIDI Capability Inquiry) Property Exchange, a two-way exchange; an AAP plug-in's port is one-way. The sender therefore sends the stated state once, ahead of the notes, as one SysEx8 message on its own stream, stream 1: the text `MeloPresto state 1` and a line break, then the state as JSON (`melo_support_state_words`; a receiver reads it with `read_melo_support_state`). Stream 0 carries the native structures of section 5. The sender states the state the sending synthesizer was prepared from, or, for one never prepared, the Kernel's syntonic definition at its prime limit with its tuning (`melo_support_unprepared_state`), and sends the state again whenever the sending synthesizer is prepared from another. A receiver prepares its synthesizer from that state, with no note sounding, as the sender's was prepared. Each note start carries the note's lattice position and its pitch without the Blue Axis bend: the bend is a transitory effect, sent apart as the Blue Axis value of `ExpressionSnapshot` with arousal, motion vibrato and tremolo, which the sender sends whenever the values it sounds change, so a held note is bent by the receiver as it is held. A key change, or a change to another prepared tuning, is sent as a `DtTuningUpdate` as it happens, and a held note follows it. MeloPresto Jammer and the MeloPresto Synth AAP plug-in its package carries use the private research identity `0x007D`, as development builds. Measurements of 25 November 2026 on an Android emulator, hosted through the AAP host library 0.12.2, found that MeloPresto Synth's AAP plug-in, in MeloPresto Jammer's package, sounds each note sent this way within 0.4 cents of the pitch the in-app synthesizer sounds for it, at lattice positions in three octaves; that a held Blue Note bends by the 107.8 cents the in-app synthesizer bends it at the top of the Blue Axis; and that a held note follows a key change of one generator, 696.6 cents. MeloPresto Jammer, choosing MeloPresto Synth by that profile on the same emulator, sends it each note's lattice position, and a held Blue Note followed the Blue Axis by 107.8 cents and a held note a change of the Reference Pitch by one generator, each within 0.05 cents. In the plug-in's own test, one performance sent this way, with a chord, the Blue Axis, a key change, motion vibrato and tremolo, sounds within 3.2 x 10^-5 of full scale of the in-app synthesizer driven as MeloPresto Jammer drives it; the difference is the strength's rounding to the 16-bit velocity of the MIDI 2.0 Note On, and with the in-app synthesizer at that rounded strength the samples are the same.

A profile describes a hosted plug-in when the route in its endpoint match is the route word of a hosted format: `vst3`, `clap` or `aap`. Such a profile applies only to a plug-in hosted in that format. It never applies to a plug-in of another format, and never to a MIDI port, whatever name the port states. The rule is stated once for every hosted format (`HostedPluginFormat::of_route`), so it covers a format added later.

A hosted VST3 or CLAP plug-in can also be sent its pitches through MTS-ESP, ODDSound's shared tuning table: one program, the master, sets the pitch of each MIDI 1.0 key number, with a table per MIDI channel if it chooses, and synthesizers that are clients read it. The mode is `MtsEspMaster`. It is selected after the tuning modes and `LegacyMidi1Mpe` and before `LegacyMidi1Basic`, and only when three facts are confirmed: `mts_esp_client` and `mts_esp_per_channel`, which only a measured profile states, and `mts_esp_master_available`, which the host reports when ODDSound's library is installed and no other master is registered. The host registers as master before the first note, sets every table to 12-edo (the tuning that divides the octave into 12 equal steps), and deregisters when it stops; it never displaces a master that is already registered. Each note goes on the MIDI channel of its accidental class, which the Kernel gives from the note's generators from Re: channel index 0 for natural notes, 1 for single flats, 2 for single sharps, 3 for double flats and 4 for double sharps, the order of the accidental channel bank of `NativeMidi2`. The rule is the key-table projector's in `melo-midi` (`KeyTableProjector`), which the shared projector in `melo-api` combines as it does the MPE projector. Before a Note On the shared projector emits a record that sets that key's offset in that channel's table, unless the table already holds it; the record is not a MIDI message, and the host writes it to the master's table at its own frame. A note start that states no generators from Re is not sent on this mode. A second note that needs a key already sounding at another offset in the same channel's table is left out and counted. A held note is moved by a table write when `mts_esp_held_note_follows` is true, unless another note, with other generators from Re, sounds on its key of its channel. Two notes with the same generators from Re there are one note sounded twice and move together: the first one's change writes the table and the other's finds it written. Measurements of 23 November 2026 on VST3 builds found that Six Sines 1.2.0 and Dexed 1.1.0 read a table per channel, that Surge XT 1.3.4 does not read a table per channel, and that OB-Xf 1.1 reads one but sounds one key once. Each of the four is reached by an earlier mode, so no shipped profile selects `MtsEspMaster`.

`LegacyMidi1Mts` uses the MIDI Tuning Standard (MTS) only where capability and setup are confirmed. `LegacyMidi1Basic` exposes two honest policies: `PolyphonicQuantized` preserves chords but quantizes pitch to semitones, while `MonophonicResidualBend` preserves a monophonic residual pitch through channel pitch bend but cannot honestly preserve independent polyphonic pitch.

`LegacyOscMapped` sends directly to documented receiver addresses. For SuperCollider it uses direct `/s_new`, `/n_set`, and `/n_free` messages. There is no MeloPresto-to-SuperCollider adapter process.

## 8. Scheduling and recovery

Three bounded lanes isolate life cycle, continuous data, and configuration. The lifecycle lane reserves capacity for matched Note Off, panic, all-sound-off, and required recovery. The continuous lane uses fixed latest-value slots, unchanged-value suppression, explicit pacing, and visible coalesced or dropped counters. The configuration lane runs discovery, setup, acknowledgements, retry, and refresh outside the real-time note path.

The hot path performs no heap allocation, lock wait, device discovery, file access, or network wait. Disconnect and reconnect preserve matched release safety, reset receiver state in bounded work, rediscover capabilities, and request complete current tuning before native output resumes.

## 9. Diagnostics

The closed `ExportDiagnosticCode` set is generated in `Specs/RealTimeExport/data/implementation-contract.json`. It covers invalid ranges, unavailable modes, unknown capabilities, queue and voice limits, lifecycle mismatch, transport loss, incomplete or stale state, version, fingerprint, integrity, and missing public organization identity. Protocol encoders may carry these codes but may not give them different meanings.

## 10. Verification

Pure encoders and reference decoders are tested with positive, boundary, malformed, loss, duplicate, reorder, reconnect, pacing, and lifecycle vectors. Native private-payload meaning is reference self-consistency; standard packet envelopes and OSC types are checked by independent FOSS implementations.

Known-good local receiver coverage includes the MeloPresto-modified MuseScore checkout at `~/Developer/MeloPresto/GitHub/melopresto-score`, FluidSynth, Surge XT, JS80P, SuperCollider, libossia or ossia score, MTS-ESP, UAPMD, midicci, and the independent C99 midi2 library. Standard MuseScore from `/Applications` is not a test target and must not be substituted for the MeloPresto-modified build.

Each compatibility claim records whether it was proven by pure unit tests, an independent decoder, an audible local synthesizer, or a hardware or remote black-box result. ReSYP and Play-a-Synth may provide optional MIDI 1 audible evidence only; they do not prove MIDI 2, MIDI-CI, OSC, packet order, receiver bytes, or certification.
"""


def render_contract(rows: list[dict]) -> str:
    lines = [
        "<!--",
        "SPDX-FileCopyrightText: 2026 Jim Plamondon",
        "SPDX-License-Identifier: Apache-2.0",
        "-->",
        "",
        "# MeloPresto Real-Time Export — Data-Structure Contract",
        "",
        "**Status:** implementation contract, 2026-08-19. This file is generated from `tools/realtime_export/implementation_contract.py`; edit the generator, not this output.",
        "",
        "The contract uses data structures rather than transport-specific classes. Structure owners define meaning and validation. Pure MIDI and Open Sound Control (OSC) codecs serialize validated values but do not own devices, sockets, discovery, or pitch arithmetic.",
        "",
    ]
    for row in sorted(rows, key=lambda item: item["id"]):
        lines.extend([f"## {row['name']}", "", f"**Kind:** {row['kind']}. **Owner:** {row['owner']}. **Canonical id:** `{row['id']}`.", "", row["statement"], ""])
        if row["values"]:
            lines.extend(["| Allowed value |", "|---|"])
            lines.extend(f"| `{value}` |" for value in row["values"])
            lines.append("")
        if row["fields"]:
            lines.extend(["| Field | Type | Required | Units | Meaning |", "|---|---|---|---|---|"])
            for field in row["fields"]:
                required = "yes" if field["required"] else "no"
                lines.append(f"| `{field['name']}` | `{field['type']}` | {required} | {field['units']} | {field['meaning']} |")
            lines.append("")
    lines.extend(["## Cross-structure rules", "", "Every `ExportEvent` originates from Kernel facts. Every output mode references one `CompatibilityReport`. Every legacy mapping used for output is the same `LegacyControlMap` used to produce that report. A new `DtSnapshot` becomes active only after complete validation. Lifecycle messages cannot be starved by continuous or configuration traffic. Mode and destination remain stable while notes are active.", ""])
    return "\n".join(lines)
