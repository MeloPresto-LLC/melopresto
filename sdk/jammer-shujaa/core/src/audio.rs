// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! SDK scheduling over Kernel note projections; VST3 remains the synth boundary.
use serde::Deserialize;
use melo_audio_contracts::{AudioEvent,AudioPlan,ParameterPoint,ParameterTransaction,RecordedBacking};
#[derive(Deserialize)]
struct Projection {key_number:i32,cents_offset:f64}

pub fn audio_plan(song_json:&str,arrangement:&str,speed_milli:u16,guide:bool,sample_rate:i32)->Result<AudioPlan,String> {
    if !(500..=1000).contains(&speed_milli) || !(8000..=384000).contains(&sample_rate) {return Err("Invalid audio speed or sample rate".into());}
    let song=melo_api::parse_song(song_json)?;
    let chosen=song.arrangements.iter().find(|a|a.id==arrangement).ok_or("Unknown arrangement")?;
    let target_ids:std::collections::HashSet<_>=chosen.event_ids.iter().collect();
    let target_parts:std::collections::HashSet<_>=song.notes.iter().filter(|note|target_ids.contains(&note.id)).map(|note|&note.part_id).collect();
    let tempo=&song.tempo_map[0];
    let beat_us=(60_000_000.0/tempo.bpm*4.0/f64::from(tempo.denominator)).round() as i64;
    let count_us=beat_us*i64::from(tempo.numerator);
    let frames=|us:i64| ((i128::from(us)*i128::from(sample_rate)*1000)/(1_000_000*i128::from(speed_milli))) as i64;
    let mut result=AudioPlan {sample_rate,count_in_frames:frames(count_us),duration_frames:frames(count_us+song.duration_us)+i64::from(sample_rate)*2,events:vec![],tuning_profiles:vec![],pitch_updates:vec![],backing:vec![]};
    for asset in &song.backing {
        // A named stem is separable only when every covered part belongs to
        // the selected targets. Empty coverage denotes an inseparable full mix.
        if !guide && !asset.part_ids.is_empty() && asset.part_ids.iter().all(|part|target_parts.contains(part)) {continue;}
        let offset=count_us.checked_add(asset.offset_us).ok_or("Backing offset exceeds timeline bounds")?;
        if offset.unsigned_abs()>172_800_000_000 {return Err("Backing offset exceeds timeline bounds".into());}
        result.backing.push(RecordedBacking{relative_path:asset.relative_path.clone(),sha256:asset.sha256.clone(),start_frame:frames(offset),speed_milli});
    }
    // Each committed profile alternates staging slots. Musical values and
    // digest come exclusively from the existing Kernel profile producer.
    #[derive(Deserialize)]
    struct ProfilePoint {param_id:u32,normalized:f64}
    for (generation,(at,state)) in std::iter::once((0,&song.state_map[0])).chain(song.state_map.iter().map(|s|(count_us+s.at_us,s))).enumerate() {
        let notation=serde_json::to_string(&state.notation).map_err(|e|e.to_string())?;
        let points:Vec<ProfilePoint>=serde_json::from_str(&melo_vst3_staff_profile::melo_staff_state_v1_vst3_profile_points_json(&notation,(generation%2) as u32,generation as u32+1,0)?).map_err(|e|e.to_string())?;
        let metadata=melo_vst3::profile::profile_parameter_metadata();
        result.tuning_profiles.push(ParameterTransaction{frame:frames(at),points:points.into_iter().map(|p|ParameterPoint{id:p.param_id as i32,steps:metadata.iter().find(|m|m.param_id==p.param_id).expect("Kernel profile metadata").step_count,value:p.normalized}).collect()});
    }
    let bounds=melo_vst3::lattice_note_expression_bounds();
    let mut voice=0;
    let mut add=|onset:i64,duration:i64,n_per:i32,n_gen:i32,strength:f64,state_json:&str|->Result<(),String> {
        voice+=1;
        let projection:Projection=serde_json::from_str(&melo_api::melo_staff_state_v1_note_sounding_pitch_json(state_json,n_per,n_gen)?).map_err(|e|e.to_string())?;
        let frame=frames(onset);
        // The note's generators from Re are its lattice identity; a receiver that is sent each note on the channel of its accidental class reads them.
        result.events.push(AudioEvent {frame,kind:1,note_id:voice,pitch_or_type:projection.key_number,value:strength,tuning_cents:projection.cents_offset,generators_from_re:Some(n_gen)});
        for (id,value) in [(melo_vst3::VST3_NOTE_EXPRESSION_NPER_TYPE_ID,melo_vst3::lattice_coordinate_to_normalized(n_per,bounds.nPer_min,bounds.nPer_max)),(melo_vst3::VST3_NOTE_EXPRESSION_NGEN_TYPE_ID,melo_vst3::lattice_coordinate_to_normalized(n_gen,bounds.nGen_min,bounds.nGen_max))] {
            result.events.push(AudioEvent{frame,kind:3,note_id:voice,pitch_or_type:id as i32,value:value.ok_or("Note outside VST3 structural bounds")?,tuning_cents:0.0,generators_from_re:None});
        }
        let mut previous_cents=0.0;
        for state in &song.state_map {
            let change=count_us+state.at_us;
            if change<=onset || change>=onset+duration {continue;}
            let to=serde_json::to_string(&state.notation).map_err(|e|e.to_string())?;
            let cents=melo_api::melo_staff_note_retuning_cents(state_json,&to,n_per,n_gen)?;
            let value=melo_vst3::cents_to_vst3_tuning_normalized(cents);
            if !(0.0..=1.0).contains(&value){return Err("Held-note retuning exceeds VST3 expression range".into());}
            if (cents-previous_cents).abs()>1e-9 {result.pitch_updates.push(AudioEvent{frame:frames(change),kind:3,note_id:voice,pitch_or_type:melo_vst3::VST3_NOTE_EXPRESSION_TUNING_TYPE_ID as i32,value,tuning_cents:0.0,generators_from_re:None});}
            previous_cents=cents;
        }
        result.events.push(AudioEvent {frame:frames(onset+duration),kind:2,note_id:voice,pitch_or_type:projection.key_number,value:0.0,tuning_cents:0.0,generators_from_re:None});
        Ok(())
    };
    let initial=&song.state_map[0];
    let notation=serde_json::to_string(&initial.notation).map_err(|e|e.to_string())?;
    for beat in 0..tempo.numerator {add(i64::from(beat)*beat_us,beat_us/4,initial.tonic.n_per,initial.tonic.n_gen,if beat==0{0.65}else{0.4},&notation)?;}
    for note in &song.notes {
        // An empty part list identifies a full recording. Named stems replace
        // synthesis of their declared parts; the remaining parts stay audible.
        if song.backing.iter().any(|asset|asset.part_ids.is_empty() || asset.part_ids.contains(&note.part_id)) {continue;}
        if !guide && target_ids.contains(&note.id) {continue;}
        let state=song.state_at(note.onset_us);
        add(count_us+note.onset_us,note.duration_us,note.note.n_per,note.note.n_gen,f64::from(note.strength),&serde_json::to_string(&state.notation).map_err(|e|e.to_string())?)?;
    }
    // Stable ordering retains NoteOn before its structural expressions.
    result.events.sort_by_key(|event|event.frame);
    result.pitch_updates.sort_by_key(|event|event.frame);
    result.validate()?;
    Ok(result)
}
