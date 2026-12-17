// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Explicit adapter for MeloPresto_Schema.md §8's historical JSON bundle form.
//! This file importer is unrelated to the game's standard Network MIDI 2 link.
use super::*;
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct File {
    format: String,
    version: String,
    bundles: Vec<Bundle>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Bundle {
    time: f64,
    messages: Vec<Message>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Message {
    address: String,
    #[serde(rename = "type")]
    tags: String,
    args: Vec<Value>,
}
impl Message {
    fn check(&self, tags: &str) -> Result<(), String> {
        if self.tags == tags && self.args.len() == tags.len() {
            Ok(())
        } else {
            Err(format!("OSC type/argument mismatch at {}", self.address))
        }
    }
    fn integer(&self, i: usize) -> Result<i32, String> {
        self.args
            .get(i)
            .and_then(|v| v.as_i64())
            .and_then(|v| i32::try_from(v).ok())
            .ok_or("OSC argument must be int32".into())
    }
    fn float(&self, i: usize) -> Result<f64, String> {
        self.args
            .get(i)
            .and_then(|v| v.as_f64())
            .filter(|v| v.is_finite())
            .ok_or("OSC argument must be finite".into())
    }
    fn text(&self, i: usize) -> Result<&str, String> {
        self.args
            .get(i)
            .and_then(|v| v.as_str())
            .ok_or("OSC argument must be text".into())
    }
}
pub(super) fn parse(bytes: &[u8]) -> Result<Raw, String> {
    let file: File =
        serde_json::from_slice(bytes).map_err(|e| format!("Invalid OSC event JSON: {e}"))?;
    if file.format != "JiMSchema/JSON" || file.version != "0.1" {
        return Err("Expected explicit JiMSchema/JSON version 0.1 bundles".into());
    }
    let mut raw = Raw {
        notes: vec![],
        parts: vec![],
        tempo: vec![],
        markers: vec![],
        title: String::new(),
        artist: String::new(),
        review: vec![],
        end: 0.0,
        absolute_seconds: true,
        source_context: None,
    };
    let mut active = BTreeMap::<(String, i32, i32), Vec<(f64, f32)>>::new();
    let mut players = BTreeSet::new();
    let mut headers = BTreeMap::<String, Message>::new();
    let mut last = 0.0;
    let mut notes_started = false;
    for bundle in file.bundles {
        if !bundle.time.is_finite()
            || bundle.time < last
            || bundle.time > MAX_US as f64 / 1_000_000.0
        {
            return Err("OSC bundles must have ordered nonnegative times within 24 hours".into());
        }
        last = bundle.time;
        raw.end = last;
        for message in bundle.messages {
            let address = message.address.as_str();
            if address == "/jims/global/tempo/set" {
                message.check("f")?;
                raw.tempo.push(RawTempo {
                    at: last,
                    bpm: Some(message.float(0)?),
                    meter: None,
                });
                continue;
            }
            if address == "/jims/global/time-signature/set" {
                message.check("ii")?;
                let n = message.integer(0)?;
                let d = message.integer(1)?;
                if n <= 0 || n > u16::MAX as i32 || d <= 0 || d > 64 {
                    return Err("OSC meter requires correction".into());
                }
                raw.tempo.push(RawTempo {
                    at: last,
                    bpm: None,
                    meter: Some((n as u16, d as u16)),
                });
                continue;
            }
            if address.starts_with("/jims/global/") {
                if last != 0.0 || notes_started {
                    return Err("Authored OSC musical-state changes require the canonical state-timeline adapter before import".into());
                }
                if headers.contains_key(address) {
                    return Err(
                        "Repeated OSC header state requires correction before import".into(),
                    );
                }
                headers.insert(address.into(), message);
                continue;
            }
            let fields: Vec<_> = address.split('/').collect();
            if fields.len() == 6
                && fields[1] == "jims"
                && fields[2].starts_with("player_")
                && fields[2][7..].len() == 2
                && fields[2][7..].bytes().all(|b| b.is_ascii_digit())
                && fields[3..] == ["synth", "preset", "set"]
            {
                message.check("s")?;
                raw.review.push(format!("{} requests preset {}; select the corresponding installed MeloPresto instrument/preset for playback.",fields[2],message.text(0)?));
                continue;
            }
            if fields.len() != 5
                || fields[1] != "jims"
                || !fields[2].starts_with("player_")
                || fields[2][7..].len() != 2
                || !fields[2][7..].bytes().all(|b| b.is_ascii_digit())
            {
                return Err(format!("Unsupported OSC address {address}"));
            }
            let player = fields[2].to_string();
            match (fields[3], fields[4]) {
                ("note", "on") => {
                    notes_started = true;
                    message.check("iif")?;
                    let p = message.integer(0)?;
                    let g = message.integer(1)?;
                    melo_api::octave_number(p, g)?;
                    let velocity = message.float(2)?;
                    if !(0.0..=1.0).contains(&velocity) || velocity == 0.0 {
                        return Err("OSC note strength must be positive and at most 1".into());
                    }
                    active
                        .entry((player.clone(), p, g))
                        .or_default()
                        .push((last, velocity as f32));
                    players.insert(player);
                }
                ("note", "off") => {
                    message.check("ii")?;
                    let p = message.integer(0)?;
                    let g = message.integer(1)?;
                    let stack = active
                        .get_mut(&(player.clone(), p, g))
                        .ok_or("OSC note-off has no matching note-on")?;
                    let (at, strength) =
                        stack.pop().ok_or("OSC note-off has no remaining voice")?;
                    raw.notes.push(RawNote {
                        part_id: player,
                        at,
                        end: last,
                        pitch: Pitch::Structural { n_per: p, n_gen: g },
                        strength,
                    });
                }
                _ => return Err(format!(
                    "Unsupported OSC player event {address}; retain it through a canonical adapter"
                )),
            }
            if raw.notes.len() > MAX_NOTES {
                return Err("OSC file exceeds note bounds".into());
            }
        }
    }
    if active.values().any(|stack| !stack.is_empty()) {
        return Err("OSC recording ends with unreleased voices".into());
    }
    let tonic = headers
        .remove("/jims/global/tonic-pitch-class/set")
        .ok_or("OSC structural notes need the authored tonic-pitch-class header")?;
    tonic.check("s")?;
    let spelling = tonic.text(0)?;
    let mut chars = spelling.chars();
    let step = chars
        .next()
        .filter(|s| ('A'..='G').contains(s))
        .ok_or("Invalid OSC tonic step")?;
    let suffix: String = chars.collect();
    if suffix.len() > 2 || (!suffix.chars().all(|c| c == '#') && !suffix.chars().all(|c| c == 'b'))
    {
        return Err("OSC tonic accidental requires correction".into());
    }
    let alter = suffix.chars().map(|c| if c == '#' { 1 } else { -1 }).sum();
    let mode = headers
        .remove("/jims/global/mode/set")
        .ok_or("OSC structural notes need the authored mode header")?;
    mode.check("s")?;
    let mut chosen = None;
    for rotation in 0..7 {
        let state = melo_api::diatonic_import_state_json(step.to_string(), alter, 4, rotation)?;
        let tonic: Value = serde_json::from_str(
            &melo_api::melo_staff_state_v1_tonic_pitch_label_json(&state)?,
        )
        .map_err(|e| e.to_string())?;
        if melo_api::canonical_note_class_name(
            tonic["nGen"].as_i64().ok_or("Kernel tonic missing")? as i32,
        )? == mode.text(0)?
        {
            chosen = Some((rotation, state));
            break;
        }
    }
    let (rotation, state) = chosen.ok_or("OSC mode needs an authored scale adapter")?;
    if let Some(scale) = headers.remove("/jims/global/scale/set") {
        scale.check("s")?;
        let state: Value = serde_json::from_str(&state).map_err(|e| e.to_string())?;
        let expected = state["configuration"]["scale"]
            .as_array()
            .ok_or("Kernel scale missing")?
            .iter()
            .filter_map(|v| v.as_str())
            .collect::<Vec<_>>()
            .join(" ");
        if scale.text(0)? != expected {
            return Err(
                "OSC scale differs from the import context; supply its canonical state".into(),
            );
        }
    }
    if let Some(generator) = headers.remove("/jims/global/tuning/generator/set") {
        generator.check("f")?;
        if generator.float(0)? != 700.0 {
            return Err("OSC non-12-edo tuning requires a canonical tuning-state import".into());
        }
    }
    if let Some(reference) = headers.remove("/jims/global/reference/freq/set") {
        reference.check("f")?;
        let pitch: Value = serde_json::from_str(
            &melo_api::melo_staff_state_v1_note_sounding_pitch_json(&state, 0, 0)?,
        )
        .map_err(|e| e.to_string())?;
        if reference.float(0)?
            != pitch["reference_frequency_hz"]
                .as_f64()
                .ok_or("Kernel reference missing")?
        {
            return Err("OSC explicit reference differs from the declared tonic; preserve it through a canonical tuning-state import".into());
        }
    }
    if let Some(diamond) = headers.remove("/jims/global/tone-diamond/set") {
        diamond.check("ffs")?;
        if diamond.float(0)? != 0.0 || diamond.float(1)? != 0.0 || diamond.text(2)? != "major" {
            return Err("OSC Tone Diamond state requires a canonical tuning-state import".into());
        }
    }
    if !headers.is_empty() {
        return Err(format!(
            "Unsupported OSC global headers: {}",
            headers.keys().cloned().collect::<Vec<_>>().join(", ")
        ));
    }
    raw.parts = players
        .into_iter()
        .map(|id| Part {
            name: id.replace('_', " "),
            id,
        })
        .collect();
    raw.source_context = Some(Context {
        tonic_step: step.to_string(),
        tonic_alter: alter,
        tonic_octave: 4,
        mode_rotation: rotation,
    });
    raw.review.push("Historical OSC bundle import preserves structural coordinates and absolute timestamps; stacked voices follow the documented last-on, first-off rule. Confirm rights and choose the melody analysis part.".into());
    Ok(raw)
}
