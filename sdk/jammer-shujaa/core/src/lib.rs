// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! ARCH-012: game adjudication lives in the SDK, above the musical Kernel.
//! All inputs are elapsed performance microseconds after clock calibration.
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap,BTreeSet};

pub const RULE_VERSION: u32 = 1;
pub mod wait;
pub mod journal;
pub mod interchange;
pub mod navigation;
pub mod states;
pub mod state_program;
pub mod demos;
pub mod calibration;
pub mod recording;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Settings {
    pub speed_milli: u16,
    pub practice: bool,
}
impl Default for Settings {
    fn default() -> Self {
        Self {
            speed_milli: 1000,
            practice: false,
        }
    }
}
impl Settings {
    pub fn validate(&self)->Result<(),String> {
        if !(500..=1000).contains(&self.speed_milli) {return Err("Practice speed must be 50–100 percent".into());}
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Grade {
    Perfect,
    Great,
    Good,
    Miss,
    Wrong,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Input {
    NoteOn {
        sequence: u64,
        voice: u64,
        at_us: i64,
        n_per: i32,
        n_gen: i32,
        state_revision: u64,
    },
    NoteOff {
        sequence: u64,
        voice: u64,
        at_us: i64,
    },
}
impl Input {
    fn sequence(&self) -> u64 {
        match self {
            Self::NoteOn { sequence, .. } | Self::NoteOff { sequence, .. } => *sequence,
        }
    }
    fn time(&self) -> i64 {
        match self {
            Self::NoteOn { at_us, .. } | Self::NoteOff { at_us, .. } => *at_us,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Judgement {
    pub event_id: Option<String>,
    pub grade: Grade,
    pub error_us: i64,
    pub at_us: i64,
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GameView {
    pub at_us: i64,
    pub score_milli: u64,
    pub maximum_milli: u64,
    pub streak: u32,
    pub best_streak: u32,
    pub multiplier: u32,
    pub stars: u8,
    pub judgements: Vec<Judgement>,
    pub target_states: Vec<String>,
    pub completed: bool,
    #[serde(default,skip_serializing_if="Vec::is_empty")]
    pub state_judgements:Vec<states::StateJudgement>,
}

/// Live presentation keeps only a conservative visible time window. Complete
/// histories remain available through view() and the independently checked replay.
#[derive(Debug,Serialize)]
pub struct LiveView {
    #[serde(flatten)]
    pub status:GameView,
    pub target_grades:BTreeMap<String,String>,
}

#[derive(Debug, Clone)]
struct Target {
    id: String,
    n_per: i32,
    n_gen: i32,
    state_revision: u64,
    onset: i64,
    end: i64,
    consumed: bool,
    missed: bool,
    base: u64,
    held_since: i64,
    held_awarded: u64,
    held_carried_us: i64,
    held_done: bool,
    resume_eligible: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Action {
    Input { input: Input },
    Advance { at_us: i64 },
    State {at_us:i64,performed_revision:u64,matching_revisions:Vec<u64>,gesture:bool},
    Suspend { at_us: i64 },
    Resume { at_us: i64 },
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Replay {
    rule_version: u32,
    song_sha256: String,
    arrangement: String,
    settings: Settings,
    actions: Vec<Action>,
}

pub struct Game {
    targets: Vec<Target>,
    interval_maximum:Vec<i64>,
    miss_cursor:usize,
    active_holds:BTreeSet<usize>,
    resumable:BTreeSet<usize>,
    voices: BTreeMap<u64, Option<usize>>,
    received: BTreeMap<u64, Input>,
    replay: Replay,
    at_us: i64,
    duration_us: i64,
    score: u64,
    maximum: u64,
    streak: u32,
    best_streak: u32,
    judgements: Vec<Judgement>,
    suspended: bool,
    state_tracking:states::Tracking,
}
fn multiplier(streak: u32) -> u32 {
    match streak {
        50.. => 4,
        30.. => 3,
        10.. => 2,
        _ => 1,
    }
}

impl Game {
    pub fn new(song_json: &str, arrangement: &str, settings: Settings) -> Result<Self, String> {
        settings.validate()?;
        let song = melo_api::parse_song(song_json)?;
        let selected = song
            .arrangements
            .iter()
            .find(|a| a.id == arrangement)
            .ok_or("Unknown arrangement")?;
        let selected_ids:BTreeSet<_>=selected.event_ids.iter().collect();
        let timescale = |t: i64| t * 1000 / i64::from(settings.speed_milli);
        let targets: Vec<_> = song
            .notes
            .iter()
            .filter(|n| selected_ids.contains(&n.id))
            .map(|n| Target {
                id: n.id.clone(),
                n_per: n.note.n_per,
                n_gen: n.note.n_gen,
                state_revision: song.state_at(n.onset_us).revision,
                onset: timescale(n.onset_us),
                end: timescale(n.onset_us + n.duration_us),
                consumed: false,
                missed: false,
                base: 0,
                held_since: 0,
                held_awarded: 0,
                held_carried_us: 0,
                held_done: false,
                resume_eligible: false,
            })
            .collect();
        let maximum = targets
            .iter()
            .enumerate()
            .map(|(i, _)| 150000 * u64::from(multiplier(i as u32 + 1)))
            .sum();
        let canonical = melo_api::song_validate_json(song_json)?.into_bytes();
        let hash = format!("{:x}", Sha256::digest(canonical));
        let mut interval_maximum=vec![i64::MIN;targets.len()*4];
        fn build(targets:&[Target],tree:&mut [i64],node:usize,low:usize,high:usize)->i64 {
            let maximum=if high-low==1 {targets[low].end}else{
                let middle=(low+high)/2;
                build(targets,tree,node*2,low,middle).max(build(targets,tree,node*2+1,middle,high))
            };
            tree[node]=maximum;maximum
        }
        build(&targets,&mut interval_maximum,1,0,targets.len());
        Ok(Self {
            targets,
            interval_maximum,miss_cursor:0,active_holds:BTreeSet::new(),resumable:BTreeSet::new(),
            voices: BTreeMap::new(),
            received: BTreeMap::new(),
            replay: Replay {
                rule_version: RULE_VERSION,
                song_sha256: hash,
                arrangement: arrangement.into(),
                settings,
                actions: vec![],
            },
            at_us: -100000,
            duration_us: timescale(song.duration_us),
            score: 0,
            maximum,
            streak: 0,
            best_streak: 0,
            judgements: vec![],
            suspended: false,
            state_tracking:states::Tracking::new(&song,settings.speed_milli),
        })
    }

    pub fn input(&mut self, input: Input) -> Result<(), String> {
        if self.suspended {return Err("Game is paused; resume before accepting input".into());}
        if let Some(previous) = self.received.get(&input.sequence()) {
            return if previous == &input {
                Ok(())
            } else {
                Err("Duplicate sequence has different content".into())
            };
        }
        let expected = self
            .received
            .last_key_value()
            .map_or(1, |(sequence, _)| sequence + 1);
        if input.sequence() != expected {
            return Err("Input sequence gap; recover before adjudication".into());
        }
        if input.time() < self.at_us || input.time() > self.duration_us + 1000000 {
            return Err("Input outside current adjudication watermark".into());
        }
        match &input {
            Input::NoteOn {
                voice,
                n_per,
                n_gen,
                ..
            } => {
                if *voice == 0 || self.voices.contains_key(voice) {
                    return Err("Voice already active or zero".into());
                }
                melo_api::note_for_lattice_json(*n_per, *n_gen)?;
            }
            Input::NoteOff { voice, .. } => {
                if !self.voices.contains_key(voice) {
                    return Err("Unmatched note end".into());
                }
            }
        }
        self.advance_inner(input.time())?;
        match input {
            Input::NoteOn {
                voice,
                at_us,
                n_per,
                n_gen,
                state_revision,
                ..
            } => {
                let first=self.targets.partition_point(|t|t.onset<at_us-100000);
                let last=self.targets.partition_point(|t|t.onset<=at_us+100000);
                let pending_target = self.targets[first..last]
                    .iter()
                    .enumerate()
                    .filter(|(_, t)| {
                        !t.consumed
                            && !t.missed
                            && t.n_per == n_per
                            && t.n_gen == n_gen
                            && self.state_tracking.matches(state_revision,t.state_revision)
                            && (at_us - t.onset).abs() <= 100000
                    })
                    .min_by_key(|(i, t)| ((at_us - t.onset).abs(), t.onset, *i))
                    .map(|(i, _)| first+i);
                let continuation=if pending_target.is_none() {self.resumable.iter().copied().find(|i|{let t=&self.targets[*i];t.end>at_us && t.n_per==n_per && t.n_gen==n_gen && self.state_tracking.matches_held(state_revision,t.state_revision,at_us)})}else{None};
                let target=pending_target.or(continuation);
                self.voices.insert(voice, target);
                if let Some(index)=continuation {
                    let t=&mut self.targets[index];
                    t.held_since=at_us;t.held_done=false;t.resume_eligible=false;
                    self.resumable.remove(&index);self.active_holds.insert(index);
                } else if let Some(index) = target {
                    let t = &mut self.targets[index];
                    let error = at_us - t.onset;
                    let (grade, points) = match error.abs() {
                        0..=30000 => (Grade::Perfect, 100000),
                        30001..=60000 => (Grade::Great, 75000),
                        _ => (Grade::Good, 50000),
                    };
                    if grade == Grade::Good {
                        self.streak = 0;
                    } else {
                        self.streak += 1;
                    }
                    self.best_streak = self.best_streak.max(self.streak);
                    t.base = points * u64::from(multiplier(self.streak));
                    t.consumed = true;
                    t.held_since = at_us.max(t.onset);
                    self.active_holds.insert(index);
                    if !self.replay.settings.practice {
                        self.score += t.base;
                    }
                    self.judgements.push(Judgement {
                        event_id: Some(t.id.clone()),
                        grade,
                        error_us: error,
                        at_us,
                    });
                } else {
                    self.streak = 0;
                    self.judgements.push(Judgement {
                        event_id: None,
                        grade: Grade::Wrong,
                        error_us: 0,
                        at_us,
                    });
                }
            }
            Input::NoteOff { voice, .. } => {
                if let Some(Some(index)) = self.voices.remove(&voice) {
                    self.targets[index].held_done = true;
                    self.active_holds.remove(&index);
                }
            }
        }
        self.received.insert(input.sequence(), input.clone());
        self.replay.actions.push(Action::Input { input });
        Ok(())
    }

    /// Advance only after the receiver guarantees no older input remains pending.
    pub fn advance(&mut self, at_us: i64) -> Result<(), String> {
        if self.suspended {return Err("Paused game clock cannot advance".into());}
        self.advance_inner(at_us)?;
        // Adjacent watermark-only advances have no intervening input. Keeping
        // their final endpoint preserves adjudication while bounding idle replay
        // growth independently of audio polling frequency.
        if let Some(Action::Advance {at_us:last})=self.replay.actions.last_mut() {*last=at_us;}
        else {self.replay.actions.push(Action::Advance { at_us });}
        Ok(())
    }
    /// The caller has drained the phone watermark through the actual frozen
    /// source frame. Stale voices end here; only a new physical attack can
    /// continue an interrupted hold, without another onset judgement.
    pub fn suspend(&mut self,at_us:i64)->Result<(),String> {
        if self.suspended || at_us>=self.duration_us{return Err("Game cannot pause in its current state".into());}
        self.advance_inner(at_us)?;
        for &index in &self.active_holds {
            let t=&mut self.targets[index];
            if t.consumed && !t.held_done {
                t.held_carried_us+=(at_us.min(t.end)-t.held_since).max(0);
                t.held_done=true;t.resume_eligible=true;
                self.resumable.insert(index);
            }
        }
        self.active_holds.clear();
        self.voices.clear();self.suspended=true;
        self.replay.actions.push(Action::Suspend{at_us});Ok(())
    }
    pub fn resume(&mut self)->Result<(),String> {
        if !self.suspended{return Err("Game is not paused".into());}
        self.suspended=false;
        self.replay.actions.push(Action::Resume{at_us:self.at_us});Ok(())
    }
    pub fn interruptions(&self)->usize {self.replay.actions.iter().filter(|action|matches!(action,Action::Suspend{..})).count()}
    /// The capture verifier independently derives matching revisions from the
    /// actual Kernel-validated snapshot and performed context. These replay
    /// actions contain adjudication facts, not a second tuning implementation.
    pub fn state_change(&mut self,at_us:i64,performed_revision:u64,matching_revisions:Vec<u64>,gesture:bool)->Result<(),String> {
        if self.suspended{return Err("Cannot change performed state while paused".into());}
        if !self.state_tracking.active() && (at_us!=-100000 || !self.replay.actions.is_empty()){return Err("Performed state must be initialized before the count-in".into());}
        self.state_tracking.check_change(performed_revision,&matching_revisions,gesture)?;
        self.advance_inner(at_us)?;
        if self.state_tracking.change(at_us,performed_revision,matching_revisions.clone(),gesture){self.streak=0;}
        self.replay.actions.push(Action::State{at_us,performed_revision,matching_revisions,gesture});Ok(())
    }
    fn advance_inner(&mut self, at_us: i64) -> Result<(), String> {
        if at_us < self.at_us || at_us > self.duration_us + 1000000 {
            return Err("Nonmonotonic or out-of-range game clock".into());
        }
        self.active_holds.retain(|index| {
            let target=&mut self.targets[*index];
            if target.consumed && !target.held_done {
                target.held_carried_us+=self.state_tracking.held_us(target.held_since,at_us.min(target.end));
                target.held_since=target.held_since.max(at_us.min(target.end));
                let overlap = target.held_carried_us as u64;
                let total = target.base * overlap / (2 * (target.end - target.onset) as u64);
                if !self.replay.settings.practice {
                    self.score += total - target.held_awarded;
                }
                target.held_awarded = total;
                if at_us >= target.end {
                    target.held_done = true;
                }
            }
            !target.held_done
        });
        self.resumable.retain(|index|self.targets[*index].end>at_us);
        while self.miss_cursor<self.targets.len() && at_us>self.targets[self.miss_cursor].onset+100000 {
            let target=&mut self.targets[self.miss_cursor];
            if !target.consumed && !target.missed && at_us > target.onset + 100000 {
                target.missed = true;
                self.streak = 0;
                self.judgements.push(Judgement {
                    event_id: Some(target.id.clone()),
                    grade: Grade::Miss,
                    error_us: 100001,
                    at_us: target.onset + 100001,
                });
            }
            self.miss_cursor+=1;
        }
        if self.state_tracking.expires(at_us){self.streak=0;}
        self.at_us = at_us;
        Ok(())
    }
    fn summary_view(&self) -> GameView {
        let percent = self.score * 100 / self.maximum.max(1);
        let stars = if self.replay.settings.practice {
            0
        } else {
            match percent {
                95.. => 5,
                80.. => 4,
                60.. => 3,
                40.. => 2,
                20.. => 1,
                _ => 0,
            }
        };
        GameView {
            at_us: self.at_us,
            score_milli: self.score,
            maximum_milli: self.maximum,
            streak: self.streak,
            best_streak: self.best_streak,
            multiplier: multiplier(self.streak),
            stars,
            judgements:vec![],
            target_states:vec![],
            completed: self.at_us >= self.duration_us,
            state_judgements:vec![],
        }
    }
    fn target_grade(&self,t:&Target)->String {
                    if t.missed {
                        "miss"
                    } else if t.resume_eligible && t.end>self.at_us {
                        "interrupted"
                    } else if t.held_done {
                        "done"
                    } else if t.consumed {
                        "held"
                    } else {
                        "pending"
                    }
                    .into()
    }
    pub fn view(&self)->GameView {
        let mut view=self.summary_view();
        view.judgements=self.judgements.clone();
        view.target_states=self.targets.iter().map(|t|self.target_grade(t)).collect();
        view.state_judgements=self.state_tracking.judgements.clone();
        view
    }
    pub fn live_view(&self)->LiveView {
        // The staff looks ahead five song seconds. Twelve performance seconds
        // cover half speed, display calibration and edge clipping.
        let from=self.at_us-2_000_000;let to=self.at_us+12_000_000;
        let mut grades=BTreeMap::new();
        fn visit(game:&Game,node:usize,low:usize,high:usize,from:i64,to:i64,grades:&mut BTreeMap<String,String>) {
            if game.interval_maximum[node]<from || game.targets[low].onset>to{return;}
            if high-low==1 {let t=&game.targets[low];grades.insert(t.id.clone(),game.target_grade(t));return;}
            let middle=(low+high)/2;
            visit(game,node*2,low,middle,from,to,grades);visit(game,node*2+1,middle,high,from,to,grades);
        }
        visit(self,1,0,self.targets.len(),from,to,&mut grades);
        LiveView{status:self.summary_view(),target_grades:grades}
    }
    pub fn performed_state_matches(&self)->Option<bool> {self.state_tracking.current_matches(self.at_us)}
    pub fn replay_json(&self) -> Result<String, String> {
        serde_json::to_string(&self.replay).map_err(|e| e.to_string())
    }
    pub fn replay(song: &str, replay_json: &str) -> Result<Self, String> {
        let replay: Replay = serde_json::from_str(replay_json).map_err(|e| e.to_string())?;
        if replay.rule_version != RULE_VERSION {
            return Err("Replay rule version unsupported".into());
        }
        let mut game = Self::new(song, &replay.arrangement, replay.settings)?;
        if game.replay.song_sha256 != replay.song_sha256 {
            return Err("Replay belongs to different song content".into());
        }
        for action in replay.actions {
            match action {
                Action::Input { input } => game.input(input)?,
                Action::Advance { at_us } => game.advance(at_us)?,
                Action::State{at_us,performed_revision,matching_revisions,gesture}=>game.state_change(at_us,performed_revision,matching_revisions,gesture)?,
                Action::Suspend { at_us } => game.suspend(at_us)?,
                Action::Resume { at_us } => {if at_us!=game.at_us{return Err("Resume moved the frozen game clock".into());}game.resume()?;},
            }
        }
        Ok(game)
    }
}

pub mod audio;
pub mod capture;
pub mod preparation;
pub mod practice;
pub mod scene;
