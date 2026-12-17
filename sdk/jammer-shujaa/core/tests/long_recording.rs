// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{Game,Input,Settings,recording};
use serde_json::json;
use sha2::{Digest,Sha256};
use std::io::Write;

#[test]
#[ignore="Explicit one-hour recording acceptance; run with --ignored --nocapture"]
fn one_hour_of_dense_captures_verifies_without_inline_capture_arrays() {
    let started=std::time::Instant::now();
    let output=std::env::var_os("SHUJAA_RECORDING_EVIDENCE").map(std::path::PathBuf::from).unwrap_or_else(||std::env::temp_dir().join(format!("shujaa-long-{}",std::process::id())));
    std::fs::create_dir_all(&output).unwrap();
    let count=72_000usize;let duration=3_601_000_000i64;
    let mut value:serde_json::Value=serde_json::from_str(&jammer_shujaa_core::calibration::exercise().unwrap()).unwrap();
    value["song_id"]=json!("one-hour-recording-stress");value["title"]=json!("One-hour capture verifier stress");
    value["duration_us"]=json!(duration);value["sections"][0]["end_us"]=json!(duration);
    let template=value["notes"][0].clone();
    value["notes"]=json!((0..count).map(|i|{let mut note=template.clone();note["id"]=json!(format!("n{i}"));note["onset_us"]=json!(i as i64*50_000);note["duration_us"]=json!(25_000);note}).collect::<Vec<_>>());
    value["arrangements"][0]["event_ids"]=json!((0..count).map(|i|format!("n{i}")).collect::<Vec<_>>());
    value["provenance"]=json!([{"name":"sdk/jammer-shujaa/core/tests/long_recording.rs","sha256":format!("{:x}",Sha256::digest(include_bytes!("long_recording.rs"))),"license":"Apache-2.0","transformation":"One-hour synthetic capture-verifier stress; not a human performance or course song."}]);
    let source=melo_api::song_validate_json(&value.to_string()).unwrap();drop(value);
    std::fs::write(output.join("source.melosong"),&source).unwrap();
    let parsed=melo_api::parse_song(&source).unwrap();
    let initial=jammer_shujaa_core::states::PerformedState::from_song(&parsed,0).unwrap();drop(parsed);
    let mut game=Game::new(&source,"easy",Settings::default()).unwrap();
    game.state_change(-100000,1,vec![1],false).unwrap();
    let captures=output.join("captures.jsonl");let mut file=std::io::BufWriter::new(std::fs::File::create(&captures).unwrap());
    for i in 0..count {
        for (on,at) in [(true,i as i64*50_000),(false,i as i64*50_000+25_000)] {
            let sequence=(i*2+if on{1}else{2}) as u64;
            game.input(if on{Input::NoteOn{sequence,voice:1,at_us:at,n_per:0,n_gen:0,state_revision:1}}else{Input::NoteOff{sequence,voice:1,at_us:at}}).unwrap();
            let host=10_000_000_000i64+at*1000;let frame=at*48000/1_000_000;
            let capture=json!({"source_sequence":sequence,"source_ns":host,"received_host_ns":host+2_000_000,"peer_minus_host_ns":0,"uncertainty_ns":1_000_000,"estimate_at_ns":host-100_000_000,"host_ns":host,"performance_us":at,"before_anchor":host,"after_anchor":host,"on":on,"voice":1,"n_per":0,"n_gen":0,"state_revision":1});
            writeln!(file,"{}",json!({"capture":capture,"anchors":[[host,frame],[host,frame]]})).unwrap();
        }
    }
    file.flush().unwrap();drop(file);game.advance(duration).unwrap();
    let view=game.view();assert_eq!(view.score_milli,view.maximum_milli);
    let generation="00000000-0000-0000-0000-000000000001";
    let replay:serde_json::Value=serde_json::from_str(&game.replay_json().unwrap()).unwrap();drop(game);
    let root=json!({"id":"long-stress","profile_id":"synthetic","song_sha256":format!("{:x}",Sha256::digest(source.as_bytes())),"arrangement":"easy","practice":false,"created":"2026-09-10T00:00:00Z","view":view,"replay":{"game":replay,"capture_metadata":{
        "version":6,"initial_performed_state":initial,"interruptions":[],"preparation_manifest":jammer_shujaa_core::preparation::manifest(&source,"easy",Settings::default(),generation).unwrap(),"playback_generation":generation,"sample_rate":48000,"count_in_frames":0,"input_offset_us":0,"display_offset_us":0,"plugin_latency_frames":0,"profile_transactions":0,"pitch_update_count":0,"plugin_id":"/plugins/Synth.vst3","plugin_state_sha256":"a".repeat(64),"calibration":null,
        "route":{"plugin_id":"/plugins/Synth.vst3","phone_instance":"synthetic-phone","phone_audio":{"device_id":3,"rate":48000,"buffer":192},"mac_audio":{"uid":"speakers","rate":48000,"buffer":512},"display":{"id":"screen","scale":2},"plugin_state_sha256":"a".repeat(64),"plugin_latency_frames":0},
        "clock_samples_observed":count*2,"source_transitions":[{"device_frame":0,"source_frame":0,"running":true}]
    }}});
    let archive=output.join("one-hour.shujaa");
    recording::write_draft(&archive,&root.to_string(),&captures,count*2).unwrap();drop(root);
    let input_bytes=std::fs::metadata(&captures).unwrap().len();assert!(input_bytes>32*1024*1024);
    let verifying=std::time::Instant::now();
    let (result,receipt)=recording::verify(&source,&archive).unwrap();
    assert_eq!(receipt.captures,count*2);assert_eq!(receipt.scored_inputs,count*2);assert_eq!(receipt.retained_anchors,count*2);
    assert_eq!(result["view"]["score_milli"],result["view"]["maximum_milli"]);
    let summary=recording::summary(&archive).unwrap();assert!(summary.len()<4096);
    eprintln!("LONG_RECORDING notes={count} captures={} source_bytes={input_bytes} archive_bytes={} summary_bytes={} verify_ms={} total_ms={}",count*2,std::fs::metadata(&archive).unwrap().len(),summary.len(),verifying.elapsed().as_millis(),started.elapsed().as_millis());
    if std::env::var_os("SHUJAA_RECORDING_EVIDENCE").is_none(){std::fs::remove_dir_all(output).unwrap();}
}
