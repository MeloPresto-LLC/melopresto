// SPDX-FileCopyrightText: 2026 MeloPresto LLC
// SPDX-License-Identifier: Apache-2.0

//! Prints, as JSON, what the session crate selects for a hosted CLAP
//! (CLever Audio Plug-in) synthesizer and the MIDI 1.0 bytes its
//! `MidiPortOutput` forms for a list of note events when the selected route
//! carries MIDI bytes (such as MPE).
//!
//! It reads one JSON document from standard input:
//!
//! ```json
//! {"profiles": "<folder of receiver profiles>",
//!  "plugin": {"name": "OB-Xf", "version": "1.1.0", "takes_note_events": false, "takes_midi_bytes": true},
//!  "events": [{"op": "setup"},
//!             {"op": "note_start", "voice": 1, "frequency_hz": 440.0, "strength": 0.9},
//!             {"op": "note_end", "voice": 1},
//!             {"op": "reset"}]}
//! ```
//!
//! Run from `Libraries/melo`: `cargo run -p melo-realtime-session --example hosted_clap_bytes < request.json`

use std::io::Read;

use melo_realtime_session::{
    load_receiver_profiles, select_hosted_plugin, HostedNoteTransport, HostedPluginReport, MidiPortOutput,
    MidiPortPacket,
};
use serde::Deserialize;
use serde_json::{json, Value};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    profiles: String,
    plugin: Plugin,
    events: Vec<Event>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Plugin {
    name: String,
    version: String,
    takes_note_events: bool,
    takes_midi_bytes: bool,
}

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Setup,
    NoteStart { voice: u64, frequency_hz: f64, strength: f32 },
    NoteEnd { voice: u64 },
    Reset,
}

fn packets(packets: &[MidiPortPacket]) -> Value {
    packets
        .iter()
        .map(|packet| json!({"bytes": packet.bytes, "after_note_on": packet.after_note_on}))
        .collect()
}

fn run(text: &str) -> Result<Value, String> {
    let request: Request = serde_json::from_str(text).map_err(|error| format!("the request: {error}"))?;
    let profiles = load_receiver_profiles(std::path::Path::new(&request.profiles))?;
    let report = HostedPluginReport::clap(request.plugin.takes_note_events, request.plugin.takes_midi_bytes);
    let hosted = select_hosted_plugin(
        &request.plugin.name,
        &request.plugin.version,
        report,
        &profiles,
        "hosted-clap-bytes",
    )?;
    if hosted.note_transport != HostedNoteTransport::MidiBytes {
        return Err(format!(
            "selected route {:?} uses {:?}, not MIDI 1.0 bytes",
            hosted.selection.mode.name, hosted.note_transport
        ));
    }
    let mut output = MidiPortOutput::new(hosted.policy);
    let events: Vec<Value> = request
        .events
        .iter()
        .map(|event| {
            let (op, produced) = match *event {
                Event::Setup => ("setup", output.setup()),
                Event::NoteStart { voice, frequency_hz, strength } => {
                    ("note_start", output.note_start_at_frequency(voice, frequency_hz, strength))
                }
                Event::NoteEnd { voice } => ("note_end", output.note_end(voice)),
                Event::Reset => ("reset", Ok(output.reset())),
            };
            match produced {
                Ok(produced) => json!({"op": op, "packets": packets(&produced), "refused": null}),
                Err(reason) => json!({"op": op, "packets": [], "refused": reason}),
            }
        })
        .collect();
    Ok(json!({
        "plugin": {
            "name": request.plugin.name,
            "version": request.plugin.version,
            "takes_note_events": request.plugin.takes_note_events,
            "takes_midi_bytes": request.plugin.takes_midi_bytes,
        },
        "profile": hosted.selection.mode.selected_profile,
        "mode": format!("{:?}", hosted.selection.mode.name),
        "note_transport": format!("{:?}", hosted.note_transport),
        "reason": hosted.selection.mode.reason,
        "events": events,
    }))
}

fn main() {
    let mut text = String::new();
    if let Err(error) = std::io::stdin().read_to_string(&mut text) {
        eprintln!("standard input: {error}");
        std::process::exit(2);
    }
    match run(&text) {
        Ok(document) => println!("{document}"),
        Err(error) => {
            eprintln!("{error}");
            std::process::exit(1);
        }
    }
}
