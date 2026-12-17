// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{preparation::manifest,Settings};

#[test]
fn prepared_manifest_binds_song_arrangement_settings_and_required_structural_notes() {
    let song=melo_api::import_v2_song_json(include_str!("../../../../Libraries/melo/crates/melo-api/tests/fixtures/song-v2/CMajor_Scale_Drill.melosong"),"scale").unwrap();
    let value=manifest(&song,"easy",Settings::default(),"00000000-0000-0000-0000-000000000001").unwrap();
    assert_eq!(value.song_sha256.len(),64);
    assert_eq!(value.layout,"whobawi-offset-v1");
    assert_eq!(value.required_notes.len(),7); // The authored drill peaks at Ti0.
    assert_eq!(value.required_polyphony,1);
    let slower=manifest(&song,"easy",Settings{practice:true,speed_milli:750},&value.generation).unwrap();
    assert_eq!(value.song_sha256,slower.song_sha256);
    assert_ne!(value.settings,slower.settings);
    assert!(manifest(&song,"missing",Settings::default(),&value.generation).is_err());
    assert!(manifest(&song,"easy",Settings::default(),"bad-generation").is_err());
}

#[test]
fn required_polyphony_counts_overlap_and_preserves_coincident_identities() {
    let original=melo_api::import_v2_song_json(include_str!("../../../../Libraries/melo/crates/melo-api/tests/fixtures/song-v2/CMajor_Scale_Drill.melosong"),"scale").unwrap();
    let mut song:serde_json::Value=serde_json::from_str(&original).unwrap();
    let mut extra=song["notes"][0].clone();extra["id"]="other-structural-note".into();extra["note"]=serde_json::json!({"n_per":0,"n_gen":0});
    song["notes"].as_array_mut().unwrap().insert(1,extra);
    song["arrangements"][0]["event_ids"].as_array_mut().unwrap().push("other-structural-note".into());
    let value=manifest(&song.to_string(),"easy",Settings::default(),"00000000-0000-0000-0000-000000000001").unwrap();
    assert_eq!(value.required_polyphony,2);
    assert!(value.required_notes.contains(&[1,-2]));
    assert!(value.required_notes.contains(&[0,0]));
}
#[test]
fn easy_preflight_keeps_generator_changes() {
    let source=include_str!("../../../../Songs/demos/Generator_Shift_Etude.melosong");
    jammer_shujaa_core::preparation::validate_level(source,"easy").unwrap();
}

#[test]
fn easy_preflight_rejects_relative_changes_even_when_they_coincide_acoustically() {
    for (generator,n_per,n_gen) in [(700.0,-7,12),(4800.0/7.0,-4,7),(720.0,-3,5)] {
        let mut song:serde_json::Value=serde_json::from_str(include_str!("../../../../Songs/CMajor_Scale_Drill.melosong")).unwrap();
        song["configuration_history"][0]["configuration"]["generator_cents"]=serde_json::json!(generator);
        let at=serde_json::json!({"numerator":3,"denominator":4});
        song["reference_timeline"]["events"]=serde_json::json!([{"at":at,"interval":{"nPer":n_per,"nGen":n_gen}}]);
        let mut state=song["state_map"][0].clone();state["source_at"]=at;state["at_us"]=serde_json::json!(2_000_000);state["revision"]=serde_json::json!(2);
        song["state_map"].as_array_mut().unwrap().push(state);
        let source=song.to_string();let resolved=melo_api::parse_song(&source).unwrap();
        assert!((resolved.state_map[0].snapshot.tuning.reference_tone_hz-resolved.state_map[1].snapshot.tuning.reference_tone_hz).abs()<1e-9);
        assert!(jammer_shujaa_core::preparation::validate_level(&source,"easy").is_err());
        let after=melo_api::song_excerpt_json(&source,2_100_000,3_000_000).unwrap();
        jammer_shujaa_core::preparation::validate_level(&after,"easy").unwrap();
    }
}
