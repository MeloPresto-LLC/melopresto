// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::calibration::{estimate, Calibration, Route};
use serde_json::json;

fn route()->Route {serde_json::from_value(json!({"plugin_id":"/plugins/Synth.vst3","phone_instance":"persistent-phone","phone_audio":{"device_id":3,"rate":48000,"buffer":192},"mac_audio":{"uid":"speakers","rate":48000,"buffer":512},"display":{"id":"screen","scale":2},"plugin_state_sha256":"a".repeat(64),"plugin_latency_frames":64})).unwrap()}
fn taps(offset:i64)->Vec<i64>{(0..12).map(|i|i*1_000_000+offset+[-2000,1000,0,2000,-1000,0][i as usize%6]).collect()}

#[test] fn calibration_requires_verified_unadjusted_real_note_captures() {
    use jammer_shujaa_core::{Game,Input,Settings,states::PerformedState};
    let source=jammer_shujaa_core::calibration::exercise().unwrap();
    let song=melo_api::parse_song(&source).unwrap();let settings=Settings{practice:true,speed_milli:1000};
    let actual=PerformedState::from_song(&song,0).unwrap();let mut game=Game::new(&source,"easy",settings).unwrap();
    game.state_change(-100000,1,vec![1],false).unwrap();
    let mut captures=Vec::new();let mut anchors=Vec::new();let mut sequence=0;
    for onset in taps(42000) {for (on,at) in [(true,onset),(false,onset+80000)] {
        sequence+=1;game.input(if on{Input::NoteOn{sequence,voice:1,at_us:at,n_per:0,n_gen:0,state_revision:1}}else{Input::NoteOff{sequence,voice:1,at_us:at}}).unwrap();
        let host=10_000_000_000i64+(4_000_000+at)*1000;
        anchors.push(json!([host,192000+at*48000/1000000]));
        captures.push(json!({"source_sequence":sequence,"source_ns":host,"received_host_ns":host+2000000,"peer_minus_host_ns":0,"uncertainty_ns":1000000,"estimate_at_ns":host-100000000,"host_ns":host,"performance_us":at,"before_anchor":host,"after_anchor":host,"on":on,"voice":1,"n_per":0,"n_gen":0,"state_revision":1}));
    }}
    game.advance(song.duration_us).unwrap();let replay=game.replay_json().unwrap();let generation="00000000-0000-0000-0000-000000000001";
    let wrapper=json!({"game":serde_json::from_str::<serde_json::Value>(&replay).unwrap(),"practice_feedback":jammer_shujaa_core::practice::evaluate_assisted(&source,&replay,false).unwrap(),"capture_metadata":{
        "version":6,"initial_performed_state":actual,"interruptions":[],"preparation_manifest":jammer_shujaa_core::preparation::manifest(&source,"easy",settings,generation).unwrap(),"playback_generation":generation,"sample_rate":48000,"count_in_frames":192000,"input_offset_us":0,"display_offset_us":0,"calibration":null,"plugin_id":"/plugins/Synth.vst3","route":route(),"plugin_latency_frames":64,"plugin_state_sha256":"a".repeat(64),"profile_transactions":2,"pitch_update_count":0,"clock_samples_observed":100,"anchors":anchors,"captures":captures,"source_transitions":[{"device_frame":0,"source_frame":0,"running":true}]
    }});
    assert_eq!(jammer_shujaa_core::calibration::analyze_capture(&source,&wrapper.to_string()).unwrap().offset_us,42000);
    for (field,value) in [("display_offset_us",json!(1)),("input_offset_us",json!(1)),("plugin_state_sha256",json!("b".repeat(64))),("route",json!(null))] {
        let mut forged=wrapper.clone();forged["capture_metadata"][field]=value;
        assert!(jammer_shujaa_core::calibration::analyze_capture(&source,&forged.to_string()).is_err(),"{field} mismatch must fail");
    }
}

#[test] fn exercise_has_twelve_kernel_notes_and_audible_or_silent_trials() {
    let source=jammer_shujaa_core::calibration::exercise().unwrap();
    let song=melo_api::parse_song(&source).unwrap();
    assert_eq!(song.notes.len(),12);assert_eq!(song.state_map[0].mode,"Re");
    for note in &song.notes {assert_eq!((note.note.n_per,note.note.n_gen),(0,0));}
    let audible=jammer_shujaa_core::audio::audio_plan(&source,"easy",1000,true,48000).unwrap();
    let visual=jammer_shujaa_core::audio::audio_plan(&source,"easy",1000,false,48000).unwrap();
    assert_eq!(audible.count_in_frames,192000);
    assert_eq!(audible.events.iter().filter(|e|e.kind==1).count(),16);
    assert_eq!(visual.events.iter().filter(|e|e.kind==1).count(),4);
}

#[test] fn separates_offsets_retains_residual_and_checks_every_route_component() {
    let audio=estimate(&taps(42000)).unwrap();
    let visual=estimate(&taps(73000)).unwrap();
    assert_eq!(audio.offset_us,42000);assert_eq!(audio.residual_p90_us,2000);
    let calibration=Calibration::new(route(),audio,visual,3000,-1000).unwrap();
    assert_eq!(calibration.offsets(&route()).unwrap(),(45000,30000));
    let source=serde_json::to_value(&route()).unwrap();
    for (key,replacement) in [("plugin_id",json!("/plugins/Other.vst3")),("phone_instance",json!("another-phone")),("phone_audio",json!({"device":4})),("mac_audio",json!({"uid":"headphones"})),("display",json!({"scale":1})),("plugin_state_sha256",json!("b".repeat(64))),("plugin_latency_frames",json!(128))] {
        let mut changed=source.clone();changed[key]=replacement;
        assert!(calibration.offsets(&serde_json::from_value(changed).unwrap()).is_err(),"{key} must invalidate calibration");
    }
    let mut forged=calibration.clone();forged.audio.offset_us+=1;
    assert!(forged.offsets(&route()).is_err(),"Stored estimates are recomputed from captured tap errors");
}

#[test] fn rejects_ambiguous_duplicates_inadequate_and_inconsistent_taps() {
    assert!(estimate(&[1000,1_000_000]).is_err());
    let mut duplicate=taps(0);duplicate.insert(1,3000);assert!(estimate(&duplicate).is_err());
    let jitter:Vec<_>=(0..12).map(|i|i*1_000_000+if i%2==0{100000}else{-100000}).collect();
    assert!(estimate(&jitter).is_err());
    let mut missed=taps(0);missed.remove(5);let report=estimate(&missed).unwrap();assert_eq!(report.missed_beats,1);
    assert!(Calibration::new(route(),estimate(&taps(0)).unwrap(),estimate(&taps(0)).unwrap(),500001,0).is_err());
}

#[test] fn an_unidentified_phone_backend_remains_playable_but_cannot_claim_calibration() {
    let mut unknown=route();unknown.phone_audio["device_id"]=json!(0);
    unknown.validate().unwrap();
    assert!(Calibration::new(unknown,estimate(&taps(0)).unwrap(),estimate(&taps(0)).unwrap(),0,0).unwrap_err().contains("zero offsets"));
}
