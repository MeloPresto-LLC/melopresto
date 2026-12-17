// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

use melo_audio_spectral::analysis::{Peak, PeakPicker, PeakPickerConfig, Stft};

#[test]
fn phase_vocoder_refines_a_single_sinusoid() {
    let sample_rate = 44_100.0;
    let frequency = 437.3;
    let mut stft = Stft::new(4096, sample_rate).unwrap();
    let mut picker = PeakPicker::new(PeakPickerConfig::default(), stft.bin_count());
    let mut peaks = vec![Peak::default(); 50];
    let mut measured = 0.0;
    for index in 0..(4096 * 3) {
        let sample = (std::f64::consts::TAU * frequency * index as f64 / sample_rate).sin() as f32;
        if let Some(frame) = stft.push_sample(sample) {
            let count = picker.pick(frame, sample_rate, 4096, 1024, &mut peaks);
            if count > 0 {
                measured = peaks[..count]
                    .iter()
                    .min_by(|left, right| {
                        (left.freq_hz - frequency as f32)
                            .abs()
                            .total_cmp(&(right.freq_hz - frequency as f32).abs())
                    })
                    .unwrap()
                    .freq_hz as f64;
            }
        }
    }
    let cents = 1200.0 * (measured / frequency).log2();
    assert!(cents.abs() <= 0.5, "measured={measured}, cents={cents}");
}
