// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Practice selects authored events; the Kernel owns faithful document excerpts.
use crate::{Game,Grade};
use serde::{Deserialize,Serialize};
use sha2::{Digest,Sha256};
use std::collections::BTreeSet;

#[derive(Debug,Clone,Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct PracticeRequest {
    pub version:u32,pub arrangement:String,pub start_us:i64,pub end_us:i64,pub part_id:Option<String>,
}
#[derive(Debug,Clone,Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct PreparedPractice {pub request:PracticeRequest,pub source_sha256:String,pub song_sha256:String,pub song_json:String}
#[derive(Debug,Clone,Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct PracticeReceipt {pub request:PracticeRequest,pub source_sha256:String,pub song_sha256:String}
impl PreparedPractice {
    pub fn receipt(&self)->PracticeReceipt {PracticeReceipt{request:self.request.clone(),source_sha256:self.source_sha256.clone(),song_sha256:self.song_sha256.clone()}}
}
fn hash(text:&str)->String {format!("{:x}",Sha256::digest(text.as_bytes()))}

/// Reconstruct exactly what the paired phone prepared, using the immutable
/// source plus the saved selection. Derived Practice cannot enter ranked play.
pub fn replay_song(source:&str,wrapper:&serde_json::Value)->Result<String,String> {
    let Some(value)=wrapper.get("practice_receipt") else {return Ok(source.into())};
    let receipt:PracticeReceipt=serde_json::from_value(value.clone()).map_err(|e|e.to_string())?;
    let prepared=prepare(source,&receipt.request)?;
    if prepared.receipt()!=receipt || wrapper["game"]["settings"]["practice"]!=true || wrapper["game"]["arrangement"]!=receipt.request.arrangement {
        return Err("Practice source, selection or scoring mode disagrees with its receipt".into());
    }
    Ok(prepared.song_json)
}

pub fn prepare(source:&str,request:&PracticeRequest)->Result<PreparedPractice,String> {
    if request.version!=1 {return Err("Unsupported Practice selection version".into());}
    let excerpt=melo_api::song_excerpt_json(source,request.start_us,request.end_us)?;
    let mut song:melo_api::SongSourceV4=serde_json::from_str(&excerpt).map_err(|e|e.to_string())?;
    if let Some(part)=&request.part_id {
        if !song.parts.iter().any(|p|&p.id==part) {return Err("Unknown Practice part".into());}
    }
    let allowed:BTreeSet<_>=song.notes.iter().filter(|n|request.part_id.as_ref().is_none_or(|p|&n.part_id==p)).map(|n|n.id.clone()).collect();
    let selected=song.arrangements.iter_mut().find(|a|a.id==request.arrangement).ok_or("The arrangement has no notes in this interval")?;
    selected.event_ids.retain(|id|allowed.contains(id));
    if selected.event_ids.is_empty() {return Err("The selected part has no target notes in this interval".into());}
    // The excerpt carries the source hash and clipping operation. The exact
    // part/arrangement selection is retained separately in the replay recipe.
    let song_json=melo_api::song_validate_json(&serde_json::to_string(&song).map_err(|e|e.to_string())?)?;
    Ok(PreparedPractice{request:request.clone(),source_sha256:hash(source),song_sha256:hash(&song_json),song_json})
}

#[derive(Debug,Clone,Serialize,Deserialize,PartialEq,Eq)]
pub struct PracticeLevel {pub arrangement:String,pub name:String,pub level:String,pub target_count:usize}
#[derive(Debug,Clone,Serialize,Deserialize,PartialEq,Eq)]
pub struct PracticeSection {pub id:String,pub name:String,pub start_us:i64,pub end_us:i64,pub levels:Vec<PracticeLevel>,pub issue:Option<String>}
#[derive(Debug,Clone,Serialize,Deserialize,PartialEq,Eq)]
pub struct PracticeCatalog {pub source_sha256:String,pub sections:Vec<PracticeSection>,pub policy:AdaptivePolicy}

/// Each section derives its candidates from authored arrangements. Adaptive
/// selection requires unique difficulty labels and nested event sets. It does
/// not infer melody, harmony or ornaments from an unreviewed transcription.
pub fn catalog(source:&str,part_id:Option<&str>)->Result<PracticeCatalog,String> {
    let song=melo_api::parse_song(source)?;
    if part_id.is_some_and(|part|!song.parts.iter().any(|p|p.id==part)) {return Err("Unknown Practice part".into());}
    let mut sections=vec![];
    let mut arrangements:Vec<_>=song.arrangements.iter().collect();arrangements.sort_by_key(|a|a.level);
    for section in &song.sections {
        let available:BTreeSet<_>=song.notes.iter().filter(|n|n.onset_us<section.end_us && n.onset_us+n.duration_us>section.start_us && part_id.is_none_or(|part|n.part_id==part)).map(|n|n.id.clone()).collect();
        let(mut previous,mut labels,mut levels,mut issue)=(BTreeSet::new(),BTreeSet::new(),vec![],None);
        for arrangement in &arrangements {
            let level=serde_json::to_value(arrangement.level).map_err(|e|e.to_string())?.as_str().ok_or("Invalid difficulty")?.to_string();
            // The historical Expert arrangements belong to the excluded
            // two-phone mode; they remain preserved in the song document.
            if level=="expert" {continue;}
            let included:BTreeSet<_>=arrangement.event_ids.iter().filter(|id|available.contains(*id)).cloned().collect();
            if included.is_empty() {continue;}
            if !labels.insert(level.clone()) {issue=Some("Choose or correct the section arrangements: more than one arrangement uses the same difficulty.".into());}
            if !previous.is_subset(&included) {issue=Some("Review the section levels: a harder arrangement removes or replaces notes from an easier one.".into());}
            levels.push(PracticeLevel{arrangement:arrangement.id.clone(),name:arrangement.name.clone(),level,target_count:included.len()});
            previous=included;
        }
        if levels.is_empty() {issue=Some("This section has no authored one-phone targets for the selected part.".into());}
        sections.push(PracticeSection{id:section.id.clone(),name:section.name.clone(),start_us:section.start_us,end_us:section.end_us,levels,issue});
    }
    Ok(PracticeCatalog{source_sha256:hash(source),sections,policy:AdaptivePolicy::default()})
}

#[derive(Debug,Clone,Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct PracticeFeedback {pub timing_permille:u16,pub hold_permille:u16,pub mastered:bool,pub timing_assisted:bool,pub review_event_ids:Vec<String>,pub wrong_notes:usize}

pub fn evaluate(song:&str,replay:&str)->Result<PracticeFeedback,String> {
    let game=Game::replay(song,replay)?;
    if !game.replay.settings.practice || !game.view().completed {return Err("Practice feedback requires a completed unscored attempt".into());}
    let accurate:BTreeSet<_>=game.judgements.iter().filter(|j|matches!(j.grade,Grade::Perfect|Grade::Great)).filter_map(|j|j.event_id.as_ref()).collect();
    let wrong_notes=game.judgements.iter().filter(|j|j.grade==Grade::Wrong).count();
    let(state_accurate,state_total)=game.state_tracking.accuracy_counts();
    let timing_permille=((accurate.len()+state_accurate)*1000/(game.targets.len()+wrong_notes+state_total).max(1)) as u16;
    let mut held_total=0;let mut review_event_ids=vec![];
    for target in &game.targets {
        let held=if target.base==0 {0}else{(target.held_awarded*2000/target.base).min(1000)};
        held_total+=held;
        if held<900 || !accurate.contains(&target.id) {review_event_ids.push(target.id.clone());}
    }
    let hold_permille=(held_total/game.targets.len().max(1) as u64) as u16;
    let timing_assisted=game.interruptions()>0;
    Ok(PracticeFeedback{timing_permille,hold_permille,mastered:timing_permille>=900 && hold_permille>=900 && !timing_assisted,timing_assisted,review_event_ids,wrong_notes})
}
pub fn evaluate_assisted(song:&str,replay:&str,assisted:bool)->Result<PracticeFeedback,String> {
    let mut feedback=evaluate(song,replay)?;
    feedback.timing_assisted|=assisted;
    if feedback.timing_assisted{feedback.mastered=false;}
    Ok(feedback)
}

#[derive(Debug,Clone,Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct AdaptivePolicy {pub version:u32,pub promote_permille:u16,pub demote_permille:u16,pub consecutive_attempts:u16}
impl Default for AdaptivePolicy {fn default()->Self {Self{version:1,promote_permille:900,demote_permille:700,consecutive_attempts:2}}}
#[derive(Debug,Clone,Default,Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct AdaptiveProgress {pub level_index:usize,pub consecutive_mastered:u16,pub attempts:u64}
impl AdaptiveProgress {
    /// Called only between completed attempts; the active chart never changes.
    pub fn record(&mut self,feedback:&PracticeFeedback,levels:usize,policy:&AdaptivePolicy)->Result<usize,String> {
        if feedback.timing_assisted || levels==0 || self.level_index>=levels || policy.version!=1 || policy.promote_permille>1000 || policy.demote_permille>=policy.promote_permille || policy.consecutive_attempts==0 || feedback.timing_permille>1000 || feedback.hold_permille>1000 {
            return Err("Invalid adaptive Practice state or policy".into());
        }
        let attempts=self.attempts.checked_add(1).ok_or("Practice attempt count overflow")?;
        let quality=feedback.timing_permille.min(feedback.hold_permille);
        if quality>=policy.promote_permille {
            self.consecutive_mastered=self.consecutive_mastered.saturating_add(1);
            if self.consecutive_mastered>=policy.consecutive_attempts {
                self.level_index=(self.level_index+1).min(levels-1);self.consecutive_mastered=0;
            }
        } else {
            self.consecutive_mastered=0;
            if quality<policy.demote_permille {self.level_index=self.level_index.saturating_sub(1);}
        }
        self.attempts=attempts;Ok(self.level_index)
    }
}

#[derive(Debug,Clone,Serialize,Deserialize,PartialEq,Eq)]
#[serde(deny_unknown_fields)]
pub struct AdaptiveDecision {
    pub version:u32,pub source_sha256:String,pub section_id:String,
    pub from_request:PracticeRequest,pub next_request:PracticeRequest,
    pub feedback:PracticeFeedback,pub policy:AdaptivePolicy,
    pub before:AdaptiveProgress,pub after:AdaptiveProgress,
}

/// Select only from the reviewed nested levels for this exact authored section.
/// The decision is saved with the completed attempt and reproduced offline.
pub fn next_selection(source:&str,request:&PracticeRequest,replay:&str,progress:Option<AdaptiveProgress>)->Result<AdaptiveDecision,String> {
    let prepared=prepare(source,request)?;
    let feedback=evaluate(&prepared.song_json,replay)?;
    let catalog=catalog(source,request.part_id.as_deref())?;
    let section=catalog.sections.iter().find(|s|s.start_us==request.start_us && s.end_us==request.end_us).ok_or("Adaptive Practice requires one complete authored section")?;
    if let Some(issue)=&section.issue {return Err(issue.clone());}
    let index=section.levels.iter().position(|l|l.arrangement==request.arrangement).ok_or("Arrangement is not an authored adaptive level")?;
    let before=progress.unwrap_or(AdaptiveProgress{level_index:index,..Default::default()});
    if before.level_index!=index {return Err("Adaptive history belongs to a different selected level".into());}
    let policy=AdaptivePolicy::default();let mut after=before.clone();
    let next=after.record(&feedback,section.levels.len(),&policy)?;
    let mut next_request=request.clone();next_request.arrangement=section.levels[next].arrangement.clone();
    Ok(AdaptiveDecision{version:1,source_sha256:catalog.source_sha256,section_id:section.id.clone(),from_request:request.clone(),next_request,feedback,policy,before,after})
}

pub fn verify_adaptation(source:&str,wrapper:&serde_json::Value)->Result<(),String> {
    if let Some(value)=wrapper.get("practice_adaptation") {
        let decision:AdaptiveDecision=serde_json::from_value(value.clone()).map_err(|e|e.to_string())?;
        let receipt:PracticeReceipt=serde_json::from_value(wrapper["practice_receipt"].clone()).map_err(|e|e.to_string())?;
        if decision.from_request!=receipt.request || next_selection(source,&receipt.request,&wrapper["game"].to_string(),Some(decision.before.clone()))?!=decision {
            return Err("Adaptive decision does not reproduce from the completed attempt".into());
        }
    }
    Ok(())
}
