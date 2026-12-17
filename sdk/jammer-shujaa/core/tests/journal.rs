// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{Game,Settings,practice::*,journal::*};
use serde_json::{json,Value};

fn fixture(progress:Option<AdaptiveProgress>)->(String,PracticeRequest,String,AdaptiveDecision) {
    let source=melo_api::import_v2_song_json(include_str!("../../../../Libraries/melo/crates/melo-api/tests/fixtures/song-v2/CMajor_Scale_Drill.melosong"),"journal").unwrap();
    let doc=melo_api::parse_song(&source).unwrap();
    let request=PracticeRequest{version:1,arrangement:"easy".into(),start_us:0,end_us:doc.duration_us,part_id:None};
    let prepared=prepare(&source,&request).unwrap();let settings=Settings{practice:true,..Settings::default()};
    let mut game=Game::new(&prepared.song_json,"easy",settings).unwrap();game.advance(doc.duration_us).unwrap();
    let replay=game.replay_json().unwrap();let decision=next_selection(&source,&request,&replay,progress).unwrap();
    let generation="00000000-0000-0000-0000-000000000001";
    let wrapper=json!({"game":serde_json::from_str::<Value>(&replay).unwrap(),"practice_receipt":prepared.receipt(),"practice_feedback":evaluate(&prepared.song_json,&replay).unwrap(),"practice_adaptation":decision,"capture_metadata":{
        "version":3,"preparation_manifest":jammer_shujaa_core::preparation::manifest(&prepared.song_json,"easy",settings,generation).unwrap(),"playback_generation":generation,"sample_rate":48000,"count_in_frames":48000,"input_offset_us":0,"plugin_latency_frames":0,"profile_transactions":0,"pitch_update_count":0,"clock_samples_observed":100,"anchors":[],"captures":[],"source_transitions":[{"device_frame":0,"source_frame":0,"running":true}]
    }});
    (source,request,wrapper.to_string(),decision)
}

#[test]
fn reconstructs_progress_from_verified_records_in_any_load_order() {
    let(source,request,first,decision)=fixture(None);let(_,_,second,next)=fixture(Some(decision.after));
    let mut journal=Journal::new(&source,"player").unwrap();
    journal.add("second","player",2000,&second).unwrap();journal.add("first","player",1000,&first).unwrap();
    let view=journal.view().unwrap();assert_eq!(view.attempts.len(),2);assert_eq!(view.sections[0].attempt_count,2);
    let resumed=journal.resume(&request).unwrap().unwrap();assert_eq!(resumed.progress,next.after);assert_eq!(resumed.request,next.next_request);
    let mut reopened=Journal::new(&source,"player").unwrap();
    reopened.add("first","player",1000,&first).unwrap();reopened.add("second","player",2000,&second).unwrap();
    assert_eq!(journal.view().unwrap(),reopened.view().unwrap());
}

#[test]
fn excludes_other_profiles_corrupt_captures_duplicates_and_unlinked_progress() {
    let(source,request,first,decision)=fixture(None);let(_,_,second,_)=fixture(Some(decision.after));
    let mut journal=Journal::new(&source,"player").unwrap();
    assert!(journal.add("wrong","another-player",1000,&first).is_err());
    let mut corrupt:Value=serde_json::from_str(&first).unwrap();corrupt["capture_metadata"]["version"]=json!(2);
    assert!(journal.add("corrupt","player",1000,&corrupt.to_string()).is_err());
    journal.add("second","player",2000,&second).unwrap();assert!(journal.resume(&request).unwrap().is_none());
    assert!(!journal.view().unwrap().sections[0].issues.is_empty());
    journal.add("first","player",1000,&first).unwrap();assert!(journal.resume(&request).unwrap().is_some());
    assert!(journal.add("first","player",1000,&first).is_err());
}

#[test]
fn missed_note_review_uses_canonical_names_parts_and_authored_section_requests() {
    let(source,request,wrapper,_)=fixture(None);let review=review(&source,&wrapper).unwrap();
    assert!(!review.notes.is_empty());assert_eq!(review.notes[0].retry,request);
    assert!(!review.notes[0].label.is_empty());assert!(!review.notes[0].part_name.is_empty());
    assert_eq!(review.notes[0].reason,"Missed note");
}
