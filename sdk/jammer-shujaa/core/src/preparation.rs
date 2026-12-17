// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! SDK preparation requirements, derived from the canonical Kernel song reader.
use crate::{Settings,RULE_VERSION};
use serde::{Deserialize,Serialize};
use sha2::{Digest,Sha256};
use std::collections::{BTreeMap,BTreeSet};

/// Product-level preflight for a new attempt. Kept separate from the historical
/// capture manifest so auditing a previously saved recording stays possible.
pub fn validate_level(source:&str,arrangement:&str)->Result<(),String> {
    let song=melo_api::parse_song(source)?;
    let selected=song.arrangements.iter().find(|a|a.id==arrangement).ok_or("Unknown arrangement")?;
    let first=&song.state_map[0];
    let level=serde_json::to_value(&selected.level).map_err(|error|error.to_string())?;
    let last=&song.state_map[song.state_map.len()-1];
    let changes_key=first.notation.reference_timeline.events().iter().any(|event|event.at()>first.notation.at && event.at()<=last.notation.at);
    if level=="easy" && (changes_key || song.state_map.iter().any(|state|state.tonic!=first.tonic || state.mode!=first.mode)) {
        return Err("Easy arrangements must keep one key and mode. Choose a Medium or Hard arrangement, or correct the song's level before playing.".into());
    }
    Ok(())
}

#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Manifest {
    pub version:u32,
    pub song_sha256:String,
    pub title:String,
    pub arrangement:String,
    pub generation:String,
    pub rule_version:u32,
    pub settings:Settings,
    pub layout:String,
    pub required_notes:Vec<[i32;2]>,
    pub required_polyphony:u32,
    pub required_capabilities:Vec<String>,
    pub state_revisions:Vec<u64>,
    pub state_map_sha256:String,
}
pub fn manifest(song_json:&str,arrangement:&str,settings:Settings,generation:&str)->Result<Manifest,String> {
    settings.validate()?;
    if generation.len()!=36 || !generation.bytes().enumerate().all(|(i,b)|if [8,13,18,23].contains(&i){b==b'-'}else{b.is_ascii_hexdigit()}) {return Err("Invalid playback generation".into());}
    let song=melo_api::parse_song(song_json)?;
    let selected=song.arrangements.iter().find(|a|a.id==arrangement).ok_or("Unknown arrangement")?;
    let target_ids:BTreeSet<_>=selected.event_ids.iter().collect();
    let mut required=BTreeSet::new();let mut overlaps=BTreeMap::<i64,i64>::new();
    for note in song.notes.iter().filter(|n|target_ids.contains(&n.id)) {
        required.insert([note.note.n_per,note.note.n_gen]);
        *overlaps.entry(note.onset_us).or_default()+=1;
        *overlaps.entry(note.onset_us+note.duration_us).or_default()-=1;
    }
    let (mut held,mut peak)=(0,0);
    for delta in overlaps.into_values(){held+=delta;peak=peak.max(held);}
    let mut capabilities=vec!["native-midi2".into(),"source-capture-clock".into(),"structural-note-identity".into()];
    if song.state_map.len()>1 {capabilities.push("authored-state-changes".into());}
    if song.state_map.iter().any(|s|s.require_gesture){capabilities.push("live-state-gestures".into());}
    Ok(Manifest{version:1,song_sha256:format!("{:x}",Sha256::digest(song_json.as_bytes())),title:song.title.clone(),arrangement:arrangement.into(),generation:generation.into(),rule_version:RULE_VERSION,settings,layout:"whobawi-offset-v1".into(),required_notes:required.into_iter().collect(),required_polyphony:peak as u32,required_capabilities:capabilities,state_revisions:song.state_map.iter().map(|s|s.revision).collect(),state_map_sha256:format!("{:x}",Sha256::digest(serde_json::to_vec(&song.state_map).map_err(|e|e.to_string())?))})
}
