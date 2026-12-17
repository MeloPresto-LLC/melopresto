// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Immutable game preparation, separate from the persisted manifest. Musical
//! facts come from the canonical song reader and accepted Kernel snapshots.
use crate::states::{PerformedState, ReferenceIdentity};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Preset {
    pub tonic: [i32; 2],
    pub mode: String,
    pub tuning: melo_api::DtTuningDto,
    pub label: String,
    /// Which pitch this state's Reference Pitch is, which the phone needs to
    /// name the pitch on each note-button; a tuning states only its frequency.
    pub reference: ReferenceIdentity,
}
impl Preset {
    fn from_performed(state: &PerformedState) -> Result<Self, String> {
        let tonic = melo_api::note_name_display_label(state.tonic[0], state.tonic[1], "melo-canonical-solfa")?;
        Ok(Self { tonic: state.tonic, mode: state.mode.clone(), tuning: state.snapshot.tuning,
            label: format!("{tonic} · {} mode", state.mode), reference: state.reference.clone() })
    }
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Step {
    pub at_us: i64,
    pub revision: u64,
    pub preset_index: u16,
    pub require_gesture: bool,
}
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Program {
    pub version: u32,
    pub initial_context: Preset,
    pub presets: Vec<Preset>,
    pub steps: Vec<Step>,
}

pub fn prepare(source: &str, initial: Option<&PerformedState>) -> Result<Program, String> {
    let song = melo_api::parse_song(source)?;
    let first = PerformedState::from_song(&song, 0)?;
    let initial = initial.unwrap_or(&first);
    melo_api::validate_realtime_snapshot(initial.snapshot.clone())?;
    if initial.snapshot.fingerprint != first.snapshot.fingerprint {
        return Err("Initial state requires a different temperament agreement".into());
    }
    if !song.state_map.iter().any(|s| [s.tonic.n_per, s.tonic.n_gen] == initial.tonic && s.mode == initial.mode) {
        return Err("Initial tonic and mode are outside the prepared command bank".into());
    }
    let mut program = Program { version: 3, initial_context: Preset::from_performed(initial)?, presets: Vec::new(), steps: Vec::new() };
    for (index, state) in song.state_map.iter().enumerate() {
        if state.snapshot.fingerprint != first.snapshot.fingerprint {
            return Err("Song requires a new temperament agreement during playback".into());
        }
        let preset = Preset::from_performed(&PerformedState::from_song(&song, index)?)?;
        let slot = if let Some(slot) = program.presets.iter().position(|existing| existing == &preset) { slot }
        else {
            if program.presets.len() >= 256 { return Err("Song requires more than 256 distinct prepared state commands".into()); }
            program.presets.push(preset);
            program.presets.len() - 1
        };
        program.steps.push(Step { at_us: state.at_us, revision: state.revision, preset_index: slot as u16, require_gesture: state.require_gesture });
    }
    Ok(program)
}

/// Recover context from the command that Rust actually accepted. Equal tuning
/// in another mode is not evidence that the performer chose that other mode.
pub fn performed_preset(source: &str, index: u16, actual: melo_api::DtSnapshotDto) -> Result<PerformedState, String> {
    let program = prepare(source, None)?;
    let preset = program.presets.get(usize::from(index)).ok_or("Captured preset index is outside the prepared bank")?;
    let song = melo_api::parse_song(source)?;
    let mut requested = song.state_map[0].snapshot.clone();
    requested.tuning = preset.tuning;
    requested.revision = actual.revision;
    requested.effective_sequence = actual.effective_sequence;
    melo_api::verify_prepared_realtime_snapshot(&requested, &actual)?;
    Ok(PerformedState { snapshot: actual, tonic: preset.tonic, mode: preset.mode.clone(), reference: preset.reference.clone() })
}
