// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! The VST3 translation: the desktop MeloPresto Synth VST3 instrument hands
//! the C ABI [`Event`] records (VST3's key number plus residual cents, the
//! normalized `kTuningTypeID` note expression, the two normalized lattice
//! note expressions `melo.note.nPer` and `melo.note.nGen`, normalized
//! parameter values and VST3 note identifiers); [`Vst3Events`] turns each
//! into a neutral [`SynthOp`]. The C layout of [`Event`] and the shell's
//! behaviour are unchanged by the translation (receipt:
//! `tests/melo_synth_adapter.rs` and the C++ harness's byte-identical
//! comparison with `melo_synth_oracle`).

use super::adapter::{MeloSynth, ProcessError, ProcessInfo, MAX_VOICES};
use super::events::{
    vst3_note_to_hz, vst3_tuning_normalized_to_cents, Event, EVENT_ALL_NOTES_OFF, EVENT_NOTE_NGEN,
    EVENT_NOTE_NPER, EVENT_NOTE_OFF, EVENT_NOTE_ON, EVENT_NOTE_TUNING, EVENT_PARAM, EVENT_RESET,
};
use super::ops::{OpTranslator, SynthOp, SynthView, Translation};
use melo_vst3::{lattice_note_expression_bounds, normalized_to_lattice_coordinate};

/// VST3 identities with a negative note id live in the top half of the
/// voice-identifier space, keyed by channel and key number.
const PITCH_CHANNEL_ID_BASE: u32 = 0x8000_0000;

/// The voice identifier of a VST3 note: a non-negative note id as it is; a
/// negative one (a host that states no note id) a deterministic
/// channel/key identity in the reserved top half.
pub fn vst3_voice_id(note_id: i32, pitch: i32, channel: i32) -> u32 {
    if note_id >= 0 {
        note_id as u32
    } else {
        PITCH_CHANNEL_ID_BASE
            | (((channel.clamp(0, 15) as u32) << 7) | (pitch.clamp(0, 127) as u32))
    }
}

#[derive(Debug, Clone, Copy)]
struct PendingLattice {
    id: u32,
    n_per: Option<i32>,
    n_gen: Option<i32>,
}

const NO_PENDING_LATTICE: PendingLattice = PendingLattice {
    id: u32::MAX,
    n_per: None,
    n_gen: None,
};

/// The VST3 translator. VST3 sends a note's lattice position as two
/// separate note expressions; the translator pairs them per voice and
/// states the position once both halves have arrived.
#[derive(Debug, Clone)]
pub struct Vst3Events {
    // One held voice per MPE member, with its wheel value at onset.
    wheels: [f32; 16],
    members: [Option<(u32, f32)>; 16],
    lattice_pending: [PendingLattice; MAX_VOICES * 2],
}

impl Default for Vst3Events {
    fn default() -> Self {
        Self {
            wheels: [0.0; 16],
            members: [None; 16],
            lattice_pending: [NO_PENDING_LATTICE; MAX_VOICES * 2],
        }
    }
}

impl Vst3Events {
    /// Forget every half-received lattice position (prepare, reset).
    pub fn clear(&mut self) {
        *self = Self::default();
    }

    fn slot(&mut self, id: u32) -> usize {
        if let Some(i) = self.lattice_pending.iter().position(|p| p.id == id) {
            return i;
        }
        let i = self
            .lattice_pending
            .iter()
            .position(|p| p.id == u32::MAX)
            .unwrap_or(0);
        self.lattice_pending[i] = PendingLattice {
            id,
            n_per: None,
            n_gen: None,
        };
        i
    }

    fn clear_voice(&mut self, id: u32) {
        for p in self.lattice_pending.iter_mut() {
            if p.id == id {
                *p = NO_PENDING_LATTICE;
            }
        }
    }
}

impl OpTranslator for Vst3Events {
    type Record = Event;

    fn offset(record: &Event) -> u32 {
        record.sample_offset
    }

    fn rank(record: &Event) -> u8 {
        record.rank()
    }

    fn translate(&mut self, e: &Event, view: &dyn SynthView) -> Translation {
        let id = vst3_voice_id(e.note_id, e.pitch, e.channel);
        match e.kind {
            EVENT_NOTE_ON => {
                if !e.velocity.is_finite()
                    || !e.tuning_cents.is_finite()
                    || !(0..=127).contains(&e.pitch)
                {
                    return Translation::Rejected;
                }
                self.clear_voice(id);
                let Some(&bend) = self.wheels.get(e.channel as usize) else {
                    return Translation::Rejected;
                };
                if e.channel != 0 {
                    self.members[e.channel as usize] = Some((id, bend));
                }
                Translation::Apply(SynthOp::NoteStart {
                    voice: id,
                    frequency_hz: vst3_note_to_hz(e.pitch, e.tuning_cents + bend),
                    strength: e.velocity,
                })
            }
            EVENT_NOTE_OFF => {
                self.clear_voice(id);
                for member in &mut self.members {
                    if member.is_some_and(|(voice, _)| voice == id) {
                        *member = None;
                    }
                }
                Translation::Apply(SynthOp::NoteEnd { voice: id })
            }
            EVENT_NOTE_TUNING => {
                if !e.value.is_finite() || !(0.0..=1.0).contains(&e.value) {
                    return Translation::Rejected;
                }
                Translation::Apply(SynthOp::NotePitchOffset {
                    voice: id,
                    cents: vst3_tuning_normalized_to_cents(e.value) as f32,
                })
            }
            EVENT_NOTE_NPER | EVENT_NOTE_NGEN => {
                if !view.has_voice(id) {
                    return Translation::Rejected;
                }
                let b = lattice_note_expression_bounds();
                let (min, max) = if e.kind == EVENT_NOTE_NPER {
                    (b.nPer_min, b.nPer_max)
                } else {
                    (b.nGen_min, b.nGen_max)
                };
                let Some(coord) = normalized_to_lattice_coordinate(e.value, min, max) else {
                    // A value that is no lattice step: this half is dropped,
                    // and with it any half already received for the voice.
                    self.clear_voice(id);
                    return Translation::Rejected;
                };
                let slot = self.slot(id);
                if e.kind == EVENT_NOTE_NPER {
                    self.lattice_pending[slot].n_per = Some(coord);
                } else {
                    self.lattice_pending[slot].n_gen = Some(coord);
                }
                let p = self.lattice_pending[slot];
                if let (Some(n_per), Some(n_gen)) = (p.n_per, p.n_gen) {
                    self.lattice_pending[slot] = NO_PENDING_LATTICE;
                    return Translation::Apply(SynthOp::NoteLattice {
                        voice: id,
                        n_per,
                        n_gen,
                    });
                }
                Translation::Held
            }
            // Member wheel parameter IDs are assigned by member_pitch.h.
            EVENT_PARAM if (0x4d50_0001..=0x4d50_000f).contains(&e.param_id) => {
                let Some(bend) = melo_vst3::member_bend_cents(e.value) else {
                    return Translation::Rejected;
                };
                let channel = (e.param_id & 15) as usize;
                self.wheels[channel] = bend;
                if let Some((voice, start)) = self.members[channel] {
                    if view.has_voice(voice) {
                        return Translation::Apply(SynthOp::NotePitchOffset {
                            voice,
                            cents: bend - start,
                        });
                    }
                }
                Translation::Held
            }
            EVENT_PARAM => {
                if !e.value.is_finite() {
                    return Translation::Rejected;
                }
                match view.param_normalized_to_plain(e.param_id, e.value) {
                    Some(plain) => Translation::Apply(SynthOp::Param {
                        id: e.param_id,
                        plain,
                    }),
                    None => Translation::Rejected,
                }
            }
            EVENT_ALL_NOTES_OFF => {
                self.members.fill(None);
                Translation::Apply(SynthOp::AllNotesOff)
            }
            EVENT_RESET => {
                self.clear();
                Translation::Apply(SynthOp::Reset)
            }
            _ => Translation::Rejected,
        }
    }
}

/// The adapter with the VST3 translation in front of it: what the C ABI's
/// handle holds. Every adapter method is reached through `Deref`; the
/// methods below are the ones whose meaning the VST3 records change.
pub struct Vst3Synth {
    synth: MeloSynth,
    translator: Vst3Events,
}

impl Vst3Synth {
    pub fn new(synth: MeloSynth) -> Self {
        Self {
            synth,
            translator: Vst3Events::default(),
        }
    }

    /// Prepare the adapter and forget half-received lattice positions.
    pub fn prepare(&mut self, sample_rate: f64, max_block_frames: u32) -> Result<(), String> {
        self.translator.clear();
        self.synth.prepare(sample_rate, max_block_frames)
    }

    /// Hard reset of the adapter and of the translator.
    pub fn reset(&mut self) {
        self.translator.clear();
        self.synth.reset();
    }

    /// Apply VST3 `events` (any order) and render `frames`. Allocation-free.
    pub fn process(
        &mut self,
        events: &[Event],
        left: &mut [f32],
        right: &mut [f32],
        frames: usize,
    ) -> Result<ProcessInfo, ProcessError> {
        self.synth
            .process_with(&mut self.translator, events, left, right, frames)
    }

    /// The host voice of the VST3 note `note_id`.
    pub fn host_voice(&self, note_id: i32) -> Option<melo_api::HostVoiceInfoDto> {
        self.synth.host_voice(vst3_voice_id(note_id, 0, 0))
    }
}

impl std::ops::Deref for Vst3Synth {
    type Target = MeloSynth;
    fn deref(&self) -> &MeloSynth {
        &self.synth
    }
}

impl std::ops::DerefMut for Vst3Synth {
    fn deref_mut(&mut self) -> &mut MeloSynth {
        &mut self.synth
    }
}

#[cfg(test)]
mod member_tests {
    use super::*;

    struct Held;
    impl SynthView for Held {
        fn has_voice(&self, _: u32) -> bool {
            true
        }
        fn param_normalized_to_plain(&self, _: u32, _: f64) -> Option<f64> {
            None
        }
    }

    #[test]
    fn member_pitch_follows_the_anonymous_voice_on_its_own_channel() {
        let mut input = Vst3Events::default();
        let mut wheel = Event::empty(EVENT_PARAM, 0);
        wheel.param_id = 0x4d50_0002;
        wheel.value = 8151.0 / 16383.0;
        assert_eq!(input.translate(&wheel, &Held), Translation::Held);
        for channel in [1, 2] {
            let mut note = Event::note_on(0, -1, 63, 5.0, 0.8);
            note.channel = channel;
            let bend = if channel == 2 { -24.0234375 } else { 0.0 };
            assert_eq!(
                input.translate(&note, &Held),
                Translation::Apply(SynthOp::NoteStart {
                    voice: vst3_voice_id(-1, 63, channel),
                    frequency_hz: vst3_note_to_hz(63, 5.0 + bend),
                    strength: 0.8,
                })
            );
        }
        wheel.value = 0.5;
        assert_eq!(
            input.translate(&wheel, &Held),
            Translation::Apply(SynthOp::NotePitchOffset {
                voice: vst3_voice_id(-1, 63, 2),
                cents: 24.0234375,
            })
        );
        let mut off = Event::note_off(0, -1, 63);
        off.channel = 2;
        input.translate(&off, &Held);
        assert_eq!(input.translate(&wheel, &Held), Translation::Held);
    }
}
