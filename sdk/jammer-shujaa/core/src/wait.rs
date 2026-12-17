// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Wait-for-note policy uses the same structural targets and judgement state.
use crate::Game;
use serde::{Deserialize,Serialize};
use std::collections::BTreeMap;

#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WaitGate {pub source_frame:u64,pub event_ids:Vec<String>}
#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WaitPlan {pub version:u32,pub gates:Vec<WaitGate>}
impl Game {
    pub fn wait_plan(&self,rate:i64,count_in_frames:i64,offset_us:i64)->Result<WaitPlan,String> {
        if !self.replay.settings.practice {return Err("Wait-for-note is available in unscored Practice".into());}
        if !(8000..=384000).contains(&rate) || count_in_frames<0 || !(-500_000..=500_000).contains(&offset_us) {return Err("Invalid wait clock configuration".into());}
        let mut groups:BTreeMap<u64,Vec<String>>=BTreeMap::new();
        for target in &self.targets {
            let numerator=i128::from(count_in_frames)*1_000_000+(i128::from(target.onset)+i128::from(offset_us))*i128::from(rate);
            if numerator<0 {return Err("Input calibration places a required wait before the prepared audio begins".into());}
            let frame=u64::try_from((numerator+999_999)/1_000_000).map_err(|_|"Wait frame overflow")?;
            groups.entry(frame).or_default().push(target.id.clone());
        }
        Ok(WaitPlan{version:1,gates:groups.into_iter().map(|(source_frame,event_ids)|WaitGate{source_frame,event_ids}).collect()})
    }
    pub fn wait_ready(&self,gate:&WaitGate)->Result<bool,String> {
        if !self.replay.settings.practice || gate.event_ids.is_empty(){return Err("Invalid Practice wait group".into());}
        for id in &gate.event_ids {
            let target=self.targets.iter().find(|target|target.id==*id).ok_or("Wait group contains an unknown target")?;
            if !target.consumed{return Ok(false);}
        }
        Ok(true)
    }
}
