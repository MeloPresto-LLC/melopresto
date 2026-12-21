<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!--
  GENERATED FILE - do not hand-edit.
  Regenerate: python3 tools/generate_compatible_controllers.py
  Verify in CI: python3 tools/generate_compatible_controllers.py --check
  Generator: tools/generate_compatible_controllers.py
  Sources: sdk/realtime-export/controller-profiles/*.json,
           sdk/realtime-export/controller-profiles/schema.json,
           sdk/realtime-export/controller-profiles/standards.json
-->
# Controllers whose real-time output MeloPresto has documented

MeloPresto thanks every controller project named below. This is the other
side of the coin from [`SYNTH_COMPATIBILITY.md`](SYNTH_COMPATIBILITY.md): instead
of what a synthesizer accepts, each row here reports what one controller
(a hardware or software instrument a performer plays) sends, taken directly
from this repository's controller output profiles
(`sdk/realtime-export/controller-profiles/`); it is generated, never
hand-edited, so the list can never drift from what those records state.

A row's absence is not a claim that a controller fails or lacks a feature;
it means no record of it exists yet here. A cell reading "Not documented in
the sources checked" means exactly that: the sources this project checked,
including the maker's own documentation, did not describe the feature,
not that the controller necessarily lacks it.

| Controller | Platform / Output route | Output formats & pitch carriers | Status & date | Lattice / 2D identity | Caveats | Record & Sources |
|---|---|---|---|---|---|---|
| C-Thru Music AXiS-49 | Hardware isomorphic keyboard (harmonic table layout) - DIN MIDI OUT — default route: 5-pin DIN MIDI OUT | MIDI 1.0 | Spec-documented — checked 2026-12-19 | Raw pad/key indices | The official PDF user guide documents only MIDI 1.0, channel 1, note-per-key output; it does not describe Selfless mode, MPE, MIDI 2.0, OSC, or any 2D coordinate message. Selfless mode is documented on a separate page of C-Thru Music's own website. | [c-thru-axis-49.json](sdk/realtime-export/controller-profiles/c-thru-axis-49.json); [https://www.c-thru-music.com/docs/pdf/AXiS-49_User_Guide.pdf](https://www.c-thru-music.com/docs/pdf/AXiS-49_User_Guide.pdf); [https://www.c-thru-music.com/cgi/?page=layout_49map](https://www.c-thru-music.com/cgi/?page=layout_49map); [https://www.c-thru-music.com/cgi/?page=spec_49-selfless](https://www.c-thru-music.com/cgi/?page=spec_49-selfless); [https://www.dynamictonality.com/about.htm](https://www.dynamictonality.com/about.htm) |
| C-Thru Music AXiS-64 | Hardware isomorphic keyboard (harmonic table layout) - DIN MIDI OUT — default route: 5-pin DIN MIDI OUT | MIDI 1.0 | Spec-documented — checked 2026-12-19 | No lattice/2D identity encoding documented | The official user manual documents only MIDI 1.0 output (channel, key, pitch wheel, aftertouch); it does not describe MPE, MIDI 2.0, OSC, or any 2D coordinate message. | [c-thru-axis-64.json](sdk/realtime-export/controller-profiles/c-thru-axis-64.json); [https://www.c-thru-music.com/docs/pdf/AXiS-64_User_Manual.pdf](https://www.c-thru-music.com/docs/pdf/AXiS-64_User_Manual.pdf) |
| Expressive E Osmose | Hardware keyboard - USB MIDI (2 ports) and 5-pin DIN MIDI OUT — default route: USB MIDI, Port 1 | MPE | Spec-documented — checked 2026-12-19 | No lattice/2D identity encoding documented | Sound Engine mode (internal synthesis) and External MIDI mode run in parallel at all times; switching between them with the Mode button changes which one the player controls directly, not whether either is transmitting. The manual makes no mention of MIDI 2.0; Expressive E's support site states MIDI 2.0 is not currently supported, pending more MIDI 2.0 hardware in the market. | [expressive-e-osmose.json](sdk/realtime-export/controller-profiles/expressive-e-osmose.json); [https://files.kraftmusic.com/media/ownersmanual/Expressive_E_Osmose_User_Manual.pdf](https://files.kraftmusic.com/media/ownersmanual/Expressive_E_Osmose_User_Manual.pdf); [https://expressivee.happyfox.com/kb/article/162-will-osmose-support-midi-20/](https://expressivee.happyfox.com/kb/article/162-will-osmose-support-midi-20/) |
| Intuitive Instruments Exquis | Hardware isomorphic pad grid - USB MIDI — default route: USB MIDI | SysEx; MPE | Spec-documented — checked 2026-12-19 | Raw pad/key indices | No MIDI 2.0 output is documented. | [exquis.json](sdk/realtime-export/controller-profiles/exquis.json); [https://dualo.com/en/exquis](https://dualo.com/en/exquis); [https://dualo.com/download/16645](https://dualo.com/download/16645); [https://dualo.com/en/help-faq/](https://dualo.com/en/help-faq/) |
| GeoShred | iOS app - MIDI output (MPE) — default route: MIDI 1.0 port | MPE | Spec-documented — checked 2026-12-19 | Per-string note identity | No MIDI 2.0 or OSC output is documented. | [geoshred.json](sdk/realtime-export/controller-profiles/geoshred.json); [https://www.moforte.com/geoShredAssets7000/help/banksAndPresets/presets/midi-out-mpe-mode-4-pkb.html](https://www.moforte.com/geoShredAssets7000/help/banksAndPresets/presets/midi-out-mpe-mode-4-pkb.html) |
| Haken Audio Continuum | Hardware continuous-surface controller - MIDI output — default route: MIDI 1.0 port | MIDI 1.0; MPE | Spec-documented — checked 2026-12-19 | No lattice/2D identity encoding documented | Haken Audio is credited here as a pioneering expressive-controller design whose multi-dimensional per-note MIDI work preceded and informed MPE. | [haken-continuum.json](sdk/realtime-export/controller-profiles/haken-continuum.json); [https://www.hakenaudio.com/mpe](https://www.hakenaudio.com/mpe) |
| Hexiano / StarChord | Android app - internal sample playback (SoundPool); no MIDI output in the current codebase — default route: no output to another device or app | Not documented in the sources checked | Spec-documented — checked 2026-12-19 | No lattice/2D identity encoding documented | StarChord's own ROADMAP.md lists 'a full midi keyboard and synthesizer' as a longer-term goal, not current functionality, and explicitly places acting as a host for an external MIDI keyboard outside its roadmap. A third-party fork (not the Hexiano or StarChord maintainers' own work) claims to add MIDI keyboard output; that claim was not verified here and is not part of this record. | [hexiano-starchord.json](sdk/realtime-export/controller-profiles/hexiano-starchord.json); [https://github.com/lrq3000/hexiano](https://github.com/lrq3000/hexiano); [https://github.com/lrq3000/starchord](https://github.com/lrq3000/starchord); [https://github.com/trapicki/hexiano](https://github.com/trapicki/hexiano) |
| H-Pi Instruments Tonal Plexus | Hardware keyboard (multiple key-count models) - MIDI output — default route: MIDI 1.0 port | MIDI 1.0 | Spec-documented — checked 2026-12-19 | Fixed channel+note pair, no tuning lookup | No MPE, MIDI 2.0, or OSC output is documented. | [hpi-tonal-plexus.json](sdk/realtime-export/controller-profiles/hpi-tonal-plexus.json); [https://hpi.zentral.zone/usermanuals/tpx2s4s6-usermanual.pdf](https://hpi.zentral.zone/usermanuals/tpx2s4s6-usermanual.pdf) |
| KB-1 Keyboard Suite | iOS app - standalone and AUv3 MIDI plug-in; USB, Bluetooth LE, Inter-App, and wireless MIDI — default route: MIDI 1.0 port | MPE | Spec-documented — checked 2026-12-19 | No lattice/2D identity encoding documented | Layout names Classic, Uniform, String, Scale, and Chord are confirmed on numericalaudio.com/kb1, but exact per-layout MIDI CC mappings and pitch-bend range are not detailed on that page; no manual or FAQ page beyond it was found. | [kb-1.json](sdk/realtime-export/controller-profiles/kb-1.json); [https://numericalaudio.com/kb1](https://numericalaudio.com/kb1) |
| Roger Linn Design LinnStrument | Hardware grid controller - USB MIDI, DIN MIDI — default route: USB MIDI | MIDI 1.0; MPE | Spec-documented — checked 2026-12-19 | Raw pad/key indices; Channel = row, note = column | No MIDI 2.0 output is documented in the firmware's own MIDI reference. | [linnstrument.json](sdk/realtime-export/controller-profiles/linnstrument.json); [https://github.com/rogerlinndesign/linnstrument-firmware/blob/master/midi.md](https://github.com/rogerlinndesign/linnstrument-firmware/blob/master/midi.md); [https://github.com/rogerlinndesign/linnstrument-firmware/blob/master/user_firmware_mode.md](https://github.com/rogerlinndesign/linnstrument-firmware/blob/master/user_firmware_mode.md) |
| Lumatone | Hardware hex-grid keyboard (280 keys) - USB MIDI, SysEx configuration — default route: USB MIDI | MIDI 1.0; SysEx | Spec-documented — checked 2026-12-19 | Per-pad independent note assignment | Microtonality is reached through the receiving synthesizer's own tuning file (Scala .scl/.kbm, TUN, or H-Pi's UTE/microTune format), not by tuning data the Lumatone itself transmits over MIDI. No MPE and no 2D grid-coordinate message is documented; each key's channel and note are independently fixed by its mapping. The manual (v1.21) states MIDI 2.0 as a stated intention, not a shipped feature: 'we plan to offer MIDI 2.0 for Lumatone the moment we're able.' No firmware version is named in that passage. | [lumatone.json](sdk/realtime-export/controller-profiles/lumatone.json); [https://static1.squarespace.com/static/5d2dc6df0c51af000126cfe1/t/67db4de4e63f083a35b25942/1742425595571/Lumatone+Manual+1.21.pdf](https://static1.squarespace.com/static/5d2dc6df0c51af000126cfe1/t/67db4de4e63f083a35b25942/1742425595571/Lumatone+Manual+1.21.pdf); [https://www.lumatone.io/support/software](https://www.lumatone.io/support/software) |
| Marcodi Harpejji (K24, G16, D1, M5) | Hardware string instrument - piezo pickup, analog output; no documented built-in MIDI — default route: analog output only; no MIDI documented | Not documented in the sources checked | Not documented — checked 2026-12-19 | No lattice/2D identity encoding documented | Claims of an MPE mode or per-column MIDI channels for the Harpejji trace only to a KVR Audio forum thread, not to any Marcodi documentation; this record does not repeat that claim as fact. D1 was the first Harpejji model (2008-2010) and is no longer part of Marcodi's current lineup (K24, G16, M5, and the Bass Harpejji MSF); no MIDI information was found for it either. | [marcodi-harpejji.json](sdk/realtime-export/controller-profiles/marcodi-harpejji.json); [https://www.marcodi.com/pages/harpejji-model-comparison](https://www.marcodi.com/pages/harpejji-model-comparison); [https://www.marcodi.com/pages/learn-more-copy](https://www.marcodi.com/pages/learn-more-copy); [https://en.wikipedia.org/wiki/Harpejji](https://en.wikipedia.org/wiki/Harpejji) |
| MeloPresto Jammer | Isomorphic lattice performance app (Android, iOS, browser) - MIDI 1.0, MIDI 2.0, OSC, VST3, CLAP, and MTS-ESP output, chosen per destination — default route: MIDI 1.0 port | MIDI 1.0; MIDI 2.0; OSC; MPE; MTS (MIDI Tuning Standard) bulk dump; MTS-ESP master; VST3 Note On tuning; VST3 tuning note expression; CLAP tuning note expression; MeloPresto Support native MIDI 2.0 state; MPE pitch-bend range: 48 semitones | Bench-measured; Spec-documented — checked 2026-12-20 | Explicit lattice/grid coordinates | Mode selection is automatic per destination, from that destination's own confirmed facts; a user never hand-picks a wire format. Only the Android-to-Mac USB MIDI run and the iPhone-to-Mac Network MIDI (RTP-MIDI) runs cited above (LegacyMidi1Mpe and LegacyMidi1Basic) were bench-measured for this record; every other mode's description is read directly from the specification, not independently re-measured here. | [melopresto-jammer.json](sdk/realtime-export/controller-profiles/melopresto-jammer.json); [MeloPresto_RealTime_Export_Spec.md](Specs/MeloPresto_RealTime_Export_Spec.md); [MeloPresto_RealTime_Export_Class_Contract.md](Specs/MeloPresto_RealTime_Export_Class_Contract.md); [native_midi.rs](Libraries/melo/crates/melo-api/src/native_midi.rs); [usb-midi.json](sdk/conformance/realtime-export/android-aap/results/usb-midi.json); [ios-network-midi.json](sdk/conformance/realtime-export/results/ios-network-midi.json); [ios-network-midi-vst3.json](sdk/conformance/realtime-export/results/ios-network-midi-vst3.json); [ios-network-midi-mpe.json](sdk/conformance/realtime-export/results/ios-network-midi-mpe.json) |
| MusiKraken | iOS app - MIDI output — default route: MIDI 1.0 port | MIDI 1.0; MPE | Spec-documented — checked 2026-12-19 | No lattice/2D identity encoding documented | MIDI 2.0 output is described by the developer's own page as in progress, not yet shipped. | [musikraken.json](sdk/realtime-export/controller-profiles/musikraken.json); [https://www.musikraken.com/keyboard.html](https://www.musikraken.com/keyboard.html) |
| Musix Pro | iOS app - MIDI and OSC output — default route: MIDI 1.0 port | MIDI 1.0; OSC | Spec-documented — checked 2026-12-19 | Explicit lattice/grid coordinates | No MPE or MIDI 2.0 output is documented. | [musix-pro.json](sdk/realtime-export/controller-profiles/musix-pro.json); [https://shiverware.com/musixpro/oscmidi.html](https://shiverware.com/musixpro/oscmidi.html) |
| Striso Board | Hardware isomorphic keyboard - USB MIDI — default route: USB MIDI | MIDI 1.0; MPE; MPE pitch-bend range: 48 semitones | Spec-documented — checked 2026-12-19 | Invertible single-note encoding of two coordinates | No MIDI 2.0 or OSC output is documented. striso.org states only the MPE-protocol-limited maximum polyphony of 15 notes (one per MPE member channel, channels 2-16); the 6-voice default above, and the pitch-bend-range, pressure, and CC74 defaults, come from the firmware's own default preset in config.h, which also allows 1-15 voices. | [striso-board.json](sdk/realtime-export/controller-profiles/striso-board.json); [https://www.striso.org/](https://www.striso.org/); [https://github.com/striso/striso-control-firmware](https://github.com/striso/striso-control-firmware); [https://github.com/striso/striso-control-firmware/blob/main/config.h](https://github.com/striso/striso-control-firmware/blob/main/config.h); [https://github.com/striso/striso-control-firmware/raw/main/doc/quick_start_guide.pdf](https://github.com/striso/striso-control-firmware/raw/main/doc/quick_start_guide.pdf) |

## Matching controllers to synths

This table and [`SYNTH_COMPATIBILITY.md`](SYNTH_COMPATIBILITY.md) are two sides of the
same coin: one records what a controller sends, the other what a synthesizer
accepts. Both use the same `(domain, key, value)` fact vocabulary, drawn from
[`sdk/realtime-export/controller-profiles/schema.json`](sdk/realtime-export/controller-profiles/schema.json)
and [`sdk/realtime-export/profiles/schema.json`](sdk/realtime-export/profiles/schema.json),
so a controller's output fact and a synthesizer's input fact at the same
`(domain, key)` describe the same real-time concept from opposite ends of the
wire. To check whether a controller and a synthesizer can exchange pitch and
expression, look for an overlapping `(domain, key)` pair whose value agrees
on both sides, for example:

- `(microtuning, mpe)`: the controller must send MPE and the synthesizer must accept it.
- `(microtuning, mpe_pitch_bend_range_semitones)`: the controller's configured range must match what the synthesizer honors.
- `(microtuning, vst3_note_on_tuning)`, `(microtuning, vst3_tuning_expression)`, `(microtuning, clap_tuning_expression)`: a hosted plug-in route where the controller's chosen tuning mechanism must be one the plug-in's own profile confirms.
- `(microtuning, melo_native_midi2)`, `(microtuning, midi2_note_on_pitch)`, `(microtuning, midi2_per_note_pitch_bend)`, `(microtuning, midi2_registered_per_note_pitch)`: MIDI 2.0 per-note pitch mechanisms that both ends must confirm.
- `(ordering, note_identity)`: whether notes are told apart by MIDI channel and key, by a note identifier, or by key alone must agree on both sides for overlapping notes to behave as expected.
- `(ordering, mpe_pitch_bend_follows_note_on)`: on the synth side, this records whether that receiver needs (or was measured needing) its per-note pitch bend to arrive after the Note On (true) or tolerates or needs it before (false). A controller's value at the same key records the order its own output places them in by default; an adaptive sender may place the bend before the Note On instead whenever a specific destination's own fact says it needs that, so the recorded value describes the controller's default case, not one wire order guaranteed for every destination.

A controller's `identity` domain facts (lattice coordinates, raw pad indices,
channel/row/note/column encodings, invertible note encodings, per-string or
per-pad note assignment) have no equivalent `(domain, key)` on the synth side
today: no synth profile in this repository's receiver schema accepts a
lattice or 2D coordinate directly, which is why MeloPresto's own native modes
exist to carry that information outside the standard note-number channel.

## Real-time pitch and expression standards reference

| Standard | Summary | Citation |
|---|---|---|
| MIDI 1.0 | Channel voice messages address a note by MIDI channel (1-16) and key number (0-127). Pitch bend is a single 14-bit value per channel, shared by every note sounding on that channel. | [https://midi.org/midi-1-0-detailed-specification](https://midi.org/midi-1-0-detailed-specification) |
| MPE (MIDI Polyphonic Expression) | A MIDI 1.0 Recommended Practice (RP-053/RP-054) that assigns each note to its own MIDI channel within a zone, so channel-wide pitch bend, channel pressure and a chosen CC become per-note controls. Still addresses a note by channel and key number; carries no lattice, enharmonic, or 2D coordinate field. | [https://midi.org/mpe-midi-polyphonic-expression](https://midi.org/mpe-midi-polyphonic-expression) |
| MIDI 2.0 (Universal MIDI Packet and MIDI 2.0 Protocol, v1.1.1) | Universal MIDI Packets carry a new MIDI 2.0 Protocol alongside backward-compatible MIDI 1.0 Protocol messages. MIDI 2.0 adds a 32-bit Per-Note Pitch Bend message, a Pitch 7.9 note-on attribute (a 32-bit absolute pitch that overrides any pitch implied by Registered Per-Note Controller Pitch 7.25 or by MTS), and Registered/Assignable Per-Note Controllers (256 each). All of these still address a note by group, channel and note number; none defines a standard lattice, enharmonic-spelling, or 2D coordinate field. Manufacturer-specific and profile-specific data is carried by MIDI-CI Property Exchange or SysEx8, outside the channel-voice message set. | [https://amei.or.jp/midistandardcommittee/MIDI2.0/MIDI2.0-DOCS/M2-104-UM_v1-1-1_UMP_and_MIDI_2-0_Protocol_Specification.pdf](https://amei.or.jp/midistandardcommittee/MIDI2.0/MIDI2.0-DOCS/M2-104-UM_v1-1-1_UMP_and_MIDI_2-0_Protocol_Specification.pdf) |
| OSC (Open Sound Control) 1.0 | A transport-independent, message-based protocol with hierarchical string addresses (e.g. /instrument/parameter) and typed arguments (int32, float32, string, blob, OSC-timetag, among others). OSC defines no fixed note-identity or pitch-carrier convention; each sender documents its own address and argument layout. | [https://opensoundcontrol.stanford.edu/publications/2002-Open-Sound-Control-10-Specification.html](https://opensoundcontrol.stanford.edu/publications/2002-Open-Sound-Control-10-Specification.html) |
| MTS (MIDI Tuning Standard) | A MIDI 1.0 System Exclusive specification for retuning MIDI note numbers, in Bulk Dump (whole 128-note table), Single Note Change, and Scale/Octave Tuning (1-byte and 2-byte, with a theoretical resolution of about 0.0061 cent) forms. Tuning is keyed by MIDI note number, optionally per channel; it defines no lattice or enharmonic-spelling field. | [https://midi.org/midi-tuning-updated-specification](https://midi.org/midi-tuning-updated-specification) |
| MTS-ESP | ODDSound's own C/C++ client/master library for sharing a live tuning table between one master plug-in and any number of client plug-ins in the same host process, independent of MIDI System Exclusive. A client queries a MIDI note number's (and optional MIDI channel's) frequency or retuning on demand, including continuously for a held note. Not an MMA/AMEI standard; it is a de facto plug-in convention documented only by ODDSound. | [https://github.com/ODDSound/MTS-ESP/blob/main/README.md](https://github.com/ODDSound/MTS-ESP/blob/main/README.md) |
| CLAP (CLever Audio Plug-in) | A host-to-plug-in audio plug-in ABI (not a controller-to-synth wire protocol). Its note events (clap_event_note_t) identify a voice by the tuple (port, channel, key, note_id), each field wildcardable with -1. Its note expressions (clap_event_note_expression_t), including CLAP_NOTE_EXPRESSION_TUNING (relative tuning in semitones, -120 to +120, applied as 100 * value cents), target the same tuple. A CLAP host can turn a controller's MIDI 1.0 or MPE input into these events and expressions for a CLAP plug-in; CLAP itself never travels over a MIDI cable or network link between a controller and a synth. | [https://github.com/free-audio/clap/blob/main/include/clap/events.h](https://github.com/free-audio/clap/blob/main/include/clap/events.h) |

## How to add a controller

Adding a row means recording what was found in the controller maker's own
documentation or source code (or clearly naming a third-party source, or
bench-measuring real output), never editing this file by hand.

1. Add or edit a file in `sdk/realtime-export/controller-profiles/`,
   following [`schema.json`](sdk/realtime-export/controller-profiles/schema.json)
   and the conventions in that directory's
   [`README.md`](sdk/realtime-export/controller-profiles/README.md).
2. Add a `.license` sidecar for any new file, matching the sidecars already
   in that directory.
3. Regenerate this file from the repository root:

   ```sh
   python3 tools/generate_compatible_controllers.py
   ```

CI enforces that the committed file matches the records with:

```sh
python3 tools/generate_compatible_controllers.py --check
```

### Open a pull request

Commit the updated profile and this regenerated file together, and open a
pull request following [`CONTRIBUTING.md`](CONTRIBUTING.md). Please credit
the controller project by its own name, and describe only what the sources
documented or what was actually measured here — this table, like the
records it comes from, states facts, not opinions, about the third-party
projects it lists.
