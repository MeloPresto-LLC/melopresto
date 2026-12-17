// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Shared test inputs: the partial numbers and tuning states the tests state through
//! `melo-api`.

#![allow(dead_code)]

use melo_api::{DtSnapshotDto, DtTuningDto, TemperamentData};
use melo_audio_spectral::target::DtTuningState;
use melo_audio_spectral::PartialNumbers;
use std::sync::{Arc, OnceLock};

pub fn syntonic_text() -> String {
    std::fs::read_to_string(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../../Sounds/library/temperaments/syntonic.temperament.json"
    ))
    .expect("syntonic temperament file")
}

/// A syntonic tuning state at `generator_cents`, Reference Pitch 440 Hz, Tone Diamond
/// point (100, 0), prime limit 11.
pub fn syntonic_state(generator_cents: f64) -> DtSnapshotDto {
    melo_api::syntonic_realtime_snapshot(
        DtTuningDto {
            period_cents: 1200.0,
            generator_cents,
            reference_tone_hz: 440.0,
            tone_diamond_x: 100.0,
            tone_diamond_y: 0.0,
        },
        1,
        11,
    )
    .expect("syntonic tuning state")
}

/// The partial numbers `melo-api` places for a note of the syntonic temperament.
pub fn partials() -> PartialNumbers {
    *cached_partials()
}

/// The first `count` of [`partials`].
pub fn first_partials(count: usize) -> &'static [usize] {
    cached_partials().first(count)
}

fn cached_partials() -> &'static PartialNumbers {
    static PARTIALS: OnceLock<PartialNumbers> = OnceLock::new();
    PARTIALS.get_or_init(|| {
        let temperament =
            TemperamentData::from_json(&syntonic_text()).expect("syntonic temperament");
        PartialNumbers::from_temperament(&syntonic_state(700.0), &temperament).expect("partials")
    })
}

/// A test temperament: the syntonic temperament file with its partial map replaced, so
/// that the partial at position `p` of [`partials`] lies at lattice position (0, p),
/// except where `overrides` says otherwise. It lets a test sweep the generator and see
/// every tracked partial move by a different number of generators.
pub fn stacked_temperament(overrides: &[(usize, i32, i32)]) -> Arc<TemperamentData> {
    let mut resource: serde_json::Value =
        serde_json::from_str(&syntonic_text()).expect("temperament JSON");
    let length = resource["partials"]["n_period"]
        .as_array()
        .expect("n_period array")
        .len();
    let mut n_period = vec![serde_json::Value::Null; length];
    let mut n_generator = vec![serde_json::Value::Null; length];
    for (position, partial) in partials().as_slice().iter().copied().enumerate() {
        n_period[partial - 1] = 0.into();
        n_generator[partial - 1] = (position as i64).into();
    }
    for &(partial, period, generator) in overrides {
        n_period[partial - 1] = period.into();
        n_generator[partial - 1] = generator.into();
    }
    resource["partials"]["n_period"] = n_period.into();
    resource["partials"]["n_generator"] = n_generator.into();
    Arc::new(TemperamentData::from_json(&resource.to_string()).expect("test temperament"))
}

/// [`stacked_temperament`] without overrides, read once.
pub fn stacked_temperament_cached() -> Arc<TemperamentData> {
    static STACKED: OnceLock<Arc<TemperamentData>> = OnceLock::new();
    Arc::clone(STACKED.get_or_init(|| stacked_temperament(&[])))
}

pub fn dt_state(generator_cents: f64, temperament: &Arc<TemperamentData>) -> DtTuningState {
    DtTuningState {
        state: Arc::new(syntonic_state(generator_cents)),
        temperament: Arc::clone(temperament),
    }
}
