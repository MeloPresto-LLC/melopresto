// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! SDK state adjudication. The Kernel validates musical states and compares
//! exact tuning; performer revisions never stand in for that comparison.
use crate::Grade;
use serde::{Deserialize,Serialize};
use std::collections::BTreeSet;

/// A conventional pitch name (a letter, an alteration and an octave, such as
/// B♭4) in the shape `melo-api` reads and writes.
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PitchName {pub step:char,pub alter:i32,pub octave:i32}
/// Whole periods and generators on the lattice.
#[derive(Debug,Clone,Copy,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LatticeInterval {#[serde(rename="nPer")] pub n_per:i32,#[serde(rename="nGen")] pub n_gen:i32}
/// Which pitch a state's Reference Pitch (the pitch `Re0` sounds) is: a stated
/// pitch name and the key changes made since, in the shape of
/// `melo_api::melo_staff_state_v1_reference_identity_json`. A tuning states
/// only the Reference Pitch's frequency, and a frequency has no spelling. The
/// displacement is kept unfolded, as the Kernel keeps it, so the pitch stays
/// identified when no conventional name spells it.
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ReferenceIdentity {pub initial:PitchName,pub displacement:LatticeInterval}
impl ReferenceIdentity {
    /// The Reference Pitch of song state `index`, as the Kernel states it from
    /// the song's reference timeline.
    pub fn of_song_state(song:&melo_api::SongDocumentDto,index:usize)->Result<Self,String> {
        let state=song.state_map.get(index).ok_or("Unknown song state")?;
        let notation=serde_json::to_string(&state.notation).map_err(|e|e.to_string())?;
        serde_json::from_str(&melo_api::melo_staff_state_v1_reference_identity_json(&notation)?).map_err(|e|e.to_string())
    }
}

/// How closely the Reference Pitch frequency a phone reports after a key
/// change must agree with the frequency its stated interval gives. The phone's
/// sound holds the frequency in 32 bits, about 7 significant digits.
const KEY_CHANGE_FREQUENCY_TOLERANCE:f64=1e-5;

#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PerformedState {pub snapshot:melo_api::DtSnapshotDto,pub tonic:[i32;2],pub mode:String,pub reference:ReferenceIdentity}
impl PerformedState {
    pub fn from_song(song:&melo_api::SongDocumentDto,index:usize)->Result<Self,String> {
        let state=song.state_map.get(index).ok_or("Unknown song state")?;
        Ok(Self{snapshot:state.snapshot.clone(),tonic:[state.tonic.n_per,state.tonic.n_gen],mode:state.mode.clone(),reference:ReferenceIdentity::of_song_state(song,index)?})
    }
    /// The state after the jammist changed key by hand: the phone reports the
    /// tuning it now sounds and the lattice interval the Reference Pitch moved
    /// by. The tonic and the mode stay; the Reference Pitch moves by that
    /// interval. The report is refused unless the interval, under this
    /// state's period and generator, gives the reported frequency, and unless
    /// nothing else in the tuning changed.
    pub fn after_key_change(&self,snapshot:melo_api::DtSnapshotDto,n_per:i32,n_gen:i32)->Result<Self,String> {
        melo_api::validate_realtime_snapshot(snapshot.clone())?;
        let (before,after)=(&self.snapshot.tuning,&snapshot.tuning);
        if snapshot.fingerprint!=self.snapshot.fingerprint || after.period_cents!=before.period_cents || after.generator_cents!=before.generator_cents
            || after.tone_diamond_x!=before.tone_diamond_x || after.tone_diamond_y!=before.tone_diamond_y {
            return Err("A key change may change only the Reference Pitch".into());
        }
        let cents=f64::from(n_per)*before.period_cents+f64::from(n_gen)*before.generator_cents;
        let expected=before.reference_tone_hz*(cents/1200.0).exp2();
        if !(after.reference_tone_hz/expected-1.0).abs().le(&KEY_CHANGE_FREQUENCY_TOLERANCE) {
            return Err(format!("The reported key-change interval ({n_per} periods, {n_gen} generators) gives {expected} Hz, but the phone reports {} Hz",after.reference_tone_hz));
        }
        let displacement=LatticeInterval{
            n_per:self.reference.displacement.n_per.checked_add(n_per).ok_or("Key changes exceed the lattice coordinate range")?,
            n_gen:self.reference.displacement.n_gen.checked_add(n_gen).ok_or("Key changes exceed the lattice coordinate range")?,
        };
        Ok(Self{snapshot,tonic:self.tonic,mode:self.mode.clone(),reference:ReferenceIdentity{initial:self.reference.initial.clone(),displacement}})
    }
}
pub fn matching_revisions(source:&str,actual:&PerformedState)->Result<Vec<u64>,String> {
    let song=melo_api::parse_song(source)?;
    melo_api::validate_realtime_snapshot(actual.snapshot.clone())?;
    melo_api::note_for_lattice_json(actual.tonic[0],actual.tonic[1])?;
    if actual.mode.is_empty() || actual.mode.len()>64{return Err("Invalid performed mode label".into());}
    Ok(song.state_map.iter().filter(|state|{
        if actual.tonic!=[state.tonic.n_per,state.tonic.n_gen] || actual.mode!=state.mode{return false;}
        let mut requested=state.snapshot.clone();requested.revision=actual.snapshot.revision;requested.effective_sequence=actual.snapshot.effective_sequence;
        melo_api::verify_prepared_realtime_snapshot(&requested,&actual.snapshot).is_ok()
    }).map(|state|state.revision).collect())
}

#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StateJudgement {pub expected_revision:Option<u64>,pub grade:Grade,pub error_us:i64,pub at_us:i64}
struct Target {at_us:i64,revision:u64,consumed:bool,missed:bool}
pub(crate) struct Tracking {
    timeline:Vec<(i64,u64)>,targets:Vec<Target>,
    current:Option<(u64,BTreeSet<u64>)>,
    pub judgements:Vec<StateJudgement>,
}
impl Tracking {
    pub fn new(song:&melo_api::SongDocumentDto,speed:u16)->Self {
        let scaled=|at:i64|at*1000/i64::from(speed);
        Self{timeline:song.state_map.iter().map(|s|(scaled(s.at_us),s.revision)).collect(),targets:song.state_map.iter().skip(1).filter(|s|s.require_gesture).map(|s|Target{at_us:scaled(s.at_us),revision:s.revision,consumed:false,missed:false}).collect(),current:None,judgements:vec![]}
    }
    pub fn active(&self)->bool {self.current.is_some()}
    pub fn check_change(&self,performed_revision:u64,matching:&[u64],gesture:bool)->Result<(),String> {
        if performed_revision==0 || self.current.as_ref().is_some_and(|(revision,_)|performed_revision<=*revision) || matching.windows(2).any(|v|v[0]>=v[1]) || matching.iter().any(|revision|!self.timeline.iter().any(|(_,expected)|expected==revision)) || (!self.active() && gesture) {return Err("Invalid or stale performed state".into());}
        Ok(())
    }
    /// Successful gestures add no note points or streak, so repeated state
    /// commands cannot farm points. A wrong, late or marginal gesture breaks
    /// the streak; missing a required gesture is recorded independently.
    pub fn change(&mut self,at_us:i64,revision:u64,matching:Vec<u64>,gesture:bool)->bool {
        let matching:BTreeSet<_>=matching.into_iter().collect();
        let mut breaks_streak=false;
        if gesture {
            let candidate=self.targets.iter().enumerate().filter(|(_,t)|!t.consumed && !t.missed && matching.contains(&t.revision) && (at_us-t.at_us).abs()<=100000).min_by_key(|(i,t)|((at_us-t.at_us).abs(),*i)).map(|(i,_)|i);
            let judgement=if let Some(index)=candidate {let target=&mut self.targets[index];target.consumed=true;let error=at_us-target.at_us;let grade=match error.abs(){0..=30000=>Grade::Perfect,30001..=60000=>Grade::Great,_=>Grade::Good};breaks_streak=grade==Grade::Good;StateJudgement{expected_revision:Some(target.revision),grade,error_us:error,at_us}}
            else{breaks_streak=true;StateJudgement{expected_revision:None,grade:Grade::Wrong,error_us:0,at_us}};
            self.judgements.push(judgement);
        }
        self.current=Some((revision,matching));breaks_streak
    }
    pub fn expires(&mut self,at_us:i64)->bool {
        if !self.active(){return false;}
        let mut missed=false;
        for target in &mut self.targets {if !target.consumed && !target.missed && at_us>target.at_us+100000 {target.missed=true;missed=true;self.judgements.push(StateJudgement{expected_revision:Some(target.revision),grade:Grade::Miss,error_us:100001,at_us:target.at_us+100001});}}
        missed
    }
    pub fn current_matches(&self,at_us:i64)->Option<bool> {
        self.current.as_ref().map(|(_,matching)|matching.contains(&self.timeline[self.timeline.partition_point(|(at,_)|*at<=at_us).saturating_sub(1)].1))
    }
    pub fn matches(&self,performed:u64,expected:u64)->bool {self.current.as_ref().map_or(performed==expected,|(revision,matching)|performed==*revision && matching.contains(&expected))}
    pub fn matches_held(&self,performed:u64,onset_revision:u64,at_us:i64)->bool {
        let expected=if self.active(){self.timeline[self.timeline.partition_point(|(at,_)|*at<=at_us).saturating_sub(1)].1}else{onset_revision};
        self.matches(performed,expected)
    }
    pub fn held_us(&self,start:i64,end:i64)->i64 {
        if end<=start{return 0;}
        let Some((_,matching))=&self.current else{return end-start;};
        let mut index=self.timeline.partition_point(|(at,_)|*at<=start).saturating_sub(1);
        let mut at=start;let mut result=0;
        while at<end {let until=self.timeline.get(index+1).map_or(end,|(next,_)|(*next).min(end));if matching.contains(&self.timeline[index].1){result+=until-at;}at=until;index+=1;}
        result
    }
    pub fn accuracy_counts(&self)->(usize,usize) {
        if !self.active(){return (0,0);}
        let accurate=self.judgements.iter().filter(|j|matches!(j.grade,Grade::Perfect|Grade::Great)).count();
        let wrong=self.judgements.iter().filter(|j|j.grade==Grade::Wrong).count();
        (accurate,self.targets.len()+wrong)
    }
}
