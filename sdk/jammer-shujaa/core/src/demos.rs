// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Original authored exercises. Named pitches are resolved by the Kernel;
//! this SDK module authors content and event/part selections, not music theory.
use serde_json::{json,Value};
use sha2::{Digest,Sha256};
pub struct Demo {pub name:&'static str,pub song:String}
fn note(class:&str,octave:i32)->Result<Value,String> {
    let (generator,_)=melo_api::canonical_note_class_catalog().into_iter().find(|(_,name)|name==class).ok_or("Unknown authored class")?;
    let point:Value=serde_json::from_str(&melo_api::note_for_class_octave_json(generator,octave)?).map_err(|e|e.to_string())?;
    Ok(json!({"n_per":point["nPer"],"n_gen":point["nGen"]}))
}
fn build(name:&'static str,title:&str,tonic:(&str,&str),mode:(&str,u32),voices:&[(&str,&str,&str,&[(&str,i32)])],tuning_change:bool)->Result<Demo,String> {
    let mut song:Value=serde_json::from_str(include_str!("../../../../Songs/CMajor_Scale_Drill.melosong")).map_err(|e|e.to_string())?;
    let mut notes=Vec::new();
    let mut levels:[Vec<String>;3]=Default::default();
    for (voice,(id,_,_,pitches)) in voices.iter().enumerate() {
        for (index,(class,octave)) in pitches.iter().enumerate() {
            let event=format!("{id}-{}",index+1);
            let onset=if tuning_change {index as i64*2_000_000+if index>=4{2_000_000}else{0}}else{index as i64*3_000_000};
            notes.push(json!({"id":event,"part_id":id,"onset_us":onset,"duration_us":if tuning_change{1_500_000}else{2_500_000},"note":note(class,*octave)?,"strength":0.65}));
            for (level,ids) in levels.iter_mut().enumerate(){
                let selected=if tuning_change{match level{0=>index%4==0,1=>index%2==0,_=>true}}else{voice<=level || level==2};
                if selected{ids.push(event.clone());}
            }
        }
    }
    notes.sort_by_key(|n|(n["onset_us"].as_i64().unwrap(),n["id"].as_str().unwrap().to_owned()));
    let duration=if tuning_change{20_000_000}else{16_000_000};
    song["song_id"]=json!(format!("melopresto-demo-{name}-v1"));song["title"]=json!(title);song["artist"]=json!("MeloPresto · original demonstration");song["license"]=json!("Apache-2.0");song["duration_us"]=json!(duration);
    song["parts"]=json!(voices.iter().map(|(id,name,role,_)|json!({"id":id,"name":name,"role":role})).collect::<Vec<_>>());
    song["notes"]=json!(notes);
    song["sections"]=json!([{"id":"first","name":"First phrase","start_us":0,"end_us":duration/2},{"id":"second","name":"Second phrase","start_us":duration/2,"end_us":duration}]);
    song["arrangements"]=json!([("easy","Easy"),("medium","Medium"),("hard","Hard")].into_iter().enumerate().map(|(i,(level,label))|json!({"id":level,"name":format!("{label} · one phone"),"level":level,"event_ids":levels[i]})).collect::<Vec<_>>());
    song["tempo_map"]=json!([{"at_us":0,"bpm":if tuning_change{120.0}else{80.0},"numerator":4,"denominator":4}]);
    let melody:Vec<_>=song["notes"].as_array().unwrap().iter().map(|n|n["note"].clone()).collect();
    let request=melo_api::diatonic_song_notation_json(tonic.1.into(),0,4,mode.1,&serde_json::to_string(&melody).unwrap())?;
    let context:Value=serde_json::from_str(&melo_api::song_initial_context_json(&request,duration)?).map_err(|e|e.to_string())?;
    song.as_object_mut().ok_or("Song must be an object")?.extend(context.as_object().ok_or("Kernel context must be an object")?.clone());
    if tuning_change {
        let mut state=song["state_map"][0].clone();
        // Authored 120-beat-per-minute exercise: 8.5 seconds is 17 quarter
        // notes, hence exact source score time 17/4 whole notes.
        let at=json!({"numerator":17,"denominator":4});
        state["at_us"]=json!(8_500_000);state["source_at"]=at.clone();state["revision"]=json!(2);state["require_gesture"]=json!(true);
        let mut configuration=song["configuration_history"][0].clone();
        configuration["at"]=at;configuration["configuration"]["generator_cents"]=json!(720.0);
        song["configuration_history"].as_array_mut().unwrap().push(configuration);
        song["state_map"].as_array_mut().unwrap().push(state);
    }
    song["harmony"]=json!([]);song["backing"]=json!([]);
    song["provenance"]=json!([{"name":"sdk/jammer-shujaa/core/src/demos.rs","sha256":format!("{:x}",Sha256::digest(include_bytes!("demos.rs"))),"license":"Apache-2.0","transformation":"Original authored demonstration exercise, not a transcription or imported composition. Kernel resolves named note classes/octaves and constructs staff notation. Authored nested levels retain all other parts as accompaniment."}]);
    Ok(Demo{name,song:melo_api::song_validate_json(&song.to_string())?})
}
pub fn catalog()->Result<Vec<Demo>,String> {
    Ok(vec![
        build("Re_Mode_Trio","Re Mode · Three Voices",("Re","D"),("Re",1),&[
            ("upper","Upper voice","melody",&[("La",0),("Ti",0),("La",0),("So",0),("La",0)]),
            ("middle","Middle voice","harmony",&[("Fa",0),("So",0),("Fa",0),("Mi",0),("Fa",0)]),
            ("lower","Lower voice","bass",&[("Re",0),("Mi",0),("Re",0),("Do",0),("Re",0)]),
        ],false)?,
        build("Choral_Do_Four_Parts","Do Mode · Four Choral Parts",("Do","G"),("Do",0),&[
            ("soprano","Soprano","melody",&[("Do",0),("Ti",-1),("Do",0),("Ti",-1),("Do",0)]),
            ("alto","Alto","harmony",&[("So",-1),("So",-1),("La",-1),("So",-1),("So",-1)]),
            ("tenor","Tenor","harmony",&[("Mi",-1),("Fa",-1),("Mi",-1),("Re",-1),("Mi",-1)]),
            ("bass","Bass","bass",&[("Do",-1),("So",-2),("La",-2),("So",-2),("Do",-1)]),
        ],false)?,
        build("Generator_Shift_Etude","Re Mode · Generator Shift",("Re","D"),("Re",1),&[
            ("melody","Melody","melody",&[("Re",0),("Mi",0),("Fa",0),("So",0),("La",0),("So",0),("Fa",0),("Re",0)]),
        ],true)?,
    ])
}
