// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Exact-source-pitch note templates.

use crate::partials::{PartialNumbers, PARTIAL_CAPACITY};
use std::fmt;

/// A protocol-neutral note model losslessly mappable from the real-time export vocabulary.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct NoteModel {
    pub id: u64,
    pub f0_hz: f64,
    pub velocity: f32,
    pub lattice: Option<(i32, i32)>,
}

impl NoteModel {
    pub fn new(
        id: u64,
        f0_hz: f64,
        velocity: f32,
        lattice: Option<(i32, i32)>,
    ) -> Result<Self, ModelError> {
        if id == 0 {
            return Err(ModelError::InvalidId);
        }
        if !f0_hz.is_finite() || f0_hz <= 0.0 {
            return Err(ModelError::InvalidFrequency);
        }
        if !velocity.is_finite() || !(0.0..=1.0).contains(&velocity) {
            return Err(ModelError::InvalidVelocity);
        }
        Ok(Self {
            id,
            f0_hz,
            velocity,
            lattice,
        })
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct TemplatePartial {
    pub partial_index: usize,
    pub expected_hz: f32,
    pub relative_amplitude: f32,
}

/// Fixed-capacity source template over the partial numbers `melo-api` returned.
#[derive(Debug, Clone)]
pub struct Template {
    note: NoteModel,
    partials: [TemplatePartial; PARTIAL_CAPACITY],
    partial_count: usize,
    assignment_window_cents: f32,
}

impl Template {
    pub fn new(
        note: NoteModel,
        partial_numbers: &PartialNumbers,
        partial_count: usize,
        assignment_window_cents: f32,
    ) -> Result<Self, ModelError> {
        if partial_count == 0 || partial_count > partial_numbers.len() {
            return Err(ModelError::InvalidPartialCount);
        }
        if !assignment_window_cents.is_finite() || assignment_window_cents <= 0.0 {
            return Err(ModelError::InvalidWindow);
        }
        let mut partials = [TemplatePartial::default(); PARTIAL_CAPACITY];
        for (slot, partial_index) in partials
            .iter_mut()
            .zip(partial_numbers.as_slice().iter().copied())
            .take(partial_count)
        {
            *slot = TemplatePartial {
                partial_index,
                expected_hz: (note.f0_hz * partial_index as f64) as f32,
                relative_amplitude: 1.0 / partial_index as f32,
            };
        }
        Ok(Self {
            note,
            partials,
            partial_count,
            assignment_window_cents,
        })
    }

    pub const fn note(&self) -> NoteModel {
        self.note
    }

    pub fn partials(&self) -> &[TemplatePartial] {
        &self.partials[..self.partial_count]
    }

    pub const fn assignment_window_cents(&self) -> f32 {
        self.assignment_window_cents
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ModelError {
    InvalidId,
    InvalidFrequency,
    InvalidVelocity,
    InvalidPartialCount,
    InvalidWindow,
}

impl fmt::Display for ModelError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let message = match self {
            Self::InvalidId => "note id must be nonzero",
            Self::InvalidFrequency => "source frequency must be finite and positive",
            Self::InvalidVelocity => "velocity must be finite and normalized",
            Self::InvalidPartialCount => "partial count must fit the partial numbers melo-api returned",
            Self::InvalidWindow => "assignment window must be finite and positive",
        };
        formatter.write_str(message)
    }
}

impl std::error::Error for ModelError {}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exact_microtuned_source_is_not_recomputed_as_twelve_tet() {
        let note = NoteModel::new(1, 442.5, 1.0, None).unwrap();
        let template =
            Template::new(note, &crate::partials::partials_for_tests(), 3, 35.0).unwrap();
        assert_eq!(template.partials()[0].expected_hz, 442.5);
        assert_eq!(template.partials()[2].expected_hz, 1327.5);
    }
}
