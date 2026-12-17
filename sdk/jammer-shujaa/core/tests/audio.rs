// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::audio::audio_plan;
#[test]
fn separate_target_stems_follow_the_guide_while_mixed_stems_remain_honest() {
    let mut song:serde_json::Value=serde_json::from_str(include_str!("../../../../Songs/demos/Re_Mode_Trio.melosong")).unwrap();
    let stem=|name:&str,parts:Vec<&str>|serde_json::json!({"relative_path":format!("audio/{name}.ogg"),"sha256":"a".repeat(64),"offset_us":0,"license":"CC0-1.0","part_ids":parts});
    song["backing"]=serde_json::json!([stem("upper",vec!["upper"]),stem("middle",vec!["middle"]),stem("lower",vec!["lower"])]);
    let muted=audio_plan(&song.to_string(),"easy",1000,false,48000).unwrap();
    assert_eq!(muted.backing.iter().map(|b|b.relative_path.as_str()).collect::<Vec<_>>(),vec!["audio/middle.ogg","audio/lower.ogg"]);
    assert_eq!(muted.events.iter().filter(|e|e.kind==1).count(),4,"Muted stems must not reappear as synthesized accompaniment");
    assert_eq!(audio_plan(&song.to_string(),"easy",1000,true,48000).unwrap().backing.len(),3);
    assert!(audio_plan(&song.to_string(),"hard",1000,false,48000).unwrap().backing.is_empty());
    song["backing"]=serde_json::json!([stem("mixed",vec!["upper","middle"]),stem("lower",vec!["lower"])]);
    assert_eq!(audio_plan(&song.to_string(),"easy",1000,false,48000).unwrap().backing.len(),2,"An inseparable stem containing accompaniment remains audible");
    assert_eq!(audio_plan(&song.to_string(),"medium",1000,false,48000).unwrap().backing.len(),1,"A stem can be muted when all its parts are targets");
    song["backing"]=serde_json::json!([stem("full",vec![])]);
    assert_eq!(audio_plan(&song.to_string(),"hard",1000,false,48000).unwrap().backing.len(),1,"Unknown part coverage is never an isolation claim");
}
#[test]
fn recorded_backing_offsets_scale_once_and_covered_parts_are_not_synthesized_twice() {
    let mut song:serde_json::Value=serde_json::from_str(include_str!("../../../../Songs/demos/Re_Mode_Trio.melosong")).unwrap();
    let part=song["parts"][0]["id"].clone();
    song["backing"]=serde_json::json!([{"relative_path":"audio/stem.ogg","sha256":"a".repeat(64),"offset_us":-500000,"license":"CC0-1.0","part_ids":[part]}]);
    let plan=serde_json::to_value(audio_plan(&song.to_string(),"hard",500,true,48000).unwrap()).unwrap();
    assert_eq!(plan["backing"][0]["speed_milli"],500);
    assert_eq!(plan["backing"][0]["start_frame"].as_i64().unwrap(),plan["count_in_frames"].as_i64().unwrap()-48000);
    assert_eq!(plan["events"].as_array().unwrap().iter().filter(|e|e["kind"]==1).count(),14,"Count-in plus the two uncovered voices");
    song["backing"][0]["part_ids"]=serde_json::json!([]);
    let full=audio_plan(&song.to_string(),"hard",1000,true,48000).unwrap();
    assert_eq!(full.events.iter().filter(|e|e.kind==1).count(),4,"An unpartitioned recording is the complete mix");
}
#[test]
fn held_note_retuning_and_atomic_profiles_follow_authored_state_changes() {
    let source=include_str!("../../../../Libraries/melo/crates/melo-api/tests/fixtures/song-v2/CMajor_Scale_Drill.melosong");
    let mut song:serde_json::Value=serde_json::from_str(&melo_api::import_v2_song_json(source,"scale").unwrap()).unwrap();
    song["notes"][0]["duration_us"]=1_500_000.into();
    let mut changed=song["state_map"][0].clone();
    changed["at_us"]=500_000.into();changed["revision"]=2.into();
    changed["source_at"]=serde_json::json!({"numerator":3,"denominator":16});
    let mut configuration=song["configuration_history"][0].clone();configuration["at"]=changed["source_at"].clone();configuration["configuration"]["generator_cents"]=720.into();
    song["configuration_history"].as_array_mut().unwrap().push(configuration);
    song["state_map"].as_array_mut().unwrap().push(changed);
    let mut restored=song["state_map"][0].clone();
    restored["at_us"]=1_000_000.into();restored["revision"]=3.into();restored["source_at"]=serde_json::json!({"numerator":3,"denominator":8});
    let mut configuration=song["configuration_history"][0].clone();configuration["at"]=restored["source_at"].clone();song["configuration_history"].as_array_mut().unwrap().push(configuration);
    song["state_map"].as_array_mut().unwrap().push(restored);
    let plan=serde_json::to_value(audio_plan(&song.to_string(),"easy",1000,true,48000).unwrap()).unwrap();
    let profiles=plan["tuning_profiles"].as_array().expect("Complete profiles must be scheduled");
    assert_eq!(profiles.len(),4,"Instantiation, playback start, and both authored changes");
    assert!(profiles.iter().all(|p|p["points"].as_array().unwrap().len()==26));
    let mut receiver=melo_vst3::profile::Vst3ProfileReceiver::default();
    for profile in profiles {
        let points:Vec<_>=profile["points"].as_array().unwrap().iter().map(|p|melo_vst3::profile::ProfileParameterPoint{param_id:p["id"].as_u64().unwrap() as u32,sample_offset:0,normalized:p["value"].as_f64().unwrap()}).collect();
        receiver.apply_block(&points).expect("The actual native profile receiver must accept the serialized transaction");
    }
    let at=plan["count_in_frames"].as_i64().unwrap()+24000;
    let fallback=plan["pitch_updates"].as_array().unwrap();
    let held=fallback.iter().find(|e|e["frame"]==at && e["note_id"]==5).expect("The sustained first Do needs retuning");
    assert_eq!(held["pitch_or_type"],2);
    assert!((held["value"].as_f64().unwrap()-(0.5-40.0/24000.0)).abs()<1e-10);
    let restored=fallback.iter().find(|e|e["frame"]==at+24000 && e["note_id"]==5).expect("Returning to the initial tuning must clear the previous offset");
    assert_eq!(restored["value"],0.5);
    assert_eq!(plan["events"].as_array().unwrap().iter().filter(|e|e["kind"]==1 && e["note_id"]==5).count(),1,"Retuning must not restrike");
}
#[test]
fn audio_plan_uses_kernel_pitches_and_scales_count_in_and_notes_once() {
    let source=include_str!("../../../../Libraries/melo/crates/melo-api/tests/fixtures/song-v2/CMajor_Scale_Drill.melosong");
    let song=melo_api::import_v2_song_json(source,"scale").unwrap();
    let guide=audio_plan(&song,"easy",1000,true,48000).unwrap();
    assert_eq!(guide.events.iter().filter(|e|e.kind==1).count(),17);
    assert_eq!(guide.events[0].pitch_or_type,60);
    assert!(guide.events[0].tuning_cents.abs()<1e-6);
    // Every note-on states its note's generators from Re, and nothing else does. The count-in sounds the tonic, Do: two generators below Re.
    assert_eq!(guide.events[0].generators_from_re,Some(-2));
    assert!(guide.events.iter().all(|e|e.generators_from_re.is_some()==(e.kind==1)));
    assert!(guide.events.iter().filter(|e|e.kind==1).all(|e|(-3..=3).contains(&e.generators_from_re.unwrap())),"A scale of white notes holds natural notes only");
    let backing=audio_plan(&song,"easy",1000,false,48000).unwrap();
    assert_eq!(backing.events.iter().filter(|e|e.kind==1).count(),4);
    let slow=audio_plan(&song,"easy",500,true,48000).unwrap();
    assert_eq!(slow.count_in_frames,guide.count_in_frames*2);
    for (a,b) in guide.events.iter().zip(&slow.events) {assert!((b.frame-2*a.frame).abs()<=1);}
}
