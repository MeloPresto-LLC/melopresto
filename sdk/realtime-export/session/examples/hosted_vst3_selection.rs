// SPDX-FileCopyrightText: 2026 MeloPresto LLC
// SPDX-License-Identifier: Apache-2.0

//! Prints, as JSON, what the session crate selects for a hosted VST3
//! synthesizer plug-in (`select_hosted_plugin` with `HostedPluginReport::vst3`).
//!
//! It reads one JSON document from standard input:
//!
//! ```json
//! {"profiles": "<folder of receiver profiles>",
//!  "plugin": {"name": "RipplerX", "version": "1.5.20",
//!             "lists_tuning_expression": false, "maps_midi_pitch_bend": true}}
//! ```
//!
//! Run from `Libraries/melo`: `cargo run -p melo-realtime-session --example hosted_vst3_selection < request.json`

use std::io::Read;

use melo_realtime_session::{load_receiver_profiles, select_hosted_plugin, HostedPluginReport};
use serde::Deserialize;
use serde_json::{json, Value};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    profiles: String,
    plugin: Plugin,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Plugin {
    name: String,
    version: String,
    lists_tuning_expression: bool,
    maps_midi_pitch_bend: bool,
}

fn run(text: &str) -> Result<Value, String> {
    let request: Request = serde_json::from_str(text).map_err(|error| format!("the request: {error}"))?;
    let profiles = load_receiver_profiles(std::path::Path::new(&request.profiles))?;
    let report = HostedPluginReport::vst3(
        request.plugin.lists_tuning_expression,
        request.plugin.maps_midi_pitch_bend,
    );
    let hosted = select_hosted_plugin(
        &request.plugin.name,
        &request.plugin.version,
        report,
        &profiles,
        "hosted-vst3-selection",
    )?;
    Ok(json!({
        "plugin": {
            "name": request.plugin.name,
            "version": request.plugin.version,
            "lists_tuning_expression": request.plugin.lists_tuning_expression,
            "maps_midi_pitch_bend": request.plugin.maps_midi_pitch_bend,
        },
        "profile": hosted.selection.mode.selected_profile,
        "mode": format!("{:?}", hosted.selection.mode.name),
        "note_transport": format!("{:?}", hosted.note_transport),
        "reason": hosted.selection.mode.reason,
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
