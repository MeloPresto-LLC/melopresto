// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{capture::verify_capture,Game,Input,Settings};
use serde_json::json;

#[test]
fn streamed_capture_rows_match_original_json_and_reject_missing_or_changed_proof() {
    let(song,wrapper)=receipt();
    let expected=verify_capture(&song,&wrapper.to_string()).unwrap();
    let metadata=&wrapper["capture_metadata"];
    let anchors:std::collections::BTreeMap<_,_>=metadata["anchors"].as_array().unwrap().iter().map(|a|(a[0].as_i64().unwrap(),a[1].as_i64().unwrap())).collect();
    let rows:Vec<_>=metadata["captures"].as_array().unwrap().iter().map(|capture|{
        let before=capture["before_anchor"].as_i64().unwrap();let after=capture["after_anchor"].as_i64().unwrap();
        json!({"capture":capture,"anchors":[[before,anchors[&before]],[after,anchors[&after]]]})
    }).collect();
    let mut header=wrapper.clone();let m=header["capture_metadata"].as_object_mut().unwrap();m.remove("captures");m.remove("anchors");
    let encode=|rows:&[serde_json::Value]|rows.iter().map(|r|format!("{r}\n")).collect::<String>();
    let verify=|rows:&[serde_json::Value],count|jammer_shujaa_core::capture::verify_capture_stream(&song,&header.to_string(),std::io::Cursor::new(encode(rows)),count);
    assert_eq!(verify(&rows,rows.len()).unwrap(),expected);
    assert!(verify(&rows[..1],rows.len()).is_err());
    assert!(verify(&rows,1).is_err());
    let mut changed=rows.clone();changed[0]["capture"]["n_gen"]=json!(0);assert!(verify(&changed,rows.len()).is_err());
    let mut changed=rows.clone();changed[0]["anchors"][1][1]=json!(1);assert!(verify(&changed,rows.len()).is_err(),"Repeated anchor identity must have identical sample data");
    let directory=std::env::temp_dir().join(format!("shujaa-archive-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir(&directory).unwrap();
    let capture_file=directory.join("captures.jsonl");std::fs::write(&capture_file,encode(&rows)).unwrap();
    let game=Game::replay(&song,&wrapper["game"].to_string()).unwrap();
    use sha2::{Digest,Sha256};
    let result=json!({"id":"archive-test","profile_id":"test","song_sha256":format!("{:x}",Sha256::digest(song.as_bytes())),"arrangement":"easy","practice":false,"created":"2026-09-10T00:00:00Z","view":game.view(),"replay":header});
    let archive=directory.join("test.shujaa");
    jammer_shujaa_core::recording::write_draft(&archive,&result.to_string(),&capture_file,rows.len()).unwrap();
    let verified=jammer_shujaa_core::recording::verify(&song,&archive).unwrap();assert_eq!(verified.1,expected);
    let summary:serde_json::Value=serde_json::from_str(&jammer_shujaa_core::recording::summary(&archive).unwrap()).unwrap();
    assert_eq!(summary["id"],"archive-test");assert!(summary["view"].get("judgements").is_none());assert!(summary["replay"]["game"].get("actions").is_none());
    let mut legacy=result.clone();legacy["replay"]=wrapper;
    let legacy_file=directory.join("old.json");std::fs::write(&legacy_file,legacy.to_string()).unwrap();
    assert_eq!(jammer_shujaa_core::recording::verify(&song,&legacy_file).unwrap().1,expected);
    assert!(jammer_shujaa_core::recording::write_draft(&archive,&result.to_string(),&capture_file,rows.len()).is_err(),"Never replace an existing recording");
    let changed_file=directory.join("changed.shujaa");std::fs::write(&capture_file,encode(&changed)).unwrap();
    jammer_shujaa_core::recording::write_draft(&changed_file,&result.to_string(),&capture_file,rows.len()).unwrap();
    assert!(jammer_shujaa_core::recording::verify(&song,&changed_file).is_err(),"Fresh archive hashes cannot make altered capture proof valid");
    let failed_file=directory.join("failed.shujaa");
    assert!(jammer_shujaa_core::recording::write_draft(&failed_file,&result.to_string(),&capture_file,rows.len()+1).is_err());
    assert!(!failed_file.exists(),"Failed draft must not publish a partial recording");
    std::fs::remove_dir_all(directory).unwrap();
}

fn receipt()->(String,serde_json::Value){
    let song=melo_api::import_v2_song_json(include_str!("../../../../Libraries/melo/crates/melo-api/tests/fixtures/song-v2/CMajor_Scale_Drill.melosong"),"scale").unwrap();
    let mut game=Game::new(&song,"easy",Settings::default()).unwrap();
    game.input(Input::NoteOn{sequence:1,voice:1,at_us:0,n_per:1,n_gen:-2,state_revision:1}).unwrap();
    game.input(Input::NoteOff{sequence:2,voice:1,at_us:500_000}).unwrap();
    game.advance(melo_api::parse_song(&song).unwrap().duration_us).unwrap();
    let captures=(0..2).map(|index|{
        let host=1_000_000_000+index*500_000_000i64;
        json!({"source_sequence":index+1,"source_ns":host+1_000_000,"received_host_ns":host+2_000_000,"peer_minus_host_ns":1_000_000,"uncertainty_ns":1_000_000,"estimate_at_ns":host-100_000_000,"host_ns":host,"performance_us":index*500_000,"before_anchor":host,"after_anchor":host,"on":index==0,"voice":1,"n_per":1,"n_gen":-2,"state_revision":1})
    }).collect::<Vec<_>>();
    let wrapper=json!({"game":serde_json::from_str::<serde_json::Value>(&game.replay_json().unwrap()).unwrap(),"capture_metadata":{
        "version":3,"source_transitions":[{"device_frame":0,"source_frame":0,"running":true}],"preparation_manifest":jammer_shujaa_core::preparation::manifest(&song,"easy",Settings::default(),"00000000-0000-0000-0000-000000000001").unwrap(),"playback_generation":"00000000-0000-0000-0000-000000000001","sample_rate":48000,"count_in_frames":0,"input_offset_us":0,"plugin_latency_frames":0,"profile_transactions":0,"pitch_update_count":0,"clock_samples_observed":3000,"anchors":[[1_000_000_000i64,0],[1_500_000_000i64,24000]],"captures":captures
    }});
    (song,wrapper)
}

fn wait_receipt(late_second_note:bool)->(String,serde_json::Value) {
    let (original,_)=receipt();let mut value:serde_json::Value=serde_json::from_str(&original).unwrap();
    let mut notes=value["notes"].as_array().unwrap()[..2].to_vec();
    for note in &mut notes {note["onset_us"]=json!(0);note["duration_us"]=json!(250000);}
    let ids=notes.iter().map(|n|n["id"].clone()).collect::<Vec<_>>();
    value["notes"]=json!(notes);value["arrangements"]=json!([{"id":"easy","name":"Chord","level":"easy","event_ids":ids}]);
    let song=value.to_string();let settings=Settings{practice:true,..Settings::default()};
    let mut game=Game::new(&song,"easy",settings).unwrap();let plan=game.wait_plan(48000,48000,0).unwrap();
    assert_eq!(plan.gates.len(),1);assert_eq!(plan.gates[0].event_ids.len(),2);
    let second_host=if late_second_note{3_010_000_000i64}else{2_300_000_000};
    let events=[(2_200_000_000i64,0,true,0usize),(second_host,if late_second_note{10000}else{0},true,1),(3_250_000_000,250000,false,0),(3_260_000_000,260000,false,1)];
    let mut captures=Vec::new();let mut anchors=Vec::new();
    for (index,(host,at,on,note_index)) in events.into_iter().enumerate() {
        let sequence=index as u64+1;let voice=note_index as u64+1;
        let n_per=notes[note_index]["note"]["n_per"].as_i64().unwrap() as i32;let n_gen=notes[note_index]["note"]["n_gen"].as_i64().unwrap() as i32;
        game.input(if on {Input::NoteOn{sequence,voice,at_us:at,n_per,n_gen,state_revision:1}}else{Input::NoteOff{sequence,voice,at_us:at}}).unwrap();
        if index==0 {assert!(!game.wait_ready(&plan.gates[0]).unwrap(),"One note cannot release the entire chord");}
        if index==1 {assert!(game.wait_ready(&plan.gates[0]).unwrap());}
        anchors.push(json!([host,(host-1_000_000_000)*48000/1_000_000_000]));
        captures.push(json!({"source_sequence":sequence,"source_ns":host,"received_host_ns":host+2_000_000,"peer_minus_host_ns":0,"uncertainty_ns":1_000_000,"estimate_at_ns":host-100_000_000,"host_ns":host,"performance_us":at,"before_anchor":host,"after_anchor":host,"on":on,"voice":voice,"n_per":n_per,"n_gen":n_gen,"state_revision":1}));
    }
    game.advance(melo_api::parse_song(&song).unwrap().duration_us).unwrap();
    assert_eq!(game.view().score_milli,0);
    let generation="00000000-0000-0000-0000-000000000001";
    let wrapper=json!({"game":serde_json::from_str::<serde_json::Value>(&game.replay_json().unwrap()).unwrap(),"practice_feedback":jammer_shujaa_core::practice::evaluate_assisted(&song,&game.replay_json().unwrap(),true).unwrap(),"capture_metadata":{
        "version":3,"preparation_manifest":jammer_shujaa_core::preparation::manifest(&song,"easy",settings,generation).unwrap(),"playback_generation":generation,"sample_rate":48000,"count_in_frames":48000,"input_offset_us":0,"plugin_latency_frames":0,"profile_transactions":0,"pitch_update_count":0,"clock_samples_observed":100,"anchors":anchors,"captures":captures,"wait_plan":plan,
        "source_transitions":[{"device_frame":0,"source_frame":0,"running":true},{"device_frame":48000,"source_frame":48000,"running":false},{"device_frame":96000,"source_frame":48000,"running":true}]
    }});
    (song,wrapper)
}

#[test]
fn wait_receipts_preserve_chord_capture_and_reject_resuming_before_every_note() {
    let (song,wrapper)=wait_receipt(false);let proof=verify_capture(&song,&wrapper.to_string()).unwrap();assert_eq!(proof.scored_inputs,4);
    let (song,wrapper)=wait_receipt(true);let error=verify_capture(&song,&wrapper.to_string()).unwrap_err();assert!(error.contains("before every required structural note"),"{error}");
}

#[test]
fn waits_are_practice_only_and_calibration_and_speed_define_the_source_boundary() {
    let (song,_)=receipt();let game=Game::new(&song,"easy",Settings::default()).unwrap();assert!(game.wait_plan(48000,48000,0).is_err());
    let game=Game::new(&song,"easy",Settings{practice:true,speed_milli:500}).unwrap();
    let plan=game.wait_plan(48000,48000,1500).unwrap();assert_eq!(plan.gates[0].source_frame,48072);
    assert!(game.wait_plan(48000,0,-500000).is_err());
}

#[test]
fn assisted_timing_cannot_claim_mastery_in_saved_feedback_or_adaptive_policy() {
    let (song,wrapper)=wait_receipt(false);
    let feedback=jammer_shujaa_core::practice::evaluate_assisted(&song,&wrapper["game"].to_string(),true).unwrap();
    assert!(feedback.timing_assisted);assert!(!feedback.mastered);
    let mut progress=jammer_shujaa_core::practice::AdaptiveProgress::default();
    assert!(progress.record(&feedback,2,&Default::default()).is_err());
    let mut corrupt=wrapper;corrupt["practice_feedback"]["mastered"]=json!(true);
    assert!(verify_capture(&song,&corrupt.to_string()).unwrap_err().contains("assistance mode"));
}

#[test]
fn original_captures_match_scoring_without_retaining_idle_clock_samples(){
    let(song,wrapper)=receipt();let proof=verify_capture(&song,&wrapper.to_string()).unwrap();
    assert_eq!(proof.captures,2);assert_eq!(proof.scored_inputs,2);assert_eq!(proof.retained_anchors,2);
}

#[test]
fn manual_resume_requires_fresh_generation_exact_source_and_matching_actions() {
    let (song,mut wrapper)=receipt();
    let mut game=Game::new(&song,"easy",Settings::default()).unwrap();
    game.input(Input::NoteOn{sequence:1,voice:1,at_us:0,n_per:1,n_gen:-2,state_revision:1}).unwrap();
    game.suspend(250_000).unwrap();game.resume().unwrap();
    game.input(Input::NoteOn{sequence:2,voice:2,at_us:250_000,n_per:1,n_gen:-2,state_revision:1}).unwrap();
    game.input(Input::NoteOff{sequence:3,voice:2,at_us:500_000}).unwrap();
    game.advance(melo_api::parse_song(&song).unwrap().duration_us).unwrap();
    wrapper["game"]=serde_json::from_str(&game.replay_json().unwrap()).unwrap();
    let metadata=&mut wrapper["capture_metadata"];
    metadata["version"]=json!(4);
    metadata["source_transitions"]=json!([{"device_frame":0,"source_frame":0,"running":true},{"device_frame":12000,"source_frame":12000,"running":false},{"device_frame":60000,"source_frame":12000,"running":true}]);
    let generation="00000000-0000-0000-0000-000000000002";
    metadata["interruptions"]=json!([{"capture_index":1,"at_us":250000,"pause_device_frame":12000,"capture_frontier_frame":12100,"resume_device_frame":60000,"playback_generation":generation,"preparation_manifest":jammer_shujaa_core::preparation::manifest(&song,"easy",Settings::default(),generation).unwrap()}]);
    let template=metadata["captures"][0].clone();
    metadata["captures"]=json!([]);metadata["anchors"]=json!([]);
    for (host,frame,at,on,voice,sequence) in [(1_000_000_000i64,0,0,true,1,1),(2_250_000_000,60000,250000,true,2,1),(2_500_000_000,72000,500000,false,2,2)] {
        let mut capture=template.clone();
        for (name,value) in [("source_sequence",sequence),("source_ns",host+1_000_000),("received_host_ns",host+2_000_000),("estimate_at_ns",host-100_000_000),("host_ns",host),("performance_us",at),("before_anchor",host),("after_anchor",host),("voice",voice)] {capture[name]=json!(value);}
        capture["on"]=json!(on);metadata["captures"].as_array_mut().unwrap().push(capture);metadata["anchors"].as_array_mut().unwrap().push(json!([host,frame]));
    }
    for version in [4,5,6] {
    let mut wrapper=wrapper.clone();
    if version>=5 {
        let parsed=melo_api::parse_song(&song).unwrap();
        let actual=jammer_shujaa_core::states::PerformedState::from_song(&parsed,0).unwrap();
        wrapper["game"]["actions"].as_array_mut().unwrap().insert(0,json!({"kind":"state","at_us":-100000,"performed_revision":1,"matching_revisions":[1],"gesture":false}));
        let m=&mut wrapper["capture_metadata"];m["version"]=json!(version);
        m["initial_performed_state"]=json!(actual);
        m["interruptions"][0]["prepared_state"]=json!(actual);
        if version==6 {
            m["display_offset_us"]=json!(0);m["calibration"]=json!(null);
            m["plugin_id"]=json!("/plugins/Synth.vst3");m["plugin_state_sha256"]=json!("a".repeat(64));
            m["route"]=json!({"plugin_id":"/plugins/Synth.vst3","phone_instance":"persistent-phone","phone_audio":{"device_id":3,"rate":48000,"buffer":192},"mac_audio":{"uid":"speakers","rate":48000,"buffer":512},"display":{"id":"screen","scale":2},"plugin_state_sha256":"a".repeat(64),"plugin_latency_frames":0});
        }
        let mut corrupt=wrapper.clone();corrupt["capture_metadata"]["interruptions"][0]["prepared_state"]["snapshot"]["tuning"]["generator_cents"]=json!(720);
        assert!(verify_capture(&song,&corrupt.to_string()).is_err());
    }
    assert_eq!(verify_capture(&song,&wrapper.to_string()).unwrap().scored_inputs,3);
    for (field,value) in [("at_us",json!(250001)),("resume_device_frame",json!(59999)),("capture_index",json!(2)),("playback_generation",json!("00000000-0000-0000-0000-000000000001"))] {
        let mut corrupt=wrapper.clone();corrupt["capture_metadata"]["interruptions"][0][field]=value;
        assert!(verify_capture(&song,&corrupt.to_string()).is_err(),"Changing {field} must fail");
    }
    let mut corrupt=wrapper;corrupt["capture_metadata"]["interruptions"]=json!([]);
    assert!(verify_capture(&song,&corrupt.to_string()).is_err());
    }

}

#[test]
fn changed_clock_note_or_scoring_data_fails_capture_verification(){
    let(song,wrapper)=receipt();
    for (field,value) in [("source_ns",json!(1)),("performance_us",json!(50)),("n_gen",json!(0)),("uncertainty_ns",json!(6_000_000))] {
        let mut corrupt=wrapper.clone();corrupt["capture_metadata"]["captures"][0][field]=value;
        assert!(verify_capture(&song,&corrupt.to_string()).is_err(),"Changing {field} must not verify");
    }
    let mut corrupt=wrapper.clone();corrupt["capture_metadata"]["preparation_manifest"]["arrangement"]="changed".into();
    assert!(verify_capture(&song,&corrupt.to_string()).is_err());
    let mut corrupt=wrapper;corrupt["capture_metadata"]["anchors"][1][1]=0.into();
    assert!(verify_capture(&song,&corrupt.to_string()).is_err());
}
