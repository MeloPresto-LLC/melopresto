// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Generic target maps for equal temperament, Dynamic Tonality, and sieves.

use crate::model::NoteModel;
use crate::partials::PartialNumbers;
use melo_api::{DtSnapshotDto, NotePartialsStorage, TemperamentData};
use std::fmt;
use std::sync::Arc;

pub const MAX_MAPPED_PARTIAL: usize = 64;

/// Rank-2 lattice identities for each one-based partial index.
#[derive(Debug, Clone, Copy)]
pub struct PartialLatticeMap {
    pub n_period: [Option<i32>; MAX_MAPPED_PARTIAL],
    pub n_generator: [Option<i32>; MAX_MAPPED_PARTIAL],
}

impl Default for PartialLatticeMap {
    fn default() -> Self {
        Self {
            n_period: [None; MAX_MAPPED_PARTIAL],
            n_generator: [None; MAX_MAPPED_PARTIAL],
        }
    }
}

impl PartialLatticeMap {
    pub fn set(&mut self, partial_index: usize, n_period: i32, n_generator: i32) {
        if (1..=MAX_MAPPED_PARTIAL).contains(&partial_index) {
            self.n_period[partial_index - 1] = Some(n_period);
            self.n_generator[partial_index - 1] = Some(n_generator);
        }
    }

    pub fn get(&self, partial_index: usize) -> Option<(i32, i32)> {
        let index = partial_index.checked_sub(1)?;
        Some((
            self.n_period.get(index).copied().flatten()?,
            self.n_generator.get(index).copied().flatten()?,
        ))
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct TargetSlot {
    pub partial_index: usize,
    pub target_hz: f32,
    pub lattice: Option<(i32, i32)>,
}

/// Caller-owned fixed-capacity result storage.
pub struct TargetScratch {
    slots: Vec<TargetSlot>,
}

impl TargetScratch {
    pub fn new(capacity: usize) -> Self {
        Self {
            slots: vec![TargetSlot::default(); capacity],
        }
    }

    pub fn capacity(&self) -> usize {
        self.slots.len()
    }

    pub(crate) fn empty(&self) -> &[TargetSlot] {
        &self.slots[..0]
    }
}

pub trait TargetMap {
    fn fill_targets<'a>(
        &mut self,
        note: &NoteModel,
        partial_count: usize,
        sample_rate_hz: f32,
        scratch: &'a mut TargetScratch,
    ) -> &'a [TargetSlot];

    fn partial_lattice(&self, _partial_index: usize) -> Option<(i32, i32)> {
        None
    }

    fn coincident(
        &self,
        left_note: &NoteModel,
        left_partial: usize,
        right_note: &NoteModel,
        right_partial: usize,
        fallback_window_cents: f64,
    ) -> bool {
        if let (Some(left_note_lattice), Some(right_note_lattice), Some(left), Some(right)) = (
            left_note.lattice,
            right_note.lattice,
            self.partial_lattice(left_partial),
            self.partial_lattice(right_partial),
        ) {
            return (left_note_lattice.0 + left.0, left_note_lattice.1 + left.1)
                == (
                    right_note_lattice.0 + right.0,
                    right_note_lattice.1 + right.1,
                );
        }
        let left_hz = left_note.f0_hz * left_partial as f64;
        let right_hz = right_note.f0_hz * right_partial as f64;
        (1200.0 * (left_hz / right_hz).log2()).abs() <= fallback_window_cents
    }
}

#[derive(Debug, Clone, Copy)]
pub struct NtetTargets {
    divisions: u16,
    period_ratio: f64,
    partials: PartialNumbers,
}

impl NtetTargets {
    pub fn new(
        divisions: u16,
        period_ratio: f64,
        partials: PartialNumbers,
    ) -> Result<Self, TargetError> {
        if divisions == 0 || !period_ratio.is_finite() || period_ratio <= 1.0 {
            return Err(TargetError::InvalidTuning);
        }
        Ok(Self {
            divisions,
            period_ratio,
            partials,
        })
    }

    pub fn set(&mut self, divisions: u16, period_ratio: f64) -> Result<(), TargetError> {
        *self = Self::new(divisions, period_ratio, self.partials)?;
        Ok(())
    }
}

impl TargetMap for NtetTargets {
    fn fill_targets<'a>(
        &mut self,
        note: &NoteModel,
        partial_count: usize,
        sample_rate_hz: f32,
        scratch: &'a mut TargetScratch,
    ) -> &'a [TargetSlot] {
        let count = partial_count
            .min(self.partials.len())
            .min(scratch.capacity());
        let period_log = self.period_ratio.ln();
        for (slot, partial_index) in scratch
            .slots
            .iter_mut()
            .zip(self.partials.as_slice().iter().copied())
            .take(count)
        {
            let step =
                ((partial_index as f64).ln() / period_log * f64::from(self.divisions)).round();
            let target = note.f0_hz * self.period_ratio.powf(step / f64::from(self.divisions));
            *slot = TargetSlot {
                partial_index,
                target_hz: if target < f64::from(sample_rate_hz) * 0.5 {
                    target as f32
                } else {
                    0.0
                },
                lattice: None,
            };
        }
        &scratch.slots[..count]
    }
}

/// A Dynamic Tonality tuning for the targets: a tuning state and its temperament, as
/// `melo-api` takes them. `melo-api` places each partial (`note_partials`); this crate
/// keeps no placement arithmetic of its own (`DEP-006`). Both are shared, so handing
/// a new state to an [`crate::Insert`] copies two pointers and asks for no memory.
#[derive(Debug, Clone)]
pub struct DtTuningState {
    pub state: Arc<DtSnapshotDto>,
    pub temperament: Arc<TemperamentData>,
}

pub struct DtTuningTargets {
    state: DtTuningState,
    partials: PartialNumbers,
    partial_lattice: PartialLatticeMap,
    storage: NotePartialsStorage,
}

impl DtTuningTargets {
    /// `partials` are the partial numbers this crate tracks, in `melo-api`'s order;
    /// `fill_targets` keeps the first `partial_count` of them.
    pub fn new(state: DtTuningState, partials: PartialNumbers) -> Result<Self, TargetError> {
        let mut storage = NotePartialsStorage::new();
        let partial_lattice = read_partial_lattice(&state, &mut storage)?;
        Ok(Self {
            state,
            partials,
            partial_lattice,
            storage,
        })
    }

    pub fn set_state(&mut self, state: &DtTuningState) -> Result<(), TargetError> {
        self.partial_lattice = read_partial_lattice(state, &mut self.storage)?;
        self.state = state.clone();
        Ok(())
    }
}

/// Each partial's lattice position relative to its note, as `melo-api` places it.
/// Which partials a note has, and where, does not depend on its fundamental, so the
/// call states 1 Hz.
fn read_partial_lattice(
    state: &DtTuningState,
    storage: &mut NotePartialsStorage,
) -> Result<PartialLatticeMap, TargetError> {
    let placed = melo_api::note_partials(1.0, &state.state, &state.temperament, None, storage)
        .map_err(|_| TargetError::InvalidTuning)?;
    let mut partial_lattice = PartialLatticeMap::default();
    for partial in placed {
        partial_lattice.set(partial.partial as usize, partial.nPer, partial.nGen);
    }
    Ok(partial_lattice)
}

impl TargetMap for DtTuningTargets {
    fn fill_targets<'a>(
        &mut self,
        note: &NoteModel,
        partial_count: usize,
        sample_rate_hz: f32,
        scratch: &'a mut TargetScratch,
    ) -> &'a [TargetSlot] {
        let Ok(placed) = melo_api::note_partials(
            note.f0_hz as f32,
            &self.state.state,
            &self.state.temperament,
            None,
            &mut self.storage,
        ) else {
            return scratch.empty();
        };
        let tracked = self.partials.first(partial_count);
        // melo-api places partials without a sample rate; this crate drops a partial
        // at or above half the sample rate, which it cannot render.
        let nyquist_hz = sample_rate_hz * 0.5;
        let mut count = 0;
        for partial in placed {
            if count == scratch.capacity() {
                break;
            }
            let partial_index = partial.partial as usize;
            if !tracked.contains(&partial_index) || partial.frequency_hz >= nyquist_hz {
                continue;
            }
            let partial_lattice = (partial.nPer, partial.nGen);
            scratch.slots[count] = TargetSlot {
                partial_index,
                target_hz: partial.frequency_hz,
                lattice: Some(
                    note.lattice
                        .map(|note_lattice| {
                            (
                                note_lattice.0 + partial_lattice.0,
                                note_lattice.1 + partial_lattice.1,
                            )
                        })
                        .unwrap_or(partial_lattice),
                ),
            };
            count += 1;
        }
        &scratch.slots[..count]
    }

    fn partial_lattice(&self, partial_index: usize) -> Option<(i32, i32)> {
        self.partial_lattice.get(partial_index)
    }
}

#[derive(Debug, Clone, Copy)]
pub struct HarmonicTemperamentState {
    pub period_cents: f64,
    pub generator_cents: f64,
    pub alignment: f64,
    pub partial_lattice: PartialLatticeMap,
}

pub struct HarmonicTemperamentTargets {
    state: HarmonicTemperamentState,
}

impl HarmonicTemperamentTargets {
    pub fn new(state: HarmonicTemperamentState) -> Result<Self, TargetError> {
        validate_harmonic_temperament_state(state)?;
        Ok(Self { state })
    }

    pub fn set_state(&mut self, state: &HarmonicTemperamentState) -> Result<(), TargetError> {
        validate_harmonic_temperament_state(*state)?;
        self.state = *state;
        Ok(())
    }
}

/// Canonical harmonic-temperament blend for one partial: cents of the pure
/// harmonic series, and cents after blending toward the lattice-mapped
/// temperament by `alignment`. Shared by the offline target map and the
/// real-time Harmonic-mode relocator so the formula cannot drift.
pub(crate) fn harmonic_blend_cents(
    partial_index: usize,
    lattice: Option<(i32, i32)>,
    state: &HarmonicTemperamentState,
) -> (f64, f64) {
    let harmonic_cents = 1200.0 * (partial_index as f64).log2();
    let mapped_cents = lattice
        .map(|(n_period, n_generator)| {
            f64::from(n_period) * state.period_cents
                + f64::from(n_generator) * state.generator_cents
        })
        .unwrap_or(harmonic_cents);
    let target_cents = harmonic_cents + state.alignment * (mapped_cents - harmonic_cents);
    (harmonic_cents, target_cents)
}

/// Cents -> Hz with the shared Nyquist guard: a target at or above half the
/// sample rate maps to 0.0 (silent) rather than an aliased mirror tone.
pub(crate) fn tempered_target_hz(f0_hz: f64, target_cents: f64, sample_rate_hz: f32) -> f32 {
    let target = f0_hz * 2.0_f64.powf(target_cents / 1200.0);
    if target < f64::from(sample_rate_hz) * 0.5 {
        target as f32
    } else {
        0.0
    }
}

impl TargetMap for HarmonicTemperamentTargets {
    fn fill_targets<'a>(
        &mut self,
        note: &NoteModel,
        partial_count: usize,
        sample_rate_hz: f32,
        scratch: &'a mut TargetScratch,
    ) -> &'a [TargetSlot] {
        let count = partial_count
            .min(MAX_MAPPED_PARTIAL)
            .min(scratch.capacity());
        for (index, slot) in scratch.slots.iter_mut().take(count).enumerate() {
            let partial_index = index + 1;
            let lattice = self.state.partial_lattice.get(partial_index);
            let (_, target_cents) = harmonic_blend_cents(partial_index, lattice, &self.state);
            *slot = TargetSlot {
                partial_index,
                target_hz: tempered_target_hz(note.f0_hz, target_cents, sample_rate_hz),
                lattice,
            };
        }
        &scratch.slots[..count]
    }

    fn partial_lattice(&self, partial_index: usize) -> Option<(i32, i32)> {
        self.state.partial_lattice.get(partial_index)
    }
}

/// Note-agnostic logarithmic sieve.
#[derive(Debug, Clone, Copy)]
pub struct SieveTargets {
    root_hz: f64,
    period_ratio: f64,
    divisions: u16,
    partials: PartialNumbers,
}

impl SieveTargets {
    pub fn new(
        root_hz: f64,
        period_ratio: f64,
        divisions: u16,
        partials: PartialNumbers,
    ) -> Result<Self, TargetError> {
        if !root_hz.is_finite()
            || root_hz <= 0.0
            || !period_ratio.is_finite()
            || period_ratio <= 1.0
            || divisions == 0
        {
            return Err(TargetError::InvalidTuning);
        }
        Ok(Self {
            root_hz,
            period_ratio,
            divisions,
            partials,
        })
    }

    pub fn set(
        &mut self,
        root_hz: f64,
        period_ratio: f64,
        divisions: u16,
    ) -> Result<(), TargetError> {
        *self = Self::new(root_hz, period_ratio, divisions, self.partials)?;
        Ok(())
    }

    /// Geometric-mean nearest-neighbour rule ported from TransFormSynth
    /// `SpT_Ntet.java`/`SpT_DynTon.java` (Sethares and Tiedje 2005–07). See PROVENANCE.md for the 2008 release statement.
    pub fn nearest_target_hz(&self, source_hz: f64) -> f64 {
        let step = ((source_hz / self.root_hz).ln() / self.period_ratio.ln()
            * f64::from(self.divisions))
        .round();
        self.root_hz * self.period_ratio.powf(step / f64::from(self.divisions))
    }
}

impl TargetMap for SieveTargets {
    fn fill_targets<'a>(
        &mut self,
        note: &NoteModel,
        partial_count: usize,
        sample_rate_hz: f32,
        scratch: &'a mut TargetScratch,
    ) -> &'a [TargetSlot] {
        let count = partial_count
            .min(self.partials.len())
            .min(scratch.capacity());
        for (slot, partial_index) in scratch
            .slots
            .iter_mut()
            .zip(self.partials.as_slice().iter().copied())
            .take(count)
        {
            let target = self.nearest_target_hz(note.f0_hz * partial_index as f64);
            *slot = TargetSlot {
                partial_index,
                target_hz: if target < f64::from(sample_rate_hz) * 0.5 {
                    target as f32
                } else {
                    0.0
                },
                lattice: None,
            };
        }
        &scratch.slots[..count]
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TargetError {
    InvalidTuning,
}

impl fmt::Display for TargetError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("target tuning contains an invalid value")
    }
}

impl std::error::Error for TargetError {}

fn validate_harmonic_temperament_state(state: HarmonicTemperamentState) -> Result<(), TargetError> {
    if !state.period_cents.is_finite()
        || state.period_cents <= 0.0
        || !state.generator_cents.is_finite()
        || !state.alignment.is_finite()
        || !(0.0..=1.0).contains(&state.alignment)
    {
        return Err(TargetError::InvalidTuning);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sieve_uses_logarithmic_nearest_neighbor() {
        let sieve =
            SieveTargets::new(100.0, 2.0, 12, crate::partials::partials_for_tests()).unwrap();
        let boundary = (100.0_f64 * (100.0 * 2.0_f64.powf(1.0 / 12.0))).sqrt();
        assert!((sieve.nearest_target_hz(boundary * 0.999) - 100.0).abs() < 1.0e-6);
        assert!(sieve.nearest_target_hz(boundary * 1.001) > 100.0);
    }

    #[test]
    fn harmonic_temperament_preserves_fundamental_and_maps_higher_partials() {
        let note = NoteModel::new(1, 261.625_565, 1.0, None).unwrap();
        let mut lattice = PartialLatticeMap::default();
        lattice.set(1, 0, 0);
        lattice.set(2, 1, 0);
        lattice.set(3, 1, 1);
        let mut scratch = TargetScratch::new(3);
        for generator_cents in [686.0, 700.0, 720.0] {
            let mut targets = HarmonicTemperamentTargets::new(HarmonicTemperamentState {
                period_cents: 1200.0,
                generator_cents,
                alignment: 1.0,
                partial_lattice: lattice,
            })
            .unwrap();
            let slots = targets.fill_targets(&note, 3, 48_000.0, &mut scratch);
            assert_eq!(slots.len(), 3);
            assert!((f64::from(slots[0].target_hz) - note.f0_hz).abs() < 1.0e-4);
            assert!((f64::from(slots[1].target_hz) - note.f0_hz * 2.0).abs() < 1.0e-3);
            let expected_third = note.f0_hz * 2.0_f64.powf((1200.0 + generator_cents) / 1200.0);
            assert!((f64::from(slots[2].target_hz) - expected_third).abs() < 1.0e-3);
        }
    }

    #[test]
    fn zero_alignment_is_an_exact_harmonic_identity() {
        let note = NoteModel::new(1, 300.0, 1.0, None).unwrap();
        let mut lattice = PartialLatticeMap::default();
        lattice.set(1, 0, 0);
        lattice.set(2, 1, 0);
        lattice.set(3, 1, 1);
        let mut targets = HarmonicTemperamentTargets::new(HarmonicTemperamentState {
            period_cents: 1200.0,
            generator_cents: 686.0,
            alignment: 0.0,
            partial_lattice: lattice,
        })
        .unwrap();
        let mut scratch = TargetScratch::new(3);
        let slots = targets.fill_targets(&note, 3, 48_000.0, &mut scratch);
        for (index, slot) in slots.iter().enumerate() {
            assert!((f64::from(slot.target_hz) - note.f0_hz * (index + 1) as f64).abs() < 1.0e-3);
        }
    }
}
