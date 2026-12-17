// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Offline verification of the original phone clock and device-sample brackets.
//! This checks internal consistency, not cryptographic authenticity of a result.
use crate::{Action,Game,Input,Replay};
use serde::{Deserialize,Serialize};
use std::collections::{BTreeMap,BTreeSet};
use melo_audio_contracts::transport::{SourceTransition,source_position};

#[derive(Deserialize)]
struct CaptureClock {
    source_sequence:u64,source_ns:i64,received_host_ns:i64,peer_minus_host_ns:i64,
    uncertainty_ns:i64,estimate_at_ns:i64,host_ns:i64,performance_us:i64,
    before_anchor:i64,after_anchor:i64,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct NoteCapture {
    #[serde(flatten)] clock:CaptureClock,
    on:bool,voice:u64,
    n_per:Option<i32>,n_gen:Option<i32>,state_revision:Option<u64>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct StateCapture {#[serde(flatten)] clock:CaptureClock,state:crate::states::PerformedState,gesture:bool}
#[derive(Deserialize)]
#[serde(untagged)]
enum Capture {Note(NoteCapture),State(StateCapture)}
impl std::ops::Deref for Capture {type Target=CaptureClock;fn deref(&self)->&Self::Target {match self {Self::Note(c)=>&c.clock,Self::State(c)=>&c.clock}}}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Metadata {
    preparation_manifest:crate::preparation::Manifest,
    version:u32,playback_generation:String,sample_rate:i64,count_in_frames:i64,input_offset_us:i64,
    plugin_latency_frames:i64,profile_transactions:u64,pitch_update_count:u64,
    plugin_state_sha256:Option<String>,clock_samples_observed:u64,
    anchors:Vec<[i64;2]>,captures:Vec<Capture>,
    source_transitions:Vec<SourceTransition>,wait_plan:Option<crate::wait::WaitPlan>,
    interruptions:Option<Vec<Interruption>>,
    initial_performed_state:Option<crate::states::PerformedState>,
    route:Option<crate::calibration::Route>,
    calibration:Option<crate::calibration::Calibration>,
    display_offset_us:Option<i64>,
    plugin_id:Option<String>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Interruption {
    capture_index:usize,at_us:i64,pause_device_frame:i64,capture_frontier_frame:i64,resume_device_frame:i64,
    playback_generation:String,preparation_manifest:crate::preparation::Manifest,
    prepared_state:Option<crate::states::PerformedState>,
}
#[derive(Debug,Serialize,PartialEq,Eq)]
pub struct CaptureReceipt {pub captures:usize,pub scored_inputs:usize,pub retained_anchors:usize}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CaptureRow {capture:Capture,anchors:[[i64;2];2]}

struct Rows<R> {reader:R,bytes:u64,finished:bool}
impl<R:std::io::BufRead> Iterator for Rows<R> {
    type Item=Result<CaptureRow,String>;
    fn next(&mut self)->Option<Self::Item> {
        use std::io::{Read,BufRead};
        if self.finished{return None;}
        let mut line=Vec::new();
        match self.reader.by_ref().take(crate::recording::MAX_CAPTURE_ROW_BYTES+1).read_until(b'\n',&mut line) {
            Ok(0)=>{self.finished=true;None},
            Ok(n)=>{
                self.bytes+=n as u64;
                if n as u64>crate::recording::MAX_CAPTURE_ROW_BYTES || self.bytes>crate::recording::MAX_RECORDING_BYTES || line.last()!=Some(&b'\n') {
                    self.finished=true;return Some(Err("Oversized or truncated capture row".into()));
                }
                Some(serde_json::from_slice(&line).map_err(|e|e.to_string()))
            },
            Err(e)=>{self.finished=true;Some(Err(e.to_string()))},
        }
    }
}

pub fn verify_capture(song:&str,wrapper:&str)->Result<CaptureReceipt,String>{
    let value:serde_json::Value=serde_json::from_str(wrapper).map_err(|e|e.to_string())?;
    let metadata:Metadata=serde_json::from_value(value["capture_metadata"].clone()).map_err(|e|e.to_string())?;
    verify_contents(song,&value,metadata,None)
}

/// Storage adapter: the archive carries each original capture beside its exact
/// two audio brackets. All musical/time checks remain in verify_contents.
pub fn verify_capture_stream<R:std::io::BufRead>(song:&str,header:&str,reader:R,count:usize)->Result<CaptureReceipt,String> {
    if count>crate::recording::MAX_CAPTURE_ROWS{return Err("Capture receipt exceeds bounds".into());}
    let mut value:serde_json::Value=serde_json::from_str(header).map_err(|e|e.to_string())?;
    let metadata=value.get_mut("capture_metadata").and_then(|v|v.as_object_mut()).ok_or("Missing capture metadata")?;
    if metadata.contains_key("captures") || metadata.contains_key("anchors"){return Err("Stream header also contains inline capture proof".into());}
    metadata.insert("captures".into(),serde_json::json!([]));metadata.insert("anchors".into(),serde_json::json!([]));
    let metadata:Metadata=serde_json::from_value(value["capture_metadata"].clone()).map_err(|e|e.to_string())?;
    verify_contents(song,&value,metadata,Some((Box::new(Rows{reader,bytes:0,finished:false}),count)))
}

fn verify_contents<'a>(song:&str,value:&serde_json::Value,mut metadata:Metadata,stream:Option<(Box<dyn Iterator<Item=Result<CaptureRow,String>>+'a>,usize)>)->Result<CaptureReceipt,String>{

    crate::navigation::verify_wrapper(song,&value)?;
    crate::practice::verify_adaptation(song,&value)?;
    let prepared_song=crate::practice::replay_song(song,&value)?;
    let song=prepared_song.as_str();
    let replay:Replay=serde_json::from_value(value["game"].clone()).map_err(|e|e.to_string())?;
    let game=Game::replay(song,&value["game"].to_string())?;
    let require=|condition:bool,message:&str|if condition{Ok(())}else{Err(message.to_string())};
    require((3..=6).contains(&metadata.version),"Unsupported capture receipt version")?;
    require((metadata.version>=4)==metadata.interruptions.is_some(),"Interruption metadata requires capture version 4 or later")?;
    require((metadata.version>=5)==metadata.initial_performed_state.is_some(),"Performed state requires capture version 5 or later")?;
    require((metadata.version==6)==metadata.route.is_some() && (metadata.version==6)==metadata.display_offset_us.is_some(),"Route and display offsets require capture version 6")?;
    if let Some(route)=&metadata.route {
        route.validate()?;
        require(metadata.plugin_id.as_deref()==Some(route.plugin_id.as_str()),"Calibration identifies a different rendered plug-in")?;
        require(Some(route.plugin_state_sha256.as_str())==metadata.plugin_state_sha256.as_deref() && i64::from(route.plugin_latency_frames)==metadata.plugin_latency_frames,"Calibration route disagrees with the rendered plug-in receipt")?;
        let offsets=metadata.calibration.as_ref().map(|c|c.offsets(route)).transpose()?.unwrap_or((0,0));
        require(offsets==(metadata.input_offset_us,metadata.display_offset_us.unwrap()),"Applied offsets disagree with the route-bound calibration")?;
    }else{require(metadata.calibration.is_none(),"Calibration has no audio route receipt")?;}
    let streamed=stream.is_some();
    let capture_count=stream.as_ref().map_or(metadata.captures.len(),|(_,count)|*count);
    let mut inline=std::mem::take(&mut metadata.captures).into_iter();
    let mut stream=stream.map(|(rows,_)|rows);
    let interruptions=metadata.interruptions.as_deref().unwrap_or(&[]);
    require(interruptions.len()==game.interruptions() && interruptions.len()<=10000,"Manual interruption count disagrees with the replay")?;
    require(metadata.preparation_manifest==crate::preparation::manifest(song,&replay.arrangement,replay.settings,&metadata.playback_generation)?,"Prepared song manifest disagrees with the replay")?;
    require(metadata.playback_generation.len()==36 && metadata.playback_generation.chars().all(|c|c.is_ascii_hexdigit()||c=='-'),"Invalid playback generation")?;
    require((8000..=384000).contains(&metadata.sample_rate) && metadata.count_in_frames>=0 && (-500_000..=500_000).contains(&metadata.input_offset_us) && metadata.plugin_latency_frames>=0,"Invalid capture clock configuration")?;
    require(metadata.profile_transactions<=65536 && metadata.pitch_update_count<=4_000_000 && metadata.plugin_state_sha256.as_ref().is_none_or(|s|s.len()==64 && s.chars().all(|c|c.is_ascii_hexdigit())),"Invalid plug-in receipt")?;
    require(capture_count<=crate::recording::MAX_CAPTURE_ROWS && metadata.anchors.len()<=capture_count*2 && metadata.anchors.len() as u64<=metadata.clock_samples_observed.saturating_add(1),"Capture receipt exceeds bounds")?;
    melo_audio_contracts::transport::validate(&metadata.source_transitions)?;
    let mut generations=BTreeSet::from([metadata.playback_generation.as_str()]);
    let mut previous_index=0;let mut previous_resume=-1;
    for pause in interruptions {
        require((metadata.version>=5)==pause.prepared_state.is_some(),"Resume state requires capture version 5 or later")?;
        require(pause.capture_index>=previous_index && pause.capture_index<=capture_count && pause.pause_device_frame>previous_resume && pause.capture_frontier_frame>=pause.pause_device_frame && pause.resume_device_frame>pause.capture_frontier_frame,"Invalid manual interruption order")?;
        let source=source_position(&metadata.source_transitions,i128::from(pause.pause_device_frame),1)?;
        require(source_position(&metadata.source_transitions,i128::from(pause.resume_device_frame),1)?==source,"Source moved during a manual pause")?;
        let at=((source-i128::from(metadata.count_in_frames))*1_000_000/i128::from(metadata.sample_rate)-i128::from(metadata.input_offset_us)).max(-100000);
        require(at==i128::from(pause.at_us),"Manual interruption changed the game position")?;
        require(generations.insert(pause.playback_generation.as_str()) && pause.preparation_manifest==crate::preparation::manifest(song,&replay.arrangement,replay.settings,&pause.playback_generation)?,"Resume reused a generation or prepared a different song")?;
        previous_index=pause.capture_index;previous_resume=pause.resume_device_frame;
    }
    let mut wait_game=Game::new(song,&replay.arrangement,replay.settings)?;
    let mut performed=metadata.initial_performed_state.clone();
    let mut initial_action=None;
    if let Some(actual)=&performed {
        let original=melo_api::parse_song(song)?;
        let matching=crate::states::matching_revisions(song,actual)?;
        require(matching.contains(&original.state_map[0].revision),"Initial performed state differs from the prepared song")?;
        melo_api::verify_prepared_realtime_snapshot(&original.state_map[0].snapshot,&actual.snapshot)?;
        wait_game.state_change(-100000,actual.snapshot.revision,matching.clone(),false)?;
        initial_action=Some(Action::State{at_us:-100000,performed_revision:actual.snapshot.revision,matching_revisions:matching,gesture:false});
    }
    if replay.settings.practice {
        let feedback:crate::practice::PracticeFeedback=serde_json::from_value(value["practice_feedback"].clone()).map_err(|e|e.to_string())?;
        require(feedback==crate::practice::evaluate_assisted(song,&value["game"].to_string(),metadata.wait_plan.is_some())?,"Saved Practice feedback disagrees with the verified assistance mode")?;
    }
    let mut deadlines=Vec::new();
    if let Some(plan)=&metadata.wait_plan {
        require(*plan==wait_game.wait_plan(metadata.sample_rate,metadata.count_in_frames,metadata.input_offset_us)?,"Wait plan disagrees with the prepared targets")?;
        require(value.get("practice_adaptation").is_none(),"Assisted timing cannot establish adaptive timing mastery")?;
        let mut segment_index=0;
        for gate in &plan.gates {
            let frame=i64::try_from(gate.source_frame).map_err(|_|"Wait frame overflow")?;
            while let Some(point)=metadata.source_transitions.get(segment_index) {
                if point.running && point.source_frame<=frame && metadata.source_transitions.get(segment_index+1).is_none_or(|next|next.source_frame>frame){break;}
                segment_index+=1;
            }
            let segment=metadata.source_transitions.get(segment_index).ok_or("Completed wait replay never resumed beyond a required note")?;
            deadlines.push((segment.device_frame.checked_add(frame-segment.source_frame).ok_or("Wait deadline overflow")?,gate));
        }
        let gate_frames:BTreeSet<_>=plan.gates.iter().map(|g|g.source_frame).collect();
        for point in metadata.source_transitions.iter().filter(|p|!p.running) {
            require(gate_frames.contains(&(point.source_frame as u64)) || interruptions.iter().any(|p|p.pause_device_frame==point.device_frame),"Audio paused outside a required wait or manual boundary")?;
        }
    } else {
        require(metadata.source_transitions.first().is_some_and(|p|p.running),"Ordinary playback must begin running")?;
        require(metadata.source_transitions.len()==interruptions.len()*2+1,"Ordinary playback contains an unrecorded pause or resume")?;
        for (index,pause) in interruptions.iter().enumerate(){require(metadata.source_transitions[index*2+1].device_frame==pause.pause_device_frame && metadata.source_transitions[index*2+2].device_frame==pause.resume_device_frame,"Manual resume differs from the actual source transition")?;}
        for point in metadata.source_transitions.iter().filter(|p|!p.running) {require(interruptions.iter().any(|p|p.pause_device_frame==point.device_frame),"Source pauses require an explicit interruption receipt")?;}
    }
    if !interruptions.is_empty(){require(value.get("practice_adaptation").is_none(),"Manually interrupted timing cannot establish adaptive mastery")?;}
    let mut deadline_index=0;
    let mut anchors=BTreeMap::new();
    for [host,frame] in &metadata.anchors {
        require(*host>=0 && *frame>=0 && anchors.insert(*host,*frame).is_none(),"Invalid or duplicate capture anchor")?;
    }
    let mut used=BTreeSet::new();
    let mut ignored=BTreeSet::new();
    let mut scored_inputs=0usize;
    let mut expected_actions=replay.actions.iter().filter(|a|!matches!(a,Action::Advance{..}));
    let mut accept_action=|action:Action|require(expected_actions.next()==Some(&action),"Scoring inputs or interruptions differ from the original phone capture");
    if let Some(action)=initial_action {accept_action(action)?;}
    let mut interruption_index=0;let mut generation_start_frame=0;let mut last_device_frame=0i128;
    let mut expected_source=performed.as_ref().map(|state|state.snapshot.effective_sequence);
    let(mut previous_sequence,mut previous_source)=(0,0);
    for capture_index in 0..=capture_count {
        while let Some(pause)=interruptions.get(interruption_index).filter(|p|p.capture_index==capture_index) {
            if metadata.version>=5 {require(pause.prepared_state==performed,"Resume changed the actual performed state")?;expected_source=performed.as_ref().map(|state|state.snapshot.effective_sequence);}
            require(last_device_frame<=i128::from(pause.capture_frontier_frame),"Old-generation input crossed the pause frontier")?;
            wait_game.suspend(pause.at_us)?;wait_game.resume()?;
            accept_action(Action::Suspend{at_us:pause.at_us})?;accept_action(Action::Resume{at_us:pause.at_us})?;
            ignored.clear();previous_sequence=0;previous_source=0;generation_start_frame=pause.resume_device_frame;interruption_index+=1;
        }
        if capture_index==capture_count {
            if let Some(rows)=stream.as_mut(){require(rows.next().is_none(),"Capture stream has extra rows or trailing data")?;}
            break;
        }
        let capture=if let Some(rows)=stream.as_mut() {
            let row=rows.next().ok_or("Capture stream ended early")??;
            require(row.anchors[0][0]==row.capture.before_anchor && row.anchors[1][0]==row.capture.after_anchor,"Capture row anchors do not identify its bracket")?;
            for [host,frame] in row.anchors {
                require(host>=0 && frame>=0,"Invalid capture anchor")?;
                if let Some(prior)=anchors.insert(host,frame){require(prior==frame,"Repeated audio anchor has different sample data")?;}
            }
            row.capture
        }else{inline.next().ok_or("Missing inline capture")?};
        let capture=&capture;
        if let Some(expected)=expected_source {require(capture.source_sequence==expected,"Performed-state capture stream has a sequence gap")?;expected_source=Some(expected.checked_add(1).ok_or("Capture sequence overflow")?);}
        require(capture.source_sequence>previous_sequence && capture.source_ns>=previous_source,"Capture source sequence or time moved backwards")?;
        previous_sequence=capture.source_sequence;previous_source=capture.source_ns;
        require(i128::from(capture.source_ns)-i128::from(capture.peer_minus_host_ns)==i128::from(capture.host_ns),"Phone clock mapping does not match captured time")?;
        let delay=i128::from(capture.received_host_ns)-i128::from(capture.host_ns);
        let estimate_age=i128::from(capture.received_host_ns)-i128::from(capture.estimate_at_ns);
        require((0..=5_000_000).contains(&capture.uncertainty_ns) && delay>=-i128::from(capture.uncertainty_ns) && delay<=50_000_000 && (0..=5_000_000_000).contains(&estimate_age),"Capture exceeded its network clock budget")?;
        let before=*anchors.get(&capture.before_anchor).ok_or("Missing preceding audio anchor")?;
        let after=*anchors.get(&capture.after_anchor).ok_or("Missing following audio anchor")?;
        used.insert(capture.before_anchor);used.insert(capture.after_anchor);
        require(capture.before_anchor<=capture.host_ns && capture.host_ns<=capture.after_anchor && after>=before,"Capture is outside its audio bracket")?;
        let span=i128::from(capture.after_anchor)-i128::from(capture.before_anchor);
        let rate=i128::from(metadata.sample_rate);
        let (device_numerator,denominator)=if span==0 {
            (i128::from(before),1)
        } else {
            let delta=i128::from(after)-i128::from(before);
            require(span<=1_000_000_000 && (delta*1_000_000_000/rate-span).abs()<=5_000_000,"Capture bracket crosses an audio discontinuity")?;
            (i128::from(before)*span+delta*(i128::from(capture.host_ns)-i128::from(capture.before_anchor)),span)
        };
        let source=source_position(&metadata.source_transitions,device_numerator,denominator)?;
        require(device_numerator>=i128::from(generation_start_frame)*denominator,"New-generation input predates its resume")?;
        last_device_frame=(device_numerator+denominator-1)/denominator;
        let mapped=(source-i128::from(metadata.count_in_frames)*denominator)*1_000_000/(denominator*rate)-i128::from(metadata.input_offset_us);
        require((mapped-i128::from(capture.performance_us)).abs()<=1,"Scored time disagrees with the retained audio anchors")?;
        while let Some((deadline,gate))=deadlines.get(deadline_index) {
            if i128::from(*deadline)*denominator>=device_numerator {break;}
            require(wait_game.wait_ready(gate)?,"Audio resumed before every required structural note was hit")?;deadline_index+=1;
        }
        if let Capture::State(state)=capture {
            require(metadata.version>=5,"State capture requires receipt version 5 or later")?;
            require(state.state.snapshot.effective_sequence==capture.source_sequence,"State snapshot has a different effective sequence")?;
            let prior=performed.as_ref().ok_or("State capture has no preparation")?;
            require(prior.snapshot.fingerprint==state.state.snapshot.fingerprint,"Live definition was not negotiated")?;
            require(state.state.snapshot.revision>prior.snapshot.revision,"Stale captured state revision")?;
            let matching=crate::states::matching_revisions(song,&state.state)?;
            let at=capture.performance_us.max(-100000);
            if at<=game.duration_us {
                if !state.gesture {
                    let original=melo_api::parse_song(song)?;
                    require(original.state_map.iter().skip(1).any(|expected|!expected.require_gesture && matching.contains(&expected.revision) && (expected.at_us*1000/i64::from(replay.settings.speed_milli)-at).abs()<=100000),"Automatic state was not authored at this position")?;
                }
                wait_game.state_change(at,state.state.snapshot.revision,matching.clone(),state.gesture)?;
                accept_action(Action::State{at_us:at,performed_revision:state.state.snapshot.revision,matching_revisions:matching,gesture:state.gesture})?;
            }
            performed=Some(state.state.clone());continue;
        }
        let Capture::Note(capture)=capture else{unreachable!()};
        let at=capture.clock.performance_us;
        if at< -100_000 {if capture.on{ignored.insert(capture.voice);}else{ignored.remove(&capture.voice);}continue;}
        if !capture.on && ignored.remove(&capture.voice){continue;}
        if at>game.duration_us{continue;}
        if capture.on {if let Some(actual)=&performed {require(capture.state_revision==Some(actual.snapshot.revision),"Captured note has a different actual state revision")?;}}
        let sequence=scored_inputs as u64+1;
        let input=if capture.on {Input::NoteOn{sequence,voice:capture.voice,at_us:at,n_per:capture.n_per.ok_or("Missing captured period coordinate")?,n_gen:capture.n_gen.ok_or("Missing captured generator coordinate")?,state_revision:capture.state_revision.ok_or("Missing captured state revision")?}}else{Input::NoteOff{sequence,voice:capture.voice,at_us:at}};
        wait_game.input(input.clone())?;accept_action(Action::Input{input})?;scored_inputs+=1;
    }
    for (_,gate) in &deadlines[deadline_index..] {require(wait_game.wait_ready(gate)?,"Completed wait replay contains an unreleased required note")?;}
    require(used.len()==anchors.len(),"Unreferenced audio samples do not belong in a sparse capture receipt")?;
    if streamed {require(anchors.len()<=capture_count*2 && anchors.len() as u64<=metadata.clock_samples_observed.saturating_add(1),"Stream contains more retained anchors than observed clock samples")?;}
    require(expected_actions.next().is_none(),"Scoring inputs or interruptions differ from the original phone capture")?;
    Ok(CaptureReceipt{captures:capture_count,scored_inputs,retained_anchors:anchors.len()})
}
