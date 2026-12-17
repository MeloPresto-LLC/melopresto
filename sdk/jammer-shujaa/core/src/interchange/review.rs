// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use super::*;
use serde_json::{json, Value};
use std::collections::BTreeMap;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Context {
    pub tonic_step: String,
    pub tonic_alter: i32,
    pub tonic_octave: i32,
    pub mode_rotation: u32,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Choice {
    pub n_per: i32,
    pub n_gen: i32,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Acceptance {
    pub context: Context,
    pub title: String,
    pub artist: String,
    pub license: String,
    pub melody_part: String,
    pub level: String,
    pub choices: BTreeMap<String, Choice>,
    pub reviewed_source_omissions: bool,
}

pub fn candidates(draft: &Draft, context: &Context) -> Result<Value, String> {
    if draft
        .source_context
        .as_ref()
        .is_some_and(|authored| authored != context)
    {
        return Err("The source carries an authored musical context; preserve it during import and make later changes as explicit song corrections".into());
    }
    let state = melo_api::diatonic_import_state_json(
        context.tonic_step.clone(),
        context.tonic_alter,
        context.tonic_octave,
        context.mode_rotation,
    )?;
    let mut cache = BTreeMap::<u8, Vec<Value>>::new();
    let mut entries = Vec::with_capacity(draft.notes.len());
    for note in &draft.notes {
        let candidates =
            match note.pitch {
                Pitch::Structural { n_per, n_gen } => vec![serde_json::from_str(
                    &melo_api::melo_staff_state_v1_note_sounding_pitch_json(&state, n_per, n_gen)?,
                )
                .map_err(|e| e.to_string())?],
                Pitch::Midi { key } => {
                    if let std::collections::btree_map::Entry::Vacant(entry) = cache.entry(key) {
                        entry.insert(
                            serde_json::from_str(&melo_api::melo_staff_key_number_pitch_candidates_json(
                                &state,
                                i32::from(key),
                            )?)
                            .map_err(|e| e.to_string())?,
                        );
                    }
                    cache[&key].clone()
                }
                Pitch::Spelled {
                    step,
                    alter,
                    octave,
                    transpose_steps,
                    transpose_keys,
                } => {
                    let mut projection: Value = serde_json::from_str(
                        &melo_api::melo_staff_state_v1_note_from_standard_pitch_json(
                            &state, step, alter, octave,
                        )?,
                    )
                    .map_err(|e| e.to_string())?;
                    if transpose_steps != 0 || transpose_keys != 0 {
                        projection = serde_json::from_str(
                            &melo_api::melo_staff_state_v1_transpose_note_json(
                                &state,
                                projection["nPer"].as_i64().ok_or("Missing Kernel nPer")? as i32,
                                projection["nGen"].as_i64().ok_or("Missing Kernel nGen")? as i32,
                                transpose_steps,
                                transpose_keys,
                            )?,
                        )
                        .map_err(|e| e.to_string())?;
                    }
                    vec![projection]
                }
            };
        let options:Vec<_>=candidates.into_iter().map(|pitch|->Result<Value,String>{
            let n_per=pitch["nPer"].as_i64().ok_or("Missing Kernel nPer")? as i32;
            let n_gen=pitch["nGen"].as_i64().ok_or("Missing Kernel nGen")? as i32;
            Ok(json!({"note":{"n_per":n_per,"n_gen":n_gen},"label":melo_api::note_name_display_label(n_per,n_gen,"melo-canonical-solfa")?,"projection":pitch}))
        }).collect::<Result<_,_>>()?;
        if options.is_empty() {
            return Err(format!(
                "{} has no pitch in the selected musical context",
                note.id
            ));
        }
        entries.push(json!({"id":note.id,"options":options,"requires_choice":matches!(note.pitch,Pitch::Midi{..})}));
    }
    Ok(json!({"context":context,"notes":entries}))
}

/// Re-parse the original bytes on acceptance. The preview is never an alternate
/// authority, and every requested spelling must match a fresh Kernel projection.
pub fn finish(bytes: &[u8], name: &str, acceptance: &Acceptance) -> Result<String, String> {
    let draft = inspect(bytes, name)?;
    if !acceptance.reviewed_source_omissions {
        return Err("Review source omissions and musical choices before saving".into());
    }
    if acceptance.title.trim().is_empty() || acceptance.license.trim().is_empty() {
        return Err("Title and source rights are required".into());
    }
    if !["easy", "medium", "hard"].contains(&acceptance.level.as_str()) {
        return Err("Choose a one-phone arrangement level".into());
    }
    if !draft.parts.iter().any(|p| p.id == acceptance.melody_part) {
        return Err("Choose the part whose melody supplies tonic-ambit analysis".into());
    }
    let note_ids:std::collections::BTreeSet<_>=draft.notes.iter().map(|n|n.id.as_str()).collect();
    if acceptance
        .choices
        .keys()
        .any(|id| !note_ids.contains(id.as_str()))
    {
        return Err("Spelling choice names an unknown source note".into());
    }
    let review = candidates(&draft, &acceptance.context)?;
    let mut projections = Vec::new();
    for (note, entry) in draft
        .notes
        .iter()
        .zip(review["notes"].as_array().ok_or("Invalid review")?)
    {
        let options = entry["options"].as_array().ok_or("Invalid options")?;
        let selected = if let Some(choice) = acceptance.choices.get(&note.id) {
            options
                .iter()
                .find(|v| v["note"] == json!(choice))
                .ok_or_else(|| format!("{} spelling no longer matches the source pitch", note.id))?
        } else if !matches!(note.pitch, Pitch::Midi { .. }) {
            &options[0]
        } else {
            return Err(format!("Choose the written spelling for {}", note.id));
        };
        projections.push(selected["projection"].clone());
    }
    let pitch = |p: &Value| json!({"step":p["step"],"alter":p["alter"],"octave":p["octave"]});
    let melody: Vec<_> = draft
        .notes
        .iter()
        .zip(&projections)
        .filter(|(n, _)| n.part_id == acceptance.melody_part)
        .map(|(_, p)| pitch(p))
        .collect();
    let context = &acceptance.context;
    let analyzed:Value=serde_json::from_str(&melo_musicxml_conversion::melo_stock_musicxml_analysis_v1_json(&json!({"schema":"melo.stock-musicxml-analysis.v1","tonic":{"step":context.tonic_step,"alter":context.tonic_alter,"octave":context.tonic_octave},"mode_rotation":context.mode_rotation,"melody":melody,"pitches":projections.iter().map(pitch).collect::<Vec<_>>()} ).to_string())?).map_err(|e|e.to_string())?;
    let history=json!([{"at":{"numerator":0,"denominator":1},"configuration":analyzed["configuration"]}]);
    let request=melo_api::melo_staff_request_v3_json(&history.to_string(),&analyzed["reference_timeline"].to_string(),r#"{"numerator":0,"denominator":1}"#)?;
    let context:Value=serde_json::from_str(&melo_api::song_initial_context_json(&request,draft.duration_us)?).map_err(|e|e.to_string())?;
    let notes:Vec<_>=draft.notes.iter().zip(&projections).map(|(n,p)|json!({"id":n.id,"part_id":n.part_id,"onset_us":n.onset_us,"duration_us":n.duration_us,"strength":n.strength,"note":{"n_per":p["nPer"],"n_gen":p["nGen"]}})).collect();
    let mut document = json!({"format_version":4,"song_id":format!("import:{}",draft.source_sha256),"title":acceptance.title,"artist":acceptance.artist,"license":acceptance.license,"duration_us":draft.duration_us,
        "parts":draft.parts.iter().map(|p|json!({"id":p.id,"name":p.name,"role":if p.id==acceptance.melody_part{"melody"}else{"other"}})).collect::<Vec<_>>(),"notes":notes,"sections":draft.sections,
        "arrangements":[{"id":"reviewed-full","name":"Reviewed full score","level":acceptance.level,"event_ids":draft.notes.iter().map(|n|&n.id).collect::<Vec<_>>()}],"tempo_map":draft.tempo_map,
        "provenance":[{"name":name,"sha256":draft.source_sha256,"license":acceptance.license,"transformation":format!("Reviewed {} import v1; original retained; all pitched notes and parts retained; no difficulty reduction; context, spelling and melody analysis explicitly accepted. Review: {}. Acceptance: {}",draft.format,draft.review.join(" "),serde_json::to_string(acceptance).map_err(|e|e.to_string())?)}],"harmony":[],"backing":[]});
    document.as_object_mut().ok_or("Song must be an object")?.extend(context.as_object().ok_or("Kernel context must be an object")?.clone());
    melo_api::song_validate_json(&document.to_string()).map_err(String::from)
}
