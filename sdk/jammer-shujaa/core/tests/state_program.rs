// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{state_program, states::{LatticeInterval, PerformedState, PitchName, ReferenceIdentity}};

fn reference(step: char, octave: i32, n_per: i32, n_gen: i32) -> ReferenceIdentity {
    ReferenceIdentity { initial: PitchName { step, alter: 0, octave }, displacement: LatticeInterval { n_per, n_gen } }
}
use serde_json::{json, Value};

fn source() -> String {
    let mut song: Value = serde_json::from_str(include_str!("../../../../Songs/CMajor_Scale_Drill.melosong")).unwrap();
    let mut next = song["state_map"][0].clone();
    next["require_gesture"] = json!(true);
    let mut configuration=song["configuration_history"][0].clone();configuration["at"]=json!({"numerator":3,"denominator":4});configuration["configuration"]["mode_rotation"]=json!(1);
    song["configuration_history"].as_array_mut().unwrap().push(configuration);
    for (revision, at, denominator) in [(2,2_000_000,4),(3,4_000_000,2)] {
        next["revision"] = json!(revision); next["at_us"] = json!(at);next["source_at"]=json!({"numerator":3,"denominator":denominator});
        song["state_map"].as_array_mut().unwrap().push(next.clone());
    }
    melo_api::song_validate_json(&song.to_string()).unwrap()
}

#[test]
fn easy_performance_preflight_rejects_authored_key_changes_without_invalidating_saved_replays() {
    let source=source();
    let error=jammer_shujaa_core::preparation::validate_level(&source,"easy").unwrap_err();
    assert!(error.contains("Easy"),"{error}");
    // Capture verification still has its original canonical manifest contract.
    state_program::prepare(&source,None).unwrap();
    let mut medium:Value=serde_json::from_str(&source).unwrap();
    medium["arrangements"][0]["level"]=json!("medium");
    jammer_shujaa_core::preparation::validate_level(&medium.to_string(),"easy").unwrap();
}

#[test]
fn equal_tuning_does_not_merge_distinct_tonic_and_mode_choices() {
    let source = source();
    if let Ok(path)=std::env::var("SHUJAA_STATE_PROGRAM_FIXTURE") {std::fs::write(path,&source).unwrap();}
    let program = state_program::prepare(&source, None).unwrap();
    assert_eq!(program.version, 3);
    assert_eq!(program.presets.len(), 2);
    assert_eq!(program.steps.len(), 3);
    // Every state states which pitch its Reference Pitch is: a pitch name and
    // the key changes made since.
    assert_eq!(program.initial_context.reference, reference('D', 4, 0, 0));
    assert!(program.presets.iter().all(|preset| preset.reference == reference('D', 4, 0, 0)));
    assert_eq!(program.presets[0].tuning, program.presets[1].tuning);
    assert_eq!(program.presets[0].tonic, [1,-2]);
    assert_eq!(program.presets[1].tonic, [0,0]);
    assert_eq!(program.presets[1].mode, "Re");
    assert_eq!(program.steps.iter().map(|s|s.preset_index).collect::<Vec<_>>(), [0,1,1]);
    assert_eq!(program.steps[1].at_us, 2_000_000);
    assert!(program.steps[1].require_gesture);
    let song = melo_api::parse_song(&source).unwrap();
    let mut actual = song.state_map[0].snapshot.clone();
    actual.revision = 8; actual.effective_sequence = 17;
    let selected = state_program::performed_preset(&source, 1, actual.clone()).unwrap();
    assert_eq!(selected.tonic, [0,0]); assert_eq!(selected.mode, "Re");
    assert_eq!(selected.snapshot.revision, 8);
    assert_eq!(jammer_shujaa_core::states::matching_revisions(&source, &selected).unwrap(), [2,3]);
    actual.tuning.generator_cents = 710.0;
    assert!(state_program::performed_preset(&source, 1, actual).is_err());
    assert!(state_program::performed_preset(&source, 2, selected.snapshot).is_err());
}

#[test]
fn resume_prepares_actual_wrong_state_without_replacing_it_with_the_song() {
    let source = source();
    let song = melo_api::parse_song(&source).unwrap();
    let mut actual = PerformedState::from_song(&song, 1).unwrap();
    actual.snapshot.tuning.reference_tone_hz = 330.0;
    actual.snapshot.revision = 7;
    let program = state_program::prepare(&source, Some(&actual)).unwrap();
    assert_eq!(program.initial_context.mode, "Re");
    assert_eq!(program.initial_context.tonic, [0,0]);
    assert_eq!(program.initial_context.tuning.reference_tone_hz, 330.0);
    assert_ne!(program.initial_context, program.presets[0]);
    // The performed state says which pitch its Reference Pitch is, and the
    // program hands that to the phone unchanged.
    assert_eq!(program.initial_context.reference, reference('D', 4, 0, 0));
    actual.reference = reference('D', 4, -1, 2);
    let program = state_program::prepare(&source, Some(&actual)).unwrap();
    assert_eq!(program.initial_context.reference, reference('D', 4, -1, 2));
    assert!(program.presets.iter().all(|preset| preset.reference == reference('D', 4, 0, 0)));
}

#[test]
fn a_prepared_state_names_the_reference_pitch_its_song_states() {
    // This demonstration song puts A4 on Re0.
    let source = include_str!("../../../apps/jammer-shujaa/desktop/src/desktopMain/resources/songs/Choral_Do_Four_Parts.melosong");
    let program = state_program::prepare(source, None).unwrap();
    assert_eq!(program.initial_context.reference, reference('A', 4, 0, 0));
    assert_eq!(program.presets[0].reference, reference('A', 4, 0, 0));
    assert_eq!(program.presets[0].tuning.reference_tone_hz, 440.0);
    let written: Value = serde_json::to_value(&program).unwrap();
    // The shape the Kernel writes a staff's Reference Pitch identity in.
    assert_eq!(written["presets"][0]["reference"], json!({"initial":{"step":"A","alter":0,"octave":4},"displacement":{"nPer":0,"nGen":0}}));
}
