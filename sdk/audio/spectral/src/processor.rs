// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! A ready-made spectral processor: the [`Insert`] in template mode, retargeted by a
//! Dynamic Tonality tuning that its caller states through `melo-api`.

use crate::partials::PartialNumbers;
use crate::target::DtTuningState;
use crate::{Config, Insert, Mode, NoteOn, TuningState};
use melo_api::{DtSnapshotDto, TemperamentData};
use std::sync::Arc;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SpectralProcessorError {
    InvalidConfiguration,
    InvalidNote,
    InvalidBlock,
}

pub type SpectralLatticeAssignment = crate::relocate::LatticeAssignment;

pub struct SpectralProcessor {
    insert: Insert,
    tuning_scratch: crate::target::TargetScratch,
    temperament: Arc<TemperamentData>,
    max_block_frames: usize,
}

impl SpectralProcessor {
    /// `temperament_text` is a temperament file's text, read by `melo-api`
    /// (`TemperamentData::from_json`). `state` is a tuning state for that temperament,
    /// including its Tone Diamond point, made with `melo-api` (for the syntonic
    /// temperament, `syntonic_realtime_snapshot`).
    pub fn prepare(
        sample_rate_hz: f64,
        max_block_frames: usize,
        temperament_text: &str,
        state: DtSnapshotDto,
    ) -> Result<Self, SpectralProcessorError> {
        if max_block_frames == 0 || max_block_frames > crate::relocate::MAX_BLOCK_SAMPLES {
            return Err(SpectralProcessorError::InvalidConfiguration);
        }
        let temperament = Arc::new(
            TemperamentData::from_json(temperament_text)
                .map_err(|_| SpectralProcessorError::InvalidConfiguration)?,
        );
        let partials = PartialNumbers::from_temperament(&state, &temperament)
            .map_err(|_| SpectralProcessorError::InvalidConfiguration)?;
        let mut insert = Insert::new(Config {
            sample_rate_hz,
            fft_size: 2048,
            max_block_samples: max_block_frames,
            mode: Mode::Template,
            partials,
            ..Config::default()
        })
        .map_err(|_| SpectralProcessorError::InvalidConfiguration)?;
        let mut tuning_scratch = insert.make_tuning_scratch();
        set_tuning(
            &mut insert,
            &mut tuning_scratch,
            &temperament,
            Arc::new(state),
        )?;
        Ok(Self {
            insert,
            tuning_scratch,
            temperament,
            max_block_frames,
        })
    }

    /// State a new tuning for the prepared temperament. The state is shared, so this
    /// asks for no memory.
    pub fn set_tuning(&mut self, state: Arc<DtSnapshotDto>) -> Result<(), SpectralProcessorError> {
        set_tuning(
            &mut self.insert,
            &mut self.tuning_scratch,
            &self.temperament,
            state,
        )
    }

    pub fn note_on(
        &mut self,
        id: u64,
        frequency_hz: f64,
        velocity: f32,
        n_per: i32,
        n_gen: i32,
    ) -> Result<(), SpectralProcessorError> {
        self.insert
            .note_on(NoteOn {
                id,
                f0_hz: frequency_hz,
                velocity,
                lattice: Some((n_per, n_gen)),
            })
            .map_err(|_| SpectralProcessorError::InvalidNote)
    }

    pub fn retune(
        &mut self,
        id: u64,
        frequency_hz: f64,
        n_per: i32,
        n_gen: i32,
    ) -> Result<(), SpectralProcessorError> {
        self.insert
            .retune(id, frequency_hz, Some((n_per, n_gen)))
            .map_err(|_| SpectralProcessorError::InvalidNote)
    }

    pub fn note_off(&mut self, id: u64) -> Result<(), SpectralProcessorError> {
        self.insert
            .note_off(id)
            .map_err(|_| SpectralProcessorError::InvalidNote)
    }

    pub fn process(
        &mut self,
        input_left: &[f32],
        input_right: &[f32],
        output_left: &mut [f32],
        output_right: &mut [f32],
    ) -> Result<(), SpectralProcessorError> {
        if input_left.len() > self.max_block_frames {
            return Err(SpectralProcessorError::InvalidBlock);
        }
        self.insert
            .process(input_left, input_right, output_left, output_right)
            .map_err(|_| SpectralProcessorError::InvalidBlock)
    }

    pub fn latency_frames(&self) -> u32 {
        self.insert.latency_samples() as u32
    }

    pub fn active_partial_count(&self) -> usize {
        self.insert.active_partial_count()
    }

    pub fn inspect_active_frequencies(&self, output: &mut [(f32, f32)]) -> usize {
        self.insert.active_frequencies(output)
    }

    pub fn inspect_active_lattice_assignments(
        &self,
        output: &mut [SpectralLatticeAssignment],
    ) -> usize {
        self.insert.active_lattice_assignments(output)
    }
}

fn set_tuning(
    insert: &mut Insert,
    scratch: &mut crate::target::TargetScratch,
    temperament: &Arc<TemperamentData>,
    state: Arc<DtSnapshotDto>,
) -> Result<(), SpectralProcessorError> {
    insert
        .set_tuning(
            &TuningState::Dt(DtTuningState {
                state,
                temperament: Arc::clone(temperament),
            }),
            scratch,
        )
        .map_err(|_| SpectralProcessorError::InvalidConfiguration)
}
