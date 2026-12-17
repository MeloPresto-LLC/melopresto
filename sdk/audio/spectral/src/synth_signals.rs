// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Deterministic offline signals for spectral evidence.

use std::f64::consts::TAU;

/// One synthetic note with an exact source pitch.
#[derive(Debug, Clone, Copy)]
pub struct NoteSpec {
    pub f0_hz: f64,
    pub amplitude: f32,
}

impl NoteSpec {
    pub const fn new(f0_hz: f64, amplitude: f32) -> Self {
        Self { f0_hz, amplitude }
    }
}

/// Sinusoidal frequency modulation applied to every partial.
#[derive(Debug, Clone, Copy)]
pub struct Modulation {
    pub rate_hz: f64,
    pub depth_cents: f64,
}

impl Modulation {
    pub const fn none() -> Self {
        Self {
            rate_hz: 0.0,
            depth_cents: 0.0,
        }
    }

    pub const fn vibrato(rate_hz: f64, depth_cents: f64) -> Self {
        Self {
            rate_hz,
            depth_cents,
        }
    }
}

/// Render additive notes with one sinusoid for each of `partials` (partial numbers,
/// 1 is the fundamental), each at amplitude 1/partial.
pub fn render_additive(
    notes: &[NoteSpec],
    sample_rate_hz: f64,
    duration_seconds: f64,
    partials: &[usize],
    modulation: Modulation,
    initial_phase_radians: f64,
) -> Vec<f32> {
    let partial_count = partials.len();
    let sample_count = (sample_rate_hz * duration_seconds).round() as usize;
    let mut output = vec![0.0_f32; sample_count];
    let mut phases = vec![initial_phase_radians; notes.len() * partial_count];
    for (sample_index, sample) in output.iter_mut().enumerate() {
        let time = sample_index as f64 / sample_rate_hz;
        let bend = if modulation.rate_hz == 0.0 {
            1.0
        } else {
            2.0_f64.powf(modulation.depth_cents * (TAU * modulation.rate_hz * time).sin() / 1200.0)
        };
        let mut mixed = 0.0_f64;
        for (note_index, note) in notes.iter().enumerate() {
            for (partial_position, partial) in partials.iter().copied().enumerate()
            {
                let phase_index = note_index * partial_count + partial_position;
                mixed += f64::from(note.amplitude) * phases[phase_index].sin() / partial as f64;
                phases[phase_index] += TAU * note.f0_hz * partial as f64 * bend / sample_rate_hz;
                phases[phase_index] = phases[phase_index].rem_euclid(TAU);
            }
        }
        *sample = mixed as f32;
    }
    output
}

/// Render a stereo pair with a fixed nonzero right-channel starting phase.
pub fn render_stereo_additive(
    notes: &[NoteSpec],
    sample_rate_hz: f64,
    duration_seconds: f64,
    partials: &[usize],
    modulation: Modulation,
    right_phase_offset_radians: f64,
) -> (Vec<f32>, Vec<f32>) {
    (
        render_additive(
            notes,
            sample_rate_hz,
            duration_seconds,
            partials,
            modulation,
            0.0,
        ),
        render_additive(
            notes,
            sample_rate_hz,
            duration_seconds,
            partials,
            modulation,
            right_phase_offset_radians,
        ),
    )
}

/// Add deterministic white noise to a bounded sample interval.
pub fn add_noise_burst(
    samples: &mut [f32],
    start: usize,
    length: usize,
    amplitude: f32,
    seed: u64,
) {
    let mut state = seed.max(1);
    let end = start.saturating_add(length).min(samples.len());
    for sample in samples.iter_mut().take(end).skip(start) {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        let unit = (state as f64 / u64::MAX as f64) * 2.0 - 1.0;
        *sample += amplitude * unit as f32;
    }
}

/// Add one full-scale-relative click at the requested sample.
pub fn add_click(samples: &mut [f32], sample_index: usize, amplitude: f32) {
    if let Some(sample) = samples.get_mut(sample_index) {
        *sample += amplitude;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::metrics::sinusoid_amplitude;

    #[test]
    fn generator_uses_the_non_contiguous_partial_table() {
        let sample_rate = 48_000.0;
        let samples = render_additive(
            &[NoteSpec::new(100.0, 1.0)],
            sample_rate,
            1.0,
            crate::partials::partials_for_tests().first(14),
            Modulation::none(),
            0.0,
        );
        assert!((sinusoid_amplitude(&samples, sample_rate, 1_400.0) - 1.0 / 14.0).abs() < 0.003);
        assert!(sinusoid_amplitude(&samples, sample_rate, 1_300.0) < 0.003);
    }
}
