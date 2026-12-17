// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! The partial numbers this crate tracks, read from the Kernel through `melo-api`.
//!
//! The Kernel decides which partials a note has. This crate does not keep its own
//! list: a caller asks `melo-api` (`note_partials`) which partials a note has under a
//! stated tuning state and temperament, and hands the reply's partial numbers to the
//! crate as a [`PartialNumbers`] (`DEP-006`, `KERN-006`).

use melo_api::{DtSnapshotDto, NotePartialDto, NotePartialsStorage, TemperamentData};
use std::fmt;

/// How many partial numbers this crate can hold. This is the crate's own storage
/// size, chosen so that fixed-size arrays need no allocation; [`PartialNumbers`]
/// refuses a `melo-api` reply longer than it.
pub const PARTIAL_CAPACITY: usize = 64;

/// The partial numbers (1 is the fundamental), in the order `melo-api` returned them.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PartialNumbers {
    numbers: [usize; PARTIAL_CAPACITY],
    count: usize,
}

impl Default for PartialNumbers {
    /// No partials. An [`crate::Insert`] refuses a configuration without partials.
    fn default() -> Self {
        Self {
            numbers: [0; PARTIAL_CAPACITY],
            count: 0,
        }
    }
}

impl PartialNumbers {
    /// The partial numbers of a `melo-api` `note_partials` reply.
    pub fn from_note_partials(placed: &[NotePartialDto]) -> Result<Self, PartialNumbersError> {
        if placed.is_empty() {
            return Err(PartialNumbersError::Empty);
        }
        if placed.len() > PARTIAL_CAPACITY {
            return Err(PartialNumbersError::OverCapacity);
        }
        let mut numbers = [0; PARTIAL_CAPACITY];
        for (slot, partial) in numbers.iter_mut().zip(placed) {
            *slot = partial.partial as usize;
        }
        let ordered = numbers[..placed.len()]
            .windows(2)
            .all(|pair| pair[0] < pair[1]);
        if numbers[0] == 0 || !ordered {
            return Err(PartialNumbersError::NotAscending);
        }
        Ok(Self {
            numbers,
            count: placed.len(),
        })
    }

    /// Ask `melo-api` which partials a note has under `state` and `temperament`, and
    /// keep their numbers. Which partials a note has does not depend on its
    /// fundamental, so the call states 1 Hz.
    pub fn from_temperament(
        state: &DtSnapshotDto,
        temperament: &TemperamentData,
    ) -> Result<Self, PartialNumbersError> {
        let mut storage = NotePartialsStorage::new();
        let placed = melo_api::note_partials(1.0, state, temperament, None, &mut storage)
            .map_err(|_| PartialNumbersError::Refused)?;
        Self::from_note_partials(placed)
    }

    pub fn as_slice(&self) -> &[usize] {
        &self.numbers[..self.count]
    }

    pub fn len(&self) -> usize {
        self.count
    }

    pub fn is_empty(&self) -> bool {
        self.count == 0
    }

    /// The first `count` partial numbers (all of them when `count` is larger).
    pub fn first(&self, count: usize) -> &[usize] {
        &self.numbers[..count.min(self.count)]
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PartialNumbersError {
    /// `melo-api` refused the stated tuning state or temperament.
    Refused,
    Empty,
    OverCapacity,
    NotAscending,
}

impl fmt::Display for PartialNumbersError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Self::Refused => "melo-api refused the stated tuning state or temperament",
            Self::Empty => "melo-api returned no partials",
            Self::OverCapacity => "melo-api returned more partials than this crate can hold",
            Self::NotAscending => "partial numbers must be positive and ascending",
        })
    }
}

impl std::error::Error for PartialNumbersError {}

/// The syntonic temperament and a syntonic tuning state, read from the sound library,
/// for this crate's own unit tests.
#[cfg(test)]
pub(crate) fn syntonic_for_tests(generator_cents: f64) -> (DtSnapshotDto, TemperamentData) {
    let text = std::fs::read_to_string(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../../Sounds/library/temperaments/syntonic.temperament.json"
    ))
    .expect("syntonic temperament file");
    let temperament = TemperamentData::from_json(&text).expect("syntonic temperament");
    let state = melo_api::syntonic_realtime_snapshot(
        melo_api::DtTuningDto {
            period_cents: 1200.0,
            generator_cents,
            reference_tone_hz: 440.0,
            tone_diamond_x: 100.0,
            tone_diamond_y: 0.0,
        },
        1,
        11,
    )
    .expect("syntonic tuning state");
    (state, temperament)
}

#[cfg(test)]
pub(crate) fn partials_for_tests() -> PartialNumbers {
    let (state, temperament) = syntonic_for_tests(700.0);
    PartialNumbers::from_temperament(&state, &temperament).expect("partial numbers")
}
