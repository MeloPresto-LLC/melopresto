// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Current-sample parametric relocation and delayed spectral fallback.

use crate::analysis::{Peak, PeakPicker, PeakPickerConfig, Stft, StftError};
use crate::model::NoteModel;
use crate::partials::PartialNumbers;
use crate::target::{
    harmonic_blend_cents, tempered_target_hz, DtTuningState, DtTuningTargets,
    HarmonicTemperamentState, NtetTargets, SieveTargets, TargetError, TargetMap, TargetScratch,
};
use realfft::{num_complex::Complex32, ComplexToReal, RealFftPlanner};
use std::f32::consts::{PI, TAU};
use std::fmt;
use std::sync::Arc;

pub const MAX_NOTES: usize = 16;
pub const MAX_PARTIALS_PER_NOTE: usize = 41;
pub const MAX_TRACKED_PARTIALS: usize = MAX_NOTES * MAX_PARTIALS_PER_NOTE;
pub const MAX_BLOCK_SAMPLES: usize = 2048;
pub type LatticeAssignment = (u64, usize, Option<(i32, i32)>);
const SOURCE_MASK_HALF_WIDTH_BINS: usize = 1;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mode {
    Template,
    Sieve,
    Harmonic,
}

#[derive(Debug, Clone, Copy)]
pub struct Config {
    pub sample_rate_hz: f64,
    pub fft_size: usize,
    pub max_notes: usize,
    pub max_partials_per_note: usize,
    pub max_tracked_partials: usize,
    pub max_block_samples: usize,
    pub fade_in_ms: f32,
    pub assignment_window_cents: f32,
    pub mode: Mode,
    /// The partial numbers to track, read from `melo-api` (see [`PartialNumbers`]).
    /// The default is empty, and [`Insert::new`] refuses a configuration that tracks
    /// more partials per note than it lists.
    pub partials: PartialNumbers,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            sample_rate_hz: 48_000.0,
            fft_size: 4096,
            max_notes: MAX_NOTES,
            max_partials_per_note: 20,
            max_tracked_partials: MAX_TRACKED_PARTIALS,
            max_block_samples: 1024,
            fade_in_ms: 2.0,
            assignment_window_cents: 35.0,
            mode: Mode::Template,
            partials: PartialNumbers::default(),
        }
    }
}

#[derive(Debug, Clone, Copy)]
pub struct NoteOn {
    pub id: u64,
    pub f0_hz: f64,
    pub velocity: f32,
    pub lattice: Option<(i32, i32)>,
}

#[derive(Debug, Clone)]
pub enum TuningState {
    Ntet {
        divisions: u16,
        period_ratio: f64,
    },
    Dt(DtTuningState),
    Sieve {
        root_hz: f64,
        period_ratio: f64,
        divisions: u16,
    },
    Harmonic(HarmonicTemperamentState),
}

#[derive(Debug, Clone, Copy, Default)]
struct PartialOscillator {
    active: bool,
    note: Option<NoteModel>,
    partial_index: usize,
    fundamental_hz: f32,
    expected_hz: f32,
    detected_hz: f32,
    target_hz: f32,
    amplitude: f32,
    target_amplitude: f32,
    amplitude_step: f32,
    amplitude_samples_remaining: usize,
    source_phase_turns: [u32; 2],
    target_phase_turns: [u32; 2],
    fade: f32,
}

#[derive(Debug, Clone, Copy, Default)]
struct KnownFundamental {
    active: bool,
    note_id: u64,
    frequency_hz: f32,
    release_samples_remaining: usize,
}

/// Local phase-controlled oscillator bank shaped after the test oscillator's `OscillatorVoice` (`melo-test-oscillator`).
pub struct PartialBank {
    oscillators: Vec<PartialOscillator>,
    sample_rate_hz: f32,
    fade_step: f32,
}

impl PartialBank {
    pub fn new(capacity: usize, sample_rate_hz: f32, fade_in_ms: f32) -> Self {
        let fade_samples = (sample_rate_hz * fade_in_ms * 0.001).max(1.0);
        Self {
            oscillators: vec![PartialOscillator::default(); capacity],
            sample_rate_hz,
            fade_step: 1.0 / fade_samples,
        }
    }

    fn note_on(
        &mut self,
        note: NoteModel,
        targets: &[crate::target::TargetSlot],
    ) -> Result<(), InsertError> {
        if self
            .oscillators
            .iter()
            .any(|oscillator| oscillator.active && oscillator.note.map(|n| n.id) == Some(note.id))
        {
            return Err(InsertError::DuplicateNote);
        }
        let available = self
            .oscillators
            .iter()
            .filter(|oscillator| !oscillator.active)
            .count();
        if available < targets.len() {
            return Err(InsertError::CapacityExceeded);
        }
        for target in targets {
            if target.target_hz <= 0.0 {
                continue;
            }
            let oscillator = self
                .oscillators
                .iter_mut()
                .find(|oscillator| !oscillator.active)
                .expect("capacity was checked before mutation");
            let expected_hz = (note.f0_hz * target.partial_index as f64) as f32;
            *oscillator = PartialOscillator {
                active: true,
                note: Some(note),
                fundamental_hz: note.f0_hz as f32,
                partial_index: target.partial_index,
                expected_hz,
                detected_hz: expected_hz,
                target_hz: target.target_hz,
                amplitude: note.velocity / target.partial_index as f32,
                target_amplitude: note.velocity / target.partial_index as f32,
                amplitude_step: 0.0,
                amplitude_samples_remaining: 0,
                source_phase_turns: [0; 2],
                target_phase_turns: [0; 2],
                fade: 0.0,
            };
        }
        Ok(())
    }

    pub fn note_off(&mut self, note_id: u64) -> bool {
        let mut found = false;
        for oscillator in &mut self.oscillators {
            if oscillator.active && oscillator.note.map(|note| note.id) == Some(note_id) {
                oscillator.active = false;
                found = true;
            }
        }
        found
    }

    fn retune_note(&mut self, note: NoteModel, targets: &[crate::target::TargetSlot]) -> bool {
        let mut found = false;
        for oscillator in &mut self.oscillators {
            if !oscillator.active || oscillator.note.map(|active| active.id) != Some(note.id) {
                continue;
            }
            found = true;
            oscillator.note = Some(note);
            oscillator.fundamental_hz = note.f0_hz as f32;
            oscillator.expected_hz = (note.f0_hz * oscillator.partial_index as f64) as f32;
            oscillator.detected_hz = oscillator.expected_hz;
            if let Some(target) = targets
                .iter()
                .find(|target| target.partial_index == oscillator.partial_index)
            {
                oscillator.target_hz = target.target_hz;
            }
        }
        found
    }

    fn update_targets<F>(&mut self, mut target_for: F)
    where
        F: FnMut(NoteModel, usize) -> Option<f32>,
    {
        for oscillator in &mut self.oscillators {
            if let Some(note) = oscillator.note.filter(|_| oscillator.active) {
                if let Some(target_hz) = target_for(note, oscillator.partial_index) {
                    oscillator.target_hz = target_hz;
                }
            }
        }
    }

    fn lattice_assignments(&self, output: &mut [LatticeAssignment]) -> usize {
        let mut count = 0;
        for oscillator in &self.oscillators {
            let Some(note) = oscillator.note.filter(|_| oscillator.active) else {
                continue;
            };
            if let Some(slot) = output.get_mut(count) {
                *slot = (note.id, oscillator.partial_index, note.lattice);
                count += 1;
            } else {
                break;
            }
        }
        count
    }

    fn update_analysis(&mut self, left_peaks: &[Peak], right_peaks: &[Peak], window_cents: f32) {
        for oscillator_index in 0..self.oscillators.len() {
            if !self.oscillators[oscillator_index].active {
                continue;
            }
            let expected_hz = self.oscillators[oscillator_index].expected_hz;
            let source_is_ambiguous =
                self.oscillators
                    .iter()
                    .enumerate()
                    .any(|(other_index, other)| {
                        other_index != oscillator_index
                            && other.active
                            && cents_distance(other.expected_hz, expected_hz) <= window_cents
                    });
            let best = left_peaks
                .iter()
                .filter(|peak| cents_distance(peak.freq_hz, expected_hz) <= window_cents)
                .min_by(|left, right| {
                    cents_distance(left.freq_hz, expected_hz)
                        .total_cmp(&cents_distance(right.freq_hz, expected_hz))
                });
            if let Some(peak) = best.copied() {
                let own_distance = cents_distance(peak.freq_hz, expected_hz);
                let belongs_to_closer_partial =
                    self.oscillators
                        .iter()
                        .enumerate()
                        .any(|(other_index, other)| {
                            other_index != oscillator_index
                                && other.active
                                && cents_distance(peak.freq_hz, other.expected_hz) < own_distance
                        });
                let oscillator = &mut self.oscillators[oscillator_index];
                if source_is_ambiguous || belongs_to_closer_partial {
                    oscillator.detected_hz = oscillator.expected_hz;
                } else if own_distance > 5.0 {
                    oscillator.detected_hz = peak.freq_hz;
                } else {
                    oscillator.detected_hz = oscillator.expected_hz;
                }
                if let Some(right) = right_peaks
                    .iter()
                    .min_by_key(|candidate| candidate.bin.abs_diff(peak.bin))
                {
                    let offset = wrap_phase(right.phase - peak.phase);
                    let offset_turns = radians_to_turns(offset);
                    oscillator.source_phase_turns[1] =
                        oscillator.source_phase_turns[0].wrapping_add(offset_turns);
                    oscillator.target_phase_turns[1] =
                        oscillator.target_phase_turns[0].wrapping_add(offset_turns);
                }
            }
        }
    }

    fn tick(&mut self, input_left: f32, input_right: f32) -> (f32, f32) {
        let mut source = [0.0_f32; 2];
        let mut relocated = [0.0_f32; 2];
        for oscillator in &mut self.oscillators {
            if !oscillator.active {
                continue;
            }
            oscillator.fade = (oscillator.fade + self.fade_step).min(1.0);
            let output_hz = oscillator.detected_hz + oscillator.target_hz - oscillator.expected_hz;
            for channel in 0..2 {
                source[channel] += oscillator.amplitude
                    * turns_to_radians(oscillator.source_phase_turns[channel]).sin();
                relocated[channel] += oscillator.amplitude
                    * oscillator.fade
                    * turns_to_radians(oscillator.target_phase_turns[channel]).sin();
                oscillator.source_phase_turns[channel] = oscillator.source_phase_turns[channel]
                    .wrapping_add(frequency_increment(
                        oscillator.detected_hz,
                        self.sample_rate_hz,
                    ));
                oscillator.target_phase_turns[channel] = oscillator.target_phase_turns[channel]
                    .wrapping_add(frequency_increment(output_hz, self.sample_rate_hz));
            }
        }
        (
            Subtractor::combine(input_left, source[0], relocated[0]),
            Subtractor::combine(input_right, source[1], relocated[1]),
        )
    }

    pub fn active_count(&self) -> usize {
        self.oscillators
            .iter()
            .filter(|oscillator| oscillator.active)
            .count()
    }

    pub fn frequencies(&self, output: &mut [(f32, f32)]) -> usize {
        let mut count = 0;
        for oscillator in self
            .oscillators
            .iter()
            .filter(|oscillator| oscillator.active)
        {
            if count == output.len() {
                break;
            }
            output[count] = (
                oscillator.detected_hz,
                oscillator.detected_hz + oscillator.target_hz - oscillator.expected_hz,
            );
            count += 1;
        }
        count
    }

    pub fn assignments(&self, output: &mut [(u64, usize)]) -> usize {
        let mut count = 0;
        for oscillator in self
            .oscillators
            .iter()
            .filter(|oscillator| oscillator.active)
        {
            if count == output.len() {
                break;
            }
            if let Some(note) = oscillator.note {
                output[count] = (note.id, oscillator.partial_index);
                count += 1;
            }
        }
        count
    }
}

/// Current-sample sinusoidal subtraction plus relocated addition.
pub struct Subtractor;

impl Subtractor {
    #[inline]
    pub fn combine(input: f32, modeled_source: f32, relocated: f32) -> f32 {
        input - modeled_source + relocated
    }
}

enum ActiveTuning {
    Ntet,
    Dt,
    Sieve,
}

struct PreparedTuning {
    active: ActiveTuning,
    ntet: NtetTargets,
    /// Absent until a caller states a Dynamic Tonality tuning.
    dt: Option<DtTuningTargets>,
    sieve: SieveTargets,
}

impl PreparedTuning {
    fn fill<'a>(
        &mut self,
        note: &NoteModel,
        partial_count: usize,
        sample_rate_hz: f32,
        scratch: &'a mut TargetScratch,
    ) -> &'a [crate::target::TargetSlot] {
        match self.active {
            ActiveTuning::Ntet => {
                self.ntet
                    .fill_targets(note, partial_count, sample_rate_hz, scratch)
            }
            ActiveTuning::Dt => match self.dt.as_mut() {
                Some(dt) => dt.fill_targets(note, partial_count, sample_rate_hz, scratch),
                None => scratch.empty(),
            },
            ActiveTuning::Sieve => {
                self.sieve
                    .fill_targets(note, partial_count, sample_rate_hz, scratch)
            }
        }
    }
}

/// One-bin-per-partial fallback with an explicit transform-length delay.
///
/// Ported from TransFormSynth `SpT_resynth.java` (Sethares and Tiedje 2005). See PROVENANCE.md for the 2008 release statement. Transform storage and oscillator storage are allocated only at `new`.
pub struct StftRelocator {
    stft: Stft,
    picker: PeakPicker,
    peaks: Vec<Peak>,
    peak_count: usize,
    delay: Vec<f32>,
    delay_index: usize,
    samples_seen: usize,
    oscillators: Vec<PartialOscillator>,
    sample_rate_hz: f32,
    sieve: SieveTargets,
    harmonic: Option<HarmonicTemperamentState>,
    inverse: Arc<dyn ComplexToReal<f32>>,
    difference_spectrum: Vec<Complex32>,
    inverse_output: Vec<f32>,
    inverse_scratch: Vec<Complex32>,
    synthesis_window: Vec<f32>,
    source_mask: Vec<bool>,
    correction_ring: Vec<f32>,
    correction_index: usize,
    known_fundamentals: [KnownFundamental; MAX_NOTES],
}

impl StftRelocator {
    pub fn new(
        fft_size: usize,
        sample_rate_hz: f32,
        peak_capacity: usize,
    ) -> Result<Self, InsertError> {
        let stft = Stft::new(fft_size, f64::from(sample_rate_hz))?;
        let bin_count = stft.bin_count();
        let picker = PeakPicker::new(PeakPickerConfig::default(), bin_count);
        let inverse = RealFftPlanner::<f32>::new().plan_fft_inverse(fft_size);
        Ok(Self {
            stft,
            picker,
            peaks: vec![Peak::default(); peak_capacity],
            peak_count: 0,
            delay: vec![0.0; fft_size],
            delay_index: 0,
            samples_seen: 0,
            oscillators: vec![PartialOscillator::default(); peak_capacity],
            sample_rate_hz,
            // The fallback asks the sieve only for the nearest step and fills no
            // per-partial targets, so it needs no partial numbers.
            sieve: SieveTargets::new(32.703_197, 2.0, 12, PartialNumbers::default())?,
            harmonic: None,
            difference_spectrum: inverse.make_input_vec(),
            inverse_output: inverse.make_output_vec(),
            inverse_scratch: inverse.make_scratch_vec(),
            synthesis_window: (0..fft_size)
                .map(|index| 0.5 - 0.5 * (TAU * index as f32 / fft_size as f32).cos())
                .collect(),
            source_mask: vec![false; bin_count],
            correction_ring: vec![0.0; fft_size * 2],
            correction_index: 0,
            known_fundamentals: [KnownFundamental::default(); MAX_NOTES],
            inverse,
        })
    }

    pub fn set_sieve(
        &mut self,
        root_hz: f64,
        period_ratio: f64,
        divisions: u16,
    ) -> Result<(), InsertError> {
        self.sieve.set(root_hz, period_ratio, divisions)?;
        Ok(())
    }

    pub fn set_harmonic(&mut self, state: HarmonicTemperamentState) -> Result<(), InsertError> {
        crate::target::HarmonicTemperamentTargets::new(state)?;
        self.harmonic = Some(state);
        Ok(())
    }

    pub fn note_on(&mut self, note_id: u64, frequency_hz: f32) {
        let index = self
            .known_fundamentals
            .iter()
            .position(|slot| slot.active && slot.note_id == note_id)
            .or_else(|| self.known_fundamentals.iter().position(|slot| !slot.active))
            .or_else(|| {
                self.known_fundamentals
                    .iter()
                    .enumerate()
                    .filter(|(_, slot)| slot.release_samples_remaining != usize::MAX)
                    .min_by_key(|(_, slot)| slot.release_samples_remaining)
                    .map(|(index, _)| index)
            });
        let Some(index) = index else {
            return;
        };
        self.known_fundamentals[index] = KnownFundamental {
            active: true,
            note_id,
            frequency_hz,
            release_samples_remaining: usize::MAX,
        };
    }

    pub fn note_off(&mut self, note_id: u64) {
        if let Some(slot) = self
            .known_fundamentals
            .iter_mut()
            .find(|slot| slot.active && slot.note_id == note_id)
        {
            slot.release_samples_remaining = (self.sample_rate_hz * 2.0) as usize;
        }
    }

    pub fn latency_samples(&self) -> usize {
        self.delay.len()
    }

    pub fn process_sample(&mut self, input: f32) -> f32 {
        for slot in &mut self.known_fundamentals {
            if slot.active && slot.release_samples_remaining != usize::MAX {
                slot.release_samples_remaining = slot.release_samples_remaining.saturating_sub(1);
                if slot.release_samples_remaining == 0 {
                    slot.active = false;
                }
            }
        }
        let fft_size = self.stft.size();
        let hop_size = self.stft.hop_size();
        let frame_ready = {
            let frame = self.stft.push_sample(input);
            if let Some(frame) = frame {
                self.peak_count = self.picker.pick(
                    frame,
                    f64::from(self.sample_rate_hz),
                    fft_size,
                    hop_size,
                    &mut self.peaks,
                );
                true
            } else {
                false
            }
        };
        if frame_ready {
            let fft_size = fft_size as f32;
            if let Some(state) = self.harmonic {
                self.source_mask.fill(false);
                update_harmonic_oscillators(
                    &mut self.oscillators,
                    &self.peaks[..self.peak_count],
                    state,
                    self.sample_rate_hz,
                    fft_size,
                    hop_size,
                    &mut self.source_mask,
                    &self.known_fundamentals,
                );
                self.render_source_correction();
            } else {
                for (slot, peak) in self
                    .oscillators
                    .iter_mut()
                    .zip(self.peaks[..self.peak_count].iter())
                {
                    let amplitude = peak.magnitude * 4.0 / fft_size;
                    if slot.active {
                        slot.detected_hz = peak.freq_hz;
                        if slot.partial_index == 0 {
                            slot.expected_hz = peak.freq_hz;
                            slot.target_hz =
                                self.sieve.nearest_target_hz(f64::from(peak.freq_hz)) as f32;
                            slot.partial_index = 1;
                        }
                        slot.target_amplitude = amplitude;
                        slot.amplitude_step =
                            (slot.target_amplitude - slot.amplitude) / hop_size as f32;
                        slot.amplitude_samples_remaining = hop_size;
                    } else {
                        *slot = PartialOscillator {
                            active: true,
                            expected_hz: peak.freq_hz,
                            detected_hz: peak.freq_hz,
                            target_hz: self.sieve.nearest_target_hz(f64::from(peak.freq_hz)) as f32,
                            amplitude: 0.0,
                            target_amplitude: amplitude,
                            amplitude_step: amplitude / hop_size as f32,
                            amplitude_samples_remaining: hop_size,
                            fade: 1.0,
                            ..PartialOscillator::default()
                        };
                    }
                }
                for slot in self.oscillators.iter_mut().skip(self.peak_count) {
                    ramp_out(slot, hop_size);
                }
            }
        }

        let delayed = self.delay[self.delay_index];
        self.delay[self.delay_index] = input;
        self.delay_index = (self.delay_index + 1) % self.delay.len();
        self.samples_seen += 1;
        let correction = self.correction_ring[self.correction_index];
        self.correction_ring[self.correction_index] = 0.0;
        self.correction_index = (self.correction_index + 1) % self.correction_ring.len();
        if self.samples_seen <= self.delay.len() {
            return 0.0;
        }
        let mut relocated = 0.0;
        for oscillator in self
            .oscillators
            .iter_mut()
            .filter(|oscillator| oscillator.active)
        {
            if oscillator.amplitude_samples_remaining > 0 {
                oscillator.amplitude += oscillator.amplitude_step;
                oscillator.amplitude_samples_remaining -= 1;
                if oscillator.amplitude_samples_remaining == 0 {
                    oscillator.amplitude = oscillator.target_amplitude;
                }
            }
            if oscillator.amplitude_samples_remaining == 0 && oscillator.target_amplitude == 0.0 {
                oscillator.active = false;
                continue;
            }
            let output_hz = oscillator.detected_hz + oscillator.target_hz - oscillator.expected_hz;
            relocated +=
                oscillator.amplitude * turns_to_radians(oscillator.target_phase_turns[0]).sin();
            oscillator.source_phase_turns[0] = oscillator.source_phase_turns[0].wrapping_add(
                frequency_increment(oscillator.detected_hz, self.sample_rate_hz),
            );
            oscillator.target_phase_turns[0] = oscillator.target_phase_turns[0]
                .wrapping_add(frequency_increment(output_hz, self.sample_rate_hz));
        }
        delayed + correction + relocated
    }

    fn render_source_correction(&mut self) {
        for (index, (difference, bin)) in self
            .difference_spectrum
            .iter_mut()
            .zip(self.stft.bins())
            .enumerate()
        {
            *difference = if self.source_mask[index] {
                -Complex32::from_polar(bin.magnitude, bin.phase)
            } else {
                Complex32::new(0.0, 0.0)
            };
        }
        self.inverse
            .process_with_scratch(
                &mut self.difference_spectrum,
                &mut self.inverse_output,
                &mut self.inverse_scratch,
            )
            .expect("inverse buffers match the prepared transform");
        let scale = 1.0 / (self.stft.size() as f32 * 1.5);
        for index in 0..self.stft.size() {
            let destination = (self.correction_index + 1 + index) % self.correction_ring.len();
            self.correction_ring[destination] +=
                self.inverse_output[index] * self.synthesis_window[index] * scale;
        }
    }
}

fn update_relocation_slot(
    oscillators: &mut [PartialOscillator],
    used_slots: &mut [bool],
    peak: Peak,
    fundamental_hz: f32,
    partial_index: usize,
    target_hz: f32,
    sample_rate_hz: f32,
    fft_size: f32,
    hop_size: usize,
    source_mask: &mut [bool],
) {
    let slot_index = oscillators
        .iter()
        .enumerate()
        .find(|(index, slot)| {
            !used_slots[*index]
                && slot.active
                && slot.partial_index == partial_index
                && cents_distance(slot.fundamental_hz, fundamental_hz) <= 1.0
        })
        .map(|(index, _)| index)
        .or_else(|| {
            oscillators
                .iter()
                .enumerate()
                .find(|(index, slot)| !used_slots[*index] && !slot.active)
                .map(|(index, _)| index)
        })
        .or_else(|| {
            used_slots[..oscillators.len()]
                .iter()
                .position(|used| !used)
        });
    let Some(slot_index) = slot_index else {
        return;
    };
    used_slots[slot_index] = true;
    let first_bin = peak.bin.saturating_sub(SOURCE_MASK_HALF_WIDTH_BINS);
    let last_bin =
        (peak.bin + SOURCE_MASK_HALF_WIDTH_BINS).min(source_mask.len().saturating_sub(1));
    source_mask[first_bin..=last_bin].fill(true);
    let amplitude = peak.magnitude * 4.0 / fft_size;
    let source_phase = peak.phase - TAU * peak.freq_hz / sample_rate_hz + PI * 0.5;
    let slot = &mut oscillators[slot_index];
    if slot.active
        && slot.partial_index == partial_index
        && cents_distance(slot.fundamental_hz, fundamental_hz) <= 1.0
    {
        slot.fundamental_hz = fundamental_hz;
        slot.expected_hz = peak.freq_hz;
        slot.detected_hz = peak.freq_hz;
        slot.target_hz = target_hz;
        slot.source_phase_turns[0] = radians_to_turns(source_phase);
        slot.target_amplitude = amplitude;
        slot.amplitude_step = (amplitude - slot.amplitude) / hop_size as f32;
        slot.amplitude_samples_remaining = hop_size;
    } else {
        *slot = PartialOscillator {
            active: true,
            partial_index,
            fundamental_hz,
            expected_hz: peak.freq_hz,
            detected_hz: peak.freq_hz,
            target_hz,
            amplitude: 0.0,
            target_amplitude: amplitude,
            amplitude_step: amplitude / hop_size as f32,
            amplitude_samples_remaining: hop_size,
            source_phase_turns: [radians_to_turns(source_phase), 0],
            target_phase_turns: [radians_to_turns(source_phase), 0],
            fade: 1.0,
            ..PartialOscillator::default()
        };
    }
}

fn update_harmonic_oscillators(
    oscillators: &mut [PartialOscillator],
    peaks: &[Peak],
    state: HarmonicTemperamentState,
    sample_rate_hz: f32,
    fft_size: f32,
    hop_size: usize,
    source_mask: &mut [bool],
    known_fundamentals: &[KnownFundamental],
) {
    let mut fundamentals = [0.0_f32; MAX_NOTES];
    let known_count = known_fundamentals
        .iter()
        .filter(|fundamental| fundamental.active)
        .count();
    let fundamental_count = if known_count > 0 {
        for (destination, source) in fundamentals.iter_mut().zip(
            known_fundamentals
                .iter()
                .filter(|fundamental| fundamental.active),
        ) {
            *destination = source.frequency_hz;
        }
        known_count
    } else {
        estimate_fundamentals(peaks, &mut fundamentals)
    };
    if fundamental_count == 0 {
        for slot in oscillators {
            ramp_out(slot, hop_size);
        }
        return;
    }
    let mut used_slots = [false; MAX_TRACKED_PARTIALS];
    // Each (fundamental, partial) pair maps to one bit-identical target_hz, so
    // it may be claimed by at most one peak per frame; a later peak inside the
    // same 45-cent window (a detuned unison, a piano string course) falls
    // through to its next-best pair instead of duplicating the oscillator.
    let mut claimed_pairs = [[false; MAX_PARTIALS_PER_NOTE + 1]; MAX_NOTES];
    for peak in peaks {
        if fundamentals[..fundamental_count]
            .iter()
            .any(|fundamental| cents_distance(peak.freq_hz, *fundamental) <= 45.0)
        {
            continue;
        }
        let assignment = fundamentals[..fundamental_count]
            .iter()
            .enumerate()
            .flat_map(|(fundamental_index, fundamental)| {
                (2..=MAX_PARTIALS_PER_NOTE).map(move |partial_index| {
                    let expected_hz = *fundamental * partial_index as f32;
                    (
                        cents_distance(peak.freq_hz, expected_hz),
                        fundamental_index,
                        *fundamental,
                        partial_index,
                        expected_hz,
                    )
                })
            })
            .filter(|(distance, fundamental_index, _, partial_index, _)| {
                *distance <= 45.0 && !claimed_pairs[*fundamental_index][*partial_index]
            })
            .min_by(|left, right| left.0.total_cmp(&right.0));
        let Some((_, fundamental_index, fundamental_hz, partial_index, expected_hz)) = assignment
        else {
            continue;
        };
        if expected_hz >= sample_rate_hz * 0.48 {
            continue;
        }
        let Some((n_period, n_generator)) = state.partial_lattice.get(partial_index) else {
            continue;
        };
        let (harmonic_cents, target_cents) =
            harmonic_blend_cents(partial_index, Some((n_period, n_generator)), &state);
        if (target_cents - harmonic_cents).abs() < 0.01 {
            continue;
        }
        let target_hz = tempered_target_hz(f64::from(fundamental_hz), target_cents, sample_rate_hz);
        if target_hz <= 0.0 {
            continue;
        }
        claimed_pairs[fundamental_index][partial_index] = true;
        update_relocation_slot(
            oscillators,
            &mut used_slots,
            *peak,
            fundamental_hz,
            partial_index,
            target_hz,
            sample_rate_hz,
            fft_size,
            hop_size,
            source_mask,
        );
    }
    for (index, slot) in oscillators.iter_mut().enumerate() {
        if !used_slots[index] {
            ramp_out(slot, hop_size);
        }
    }
}

fn estimate_fundamentals(peaks: &[Peak], output: &mut [f32]) -> usize {
    let strongest_magnitude = peaks
        .iter()
        .map(|peak| peak.magnitude)
        .max_by(f32::total_cmp)
        .unwrap_or(0.0);
    let best_score = peaks
        .iter()
        .filter(|peak| (40.0..=2_000.0).contains(&peak.freq_hz))
        .map(|peak| harmonic_family_score(peak.freq_hz, peaks))
        .max_by(f32::total_cmp)
        .unwrap_or(0.0);
    let mut count = 0usize;
    while count < output.len() {
        let candidate = peaks
            .iter()
            .filter(|peak| {
                (40.0..=2_000.0).contains(&peak.freq_hz)
                    && peak.magnitude >= strongest_magnitude * 0.02
                    && harmonic_family_score(peak.freq_hz, peaks) >= best_score * 0.08
                    && peak.magnitude >= harmonic_family_score(peak.freq_hz, peaks) * 0.25
                    && !output[..count]
                        .iter()
                        .any(|selected| cents_distance(peak.freq_hz, *selected) <= 35.0)
                    && !output[..count].iter().any(|selected| {
                        (2..=MAX_PARTIALS_PER_NOTE).any(|partial| {
                            cents_distance(peak.freq_hz, *selected * partial as f32) <= 45.0
                        })
                    })
            })
            .max_by(|left, right| {
                harmonic_family_score(left.freq_hz, peaks)
                    .total_cmp(&harmonic_family_score(right.freq_hz, peaks))
            });
        let Some(candidate) = candidate else {
            break;
        };
        output[count] = candidate.freq_hz;
        count += 1;
    }
    count
}

fn harmonic_family_score(fundamental_hz: f32, peaks: &[Peak]) -> f32 {
    (1..=MAX_PARTIALS_PER_NOTE)
        .filter_map(|partial| {
            let expected = fundamental_hz * partial as f32;
            peaks
                .iter()
                .filter(|peak| cents_distance(peak.freq_hz, expected) <= 35.0)
                .map(|peak| peak.magnitude)
                .max_by(f32::total_cmp)
                .map(|magnitude| magnitude / (partial as f32).sqrt())
        })
        .sum()
}

fn ramp_out(slot: &mut PartialOscillator, hop_size: usize) {
    if slot.active {
        slot.target_amplitude = 0.0;
        slot.amplitude_step = -slot.amplitude / hop_size as f32;
        slot.amplitude_samples_remaining = hop_size;
    }
}

pub struct Insert {
    config: Config,
    tuning: PreparedTuning,
    target_scratch: TargetScratch,
    bank: PartialBank,
    analysis_left: Stft,
    analysis_right: Stft,
    picker_left: PeakPicker,
    picker_right: PeakPicker,
    peaks_left: Vec<Peak>,
    peaks_right: Vec<Peak>,
    analysis_has_phase_history: bool,
    fallback_left: StftRelocator,
    fallback_right: StftRelocator,
}

impl Insert {
    pub fn new(config: Config) -> Result<Self, InsertError> {
        if !config.sample_rate_hz.is_finite()
            || config.sample_rate_hz <= 0.0
            || config.max_notes == 0
            || config.max_notes > MAX_NOTES
            || config.max_partials_per_note == 0
            || config.max_partials_per_note > MAX_PARTIALS_PER_NOTE
            || config.max_partials_per_note > config.partials.len()
            || config.max_tracked_partials == 0
            || config.max_block_samples == 0
            || config.max_block_samples > MAX_BLOCK_SAMPLES
        {
            return Err(InsertError::InvalidConfig);
        }
        let sample_rate_hz = config.sample_rate_hz as f32;
        let analysis_left = Stft::new(config.fft_size, config.sample_rate_hz)?;
        let analysis_right = Stft::new(config.fft_size, config.sample_rate_hz)?;
        let picker_left = PeakPicker::new(PeakPickerConfig::default(), analysis_left.bin_count());
        let picker_right = PeakPicker::new(PeakPickerConfig::default(), analysis_right.bin_count());
        Ok(Self {
            config,
            tuning: PreparedTuning {
                active: ActiveTuning::Ntet,
                ntet: NtetTargets::new(12, 2.0, config.partials)?,
                dt: None,
                sieve: SieveTargets::new(32.703_197, 2.0, 12, config.partials)?,
            },
            target_scratch: TargetScratch::new(config.max_partials_per_note),
            bank: PartialBank::new(
                config.max_tracked_partials,
                sample_rate_hz,
                config.fade_in_ms,
            ),
            analysis_left,
            analysis_right,
            picker_left,
            picker_right,
            peaks_left: vec![Peak::default(); config.max_tracked_partials.min(50)],
            peaks_right: vec![Peak::default(); config.max_tracked_partials.min(50)],
            analysis_has_phase_history: false,
            fallback_left: StftRelocator::new(config.fft_size, sample_rate_hz, 50)?,
            fallback_right: StftRelocator::new(config.fft_size, sample_rate_hz, 50)?,
        })
    }

    pub fn make_tuning_scratch(&self) -> TargetScratch {
        TargetScratch::new(self.config.max_partials_per_note)
    }

    pub fn set_tuning(
        &mut self,
        state: &TuningState,
        caller_scratch: &mut TargetScratch,
    ) -> Result<(), InsertError> {
        if caller_scratch.capacity() < self.config.max_partials_per_note {
            return Err(InsertError::CapacityExceeded);
        }
        match *state {
            TuningState::Ntet {
                divisions,
                period_ratio,
            } => {
                self.tuning.ntet.set(divisions, period_ratio)?;
                self.tuning.active = ActiveTuning::Ntet;
            }
            TuningState::Dt(ref dt) => {
                match self.tuning.dt.as_mut() {
                    Some(targets) => targets.set_state(dt)?,
                    None => {
                        self.tuning.dt = Some(DtTuningTargets::new(dt.clone(), self.config.partials)?)
                    }
                }
                self.tuning.active = ActiveTuning::Dt;
            }
            TuningState::Sieve {
                root_hz,
                period_ratio,
                divisions,
            } => {
                self.tuning.sieve.set(root_hz, period_ratio, divisions)?;
                self.fallback_left
                    .set_sieve(root_hz, period_ratio, divisions)?;
                self.fallback_right
                    .set_sieve(root_hz, period_ratio, divisions)?;
                self.tuning.active = ActiveTuning::Sieve;
            }
            TuningState::Harmonic(ref state) => {
                let state = *state;
                self.fallback_left.set_harmonic(state)?;
                self.fallback_right.set_harmonic(state)?;
                self.tuning.active = ActiveTuning::Dt;
            }
        }
        let sample_rate_hz = self.config.sample_rate_hz as f32;
        let partial_count = self.config.max_partials_per_note;
        let tuning = &mut self.tuning;
        self.bank.update_targets(|note, partial_index| {
            let targets = tuning.fill(&note, partial_count, sample_rate_hz, caller_scratch);
            targets
                .iter()
                .find(|slot| slot.partial_index == partial_index)
                .map(|slot| slot.target_hz)
        });
        Ok(())
    }

    pub fn note_on(&mut self, event: NoteOn) -> Result<(), InsertError> {
        let note = NoteModel::new(event.id, event.f0_hz, event.velocity, event.lattice)
            .map_err(|_| InsertError::InvalidNote)?;
        if self.config.mode == Mode::Harmonic {
            self.fallback_left.note_on(note.id, note.f0_hz as f32);
            self.fallback_right.note_on(note.id, note.f0_hz as f32);
            return Ok(());
        }
        let targets = self.tuning.fill(
            &note,
            self.config.max_partials_per_note,
            self.config.sample_rate_hz as f32,
            &mut self.target_scratch,
        );
        self.bank.note_on(note, targets)
    }

    pub fn note_off(&mut self, id: u64) -> Result<(), InsertError> {
        if self.config.mode == Mode::Harmonic {
            self.fallback_left.note_off(id);
            self.fallback_right.note_off(id);
            return Ok(());
        }
        if self.bank.note_off(id) {
            Ok(())
        } else {
            Err(InsertError::UnknownNote)
        }
    }

    pub fn retune(
        &mut self,
        id: u64,
        f0_hz: f64,
        lattice: Option<(i32, i32)>,
    ) -> Result<(), InsertError> {
        let note = NoteModel::new(id, f0_hz, 1.0, lattice).map_err(|_| InsertError::InvalidNote)?;
        if self.config.mode == Mode::Harmonic {
            self.fallback_left.note_off(id);
            self.fallback_right.note_off(id);
            self.fallback_left.note_on(id, f0_hz as f32);
            self.fallback_right.note_on(id, f0_hz as f32);
            return Ok(());
        }
        let targets = self.tuning.fill(
            &note,
            self.config.max_partials_per_note,
            self.config.sample_rate_hz as f32,
            &mut self.target_scratch,
        );
        if self.bank.retune_note(note, targets) {
            Ok(())
        } else {
            Err(InsertError::UnknownNote)
        }
    }

    /// Reserved expression seam. This spike intentionally leaves expression behavior unchanged.
    pub fn set_expression(
        &mut self,
        _id: u64,
        _arousal: f32,
        _blue_axis: f32,
        _motion_vibrato_intensity: f32,
        _tremolo_intensity: f32,
    ) {
    }

    pub fn process(
        &mut self,
        input_left: &[f32],
        input_right: &[f32],
        output_left: &mut [f32],
        output_right: &mut [f32],
    ) -> Result<(), InsertError> {
        let length = input_left.len();
        if input_right.len() != length
            || output_left.len() != length
            || output_right.len() != length
            || length > self.config.max_block_samples
        {
            return Err(InsertError::InvalidBlock);
        }
        for index in 0..length {
            match self.config.mode {
                Mode::Template => {
                    let left_ready =
                        if let Some(frame) = self.analysis_left.push_sample(input_left[index]) {
                            Some(self.picker_left.pick(
                                frame,
                                self.config.sample_rate_hz,
                                self.config.fft_size,
                                self.config.fft_size / 4,
                                &mut self.peaks_left,
                            ))
                        } else {
                            None
                        };
                    let right_count =
                        if let Some(frame) = self.analysis_right.push_sample(input_right[index]) {
                            self.picker_right.pick(
                                frame,
                                self.config.sample_rate_hz,
                                self.config.fft_size,
                                self.config.fft_size / 4,
                                &mut self.peaks_right,
                            )
                        } else {
                            0
                        };
                    if let Some(left_count) = left_ready {
                        if self.analysis_has_phase_history {
                            self.bank.update_analysis(
                                &self.peaks_left[..left_count],
                                &self.peaks_right[..right_count],
                                self.config.assignment_window_cents,
                            );
                        } else {
                            self.analysis_has_phase_history = true;
                        }
                    }
                    let (left, right) = self.bank.tick(input_left[index], input_right[index]);
                    output_left[index] = left;
                    output_right[index] = right;
                }
                Mode::Sieve => {
                    output_left[index] = self.fallback_left.process_sample(input_left[index]);
                    output_right[index] = self.fallback_right.process_sample(input_right[index]);
                }
                Mode::Harmonic => {
                    output_left[index] = self.fallback_left.process_sample(input_left[index]);
                    output_right[index] = self.fallback_right.process_sample(input_right[index]);
                }
            }
        }
        Ok(())
    }

    pub fn latency_samples(&self) -> usize {
        match self.config.mode {
            Mode::Template => 0,
            Mode::Sieve => self.fallback_left.latency_samples(),
            Mode::Harmonic => self.fallback_left.latency_samples(),
        }
    }

    pub fn active_partial_count(&self) -> usize {
        self.bank.active_count()
    }

    pub fn active_frequencies(&self, output: &mut [(f32, f32)]) -> usize {
        self.bank.frequencies(output)
    }

    pub fn active_assignments(&self, output: &mut [(u64, usize)]) -> usize {
        self.bank.assignments(output)
    }

    pub fn active_lattice_assignments(&self, output: &mut [LatticeAssignment]) -> usize {
        self.bank.lattice_assignments(output)
    }
}

#[derive(Debug)]
pub enum InsertError {
    InvalidConfig,
    InvalidNote,
    InvalidBlock,
    CapacityExceeded,
    DuplicateNote,
    UnknownNote,
    Analysis(StftError),
    Target(TargetError),
}

impl fmt::Display for InsertError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let message = match self {
            Self::InvalidConfig => "invalid insert configuration",
            Self::InvalidNote => "invalid note event",
            Self::InvalidBlock => "audio block slices differ or exceed configured capacity",
            Self::CapacityExceeded => "configured capacity exceeded",
            Self::DuplicateNote => "note id is already active",
            Self::UnknownNote => "note id is not active",
            Self::Analysis(error) => return error.fmt(formatter),
            Self::Target(error) => return error.fmt(formatter),
        };
        formatter.write_str(message)
    }
}

impl std::error::Error for InsertError {}

impl From<StftError> for InsertError {
    fn from(error: StftError) -> Self {
        Self::Analysis(error)
    }
}

impl From<TargetError> for InsertError {
    fn from(error: TargetError) -> Self {
        Self::Target(error)
    }
}

fn cents_distance(left_hz: f32, right_hz: f32) -> f32 {
    (1200.0 * (left_hz / right_hz).log2()).abs()
}

fn wrap_phase(phase: f32) -> f32 {
    (phase + std::f32::consts::PI).rem_euclid(TAU) - std::f32::consts::PI
}

fn frequency_increment(frequency_hz: f32, sample_rate_hz: f32) -> u32 {
    ((frequency_hz / sample_rate_hz) * 4_294_967_296.0) as u32
}

fn turns_to_radians(turns: u32) -> f32 {
    turns as f32 * (TAU / 4_294_967_296.0)
}

fn radians_to_turns(radians: f32) -> u32 {
    (radians.rem_euclid(TAU) * (4_294_967_296.0 / TAU)) as u32
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::target::PartialLatticeMap;

    #[test]
    fn template_path_reports_zero_latency_and_validates_blocks() {
        let mut insert = Insert::new(Config {
            partials: crate::partials::partials_for_tests(),
            ..Config::default()
        }).unwrap();
        assert_eq!(insert.latency_samples(), 0);
        assert!(insert.process(&[0.0], &[], &mut [0.0], &mut [0.0]).is_err());
    }

    #[test]
    fn fallback_declares_and_observes_transform_latency() {
        let mut insert = Insert::new(Config {
            fft_size: 1024,
            mode: Mode::Sieve,
            partials: crate::partials::partials_for_tests(),
            ..Config::default()
        })
        .unwrap();
        let mut left = vec![0.0; 1025];
        let right = vec![0.0; 1025];
        left[0] = 1.0;
        let mut output_left = vec![0.0; 1025];
        let mut output_right = vec![0.0; 1025];
        for ((input_left, input_right), (out_left, out_right)) in
            left.chunks(256).zip(right.chunks(256)).zip(
                output_left
                    .chunks_mut(256)
                    .zip(output_right.chunks_mut(256)),
            )
        {
            insert
                .process(input_left, input_right, out_left, out_right)
                .unwrap();
        }
        assert_eq!(insert.latency_samples(), 1024);
        assert!(output_left[..1024].iter().all(|sample| *sample == 0.0));
        assert_eq!(output_left[1024], 1.0);
    }

    #[test]
    fn fallback_does_not_click_when_detected_partials_decay() {
        let sample_rate = 48_000.0_f32;
        let fft_size = 4096;
        let hop_size = fft_size / 4;
        let signal_frames = sample_rate as usize * 3;
        let mut insert = Insert::new(Config {
            fft_size,
            sample_rate_hz: f64::from(sample_rate),
            mode: Mode::Sieve,
            partials: crate::partials::partials_for_tests(),
            ..Config::default()
        })
        .unwrap();
        let mut input = vec![0.0_f32; signal_frames + fft_size];
        for (index, sample) in input[..signal_frames].iter_mut().enumerate() {
            let time = index as f32 / sample_rate;
            let envelope = (time / 0.02).min(1.0) * ((3.0 - time) / 0.1).min(1.0);
            let partials = (1..=8)
                .map(|partial| {
                    (std::f32::consts::TAU * 220.0 * partial as f32 * time).sin() / partial as f32
                })
                .sum::<f32>();
            *sample = partials * envelope * 0.15;
        }
        let mut output_left = vec![0.0; input.len()];
        let mut output_right = vec![0.0; input.len()];
        for ((left, right), (out_left, out_right)) in input.chunks(257).zip(input.chunks(257)).zip(
            output_left
                .chunks_mut(257)
                .zip(output_right.chunks_mut(257)),
        ) {
            insert.process(left, right, out_left, out_right).unwrap();
        }
        let differences = output_left
            .windows(2)
            .map(|pair| (pair[1] - pair[0]).abs())
            .collect::<Vec<_>>();
        let mut worst_boundary_ratio = 0.0_f32;
        for sample_index in (hop_size - 1..output_left.len()).step_by(hop_size) {
            let difference_index = sample_index.saturating_sub(1);
            let start = difference_index.saturating_sub(8);
            let end = (difference_index + 9).min(differences.len());
            let neighbor_max = differences[start..end]
                .iter()
                .enumerate()
                .filter(|(offset, _)| start + offset != difference_index)
                .map(|(_, value)| *value)
                .fold(0.0_f32, f32::max);
            if neighbor_max > 1.0e-6 {
                worst_boundary_ratio =
                    worst_boundary_ratio.max(differences[difference_index] / neighbor_max);
            }
        }
        assert!(
            worst_boundary_ratio <= 2.0,
            "hop-boundary step ratio {worst_boundary_ratio} indicates an audible click"
        );
    }

    #[test]
    fn harmonic_fallback_preserves_fundamental_and_relocates_third_partial() {
        let sample_rate = 48_000.0_f32;
        let fft_size = 4096;
        let fundamental = 300.0_f32;
        let mut lattice = PartialLatticeMap::default();
        lattice.set(1, 0, 0);
        lattice.set(2, 1, 0);
        lattice.set(3, 1, 1);
        let mut insert = Insert::new(Config {
            fft_size,
            sample_rate_hz: f64::from(sample_rate),
            mode: Mode::Harmonic,
            partials: crate::partials::partials_for_tests(),
            ..Config::default()
        })
        .unwrap();
        let mut scratch = insert.make_tuning_scratch();
        insert
            .set_tuning(
                &TuningState::Harmonic(HarmonicTemperamentState {
                    period_cents: 1200.0,
                    generator_cents: 686.0,
                    alignment: 1.0,
                    partial_lattice: lattice,
                }),
                &mut scratch,
            )
            .unwrap();
        insert
            .note_on(NoteOn {
                id: 42,
                f0_hz: f64::from(fundamental),
                velocity: 1.0,
                lattice: None,
            })
            .unwrap();
        let frames = sample_rate as usize * 3;
        let input = (0..frames)
            .map(|index| {
                let time = index as f32 / sample_rate;
                (TAU * fundamental * time).sin() * 0.5
                    + (TAU * fundamental * 2.0 * time).sin() * 0.2
                    + (TAU * fundamental * 3.0 * time).sin() * 0.15
            })
            .collect::<Vec<_>>();
        let mut output = vec![0.0; frames];
        let mut right = vec![0.0; frames];
        for ((left, right_in), (left_out, right_out)) in input
            .chunks(257)
            .zip(input.chunks(257))
            .zip(output.chunks_mut(257).zip(right.chunks_mut(257)))
        {
            insert.process(left, right_in, left_out, right_out).unwrap();
        }
        let start = fft_size + sample_rate as usize;
        let end = start + sample_rate as usize;
        let delayed_input = &input[start - fft_size..end - fft_size];
        let output = &output[start..end];
        let target_third = fundamental * 2.0_f32.powf((1200.0 + 686.0) / 1200.0);
        let dry_fundamental = projection(delayed_input, sample_rate, fundamental);
        let wet_fundamental = projection(output, sample_rate, fundamental);
        assert!((wet_fundamental / dry_fundamental - 1.0).abs() < 0.05);
        assert!(
            projection(output, sample_rate, target_third)
                > projection(output, sample_rate, fundamental * 3.0)
        );
    }

    #[test]
    fn harmonic_fallback_preserves_an_unassigned_neighboring_tone() {
        let sample_rate = 48_000.0_f32;
        let fft_size = 4096;
        let bin_hz = sample_rate / fft_size as f32;
        let fundamental = bin_hz * 24.0;
        let source_third = fundamental * 3.0;
        let unassigned_neighbor = source_third + bin_hz * 3.0;
        let mut lattice = PartialLatticeMap::default();
        lattice.set(1, 0, 0);
        lattice.set(2, 1, 0);
        lattice.set(3, 1, 1);
        let mut insert = Insert::new(Config {
            fft_size,
            sample_rate_hz: f64::from(sample_rate),
            mode: Mode::Harmonic,
            partials: crate::partials::partials_for_tests(),
            ..Config::default()
        })
        .unwrap();
        let mut scratch = insert.make_tuning_scratch();
        insert
            .set_tuning(
                &TuningState::Harmonic(HarmonicTemperamentState {
                    period_cents: 1200.0,
                    generator_cents: 686.0,
                    alignment: 1.0,
                    partial_lattice: lattice,
                }),
                &mut scratch,
            )
            .unwrap();
        insert
            .note_on(NoteOn {
                id: 42,
                f0_hz: f64::from(fundamental),
                velocity: 1.0,
                lattice: None,
            })
            .unwrap();
        let frames = sample_rate as usize * 3;
        let input = (0..frames)
            .map(|index| {
                let time = index as f32 / sample_rate;
                (TAU * fundamental * time).sin() * 0.5
                    + (TAU * source_third * time).sin() * 0.2
                    + (TAU * unassigned_neighbor * time).sin() * 0.15
            })
            .collect::<Vec<_>>();
        let mut output = vec![0.0; frames];
        let mut right = vec![0.0; frames];
        for ((left, right_in), (left_out, right_out)) in input
            .chunks(257)
            .zip(input.chunks(257))
            .zip(output.chunks_mut(257).zip(right.chunks_mut(257)))
        {
            insert.process(left, right_in, left_out, right_out).unwrap();
        }
        let start = fft_size + sample_rate as usize;
        let end = start + sample_rate as usize;
        let dry = projection(
            &input[start - fft_size..end - fft_size],
            sample_rate,
            unassigned_neighbor,
        );
        let wet = projection(&output[start..end], sample_rate, unassigned_neighbor);
        assert!(
            wet / dry >= 0.8,
            "unassigned neighboring tone retained only {:.1}% of its amplitude",
            wet / dry * 100.0
        );
    }

    #[test]
    fn harmonic_grouping_keeps_overlapping_release_tail_fundamentals() {
        let mut peaks = Vec::new();
        for (fundamental, level) in [(440.0_f32, 0.3_f32), (510.0, 1.0)] {
            for partial in 1..=8 {
                peaks.push(Peak {
                    freq_hz: fundamental * partial as f32,
                    magnitude: level / partial as f32,
                    ..Peak::default()
                });
            }
        }
        peaks.sort_by(|left, right| left.freq_hz.total_cmp(&right.freq_hz));
        let mut fundamentals = [0.0_f32; 8];
        let count = estimate_fundamentals(&peaks, &mut fundamentals);
        assert!(fundamentals[..count]
            .iter()
            .any(|frequency| cents_distance(*frequency, 440.0) < 1.0));
        assert!(fundamentals[..count]
            .iter()
            .any(|frequency| cents_distance(*frequency, 510.0) < 1.0));
    }

    #[test]
    fn harmonic_oscillators_keep_same_numbered_partials_for_distinct_chord_notes() {
        let sample_rate = 48_000.0_f32;
        let fft_size = 4096.0_f32;
        let hop_size = 1024;
        let fundamentals = [
            KnownFundamental {
                active: true,
                note_id: 1,
                frequency_hz: 200.0,
                release_samples_remaining: 0,
            },
            KnownFundamental {
                active: true,
                note_id: 2,
                frequency_hz: 220.0,
                release_samples_remaining: 0,
            },
        ];
        let peaks = [
            Peak {
                bin: 51,
                freq_hz: 600.0,
                magnitude: 1.0,
                ..Peak::default()
            },
            Peak {
                bin: 56,
                freq_hz: 660.0,
                magnitude: 1.0,
                ..Peak::default()
            },
        ];
        let mut partial_lattice = PartialLatticeMap::default();
        partial_lattice.set(3, 1, 1);
        let state = HarmonicTemperamentState {
            period_cents: 1200.0,
            generator_cents: 686.0,
            alignment: 1.0,
            partial_lattice,
        };
        let mut oscillators = [PartialOscillator::default(); 8];
        let mut source_mask = [false; 2049];
        update_harmonic_oscillators(
            &mut oscillators,
            &peaks,
            state,
            sample_rate,
            fft_size,
            hop_size,
            &mut source_mask,
            &fundamentals,
        );
        let third_partials = oscillators
            .iter()
            .filter(|oscillator| oscillator.active && oscillator.partial_index == 3)
            .collect::<Vec<_>>();
        assert_eq!(third_partials.len(), 2);
        assert!(third_partials
            .iter()
            .any(|oscillator| cents_distance(oscillator.fundamental_hz, 200.0) < 1.0));
        assert!(third_partials
            .iter()
            .any(|oscillator| cents_distance(oscillator.fundamental_hz, 220.0) < 1.0));
    }

    #[test]
    fn harmonic_relocation_claims_each_partial_target_once() {
        // Two resolvable peaks inside one 45-cent window (a detuned unison,
        // or a piano's detuned string course) must not both spawn oscillators
        // for the same (fundamental, partial) pair - the pair's target_hz is
        // identical by construction, so a duplicate is pure phase-interference
        // coloration, not a second partial.
        let sample_rate = 48_000.0_f32;
        let fft_size = 4096.0_f32;
        let hop_size = 1024;
        let fundamentals = [KnownFundamental {
            active: true,
            note_id: 1,
            frequency_hz: 200.0,
            release_samples_remaining: 0,
        }];
        let peaks = [
            Peak {
                bin: 51,
                freq_hz: 597.0,
                magnitude: 1.0,
                ..Peak::default()
            },
            Peak {
                bin: 52,
                freq_hz: 603.0,
                magnitude: 0.8,
                ..Peak::default()
            },
        ];
        let mut partial_lattice = PartialLatticeMap::default();
        partial_lattice.set(3, 1, 1);
        let state = HarmonicTemperamentState {
            period_cents: 1200.0,
            generator_cents: 686.0,
            alignment: 1.0,
            partial_lattice,
        };
        let mut oscillators = [PartialOscillator::default(); 8];
        let mut source_mask = [false; 2049];
        update_harmonic_oscillators(
            &mut oscillators,
            &peaks,
            state,
            sample_rate,
            fft_size,
            hop_size,
            &mut source_mask,
            &fundamentals,
        );
        let third_partials = oscillators
            .iter()
            .filter(|oscillator| {
                oscillator.active
                    && oscillator.partial_index == 3
                    && cents_distance(oscillator.fundamental_hz, 200.0) < 1.0
            })
            .count();
        assert_eq!(
            third_partials, 1,
            "one (fundamental, partial) pair must be claimed by exactly one oscillator"
        );
    }

    #[test]
    fn harmonic_relocation_suppresses_targets_at_or_above_nyquist() {
        // A detected peak just under the 0.48*sr source gate whose tempered
        // target lands above Nyquist must be silenced, not synthesized as an
        // aliased mirror tone. The canonical HarmonicTemperamentTargets map
        // zeroes such targets; the real-time path must agree.
        let sample_rate = 48_000.0_f32;
        let fft_size = 4096.0_f32;
        let hop_size = 1024;
        let fundamentals = [KnownFundamental {
            active: true,
            note_id: 1,
            frequency_hz: 550.0,
            release_samples_remaining: 0,
        }];
        // Partial 41 of 550 Hz: expected 22_550 Hz, under 0.48*sr = 23_040.
        let peaks = [Peak {
            bin: 1924,
            freq_hz: 22_550.0,
            magnitude: 1.0,
            ..Peak::default()
        }];
        let mut partial_lattice = PartialLatticeMap::default();
        // 5 periods + 1 generator = 6_705 mapped cents vs ~6_429 harmonic
        // cents: ~+276 cents sharp, so the target lands near 26.4 kHz.
        partial_lattice.set(41, 5, 1);
        let state = HarmonicTemperamentState {
            period_cents: 1200.0,
            generator_cents: 705.0,
            alignment: 1.0,
            partial_lattice,
        };
        let mut oscillators = [PartialOscillator::default(); 8];
        let mut source_mask = [false; 2049];
        update_harmonic_oscillators(
            &mut oscillators,
            &peaks,
            state,
            sample_rate,
            fft_size,
            hop_size,
            &mut source_mask,
            &fundamentals,
        );
        for oscillator in oscillators.iter().filter(|oscillator| oscillator.active) {
            assert!(
                oscillator.target_hz < sample_rate * 0.5,
                "relocation target {} Hz is at/above Nyquist and would alias",
                oscillator.target_hz
            );
        }
    }

    fn projection(samples: &[f32], sample_rate: f32, frequency: f32) -> f32 {
        let (sine, cosine) = samples.iter().enumerate().fold(
            (0.0_f32, 0.0_f32),
            |(sine, cosine), (index, sample)| {
                let phase = TAU * frequency * index as f32 / sample_rate;
                (sine + sample * phase.sin(), cosine + sample * phase.cos())
            },
        );
        (sine * sine + cosine * cosine).sqrt() * 2.0 / samples.len() as f32
    }
}
