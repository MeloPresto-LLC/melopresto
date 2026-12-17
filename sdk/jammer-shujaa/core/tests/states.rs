// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{Game,Settings,Input,Grade,states};
fn source()->String {
    let mut value:serde_json::Value=serde_json::from_str(include_str!("../../../../Songs/CMajor_Scale_Drill.melosong")).unwrap();
    value["notes"][0]["duration_us"]=1_500_000.into();
    value["arrangements"][0]["event_ids"]=serde_json::json!([value["notes"][0]["id"]]);
    let at=serde_json::json!({"numerator":3,"denominator":16});
    let mut changed=value["state_map"][0].clone();changed["at_us"]=500_000.into();changed["source_at"]=at.clone();changed["revision"]=2.into();changed["require_gesture"]=true.into();
    let mut configuration=value["configuration_history"][0].clone();configuration["at"]=at;configuration["configuration"]["generator_cents"]=720.into();
    value["configuration_history"].as_array_mut().unwrap().push(configuration);
    value["state_map"].as_array_mut().unwrap().push(changed);
    melo_api::song_validate_json(&value.to_string()).unwrap()
}
#[test]
fn performer_revision_does_not_make_a_wrong_tuning_match_the_song() {
    let source=source();let song=melo_api::parse_song(&source).unwrap();
    let mut actual=states::PerformedState::from_song(&song,1).unwrap();
    actual.snapshot.revision=87;actual.snapshot.effective_sequence=9;
    assert_eq!(states::matching_revisions(&source,&actual).unwrap(),vec![2]);
    actual.snapshot.tuning.reference_tone_hz=400.0;
    assert!(states::matching_revisions(&source,&actual).unwrap().is_empty());
}
#[test]
fn held_duration_counts_only_time_in_the_required_state_and_replays() {
    let source=source();let song=melo_api::parse_song(&source).unwrap();let note=&song.notes[0];
    let mut game=Game::new(&source,"easy",Settings::default()).unwrap();
    game.state_change(-100000,1,vec![1],false).unwrap();
    game.input(Input::NoteOn{sequence:1,voice:1,at_us:0,n_per:note.note.n_per,n_gen:note.note.n_gen,state_revision:1}).unwrap();
    game.state_change(750000,2,vec![2],true).unwrap();
    game.advance(1500000).unwrap();
    assert_eq!(game.view().score_milli,141666,"Only 1.25 of the 1.5 held seconds are in the correct state");
    assert!(game.view().state_judgements.iter().any(|j|j.grade==Grade::Miss));
    assert_eq!(Game::replay(&source,&game.replay_json().unwrap()).unwrap().view(),game.view());
}
#[test]
fn state_gesture_has_no_free_note_points_and_cannot_duplicate_a_hit() {
    let source=source();let mut game=Game::new(&source,"easy",Settings::default()).unwrap();
    game.state_change(-100000,1,vec![1],false).unwrap();
    game.state_change(500000,2,vec![2],true).unwrap();
    assert_eq!(game.view().score_milli,0);
    assert_eq!(game.view().state_judgements.len(),1);
    assert_eq!(game.view().state_judgements[0].grade,Grade::Perfect);
    assert!(game.state_change(500000,2,vec![2],true).is_err());
}

#[test]
fn resumed_hold_uses_the_current_required_state_without_another_onset() {
    let source=source();let song=melo_api::parse_song(&source).unwrap();let note=&song.notes[0];
    let mut game=Game::new(&source,"easy",Settings::default()).unwrap();game.state_change(-100000,1,vec![1],false).unwrap();
    game.input(Input::NoteOn{sequence:1,voice:1,at_us:0,n_per:note.note.n_per,n_gen:note.note.n_gen,state_revision:1}).unwrap();
    game.state_change(500000,2,vec![2],true).unwrap();game.suspend(600000).unwrap();game.resume().unwrap();
    game.input(Input::NoteOn{sequence:2,voice:2,at_us:700000,n_per:note.note.n_per,n_gen:note.note.n_gen,state_revision:2}).unwrap();game.advance(1500000).unwrap();
    assert_eq!(game.view().score_milli,146666);assert_eq!(game.view().judgements.len(),1);
    assert_eq!(Game::replay(&source,&game.replay_json().unwrap()).unwrap().view(),game.view());
}

#[test]
fn saved_state_capture_recomputes_matches_and_rejects_unperformed_changes() {
    use serde_json::json;
    let source=source();let song=melo_api::parse_song(&source).unwrap();let note=&song.notes[0];let settings=Settings::default();
    let initial=states::PerformedState::from_song(&song,0).unwrap();let mut next=states::PerformedState::from_song(&song,1).unwrap();next.snapshot.effective_sequence=2;
    let mut game=Game::new(&source,"easy",settings).unwrap();game.state_change(-100000,1,vec![1],false).unwrap();
    game.input(Input::NoteOn{sequence:1,voice:1,at_us:0,n_per:note.note.n_per,n_gen:note.note.n_gen,state_revision:1}).unwrap();
    game.state_change(500000,2,vec![2],true).unwrap();game.input(Input::NoteOff{sequence:2,voice:1,at_us:1500000}).unwrap();game.advance(song.duration_us).unwrap();
    let mut captures=vec![];let mut anchors=vec![];
    for(sequence,at,content)in[(1,0,json!({"on":true,"voice":1,"n_per":note.note.n_per,"n_gen":note.note.n_gen,"state_revision":1})),(2,500000,json!({"state":next,"gesture":true})),(3,1500000,json!({"on":false,"voice":1}))] {
        let host=1_000_000_000i64+at*1000;
        let mut capture=json!({"source_sequence":sequence,"source_ns":host,"received_host_ns":host+2_000_000,"peer_minus_host_ns":0,"uncertainty_ns":1_000_000,"estimate_at_ns":host-100_000_000,"host_ns":host,"performance_us":at,"before_anchor":host,"after_anchor":host});
        capture.as_object_mut().unwrap().extend(content.as_object().unwrap().clone());captures.push(capture);anchors.push(json!([host,at*48000/1_000_000]));
    }
    let generation="00000000-0000-0000-0000-000000000001";
    let wrapper=json!({"game":serde_json::from_str::<serde_json::Value>(&game.replay_json().unwrap()).unwrap(),"capture_metadata":{"version":5,"initial_performed_state":initial,"interruptions":[],"preparation_manifest":jammer_shujaa_core::preparation::manifest(&source,"easy",settings,generation).unwrap(),"playback_generation":generation,"sample_rate":48000,"count_in_frames":0,"input_offset_us":0,"plugin_latency_frames":0,"profile_transactions":0,"pitch_update_count":0,"clock_samples_observed":100,"anchors":anchors,"captures":captures,"source_transitions":[{"device_frame":0,"source_frame":0,"running":true}]}});
    for version in [5,6] {
    let mut wrapper=wrapper.clone();
    if version==6 {
        let m=&mut wrapper["capture_metadata"];
        m["version"]=json!(6);m["display_offset_us"]=json!(0);m["calibration"]=json!(null);
        m["plugin_id"]=json!("/plugins/Synth.vst3");m["plugin_state_sha256"]=json!("a".repeat(64));
        m["route"]=json!({"plugin_id":"/plugins/Synth.vst3","phone_instance":"persistent-phone","phone_audio":{"device_id":3,"rate":48000,"buffer":192},"mac_audio":{"uid":"speakers","rate":48000,"buffer":512},"display":{"id":"screen","scale":2},"plugin_state_sha256":"a".repeat(64),"plugin_latency_frames":0});
    }
    let receipt=jammer_shujaa_core::capture::verify_capture(&source,&wrapper.to_string()).unwrap();assert_eq!(receipt.captures,3);assert_eq!(receipt.scored_inputs,2);
    let mut corrupt=wrapper.clone();corrupt["capture_metadata"]["captures"][1]["state"]["snapshot"]["tuning"]["generator_cents"]=700.into();
    assert!(jammer_shujaa_core::capture::verify_capture(&source,&corrupt.to_string()).is_err());
    let mut corrupt=wrapper.clone();corrupt["capture_metadata"]["captures"][1]["gesture"]=false.into();
    assert!(jammer_shujaa_core::capture::verify_capture(&source,&corrupt.to_string()).is_err());
    let mut corrupt=wrapper;corrupt["capture_metadata"]["captures"][2]["source_sequence"]=4.into();
    assert!(jammer_shujaa_core::capture::verify_capture(&source,&corrupt.to_string()).is_err());
    }

}

#[test]
fn live_state_feedback_changes_at_the_authored_boundary() {
    let source=source();let mut game=Game::new(&source,"easy",Settings::default()).unwrap();
    assert_eq!(game.performed_state_matches(),None);
    game.state_change(-100000,1,vec![1],false).unwrap();
    assert_eq!(game.performed_state_matches(),Some(true));
    game.advance(500000).unwrap();assert_eq!(game.performed_state_matches(),Some(false));
    game.state_change(510000,2,vec![2],true).unwrap();assert_eq!(game.performed_state_matches(),Some(true));
}

#[test]
fn a_key_change_made_by_hand_moves_the_reference_pitch_by_its_interval() {
    use states::{LatticeInterval, PerformedState, PitchName, ReferenceIdentity};
    let source=include_str!("../../../apps/jammer-shujaa/desktop/src/desktopMain/resources/songs/Choral_Do_Four_Parts.melosong");
    let song=melo_api::parse_song(source).unwrap();
    let before=PerformedState::from_song(&song,0).unwrap();
    let a4=PitchName{step:'A',alter:0,octave:4};
    assert_eq!(before.reference,ReferenceIdentity{initial:a4.clone(),displacement:LatticeInterval{n_per:0,n_gen:0}});
    assert_eq!(before.snapshot.tuning.reference_tone_hz,440.0);
    // Shift, Do0, So0: the Reference Pitch rises one generator (700 cents).
    let moved=|hz:f64|{let mut snapshot=before.snapshot.clone();snapshot.tuning.reference_tone_hz=hz;snapshot.revision+=1;snapshot.effective_sequence+=1;snapshot};
    let fifth_up=f64::from((440.0_f64*2f64.powf(700.0/1200.0)) as f32);
    let after=before.after_key_change(moved(fifth_up),0,1).unwrap();
    assert_eq!(after.reference,ReferenceIdentity{initial:a4.clone(),displacement:LatticeInterval{n_per:0,n_gen:1}});
    assert_eq!((after.tonic,after.mode.as_str()),(before.tonic,before.mode.as_str()));
    assert_eq!(after.snapshot.tuning.reference_tone_hz,fifth_up);
    // A second change adds to the first; the path is kept, not folded.
    let back=after.after_key_change(moved(440.0),0,-1).unwrap();
    assert_eq!(back.reference.displacement,LatticeInterval{n_per:0,n_gen:0});
    let octave=after.after_key_change(moved(fifth_up*2.0),1,0).unwrap();
    assert_eq!(octave.reference.displacement,LatticeInterval{n_per:1,n_gen:1});
    // The stated interval must be the interval the phone's sound moved by.
    assert!(before.after_key_change(moved(fifth_up),0,2).unwrap_err().contains("interval"));
    assert!(before.after_key_change(moved(440.0),0,1).is_err());
    // A key change changes the Reference Pitch and nothing else.
    let mut retuned=moved(fifth_up);retuned.tuning.generator_cents=702.0;
    assert!(before.after_key_change(retuned,0,1).is_err());
    // The written form is the Kernel's shape for a Reference Pitch identity.
    let written=serde_json::to_value(&after).unwrap();
    assert_eq!(written["reference"],serde_json::json!({"initial":{"step":"A","alter":0,"octave":4},"displacement":{"nPer":0,"nGen":1}}));
    // A state that does not say which pitch its Reference Pitch is cannot be read.
    let mut unnamed=written.clone();unnamed.as_object_mut().unwrap().remove("reference");
    assert!(serde_json::from_value::<PerformedState>(unnamed).is_err());
}
