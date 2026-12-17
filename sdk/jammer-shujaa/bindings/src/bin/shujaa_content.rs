// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Reproducible content import, using the exact same Kernel reader as the app.
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args:Vec<_>=std::env::args().collect();
    if args.len()==4 && args[1]=="inspect-interchange" {
        let source=std::fs::read(&args[2])?;
        let name=std::path::Path::new(&args[2]).file_name().and_then(|n|n.to_str()).ok_or("Invalid source name")?;
        let draft=jammer_shujaa_core::interchange::inspect(&source,name)?;
        std::fs::write(&args[3],serde_json::to_string_pretty(&draft)?)?;
        println!("Inspected {} source notes; review is required before song creation",draft.notes.len());
        return Ok(());
    }
    if args.len()==6 && args[1]=="verify-calibration" {
        let source=std::fs::read_to_string(&args[2])?;
        let record:jammer_shujaa_core::calibration::Calibration=serde_json::from_str(&std::fs::read_to_string(&args[3])?)?;
        for (path,expected) in [(&args[4],&record.audio),(&args[5],&record.visual)] {
            let text=std::fs::read_to_string(path)?;
            let report=jammer_shujaa_core::calibration::analyze_capture(&source,&text)?;
            let wrapper:serde_json::Value=serde_json::from_str(&text)?;
            let route:jammer_shujaa_core::calibration::Route=serde_json::from_value(wrapper["capture_metadata"]["route"].clone())?;
            if report!=*expected || route!=record.route{return Err("Calibration trial disagrees with the saved setup or estimator".into());}
        }
        let (input,display)=record.offsets(&record.route)?;
        println!("Verified two original MIDI 2 calibration trials; input {input} us, display {display} us; residuals {} / {} us",record.audio.residual_p90_us,record.visual.residual_p90_us);
        return Ok(());
    }
    if args.len()!=4 || !["import-v2","inspect","verify-replay"].contains(&args[1].as_str()) {return Err("Usage: shujaa_content import-v2|inspect INPUT OUTPUT, verify-replay SONG RESULT, or verify-calibration SONG RECORD AUDIO_TRIAL VISUAL_TRIAL".into());}
    let input=std::fs::read_to_string(&args[2])?;
    if args[1]=="verify-replay" {
        let (result,receipt)=jammer_shujaa_core::recording::verify(&input,std::path::Path::new(&args[3]))?;
        let expected:jammer_shujaa_core::GameView=serde_json::from_value(result["view"].clone())?;
        println!("Verified original phone timestamps and audio brackets: {} captures, {} scored inputs, {} retained anchors",receipt.captures,receipt.scored_inputs,receipt.retained_anchors);
        println!("Verified completed game replay: {} score units, {} judgements",expected.score_milli,expected.judgements.len());
        return Ok(());
    }
    let name=std::path::Path::new(&args[2]).file_name().ok_or("Missing source filename")?.to_str().ok_or("Invalid filename")?;
    let canonical=if args[1]=="import-v2" {melo_api::import_v2_song_json(&input,name)?}else {
        let song=melo_api::parse_song(&input)?;
        let state=&song.state_map[0];
        let notation=serde_json::to_string(&state.notation)?;
        let melody=serde_json::json!({"notes":song.notes.iter().map(|n|serde_json::json!({"nPer":n.note.n_per,"nGen":n.note.n_gen})).collect::<Vec<_>>()}).to_string();
        let extent=serde_json::to_value(state.notation.configuration.tonic_ambit)?.as_str().ok_or("Missing tonic ambit")?.to_string();
        let frame:serde_json::Value=serde_json::from_str(&melo_api::melo_staff_state_v1_frame_json(&notation,&melody,&extent)?)?;
        let model:serde_json::Value=serde_json::from_str(&melo_api::melo_staff_state_v1_render_model_json(&notation)?)?;
        let note:serde_json::Value=serde_json::from_str(&melo_api::melo_staff_state_v1_note_placement_json(&notation,1,-2)?)?;
        serde_json::to_string_pretty(&serde_json::json!({"frame":frame,"model":model,"note":note}))?
    };
    let output=std::path::Path::new(&args[3]);
    if let Some(parent)=output.parent(){std::fs::create_dir_all(parent)?;}
    std::fs::write(output,canonical)?;
    println!("Imported {}",output.display());
    Ok(())
}
