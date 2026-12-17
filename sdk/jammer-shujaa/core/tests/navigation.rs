// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{navigation::{SeekContext,prepare_seek,verify_origin},practice::PracticeRequest,preparation::manifest,Settings};

const SOURCE:&str=include_str!("../../../../Songs/CMajor_Scale_Drill.melosong");
const FIRST:&str="00000000-0000-0000-0000-000000000001";
const SECOND:&str="00000000-0000-0000-0000-000000000002";
fn context()->SeekContext {
    let song=melo_api::parse_song(SOURCE).unwrap();
    SeekContext{range:PracticeRequest{version:1,arrangement:"easy".into(),start_us:0,end_us:song.duration_us,part_id:None},from_request:None,from_manifest:manifest(SOURCE,"easy",Settings::default(),FIRST).unwrap(),from_source_us:1_000_000}
}

#[test]
fn seeking_both_directions_preserves_the_original_range_and_structural_holds() {
    let song=melo_api::parse_song(SOURCE).unwrap();let first=&song.notes[0];
    let at=first.onset_us+first.duration_us/2;
    let prepared=prepare_seek(SOURCE,&context(),at).unwrap();
    let excerpt=melo_api::parse_song(&prepared.prepared.song_json).unwrap();
    let clipped=excerpt.notes.iter().find(|n|n.id==first.id).unwrap();
    assert_eq!(clipped.note.n_per,first.note.n_per);assert_eq!(clipped.note.n_gen,first.note.n_gen);
    assert_eq!(clipped.onset_us,0);assert_eq!(clipped.duration_us,first.duration_us-(at-first.onset_us));
    let next_manifest=manifest(&prepared.prepared.song_json,"easy",Settings{practice:true,..Settings::default()},SECOND).unwrap();
    verify_origin(SOURCE,&prepared.origin,&prepared.prepared.receipt(),&next_manifest).unwrap();
    let again=SeekContext{range:prepared.origin.context.range.clone(),from_request:Some(prepared.prepared.request.clone()),from_manifest:next_manifest,from_source_us:at+10000};
    let backward=prepare_seek(SOURCE,&again,0).unwrap();
    assert_eq!(backward.prepared.request.start_us,0);
    assert_eq!(backward.prepared.request.end_us,song.duration_us);
}

#[test]
fn navigation_rejects_stale_generations_changed_sources_and_invalid_intervals() {
    for target in [-1,melo_api::parse_song(SOURCE).unwrap().duration_us] {assert!(prepare_seek(SOURCE,&context(),target).is_err());}
    let prepared=prepare_seek(SOURCE,&context(),100000).unwrap();
    let stale=manifest(&prepared.prepared.song_json,"easy",Settings{practice:true,..Settings::default()},FIRST).unwrap();
    assert!(verify_origin(SOURCE,&prepared.origin,&prepared.prepared.receipt(),&stale).is_err());
    let mut wrong=context();wrong.from_manifest.song_sha256="0".repeat(64);
    assert!(prepare_seek(SOURCE,&wrong,100000).is_err());
    let mut wrong=context();wrong.from_source_us=wrong.range.end_us+1;
    assert!(prepare_seek(SOURCE,&wrong,100000).is_err());
    let changed=SOURCE.replace("C Major Scale Drill","Changed song");
    assert!(prepare_seek(&changed,&context(),100000).is_err());
}

#[test]
fn completed_seek_record_verifies_the_original_source_and_destination_together() {
    use serde_json::json;
    let prepared=prepare_seek(SOURCE,&context(),100000).unwrap();
    let settings=Settings{practice:true,..Settings::default()};
    let mut game=jammer_shujaa_core::Game::new(&prepared.prepared.song_json,"easy",settings).unwrap();
    game.advance(melo_api::parse_song(&prepared.prepared.song_json).unwrap().duration_us).unwrap();
    let replay=game.replay_json().unwrap();
    let wrapper=json!({"game":serde_json::from_str::<serde_json::Value>(&replay).unwrap(),"practice_receipt":prepared.prepared.receipt(),"seek_origin":prepared.origin,"practice_feedback":jammer_shujaa_core::practice::evaluate(&prepared.prepared.song_json,&replay).unwrap(),"capture_metadata":{
        "version":4,"interruptions":[],"preparation_manifest":manifest(&prepared.prepared.song_json,"easy",settings,SECOND).unwrap(),"playback_generation":SECOND,"sample_rate":48000,"count_in_frames":0,"input_offset_us":0,"plugin_latency_frames":0,"profile_transactions":0,"pitch_update_count":0,"clock_samples_observed":100,"anchors":[],"captures":[],"source_transitions":[{"device_frame":0,"source_frame":0,"running":true}]
    }});
    jammer_shujaa_core::capture::verify_capture(SOURCE,&wrapper.to_string()).unwrap();
    let mut corrupt=wrapper.clone();corrupt["seek_origin"]["source_sha256"]=json!("0".repeat(64));
    assert!(jammer_shujaa_core::capture::verify_capture(SOURCE,&corrupt.to_string()).is_err());
    let mut corrupt=wrapper;corrupt["seek_origin"]["request"]["start_us"]=json!(200000);
    assert!(jammer_shujaa_core::capture::verify_capture(SOURCE,&corrupt.to_string()).is_err());
}
