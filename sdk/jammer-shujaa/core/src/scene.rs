// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Renderer preparation only: every musical ordinate and shape comes from melo-api.
use serde_json::{json,Value};
use std::collections::BTreeSet;
fn decoded(text:String)->Result<Value,String>{serde_json::from_str(&text).map_err(|e|e.to_string())}
fn timeline(song:&melo_api::SongDocumentDto)->Result<Vec<Value>,String> {
    song.state_map.iter().enumerate().map(|(index,state)| {
        let change=if index==0 {Value::Null}else{decoded(melo_api::melo_staff_change_indicator_v1_json(&serde_json::to_string(&song.state_map[index-1].notation).map_err(|e|e.to_string())?,&serde_json::to_string(&state.notation).map_err(|e|e.to_string())?, "melo-canonical-solfa")?)?};
        Ok(json!({"index":index,"revision":state.revision,"at_us":state.at_us,"require_gesture":state.require_gesture,
            "tonic_label":melo_api::note_name_display_label(state.tonic.n_per,state.tonic.n_gen,"melo-canonical-solfa")?,
            "mode":state.mode,"reference_hz":state.snapshot.tuning.reference_tone_hz,"period_cents":state.snapshot.tuning.period_cents,"generator_cents":state.snapshot.tuning.generator_cents,
            "tone_diamond_x":state.snapshot.tuning.tone_diamond_x,"tone_diamond_y":state.snapshot.tuning.tone_diamond_y,"change_indicator":change}))
    }).collect()
}
pub fn state_timeline(song_json:&str)->Result<String,String> {
    let song=melo_api::parse_song(song_json)?;
    serde_json::to_string(&json!({"version":1,"states":timeline(&song)?})).map_err(|e|e.to_string())
}
pub fn song_scene(song_json:&str,arrangement:&str,state_index:usize)->Result<String,String> {
    let song=melo_api::parse_song(song_json)?;
    let state=song.state_map.get(state_index).ok_or("Unknown song state")?;
    let selected=song.arrangements.iter().find(|a|a.id==arrangement).ok_or("Unknown arrangement")?;
    let targets:BTreeSet<_>=selected.event_ids.iter().collect();
    let notation=serde_json::to_string(&state.notation).map_err(|e|e.to_string())?;
    let melody=json!({"notes":song.notes.iter().map(|n|json!({"nPer":n.note.n_per,"nGen":n.note.n_gen})).collect::<Vec<_>>()}).to_string();
    let extent=serde_json::to_value(state.notation.configuration.tonic_ambit).map_err(|e|e.to_string())?.as_str().ok_or("Missing tonic ambit")?.to_string();
    let mut notes=Vec::new();
    for note in &song.notes {
        let tempo=song.tempo_map.iter().rev().find(|t|t.at_us<=note.onset_us).ok_or("Missing note tempo")?;
        let anticipation=(30_000_000.0/tempo.bpm*4.0/f64::from(tempo.denominator)).round() as i64;
        notes.push(json!({"id":note.id,"part_id":note.part_id,"onset_us":note.onset_us,"cue_at_us":note.onset_us-anticipation,"duration_us":note.duration_us,"target":targets.contains(&note.id),"n_per":note.note.n_per,"n_gen":note.note.n_gen,
            "label":melo_api::note_name_display_label(note.note.n_per,note.note.n_gen,"melo-canonical-solfa")?,
            "shape":melo_api::melo_staff_state_v1_notehead_class(note.note.n_gen)?,
            "cents":melo_api::melo_staff_state_v1_note_cents_above_extent_lower(&notation,note.note.n_per,note.note.n_gen)?}));
    }
    let mut beats=Vec::new();
    for (index,tempo) in song.tempo_map.iter().enumerate() {
        let end=song.tempo_map.get(index+1).map_or(song.duration_us,|t|t.at_us);
        let beat_us=60_000_000.0/tempo.bpm*4.0/f64::from(tempo.denominator);
        let mut i=0u32;
        loop {let at=tempo.at_us+(f64::from(i)*beat_us).round() as i64;if at>=end {break;}
            beats.push(json!({"at_us":at,"measure":i%u32::from(tempo.numerator)==0}));i+=1;
        }
    }
    let frame=decoded(melo_api::melo_staff_state_v1_frame_json(&notation,&melody,&extent)?)?;
    let segments=frame["segments"].as_array().ok_or("Invalid staff frame")?;
    let lower=segments.iter().filter_map(|s|s["lower_cents"].as_f64()).fold(f64::INFINITY,f64::min);
    let upper=segments.iter().filter_map(|s|s["upper_cents"].as_f64()).fold(f64::NEG_INFINITY,f64::max);
    let mut dots=decoded(melo_api::melo_staff_state_v1_scale_dot_labels_json(&notation, "melo-canonical-solfa", lower, upper)?)?;
    for stack in dots.as_array_mut().ok_or("Invalid scale dots")? {
        for member in stack["members"].as_array_mut().ok_or("Invalid dot members")? {
            member["shape"]=melo_api::melo_staff_state_v1_notehead_class(member["nGen"].as_i64().ok_or("Invalid dot class")? as i32)?.into();
        }
    }
    let result=json!({"frame":frame,
        "guide":decoded(melo_api::whobawi_staff_guide_json(&notation,lower,upper)?)?,
        "model":decoded(melo_api::melo_staff_state_v1_render_model_json(&notation)?)?,
        "origins":decoded(melo_api::melo_staff_state_v1_periodic_origins_json(&notation)?)?,
        "tonic":decoded(melo_api::melo_staff_state_v1_tonic_pitch_label_json(&notation)?)?,
        "glyph_rendering":decoded(melo_staff_glyph_markup::glyph_rendering_with_markup_json()?)?,
        "staff_lines":decoded(melo_api::melo_staff_state_v1_staff_lines_json(&notation)?)?,
        "tonic_n_gen":state.tonic.n_gen,
        "state_cues":song.state_map.iter().skip(1).map(|state|json!({"at_us":state.at_us,"require_gesture":state.require_gesture})).collect::<Vec<_>>(),"dots":dots,"notes":notes,"beats":beats,"tempo_map":song.tempo_map,"state_index":state_index,"state_revision":state.revision});
    serde_json::to_string(&result).map_err(|e|e.to_string())
}
