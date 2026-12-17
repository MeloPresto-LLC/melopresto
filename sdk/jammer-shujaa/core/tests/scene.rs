// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
#[test]
fn staff_scene_uses_the_canonical_extent_and_structural_labels() {
    let source=include_str!("../../../../Libraries/melo/crates/melo-api/tests/fixtures/song-v2/CMajor_Scale_Drill.melosong");
    let song=melo_api::import_v2_song_json(source,"scale").unwrap();
    let scene:serde_json::Value=serde_json::from_str(&jammer_shujaa_core::scene::song_scene(&song,"easy",0).unwrap()).unwrap();
    assert_eq!(scene["notes"][0]["label"],"Do\u{2080}");
    assert_eq!(scene["notes"][0]["cents"],0.0);
    assert_eq!(scene["frame"]["segments"][0]["upper_cents"],1200.0);
    assert_eq!(scene["glyph_rendering"]["glyphs"].as_array().unwrap().len(),6);
    assert_eq!(scene["glyph_rendering"]["dot_height_cents"],100.0);
    assert_eq!(scene["notes"].as_array().unwrap().len(),13);
    assert!(jammer_shujaa_core::scene::song_scene(&song,"easy",1).is_err());
}

#[test]
fn authored_timeline_preserves_cues_and_new_tuning_moves_the_full_staff_guide() {
    use serde_json::{Value,json};
    let mut source:Value=serde_json::from_str(include_str!("../../../../Songs/CMajor_Scale_Drill.melosong")).unwrap();
    let mut next=source["state_map"][0].clone();next["revision"]=json!(2);next["at_us"]=json!(2_000_000);next["source_at"]=json!({"numerator":3,"denominator":4});next["require_gesture"]=json!(true);
    let mut configuration=source["configuration_history"][0].clone();configuration["at"]=next["source_at"].clone();configuration["configuration"]["generator_cents"]=json!(720.0);source["configuration_history"].as_array_mut().unwrap().push(configuration);
    source["state_map"].as_array_mut().unwrap().push(next);
    let source=melo_api::song_validate_json(&source.to_string()).unwrap();
    let timeline:Value=serde_json::from_str(&jammer_shujaa_core::scene::state_timeline(&source).unwrap()).unwrap();
    assert_eq!(timeline["states"].as_array().unwrap().len(),2);assert_eq!(timeline["states"][1]["at_us"],2_000_000);assert_eq!(timeline["states"][1]["generator_cents"],720.0);assert_eq!(timeline["states"][1]["require_gesture"],true);
    let before:Value=serde_json::from_str(&jammer_shujaa_core::scene::song_scene(&source,"easy",0).unwrap()).unwrap();
    let after:Value=serde_json::from_str(&jammer_shujaa_core::scene::song_scene(&source,"easy",1).unwrap()).unwrap();
    let cents=|scene:&Value|scene["notes"].as_array().unwrap().iter().find(|n|n["label"]=="Re\u{2080}").unwrap()["cents"].as_f64().unwrap();
    assert!((cents(&after)-cents(&before)-40.0).abs()<1e-8);
    assert_eq!(after["state_cues"][0]["at_us"],timeline["states"][1]["at_us"]);
    let guide=after["guide"]["cells"].as_array().unwrap().iter().find(|n|n["n_per"]==0 && n["n_gen"]==0).unwrap();
    assert!((guide["center"]["y"].as_f64().unwrap()-cents(&after)).abs()<1e-8);
}
