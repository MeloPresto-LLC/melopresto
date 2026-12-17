// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

mod support;

use melo_audio_spectral::{metrics, synth_signals};

#[test]
fn generator_and_metrics_match_known_signals() {
    let sample_rate = 48_000.0;
    let samples = synth_signals::render_additive(
        &[synth_signals::NoteSpec::new(220.0, 1.0)],
        sample_rate,
        1.0,
        support::first_partials(8),
        synth_signals::Modulation::none(),
        0.0,
    );
    let amplitude = metrics::sinusoid_amplitude(&samples, sample_rate, 220.0);
    assert!((amplitude - 1.0).abs() < 0.01, "amplitude={amplitude}");
    assert!(metrics::cents_error(440.0, 440.0).abs() < f64::EPSILON);
    assert!((metrics::residual_fidelity_db(&samples, &samples)).abs() < 1.0e-9);
}
