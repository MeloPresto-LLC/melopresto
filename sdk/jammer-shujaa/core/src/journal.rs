// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Rebuild learning history from individually verified, immutable recordings.
use crate::{Game,Grade,practice::{self,PracticeRequest,PracticeReceipt,PracticeFeedback,AdaptiveDecision,AdaptiveProgress}};
use serde::{Deserialize,Serialize};
use serde_json::Value;
use sha2::{Digest,Sha256};
use std::collections::BTreeMap;

#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
pub struct JournalAttempt {
    pub id:String,pub created_ms:i64,pub request:PracticeRequest,pub feedback:PracticeFeedback,
    pub adaptation:Option<AdaptiveDecision>,
}
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
pub struct ResumePoint {pub request:PracticeRequest,pub progress:AdaptiveProgress,pub from_result_id:String}
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
pub struct JournalSection {
    pub request:PracticeRequest,pub name:String,pub part_name:String,pub attempt_count:usize,
    pub latest_feedback:PracticeFeedback,pub best_timing_permille:Option<u16>,pub best_hold_permille:Option<u16>,
    pub mastered_attempts:usize,pub resume:Option<ResumePoint>,pub issues:Vec<String>,
}
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
pub struct JournalView {pub source_sha256:String,pub profile_id:String,pub attempts:Vec<JournalAttempt>,pub sections:Vec<JournalSection>}

pub struct Journal {source:String,profile_id:String,attempts:BTreeMap<String,JournalAttempt>}
impl Journal {
    pub fn new(source:&str,profile_id:&str)->Result<Self,String> {
        melo_api::parse_song(source)?;
        if profile_id.is_empty() || profile_id.len()>128{return Err("Invalid journal profile".into());}
        Ok(Self{source:source.into(),profile_id:profile_id.into(),attempts:BTreeMap::new()})
    }
    /// Consume one recording at a time; never retain its captures or audio anchors.
    pub fn add(&mut self,id:&str,profile_id:&str,created_ms:i64,wrapper:&str)->Result<(),String> {
        if profile_id!=self.profile_id || id.is_empty() || id.len()>128 || created_ms<0 || self.attempts.contains_key(id){return Err("Journal record has a different profile, invalid identity, or duplicate identity".into());}
        crate::capture::verify_capture(&self.source,wrapper)?;
        let value:Value=serde_json::from_str(wrapper).map_err(|e|e.to_string())?;
        self.add_verified(id,created_ms,&value)
    }
    pub fn add_file(&mut self,id:&str,profile_id:&str,created_ms:i64,path:&std::path::Path)->Result<(),String> {
        if profile_id!=self.profile_id || id.is_empty() || id.len()>128 || created_ms<0 || self.attempts.contains_key(id){return Err("Journal record has a different profile, invalid identity, or duplicate identity".into());}
        let (result,_)=crate::recording::verify(&self.source,path)?;
        if result["id"]!=id || result["profile_id"]!=profile_id{return Err("Journal header differs from the recording".into());}
        self.add_verified(id,created_ms,&result["replay"])
    }
    fn add_verified(&mut self,id:&str,created_ms:i64,value:&Value)->Result<(),String> {
        let receipt:PracticeReceipt=serde_json::from_value(value["practice_receipt"].clone()).map_err(|e|e.to_string())?;
        let feedback=serde_json::from_value(value["practice_feedback"].clone()).map_err(|e|e.to_string())?;
        let adaptation=value.get("practice_adaptation").map(|v|serde_json::from_value(v.clone())).transpose().map_err(|e|e.to_string())?;
        self.attempts.insert(id.into(),JournalAttempt{id:id.into(),created_ms,request:receipt.request,feedback,adaptation});
        Ok(())
    }
    pub fn view(&self)->Result<JournalView,String> {
        let song=melo_api::parse_song(&self.source)?;
        let mut ordered:Vec<_>=self.attempts.values().cloned().collect();ordered.sort_by(|a,b|(a.created_ms,&a.id).cmp(&(b.created_ms,&b.id)));
        let mut groups:BTreeMap<_,Vec<&JournalAttempt>>=BTreeMap::new();
        for attempt in &ordered {groups.entry((attempt.request.start_us,attempt.request.end_us,attempt.request.part_id.clone())).or_default().push(attempt);}
        let mut sections=Vec::new();
        for ((start,end,part),attempts) in groups {
            let latest=attempts.last().ok_or("Empty journal group")?;
            let name=song.sections.iter().find(|s|s.start_us==start && s.end_us==end).map(|s|s.name.clone()).unwrap_or_else(||"Selected interval".into());
            let part_name=part.as_ref().and_then(|id|song.parts.iter().find(|p|&p.id==id)).map(|p|p.name.clone()).unwrap_or_else(||"All target parts".into());
            let mut resume=None;let mut preceding:Option<&AdaptiveDecision>=None;let mut issues=Vec::new();
            for attempt in &attempts {
                let Some(decision)=&attempt.adaptation else {continue};
                let root=decision.before.attempts==0 && decision.before.consecutive_mastered==0;
                let linked=preceding.is_some_and(|prior|prior.after==decision.before && prior.next_request==decision.from_request);
                if root || linked {
                    resume=Some(ResumePoint{request:decision.next_request.clone(),progress:decision.after.clone(),from_result_id:attempt.id.clone()});preceding=Some(decision);
                } else {
                    resume=None;preceding=None;
                    issues.push("An adaptive attempt lacks its preceding verified history; start a fresh series.".into());
                }
            }
            sections.push(JournalSection{request:latest.request.clone(),name,part_name,attempt_count:attempts.len(),latest_feedback:latest.feedback.clone(),best_timing_permille:attempts.iter().filter(|a|!a.feedback.timing_assisted).map(|a|a.feedback.timing_permille).max(),best_hold_permille:attempts.iter().filter(|a|!a.feedback.timing_assisted).map(|a|a.feedback.hold_permille).max(),mastered_attempts:attempts.iter().filter(|a|a.feedback.mastered && !a.feedback.timing_assisted).count(),resume,issues});
        }
        ordered.reverse();
        Ok(JournalView{source_sha256:format!("{:x}",Sha256::digest(self.source.as_bytes())),profile_id:self.profile_id.clone(),attempts:ordered,sections})
    }
    pub fn resume(&self,request:&PracticeRequest)->Result<Option<ResumePoint>,String> {
        practice::prepare(&self.source,request)?;
        Ok(self.view()?.sections.into_iter().find(|s|s.request.start_us==request.start_us && s.request.end_us==request.end_us && s.request.part_id==request.part_id).and_then(|s|s.resume))
    }
}

#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
pub struct ReviewNote {
    pub event_id:String,pub label:String,pub part_name:String,pub section_name:String,
    pub source_onset_us:i64,pub duration_us:i64,pub reason:String,pub hold_permille:u16,pub retry:PracticeRequest,
}
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
pub struct NoteReview {pub source_sha256:String,pub notes:Vec<ReviewNote>}

pub fn review(source:&str,wrapper:&str)->Result<NoteReview,String> {
    crate::capture::verify_capture(source,wrapper)?;
    let value:Value=serde_json::from_str(wrapper).map_err(|e|e.to_string())?;
    review_verified(source,&value)
}
pub fn review_file(source:&str,path:&std::path::Path)->Result<NoteReview,String> {
    let (result,_)=crate::recording::verify(source,path)?;
    review_verified(source,&result["replay"])
}
fn review_verified(source:&str,value:&Value)->Result<NoteReview,String> {
    let prepared=practice::replay_song(source,&value)?;
    let game=Game::replay(&prepared,&value["game"].to_string())?;
    if !game.view().completed {return Err("Note review requires a completed recording".into());}
    let original=melo_api::parse_song(source)?;let song=melo_api::parse_song(&prepared)?;
    let request=if let Some(receipt)=value.get("practice_receipt") {serde_json::from_value::<PracticeReceipt>(receipt.clone()).map_err(|e|e.to_string())?.request} else {PracticeRequest{version:1,arrangement:game.replay.arrangement.clone(),start_us:0,end_us:original.duration_us,part_id:None}};
    let grades:BTreeMap<_,_>=game.judgements.iter().filter_map(|j|j.event_id.as_ref().map(|id|(id,j.grade))).collect();
    let notes_by_id:BTreeMap<_,_>=song.notes.iter().map(|n|(&n.id,n)).collect();
    let mut notes=Vec::new();
    for target in &game.targets {
        let held=if target.base==0{0}else{(target.held_awarded*2000/target.base).min(1000) as u16};
        let accurate=grades.get(&target.id).is_some_and(|g|matches!(g,Grade::Perfect|Grade::Great));
        if accurate && held>=900{continue;}
        let note=notes_by_id.get(&target.id).ok_or("Review target is missing from the prepared song")?;
        let at=note.onset_us+request.start_us;
        let section=original.sections.iter().find(|s|s.start_us<=at && at<s.end_us).ok_or("Review note has no authored section")?;
        let retry=PracticeRequest{start_us:section.start_us,end_us:section.end_us,..request.clone()};
        let label=melo_api::note_name_display_label(note.note.n_per,note.note.n_gen,"melo-canonical-solfa")?;
        let part_name=original.parts.iter().find(|p|p.id==note.part_id).ok_or("Review note has no part")?.name.clone();
        let reason=if target.missed{"Missed note"}else if !accurate{"Timing needs practice"}else{"Released early"};
        notes.push(ReviewNote{event_id:target.id.clone(),label,part_name,section_name:section.name.clone(),source_onset_us:at,duration_us:note.duration_us,reason:reason.into(),hold_permille:held,retry});
    }
    Ok(NoteReview{source_sha256:format!("{:x}",Sha256::digest(source.as_bytes())),notes})
}
