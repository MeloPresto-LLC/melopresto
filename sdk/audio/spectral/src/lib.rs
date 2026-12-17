// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Spectral analysis and partial relocation for Dynamic Tonality: an experiment in the
//! Software Development Kit (SDK), outside the Kernel.
//!
//! This crate tracks the partials of incoming audio and moves them to the frequencies a
//! tuning asks for. It reads the Kernel only through `melo-api` (`DEP-006`): `melo-api`
//! says which partials a note has and where Dynamic Tonality places them
//! (`note_partials`). It owns no audio-device, host, transport, file-format or
//! graphical-interface logic.

pub mod analysis;
pub mod metrics;
pub mod model;
pub mod partials;
pub mod processor;
pub mod relocate;
pub mod synth_signals;
pub mod target;
pub mod track;

pub use partials::{PartialNumbers, PartialNumbersError, PARTIAL_CAPACITY};
pub use processor::{SpectralLatticeAssignment, SpectralProcessor, SpectralProcessorError};
pub use relocate::{Config, Insert, InsertError, Mode, NoteOn, TuningState};
