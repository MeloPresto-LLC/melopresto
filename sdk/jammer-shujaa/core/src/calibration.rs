// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Human tap/flash calibration policy. Transport clocks do not measure physical
//! touch-to-ear latency. Retain timing bias and residual separately; never use
//! calibration to enlarge a scoring window.
use serde::{Deserialize, Serialize};
use serde_json::Value;

pub const BEATS: usize = 12;
pub const BEAT_US: i64 = 1_000_000;

/// An original, canonical MeloPresto exercise. The button is Kernel-resolved
/// Re0 and remains a real structural note throughout the calibration session.
pub fn exercise()->Result<String,String> {
    use serde_json::json;
    use sha2::{Digest,Sha256};
    let mut song:Value=serde_json::from_str(include_str!("../../../../Songs/CMajor_Scale_Drill.melosong")).map_err(|e|e.to_string())?;
    let class=melo_api::canonical_note_class_catalog().into_iter().find(|(_,name)|name=="Re").ok_or("Kernel Re identity unavailable")?.0;
    let point:Value=serde_json::from_str(&melo_api::note_for_class_octave_json(class,0)?).map_err(|e|e.to_string())?;
    let note=json!({"n_per":point["nPer"],"n_gen":point["nGen"]});
    song["song_id"]=json!("shujaa-calibration-v1");song["title"]=json!("Timing calibration");song["artist"]=json!("MeloPresto");song["license"]=json!("Apache-2.0");
    song["duration_us"]=json!(BEATS as i64*BEAT_US);
    song["notes"]=json!((0..BEATS).map(|i|json!({"id":format!("beat-{i}"),"part_id":"instrument","onset_us":i as i64*BEAT_US,"duration_us":100000,"note":note,"strength":0.6})).collect::<Vec<_>>());
    song["arrangements"]=json!([{"id":"easy","name":"Calibration","level":"easy","event_ids":(0..BEATS).map(|i|format!("beat-{i}")).collect::<Vec<_>>()}]);
    song["sections"]=json!([{"id":"complete","name":"Twelve taps","start_us":0,"end_us":BEATS as i64*BEAT_US}]);
    song["tempo_map"]=json!([{"at_us":0,"bpm":60.0,"numerator":4,"denominator":4}]);
    let request=melo_api::diatonic_song_notation_json("D".into(),0,4,1,&json!([note]).to_string())?;
    let context:Value=serde_json::from_str(&melo_api::song_initial_context_json(&request,BEATS as i64*BEAT_US)?).map_err(|e|e.to_string())?;
    song.as_object_mut().ok_or("Song must be an object")?.extend(context.as_object().ok_or("Kernel context must be an object")?.clone());
    song["provenance"]=json!([{"name":"sdk/jammer-shujaa/core/src/calibration.rs","sha256":format!("{:x}",Sha256::digest(include_bytes!("calibration.rs"))),"license":"Apache-2.0","transformation":"Original twelve-beat tap/flash exercise. Human timing bias is retained; this is not a physical latency measurement."}]);
    melo_api::song_validate_json(&song.to_string()).map_err(String::from)
}

pub fn analyze_capture(source:&str,wrapper:&str)->Result<Estimate,String> {
    crate::capture::verify_capture(source,wrapper)?;
    let actual:Value=serde_json::from_str(&melo_api::song_validate_json(source)?).map_err(|e|e.to_string())?;
    let mut expected:Value=serde_json::from_str(&melo_api::song_validate_json(&exercise()?)?).map_err(|e|e.to_string())?;
    // Preserve the original generator's provenance. A policy-only source edit
    // must not invalidate an otherwise identical, already captured exercise.
    expected["provenance"]=actual["provenance"].clone();
    if actual!=expected {return Err("Calibration must use the canonical twelve-beat exercise".into());}
    let value:Value=serde_json::from_str(wrapper).map_err(|e|e.to_string())?;
    let replay:crate::Replay=serde_json::from_value(value["game"].clone()).map_err(|e|e.to_string())?;
    let metadata=&value["capture_metadata"];
    if !replay.settings.practice || replay.settings.speed_milli!=1000 || metadata["input_offset_us"]!=0 ||
        metadata["display_offset_us"]!=0 || metadata["interruptions"].as_array().is_none_or(|v|!v.is_empty()) ||
        !metadata["wait_plan"].is_null() || value.get("practice_receipt").is_some() {
        return Err("Calibration needs an uninterrupted unadjusted tap sequence at full speed".into());
    }
    let captures=metadata["captures"].as_array().ok_or("Missing calibration captures")?;
    let mut taps=Vec::new();
    for capture in captures {
        if capture["on"]==true {
            if capture["n_per"]!=0 || capture["n_gen"]!=0 {return Err("Use Re₀ for every calibration tap".into());}
            let at=capture["performance_us"].as_i64().ok_or("Invalid calibration tap")?;
            // Count-in is a rehearsal. Its taps are captured, but not fitted.
            if at>=-400000 {taps.push(at);}
        }else if capture.get("state").is_some(){return Err("Musical state changed during calibration".into());}
    }
    estimate(&taps)
}

#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Route {
    pub phone_instance:String,
    pub phone_audio:Value,
    pub mac_audio:Value,
    pub display:Value,
    pub plugin_id:String,
    pub plugin_state_sha256:String,
    pub plugin_latency_frames:u32,
}
impl Route {
    pub fn validate(&self)->Result<(),String> {
        if self.phone_instance.is_empty() || self.phone_instance.len()>256 || self.plugin_id.is_empty() || self.plugin_id.len()>4096 ||
            [&self.phone_audio,&self.mac_audio,&self.display].iter().any(|v|v.as_object().is_none_or(|o|o.is_empty()) || v.to_string().len()>4096) ||
            self.plugin_state_sha256.len()!=64 || !self.plugin_state_sha256.bytes().all(|b|b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
            return Err("Calibration needs the actual phone, audio route, display and plug-in configuration".into());
        }
        Ok(())
    }
}

#[derive(Debug,Clone,PartialEq,Eq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Estimate {
    pub errors_us:Vec<Option<i64>>,
    pub offset_us:i64,
    pub residual_p90_us:i64,
    pub missed_beats:usize,
}

/// Twelve one-second beats. Each attack must identify exactly one beat within
/// 400 ms; extra attacks and large jitter require a retry, not silent trimming.
pub fn estimate(taps:&[i64])->Result<Estimate,String> {
    if !(8..=BEATS).contains(&taps.len()) || taps.windows(2).any(|w|w[0]>=w[1]) {
        return Err("Tap once per beat, for at least eight of the twelve beats".into());
    }
    let mut errors_us=vec![None;BEATS];
    for &tap in taps {
        if !(-400_000..=(BEATS as i64-1)*BEAT_US+400_000).contains(&tap) {return Err("A calibration tap was outside the beat sequence".into());}
        let index=(tap+BEAT_US/2).div_euclid(BEAT_US) as usize;
        let error=tap-index as i64*BEAT_US;
        if error.abs()>400_000 || errors_us[index].replace(error).is_some() {return Err("Ambiguous or repeated calibration tap; try the sequence again".into());}
    }
    let mut sorted:Vec<i64>=errors_us.iter().flatten().copied().collect();sorted.sort_unstable();
    let count=sorted.len();let offset_us=(sorted[(count-1)/2]+sorted[count/2])/2;
    let mut residual:Vec<_>=sorted.iter().map(|e|(e-offset_us).abs()).collect();residual.sort_unstable();
    let residual_p90_us=residual[(count*9).div_ceil(10)-1];
    if residual_p90_us>50_000 {return Err("Tap timing varies by more than 50 ms; repeat the calibration sequence".into());}
    Ok(Estimate{errors_us,offset_us,residual_p90_us,missed_beats:BEATS-count})
}
fn verify_estimate(report:&Estimate)->Result<(),String> {
    if report.errors_us.len()!=BEATS {return Err("Calibration beat receipt is incomplete".into());}
    let taps:Result<Vec<_>,_>=report.errors_us.iter().enumerate().filter_map(|(i,e)|e.map(|v|(i as i64*BEAT_US).checked_add(v).ok_or("Calibration time overflow"))).collect();
    if estimate(&taps?)?!=*report {return Err("Calibration summary disagrees with its retained tap errors".into());}
    Ok(())
}

#[derive(Debug,Clone,PartialEq,Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Calibration {
    pub version:u32,
    pub route:Route,
    pub audio:Estimate,
    pub visual:Estimate,
    pub input_refinement_us:i64,
    pub display_refinement_us:i64,
}
impl Calibration {
    pub fn new(route:Route,audio:Estimate,visual:Estimate,input_refinement_us:i64,display_refinement_us:i64)->Result<Self,String> {
        let value=Self{version:1,route,audio,visual,input_refinement_us,display_refinement_us};
        value.offsets(&value.route)?;Ok(value)
    }
    pub fn offsets(&self,actual:&Route)->Result<(i64,i64),String> {
        self.route.validate()?;actual.validate()?;
        if self.route.phone_audio["device_id"].as_i64().is_none_or(|id|id<=0) {return Err("This phone audio backend cannot identify its active output; play with zero offsets or use an identifiable route for calibration".into());}
        if self.version!=1 {return Err("Unsupported calibration record".into());}
        if self.route!=*actual {return Err("Device, audio route, sound or display changed; calibrate this setup again".into());}
        verify_estimate(&self.audio)?;verify_estimate(&self.visual)?;
        if [self.input_refinement_us,self.display_refinement_us].iter().any(|v|!(-500_000..=500_000).contains(v)) {return Err("Manual calibration refinement must be within 500 ms".into());}
        let input=self.audio.offset_us+self.input_refinement_us;
        let display=self.visual.offset_us-self.audio.offset_us+self.display_refinement_us;
        if [input,display].iter().any(|v|!(-500_000..=500_000).contains(v)) {return Err("Combined calibration offset exceeds 500 ms".into());}
        Ok((input,display))
    }
}
