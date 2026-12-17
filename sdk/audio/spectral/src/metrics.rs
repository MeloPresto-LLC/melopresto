// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Independent `f64`-accumulated metrics used by the synthetic evidence cases.

use std::f64::consts::TAU;

const FLOOR: f64 = 1.0e-15;

/// Signed frequency error in cents.
pub fn cents_error(measured_hz: f64, target_hz: f64) -> f64 {
    1200.0 * (measured_hz / target_hz).log2()
}

/// Estimate a sinusoid's peak amplitude by a Hann-windowed complex projection.
pub fn sinusoid_amplitude(samples: &[f32], sample_rate_hz: f64, frequency_hz: f64) -> f64 {
    if samples.is_empty() {
        return 0.0;
    }
    let mut real = 0.0;
    let mut imaginary = 0.0;
    let mut window_sum = 0.0;
    for (index, sample) in samples.iter().copied().enumerate() {
        let phase = TAU * frequency_hz * index as f64 / sample_rate_hz;
        let window = 0.5 - 0.5 * (TAU * index as f64 / samples.len() as f64).cos();
        real += window * f64::from(sample) * phase.cos();
        imaginary -= window * f64::from(sample) * phase.sin();
        window_sum += window;
    }
    2.0 * real.hypot(imaginary) / window_sum.max(FLOOR)
}

/// Old-frequency energy relative to the relocated component, in decibels.
pub fn ghost_level_db(
    samples: &[f32],
    sample_rate_hz: f64,
    old_frequency_hz: f64,
    relocated_frequency_hz: f64,
) -> f64 {
    fn band_energy(samples: &[f32], sample_rate_hz: f64, center_hz: f64) -> f64 {
        (-5..=5)
            .map(|cents| {
                let frequency = center_hz * 2.0_f64.powf(f64::from(cents) / 1200.0);
                sinusoid_amplitude(samples, sample_rate_hz, frequency).powi(2)
            })
            .sum::<f64>()
            .max(FLOOR)
    }
    let old = band_energy(samples, sample_rate_hz, old_frequency_hz);
    let relocated = band_energy(samples, sample_rate_hz, relocated_frequency_hz);
    10.0 * (old / relocated).log10()
}

/// First hop index for which the estimate stays within tolerance for two hops.
pub fn settle_time_hops(
    estimates_hz: &[f64],
    target_hz: f64,
    tolerance_cents: f64,
) -> Option<usize> {
    estimates_hz.windows(2).position(|pair| {
        pair.iter().all(|frequency| {
            frequency.is_finite() && cents_error(*frequency, target_hz).abs() <= tolerance_cents
        })
    })
}

/// Count assignment differences without assuming contiguous partial indices.
pub fn misassignment_count(actual: &[(u64, usize)], expected: &[(u64, usize)]) -> usize {
    actual
        .iter()
        .zip(expected)
        .filter(|(actual, expected)| actual != expected)
        .count()
        + actual.len().abs_diff(expected.len())
}

/// Root-mean-square level relative to full scale, in decibels.
pub fn rms_db(samples: &[f32]) -> f64 {
    if samples.is_empty() {
        return f64::NEG_INFINITY;
    }
    let power = samples
        .iter()
        .map(|sample| f64::from(*sample).powi(2))
        .sum::<f64>()
        / samples.len() as f64;
    20.0 * power.sqrt().max(FLOOR).log10()
}

/// Candidate root-mean-square level relative to its reference, in decibels.
pub fn residual_fidelity_db(reference: &[f32], candidate: &[f32]) -> f64 {
    let count = reference.len().min(candidate.len());
    if count == 0 {
        return 0.0;
    }
    let reference_power = reference[..count]
        .iter()
        .map(|sample| f64::from(*sample).powi(2))
        .sum::<f64>()
        / count as f64;
    let candidate_power = candidate[..count]
        .iter()
        .map(|sample| f64::from(*sample).powi(2))
        .sum::<f64>()
        / count as f64;
    10.0 * (candidate_power.max(FLOOR) / reference_power.max(FLOOR)).log10()
}

/// Change from the expected right-channel phase offset, in degrees.
pub fn inter_channel_phase_drift_degrees(
    left: &[f32],
    right: &[f32],
    sample_rate_hz: f64,
    frequency_hz: f64,
    expected_offset_degrees: f64,
) -> f64 {
    fn projected_phase(samples: &[f32], sample_rate_hz: f64, frequency_hz: f64) -> f64 {
        let mut real = 0.0;
        let mut imaginary = 0.0;
        for (index, sample) in samples.iter().copied().enumerate() {
            let phase = TAU * frequency_hz * index as f64 / sample_rate_hz;
            real += f64::from(sample) * phase.cos();
            imaginary -= f64::from(sample) * phase.sin();
        }
        imaginary.atan2(real)
    }
    let measured = (projected_phase(right, sample_rate_hz, frequency_hz)
        - projected_phase(left, sample_rate_hz, frequency_hz))
    .to_degrees();
    wrap_degrees(measured - expected_offset_degrees).abs()
}

/// Largest one-sample deviation from local linear interpolation, in decibels full scale.
///
/// The interpolation removes the legitimate slope of a pitched waveform so the result isolates
/// impulsive note-on or phase-reset discontinuities rather than treating high harmonics as clicks.
pub fn click_level_db(samples: &[f32]) -> f64 {
    let peak = samples
        .windows(3)
        .map(|window| {
            let interpolated = 0.5 * (f64::from(window[0]) + f64::from(window[2]));
            (f64::from(window[1]) - interpolated).abs()
        })
        .fold(0.0, f64::max);
    20.0 * peak.max(FLOOR).log10()
}

/// Largest hop discontinuity after removing the commanded per-hop movement.
pub fn max_glide_step_cents(measured_hz: &[f64], commanded_hz: &[f64]) -> f64 {
    measured_hz
        .windows(2)
        .zip(commanded_hz.windows(2))
        .map(|(measured, commanded)| {
            let measured_step = cents_error(measured[1], measured[0]);
            let commanded_step = cents_error(commanded[1], commanded[0]);
            (measured_step - commanded_step).abs()
        })
        .fold(0.0, f64::max)
}

/// Timing difference between the largest absolute peaks of two signals, in milliseconds.
pub fn peak_timing_error_ms(reference: &[f32], candidate: &[f32], sample_rate_hz: f64) -> f64 {
    fn peak_index(samples: &[f32]) -> usize {
        samples
            .iter()
            .enumerate()
            .max_by(|(_, left), (_, right)| left.abs().total_cmp(&right.abs()))
            .map(|(index, _)| index)
            .unwrap_or(0)
    }
    peak_index(reference).abs_diff(peak_index(candidate)) as f64 * 1000.0 / sample_rate_hz
}

fn wrap_degrees(degrees: f64) -> f64 {
    (degrees + 180.0).rem_euclid(360.0) - 180.0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn known_levels_and_errors_are_recovered() {
        assert_eq!(cents_error(440.0, 440.0), 0.0);
        assert!((residual_fidelity_db(&[0.5, -0.5], &[0.25, -0.25]) + 6.0206).abs() < 0.001);
        assert_eq!(
            settle_time_hops(&[430.0, 440.0, 440.1], 440.0, 1.0),
            Some(1)
        );
        assert_eq!(misassignment_count(&[(1, 1), (2, 3)], &[(1, 1), (2, 2)]), 1);
        assert!(max_glide_step_cents(&[100.0, 101.0], &[200.0, 202.0]) < 1.0e-9);
    }
}
