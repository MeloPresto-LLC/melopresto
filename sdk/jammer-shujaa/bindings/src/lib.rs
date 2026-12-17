// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{Game, Settings};
use std::sync::Mutex;

#[uniffi::export]
pub fn validate_game_level(source:String,arrangement:String)->Result<(),GameError> {
    jammer_shujaa_core::preparation::validate_level(&source,&arrangement).map_err(Into::into)
}

#[uniffi::export]
pub fn calibration_exercise()->Result<String,GameError>{jammer_shujaa_core::calibration::exercise().map_err(Into::into)}
#[uniffi::export]
pub fn calibration_analyze(source:String,wrapper:String)->Result<String,GameError>{
    serde_json::to_string(&jammer_shujaa_core::calibration::analyze_capture(&source,&wrapper)?).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn calibration_record(route:String,audio:String,visual:String,input_refinement_us:i64,display_refinement_us:i64)->Result<String,GameError>{
    let route=serde_json::from_str(&route).map_err(|e|e.to_string())?;
    let audio=serde_json::from_str(&audio).map_err(|e|e.to_string())?;
    let visual=serde_json::from_str(&visual).map_err(|e|e.to_string())?;
    serde_json::to_string(&jammer_shujaa_core::calibration::Calibration::new(route,audio,visual,input_refinement_us,display_refinement_us)?).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn calibration_offsets(record:Option<String>,route:String)->Result<String,GameError>{
    let route:jammer_shujaa_core::calibration::Route=serde_json::from_str(&route).map_err(|e|e.to_string())?;route.validate()?;
    let (input,display)=if let Some(record)=record {
        let record:jammer_shujaa_core::calibration::Calibration=serde_json::from_str(&record).map_err(|e|e.to_string())?;record.offsets(&route)?
    }else{(0,0)};
    Ok(serde_json::json!({"input_offset_us":input,"display_offset_us":display}).to_string())
}

#[uniffi::export]
pub fn song_state_program(source:String,initial_state_json:Option<String>)->Result<String,GameError> {
    let initial=initial_state_json.map(|text|serde_json::from_str::<jammer_shujaa_core::states::PerformedState>(&text).map_err(|e|e.to_string())).transpose()?;
    let program=jammer_shujaa_core::state_program::prepare(&source,initial.as_ref())?;
    serde_json::to_string(&program).map_err(|e|e.to_string().into())
}

#[uniffi::export]
pub fn performed_preset_state(source:String,index:u16,snapshot_json:String)->Result<String,GameError> {
    let snapshot=serde_json::from_str(&snapshot_json).map_err(|e|e.to_string())?;
    let state=jammer_shujaa_core::state_program::performed_preset(&source,index,snapshot)?;
    serde_json::to_string(&state).map_err(|e|e.to_string().into())
}

/// The performed state after a key change the jammist made by hand: the state
/// before it, the tuning the phone now sounds, and the lattice interval the
/// phone reports the Reference Pitch moved by.
#[uniffi::export]
pub fn performed_key_change_state(previous_state_json:String,snapshot_json:String,n_per:i32,n_gen:i32)->Result<String,GameError> {
    let previous:jammer_shujaa_core::states::PerformedState=serde_json::from_str(&previous_state_json).map_err(|e|e.to_string())?;
    let snapshot=serde_json::from_str(&snapshot_json).map_err(|e|e.to_string())?;
    serde_json::to_string(&previous.after_key_change(snapshot,n_per,n_gen)?).map_err(|e|e.to_string().into())
}

#[uniffi::export]
pub fn song_state_snapshot(source:String,index:u32)->Result<String,GameError> {
    melo_api::song_state_snapshot_json(&source,index as usize).map_err(Into::into)
}

#[uniffi::export]
pub fn initial_performed_state(source:String,snapshot_json:String)->Result<String,GameError> {
    let song=melo_api::parse_song(&source)?;
    let snapshot=serde_json::from_str(&snapshot_json).map_err(|e|e.to_string())?;
    melo_api::verify_prepared_realtime_snapshot(&song.state_map[0].snapshot,&snapshot)?;
    let mut actual=jammer_shujaa_core::states::PerformedState::from_song(&song,0)?;actual.snapshot=snapshot;
    serde_json::to_string(&actual).map_err(|e|e.to_string().into())
}

#[uniffi::export]
pub fn correction_note_classes()->String {serde_json::to_string(&melo_api::canonical_note_class_catalog()).expect("Primitive catalog serializes")}
#[uniffi::export]
pub fn correction_note(n_gen:i32,octave:i32)->Result<String,GameError> {melo_api::note_for_class_octave_json(n_gen,octave).map_err(Into::into)}
#[uniffi::export]
pub fn correction_octave(n_per:i32,n_gen:i32)->Result<i32,GameError>{melo_api::octave_number(n_per,n_gen).map_err(Into::into)}
#[uniffi::export]
pub fn reanalyze_song(input:String,melody_part:String)->Result<String,GameError>{melo_api::song_reanalyze_json(&input,&melody_part).map_err(Into::into)}

#[uniffi::export]
pub fn interchange_modes()->Result<String,GameError> {
    let mut modes=Vec::new();
    for rotation in 0..7 {
        let state=melo_api::diatonic_import_state_json("C".into(),0,4,rotation)?;
        let tonic:serde_json::Value=serde_json::from_str(&melo_api::melo_staff_state_v1_tonic_pitch_label_json(&state)?).map_err(|e|e.to_string())?;
        let label=melo_api::canonical_note_class_name(tonic["nGen"].as_i64().ok_or("Kernel tonic missing".to_string())? as i32)?;
        modes.push(serde_json::json!({"rotation":rotation,"label":label}));
    }
    Ok(serde_json::Value::Array(modes).to_string())
}

#[uniffi::export]
pub fn inspect_interchange(bytes:Vec<u8>,source_name:String)->Result<String,GameError> {
    serde_json::to_string(&jammer_shujaa_core::interchange::inspect(&bytes,&source_name)?).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn interchange_candidates(bytes:Vec<u8>,source_name:String,context_json:String)->Result<String,GameError> {
    let draft=jammer_shujaa_core::interchange::inspect(&bytes,&source_name)?;
    let context=serde_json::from_str(&context_json).map_err(|e|e.to_string())?;
    Ok(jammer_shujaa_core::interchange::candidates(&draft,&context)?.to_string())
}
#[uniffi::export]
pub fn finish_interchange(bytes:Vec<u8>,source_name:String,acceptance_json:String)->Result<String,GameError> {
    let acceptance=serde_json::from_str(&acceptance_json).map_err(|e|e.to_string())?;
    jammer_shujaa_core::interchange::finish(&bytes,&source_name,&acceptance).map_err(Into::into)
}

#[derive(Debug, thiserror::Error, uniffi::Error)]
pub enum GameError {
    #[error("{detail}")]
    Invalid { detail: String },
}
impl From<String> for GameError {
    fn from(message: String) -> Self {
        Self::Invalid { detail: message }
    }
}
impl From<melo_api::ApiError> for GameError {
    fn from(error: melo_api::ApiError) -> Self {
        Self::from(String::from(error))
    }
}

#[derive(uniffi::Object)]
pub struct GameSession {
    source:String,
    game: Mutex<Game>,
    wait_plan:Mutex<Option<jammer_shujaa_core::wait::WaitPlan>>,
}
#[uniffi::export]
impl GameSession {
    #[uniffi::constructor]
    pub fn new(
        song_json: String,
        arrangement: String,
        settings_json: String,
    ) -> Result<Self, GameError> {
        let settings: Settings = serde_json::from_str(&settings_json).map_err(|e| e.to_string())?;
        Ok(Self {
            game: Mutex::new(Game::new(&song_json, &arrangement, settings)?),
            wait_plan:Mutex::new(None),
            source:song_json,
        })
    }
    pub fn input_json(&self, input: String) -> Result<String, GameError> {
        let input = serde_json::from_str(&input).map_err(|e| e.to_string())?;
        let mut game = self
            .game
            .lock()
            .map_err(|_| "Game lock poisoned".to_string())?;
        game.input(input)?;
        serde_json::to_string(&game.live_view()).map_err(|e| e.to_string().into())
    }
    pub fn state_change(&self,at_us:i64,performed_json:String,gesture:bool)->Result<String,GameError> {
        let actual:jammer_shujaa_core::states::PerformedState=serde_json::from_str(&performed_json).map_err(|e|e.to_string())?;
        let matching=jammer_shujaa_core::states::matching_revisions(&self.source,&actual)?;
        let mut game=self.game.lock().map_err(|_|"Game lock poisoned".to_string())?;
        game.state_change(at_us,actual.snapshot.revision,matching,gesture)?;
        serde_json::to_string(&game.live_view()).map_err(|e|e.to_string().into())
    }
    pub fn advance(&self, at_us: i64) -> Result<String, GameError> {
        let mut game = self
            .game
            .lock()
            .map_err(|_| "Game lock poisoned".to_string())?;
        game.advance(at_us)?;
        serde_json::to_string(&game.live_view()).map_err(|e| e.to_string().into())
    }
    pub fn suspend(&self,at_us:i64)->Result<String,GameError> {
        let mut game=self.game.lock().map_err(|_|"Game lock poisoned".to_string())?;
        game.suspend(at_us)?;serde_json::to_string(&game.live_view()).map_err(|e|e.to_string().into())
    }
    pub fn resume(&self)->Result<String,GameError> {
        let mut game=self.game.lock().map_err(|_|"Game lock poisoned".to_string())?;
        game.resume()?;serde_json::to_string(&game.live_view()).map_err(|e|e.to_string().into())
    }
    pub fn performed_state_matches(&self)->Result<Option<bool>,GameError> {
        Ok(self.game.lock().map_err(|_|"Game lock poisoned".to_string())?.performed_state_matches())
    }
    pub fn view_json(&self) -> Result<String, GameError> {
        let game = self
            .game
            .lock()
            .map_err(|_| "Game lock poisoned".to_string())?;
        serde_json::to_string(&game.view()).map_err(|e| e.to_string().into())
    }
    pub fn live_view_json(&self)->Result<String,GameError> {
        let game=self.game.lock().map_err(|_|"Game lock poisoned".to_string())?;
        serde_json::to_string(&game.live_view()).map_err(|e|e.to_string().into())
    }
    pub fn replay_json(&self) -> Result<String, GameError> {
        self.game
            .lock()
            .map_err(|_| "Game lock poisoned".to_string())?
            .replay_json()
            .map_err(Into::into)
    }
    pub fn configure_wait(&self,rate:i64,count_in_frames:i64,offset_us:i64)->Result<String,GameError> {
        let game=self.game.lock().map_err(|_|"Game lock poisoned".to_string())?;
        let plan=game.wait_plan(rate,count_in_frames,offset_us)?;
        let json=serde_json::to_string(&plan).map_err(|e|e.to_string())?;
        *self.wait_plan.lock().map_err(|_|"Wait plan lock poisoned".to_string())?=Some(plan);
        Ok(json)
    }
    pub fn wait_ready(&self,index:u32)->Result<bool,GameError> {
        let game=self.game.lock().map_err(|_|"Game lock poisoned".to_string())?;
        let plan=self.wait_plan.lock().map_err(|_|"Wait plan lock poisoned".to_string())?;
        let gate=plan.as_ref().and_then(|p|p.gates.get(index as usize)).ok_or("Missing prepared wait group".to_string())?;
        game.wait_ready(gate).map_err(Into::into)
    }
}

#[uniffi::export]
pub fn validate_song(input: String) -> Result<String, GameError> {
    melo_api::song_validate_json(&input).map_err(Into::into)
}
#[uniffi::export]
pub fn prepare_seek(input:String,context_json:String,target_us:i64)->Result<String,GameError> {
    let context=serde_json::from_str(&context_json).map_err(|e|e.to_string())?;
    serde_json::to_string(&jammer_shujaa_core::navigation::prepare_seek(&input,&context,target_us)?).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn verify_seek_preparation(input:String,origin_json:String,receipt_json:String,manifest_json:String)->Result<(),GameError> {
    let origin=serde_json::from_str(&origin_json).map_err(|e|e.to_string())?;
    let receipt=serde_json::from_str(&receipt_json).map_err(|e|e.to_string())?;
    let manifest=serde_json::from_str(&manifest_json).map_err(|e|e.to_string())?;
    jammer_shujaa_core::navigation::verify_origin(&input,&origin,&receipt,&manifest).map_err(Into::into)
}
#[derive(uniffi::Object)]
pub struct PracticeJournal {journal:Mutex<jammer_shujaa_core::journal::Journal>}
#[uniffi::export]
impl PracticeJournal {
    #[uniffi::constructor]
    pub fn new(source:String,profile_id:String)->Result<Self,GameError> {Ok(Self{journal:Mutex::new(jammer_shujaa_core::journal::Journal::new(&source,&profile_id)?)})}
    pub fn add(&self,id:String,profile_id:String,created_ms:i64,wrapper:String)->Result<(),GameError> {
        self.journal.lock().map_err(|_|"Practice journal lock poisoned".to_string())?.add(&id,&profile_id,created_ms,&wrapper).map_err(Into::into)
    }
    pub fn add_file(&self,id:String,profile_id:String,created_ms:i64,path:String)->Result<(),GameError> {
        self.journal.lock().map_err(|_|"Practice journal lock poisoned".to_string())?.add_file(&id,&profile_id,created_ms,std::path::Path::new(&path)).map_err(Into::into)
    }
    pub fn view_json(&self)->Result<String,GameError> {
        let view=self.journal.lock().map_err(|_|"Practice journal lock poisoned".to_string())?.view()?;
        serde_json::to_string(&view).map_err(|e|e.to_string().into())
    }
}
#[uniffi::export]
pub fn practice_note_review(source:String,wrapper:String)->Result<String,GameError> {
    serde_json::to_string(&jammer_shujaa_core::journal::review(&source,&wrapper)?).map_err(|e|e.to_string().into())
}

#[uniffi::export]
pub fn practice_note_review_file(source:String,path:String)->Result<String,GameError> {
    serde_json::to_string(&jammer_shujaa_core::journal::review_file(&source,std::path::Path::new(&path))?).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn recording_write_draft(output:String,result:String,captures:String,count:u32)->Result<(),GameError> {
    jammer_shujaa_core::recording::write_draft(std::path::Path::new(&output),&result,std::path::Path::new(&captures),count as usize).map_err(Into::into)
}

#[uniffi::export]
pub fn recording_summary(path:String)->Result<String,GameError> {
    jammer_shujaa_core::recording::summary(std::path::Path::new(&path)).map_err(Into::into)
}
#[uniffi::export]
pub fn recording_limits()->String {
    use jammer_shujaa_core::recording::*;
    serde_json::json!({"row_bytes":MAX_CAPTURE_ROW_BYTES,"captures":MAX_CAPTURE_ROWS,"total_bytes":MAX_RECORDING_BYTES}).to_string()
}
#[uniffi::export]
pub fn practice_catalog(input:String,part_id:Option<String>)->Result<String,GameError> {
    serde_json::to_string(&jammer_shujaa_core::practice::catalog(&input,part_id.as_deref())?).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn prepare_practice(input:String,request_json:String)->Result<String,GameError> {
    let request=serde_json::from_str(&request_json).map_err(|e|e.to_string())?;
    let prepared=jammer_shujaa_core::practice::prepare(&input,&request)?;
    serde_json::to_string(&serde_json::json!({"song_json":prepared.song_json,"receipt":prepared.receipt()})).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn practice_feedback(input:String,replay_json:String,timing_assisted:bool)->Result<String,GameError> {
    serde_json::to_string(&jammer_shujaa_core::practice::evaluate_assisted(&input,&replay_json,timing_assisted)?).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn adaptive_practice_next(input:String,request_json:String,replay_json:String,progress_json:Option<String>)->Result<String,GameError> {
    let request=serde_json::from_str(&request_json).map_err(|e|e.to_string())?;
    let progress=progress_json.map(|text|serde_json::from_str(&text)).transpose().map_err(|e|e.to_string())?;
    serde_json::to_string(&jammer_shujaa_core::practice::next_selection(&input,&request,&replay_json,progress)?).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn note_label(n_per: i32, n_gen: i32) -> Result<String, GameError> {
    Ok(format!(
        "{}{}",
        melo_api::canonical_note_class_name(n_gen)?,
        melo_api::octave_number(n_per, n_gen)?
    ))
}
#[uniffi::export]
pub fn staff_lines(state_json: String) -> Result<String, GameError> {
    melo_api::melo_staff_state_v1_staff_lines_json(&state_json).map_err(Into::into)
}
#[uniffi::export]
pub fn staff_note_placement(
    state_json: String,
    n_per: i32,
    n_gen: i32,
) -> Result<String, GameError> {
    melo_api::melo_staff_state_v1_note_placement_json(&state_json, n_per, n_gen).map_err(Into::into)
}
#[uniffi::export]
pub fn staff_scale_dots(state_json: String) -> Result<String, GameError> {
    melo_api::melo_staff_state_v1_scale_dots_json(&state_json).map_err(Into::into)
}
#[uniffi::export]
pub fn staff_render_model(state_json: String) -> Result<String, GameError> {
    melo_api::melo_staff_state_v1_render_model_json(&state_json).map_err(Into::into)
}
#[uniffi::export]
pub fn staff_frame(
    state_json: String,
    melody_json: String,
    extent_token: String,
) -> Result<String, GameError> {
    melo_api::melo_staff_state_v1_frame_json(&state_json, &melody_json, &extent_token)
        .map_err(Into::into)
}

uniffi::setup_scaffolding!();

#[derive(uniffi::Object)]
pub struct NativeMidiPort {
    inner: std::sync::Mutex<melo_api::NativeMidi2Port>,
}
#[uniffi::export]
impl NativeMidiPort {
    #[uniffi::constructor]
    pub fn new(organization: Option<u16>, development: bool) -> Result<Self, GameError> {
        Ok(Self {
            inner: std::sync::Mutex::new(melo_api::NativeMidi2Port::new(
                organization,
                development,
                0x7f,
                0,
                96,
            )?),
        })
    }
    pub fn voice_capacity(&self)->Result<u32,GameError> {
        Ok(self.inner.lock().map_err(|_|"MIDI port lock poisoned".to_string())?.voice_capacity())
    }
    pub fn prepare_snapshot(&self, snapshot_json: String) -> Result<Vec<u8>, GameError> {
        let snapshot = serde_json::from_str(&snapshot_json).map_err(|e| e.to_string())?;
        self.inner
            .lock()
            .map_err(|_| "MIDI port lock poisoned".to_string())?
            .prepare(snapshot)
            .map(|p| p.concat())
            .map_err(Into::into)
    }
    pub fn encode_event(&self, event_json: String) -> Result<Vec<u8>, GameError> {
        let event = serde_json::from_str(&event_json).map_err(|e| e.to_string())?;
        self.inner
            .lock()
            .map_err(|_| "MIDI port lock poisoned".to_string())?
            .encode(event)
            .map(|p| p.concat())
            .map_err(Into::into)
    }
    pub fn update_snapshot(&self,snapshot_json:String)->Result<Vec<u8>,GameError> {
        let snapshot=serde_json::from_str(&snapshot_json).map_err(|e|e.to_string())?;
        self.inner.lock().map_err(|_|"MIDI port lock poisoned".to_string())?.update(snapshot).map(|p|p.concat()).map_err(Into::into)
    }
    // The events of `bytes` as a JSON (JavaScript Object Notation) list:
    // `note_on`, `note_off` and `tuning`, whose `snapshot` is the whole
    // stated state at that tuning. Expression events are not listed: the
    // Kotlin dispatch (`JsonPerformanceNative.receiveEvents`) refuses an
    // unknown kind. A line comment keeps the generated Kotlin unchanged.
    pub fn receive_ump(&self, bytes: Vec<u8>) -> Result<String, GameError> {
        let mut port = self
            .inner
            .lock()
            .map_err(|_| "MIDI port lock poisoned".to_string())?;
        let mut events = vec![melo_api::NativeMidiEventDto::NoteOff { voice: 0 }; bytes.len() / 8];
        let count = port.receive(&bytes, &mut events).map_err(melo_api::ApiError::from)?;
        let mut listed = Vec::with_capacity(count);
        for event in &events[..count] {
            match event {
                melo_api::NativeMidiEventDto::Tuning { state_revision, effective_sequence, tuning } => {
                    let mut snapshot = port.snapshot().ok_or_else(|| "Missing prepared state".to_string())?.clone();
                    snapshot.revision = *state_revision;
                    snapshot.effective_sequence = *effective_sequence;
                    snapshot.tuning = *tuning;
                    let snapshot = serde_json::to_string(&snapshot).map_err(|e| e.to_string())?;
                    listed.push(format!(r#"{{"kind":"tuning","state_revision":{state_revision},"snapshot":{snapshot}}}"#));
                }
                melo_api::NativeMidiEventDto::Expression { .. } => {}
                event => listed.push(serde_json::to_string(event).map_err(|e| e.to_string())?),
            }
        }
        Ok(format!("[{}]", listed.join(",")))
    }
}
#[uniffi::export]
pub fn session_sysex8_encode(payload: Vec<u8>) -> Result<Vec<u8>, GameError> {
    melo_api::sysex8_encode_bytes(&payload, 0, 0)
        .map(|packets| packets.concat())
        .map_err(Into::into)
}
#[derive(uniffi::Object)]
pub struct SessionSysex8Decoder {
    inner: std::sync::Mutex<melo_api::MidiSysex8Decoder>,
}
#[uniffi::export]
impl SessionSysex8Decoder {
    #[uniffi::constructor]
    pub fn new() -> Self {
        Self {
            inner: std::sync::Mutex::new(Default::default()),
        }
    }
    pub fn receive(&self, bytes: Vec<u8>) -> Result<Vec<Vec<u8>>, GameError> {
        self.inner
            .lock()
            .map_err(|_| "Session decoder lock poisoned".to_string())?
            .receive(&bytes)
            .map_err(Into::into)
    }
    pub fn reset(&self) -> Result<(), GameError> {
        self.inner
            .lock()
            .map_err(|_| "Session decoder lock poisoned".to_string())?
            .reset();
        Ok(())
    }
}

#[derive(uniffi::Object)]
pub struct MidiCiNegotiation {
    inner: std::sync::Mutex<melo_api::NativeMidiCi>,
}
#[uniffi::export]
impl MidiCiNegotiation {
    #[uniffi::constructor]
    pub fn development(muid: u32, initiator: bool) -> Result<Self, GameError> {
        Ok(Self {
            inner: std::sync::Mutex::new(melo_api::NativeMidiCi::development(muid, initiator)?),
        })
    }
    pub fn begin(&self) -> Result<Vec<u8>, GameError> {
        self.inner
            .lock()
            .map_err(|_| "MIDI-CI lock poisoned".to_string())?
            .begin()
            .map_err(Into::into)
    }
    pub fn receive_json(&self, bytes: Vec<u8>) -> Result<String, GameError> {
        let result = self
            .inner
            .lock()
            .map_err(|_| "MIDI-CI lock poisoned".to_string())?
            .receive(&bytes)?;
        serde_json::to_string(&result).map_err(|e| e.to_string().into())
    }
    pub fn send_definition_json(&self, definition_json: String) -> Result<Vec<u8>, GameError> {
        let definition = serde_json::from_str(&definition_json).map_err(|e| e.to_string())?;
        self.inner
            .lock()
            .map_err(|_| "MIDI-CI lock poisoned".to_string())?
            .send_definition(definition)
            .map_err(Into::into)
    }
    pub fn verify_prepared_json(&self, requested:String,actual:String)->Result<(),GameError> {
        let requested=serde_json::from_str(&requested).map_err(|e|e.to_string())?;
        let actual=serde_json::from_str(&actual).map_err(|e|e.to_string())?;
        melo_api::verify_prepared_realtime_snapshot(&requested,&actual).map_err(Into::into)
    }
    pub fn verify_snapshot_json(&self, snapshot_json: String) -> Result<(), GameError> {
        let snapshot = serde_json::from_str(&snapshot_json).map_err(|e| e.to_string())?;
        self.inner
            .lock()
            .map_err(|_| "MIDI-CI lock poisoned".to_string())?
            .verify_snapshot(&snapshot)
            .map_err(Into::into)
    }
}

#[uniffi::export]
pub fn syntonic_snapshot(
    tuning_json: String,
    revision: u64,
    prime_limit: u8,
) -> Result<String, GameError> {
    let tuning = serde_json::from_str(&tuning_json).map_err(|e| e.to_string())?;
    let snapshot = melo_api::syntonic_realtime_snapshot(tuning, revision, prime_limit)?;
    serde_json::to_string(&snapshot).map_err(|e| e.to_string().into())
}

#[uniffi::export]
pub fn import_legacy_song(input: String, source_name: String) -> Result<String, GameError> {
    melo_api::import_v2_song_json(&input, &source_name).map_err(Into::into)
}

#[uniffi::export]
pub fn song_audio_plan(song_json:String,arrangement:String,speed_milli:u16,guide:bool,sample_rate:i32)->Result<String,GameError> {
    let plan=jammer_shujaa_core::audio::audio_plan(&song_json,&arrangement,speed_milli,guide,sample_rate)?;
    serde_json::to_string(&plan).map_err(|e|e.to_string().into())
}

#[uniffi::export]
pub fn song_state_timeline(song_json:String)->Result<String,GameError> {jammer_shujaa_core::scene::state_timeline(&song_json).map_err(Into::into)}

#[uniffi::export]
pub fn song_scene(song_json:String,arrangement:String,state_index:u32)->Result<String,GameError> {
    jammer_shujaa_core::scene::song_scene(&song_json,&arrangement,state_index as usize).map_err(Into::into)
}

#[uniffi::export]
pub fn song_manifest(song_json:String,arrangement:String,settings_json:String,generation:String)->Result<String,GameError> {
    let settings=serde_json::from_str(&settings_json).map_err(|e|e.to_string())?;
    let manifest=jammer_shujaa_core::preparation::manifest(&song_json,&arrangement,settings,&generation)?;
    serde_json::to_string(&manifest).map_err(|e|e.to_string().into())
}
#[uniffi::export]
pub fn dtf0_note_for_period_generator(n_per:i32,n_gen:i32)->i32 {
    let (Ok(period),Ok(generator))=(i16::try_from(n_per),i16::try_from(n_gen)) else{return -1};
    melo_api::dtf0_note_for_period_generator(period,generator).map_or(-1,i32::from)
}
