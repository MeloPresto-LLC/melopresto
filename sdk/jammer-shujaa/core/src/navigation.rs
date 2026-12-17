// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! A seek starts a fresh Practice excerpt. Navigation provenance never claims
//! to prove preceding unsaved scoring, or carries its points into a new attempt.
use crate::{practice::{self,PracticeRequest,PracticeReceipt,PreparedPractice},preparation::{self,Manifest}};
use serde::{Deserialize,Serialize};
use sha2::{Digest,Sha256};

#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SeekContext {
    /// Retain the originally selected navigation range through successive
    /// seeks, so moving forward does not remove the ability to seek backward.
    pub range:PracticeRequest,
    pub from_request:Option<PracticeRequest>,
    pub from_manifest:Manifest,
    pub from_source_us:i64,
}
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SeekOrigin {pub version:u32,pub source_sha256:String,pub context:SeekContext,pub request:PracticeRequest}
#[derive(Debug,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PreparedSeek {pub origin:SeekOrigin,pub prepared:PreparedPractice}

pub fn prepare_seek(source:&str,context:&SeekContext,target_us:i64)->Result<PreparedSeek,String> {
    practice::prepare(source,&context.range)?;
    if target_us<context.range.start_us || target_us>=context.range.end_us{return Err("Seek outside the selected source interval".into());}
    let original=melo_api::parse_song(source)?;
    let from=context.from_request.clone().unwrap_or(PracticeRequest{version:1,arrangement:context.from_manifest.arrangement.clone(),start_us:0,end_us:original.duration_us,part_id:None});
    if from.start_us<context.range.start_us || from.end_us!=context.range.end_us || from.arrangement!=context.range.arrangement || from.part_id!=context.range.part_id || context.from_source_us<from.start_us || context.from_source_us>from.end_us {
        return Err("Seek origin disagrees with the prepared source interval".into());
    }
    if context.from_request.is_some()!=context.from_manifest.settings.practice{return Err("Seek origin has no matching Practice selection".into());}
    let prior=if context.from_request.is_some(){practice::prepare(source,&from)?.song_json}else{source.into()};
    if context.from_manifest!=preparation::manifest(&prior,&from.arrangement,context.from_manifest.settings,&context.from_manifest.generation)?{return Err("Seek origin prepared a different song or generation".into());}
    let request=PracticeRequest{start_us:target_us,..context.range.clone()};
    let prepared=practice::prepare(source,&request)?;
    let origin=SeekOrigin{version:1,source_sha256:format!("{:x}",Sha256::digest(source.as_bytes())),context:context.clone(),request};
    Ok(PreparedSeek{origin,prepared})
}

pub fn verify_origin(source:&str,origin:&SeekOrigin,receipt:&PracticeReceipt,destination:&Manifest)->Result<(),String> {
    let expected=prepare_seek(source,&origin.context,origin.request.start_us)?;
    if *origin!=expected.origin || *receipt!=expected.prepared.receipt(){return Err("Seek source or destination interval changed".into());}
    if !destination.settings.practice || destination.settings.speed_milli!=origin.context.from_manifest.settings.speed_milli || destination.generation==origin.context.from_manifest.generation || *destination!=preparation::manifest(&expected.prepared.song_json,&origin.request.arrangement,destination.settings,&destination.generation)? {
        return Err("Seek requires fresh, acknowledged Practice preparation".into());
    }
    Ok(())
}

pub fn verify_wrapper(source:&str,wrapper:&serde_json::Value)->Result<(),String> {
    let Some(value)=wrapper.get("seek_origin") else{return Ok(());};
    let origin=serde_json::from_value(value.clone()).map_err(|e|e.to_string())?;
    let receipt=serde_json::from_value(wrapper["practice_receipt"].clone()).map_err(|e|e.to_string())?;
    let destination=serde_json::from_value(wrapper["capture_metadata"]["preparation_manifest"].clone()).map_err(|e|e.to_string())?;
    verify_origin(source,&origin,&receipt,&destination)
}
