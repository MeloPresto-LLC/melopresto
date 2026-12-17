// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Causal spectral analysis with preallocated transform storage.

use realfft::{num_complex::Complex32, RealFftPlanner, RealToComplex};
use std::f32::consts::{PI, TAU};
use std::fmt;
use std::sync::Arc;

/// One spectral bin from a backward-looking analysis frame.
#[derive(Debug, Clone, Copy, Default)]
pub struct SpectrumBin {
    pub magnitude: f32,
    pub phase: f32,
    pub phase_delta: f32,
}

/// One selected partial peak.
#[derive(Debug, Clone, Copy, Default)]
pub struct Peak {
    pub freq_hz: f32,
    pub magnitude: f32,
    pub bin: usize,
    pub phase: f32,
}

/// Invalid transform configuration.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StftError {
    UnsupportedSize,
    InvalidSampleRate,
}

impl fmt::Display for StftError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::UnsupportedSize => formatter.write_str("FFT size must be 1024, 2048, or 4096"),
            Self::InvalidSampleRate => {
                formatter.write_str("sample rate must be finite and positive")
            }
        }
    }
}

impl std::error::Error for StftError {}

/// Causal, backward-looking Short-Time Fourier Transform.
pub struct Stft {
    size: usize,
    hop: usize,
    sample_rate_hz: f32,
    ring: Vec<f32>,
    write_index: usize,
    filled: usize,
    since_frame: usize,
    window: Vec<f32>,
    input: Vec<f32>,
    spectrum: Vec<Complex32>,
    scratch: Vec<Complex32>,
    bins: Vec<SpectrumBin>,
    previous_phase: Vec<f32>,
    has_previous: bool,
    forward: Arc<dyn RealToComplex<f32>>,
}

impl Stft {
    pub fn new(size: usize, sample_rate_hz: f64) -> Result<Self, StftError> {
        if !matches!(size, 1024 | 2048 | 4096) {
            return Err(StftError::UnsupportedSize);
        }
        if !sample_rate_hz.is_finite() || sample_rate_hz <= 0.0 {
            return Err(StftError::InvalidSampleRate);
        }
        let mut planner = RealFftPlanner::<f32>::new();
        let forward = planner.plan_fft_forward(size);
        let spectrum = forward.make_output_vec();
        let scratch = forward.make_scratch_vec();
        let bin_count = spectrum.len();
        let window = (0..size)
            .map(|index| 0.5 - 0.5 * (TAU * index as f32 / size as f32).cos())
            .collect();
        Ok(Self {
            size,
            hop: size / 4,
            sample_rate_hz: sample_rate_hz as f32,
            ring: vec![0.0; size],
            write_index: 0,
            filled: 0,
            since_frame: 0,
            window,
            input: vec![0.0; size],
            spectrum,
            scratch,
            bins: vec![SpectrumBin::default(); bin_count],
            previous_phase: vec![0.0; bin_count],
            has_previous: false,
            forward,
        })
    }

    pub const fn size(&self) -> usize {
        self.size
    }

    pub const fn hop_size(&self) -> usize {
        self.hop
    }

    pub fn bin_count(&self) -> usize {
        self.bins.len()
    }

    pub fn bins(&self) -> &[SpectrumBin] {
        &self.bins
    }

    /// Push one current input sample and return a frame every hop after the history fills.
    pub fn push_sample(&mut self, sample: f32) -> Option<&[SpectrumBin]> {
        self.ring[self.write_index] = sample;
        self.write_index = (self.write_index + 1) % self.size;
        if self.filled < self.size {
            self.filled += 1;
            if self.filled < self.size {
                return None;
            }
            self.since_frame = self.hop;
        } else {
            self.since_frame += 1;
        }
        if self.since_frame < self.hop {
            return None;
        }
        self.since_frame = 0;
        for index in 0..self.size {
            self.input[index] =
                self.ring[(self.write_index + index) % self.size] * self.window[index];
        }
        self.forward
            .process_with_scratch(&mut self.input, &mut self.spectrum, &mut self.scratch)
            .expect("realfft buffers are constructed by the selected plan");
        for (bin_index, (complex, bin)) in self.spectrum.iter().zip(&mut self.bins).enumerate() {
            let phase = complex.arg();
            let expected = TAU * bin_index as f32 * self.hop as f32 / self.size as f32;
            let phase_delta = if self.has_previous {
                wrap_phase(phase - self.previous_phase[bin_index])
            } else {
                wrap_phase(expected)
            };
            *bin = SpectrumBin {
                magnitude: complex.norm(),
                phase,
                phase_delta,
            };
            self.previous_phase[bin_index] = phase;
        }
        self.has_previous = true;
        Some(&self.bins)
    }

    pub fn sample_rate_hz(&self) -> f32 {
        self.sample_rate_hz
    }
}

/// Peak-selection controls matching the TransFormSynth defaults.
#[derive(Debug, Clone, Copy)]
pub struct PeakPickerConfig {
    pub median_len: usize,
    pub median_factor: f32,
    pub max_peaks: usize,
}

impl Default for PeakPickerConfig {
    fn default() -> Self {
        Self {
            median_len: 20,
            median_factor: 1.5,
            max_peaks: 50,
        }
    }
}

/// Median-floor, local-maximum peak picker with phase-vocoder refinement.
///
/// Ported from TransFormSynth `SpT_analysis.java` (Sethares 2007). See PROVENANCE.md for the 2008 release statement. The LGPL `jahuwaldt` median routine is not ported.
pub struct PeakPicker {
    config: PeakPickerConfig,
    noise_floor: Vec<f32>,
    candidate_magnitudes: Vec<f32>,
    candidate_bins: Vec<usize>,
    residual_mask: Vec<bool>,
}

impl PeakPicker {
    pub fn new(config: PeakPickerConfig, bin_capacity: usize) -> Self {
        assert!(config.median_len > 0);
        assert!(config.max_peaks > 0);
        Self {
            config,
            noise_floor: vec![0.0; bin_capacity],
            candidate_magnitudes: vec![0.0; bin_capacity],
            candidate_bins: vec![0; bin_capacity],
            residual_mask: vec![true; bin_capacity],
        }
    }

    pub fn residual_mask(&self) -> &[bool] {
        &self.residual_mask
    }

    pub fn noise_floor(&self) -> &[f32] {
        &self.noise_floor
    }

    pub fn pick(
        &mut self,
        frame: &[SpectrumBin],
        sample_rate_hz: f64,
        fft_size: usize,
        hop_size: usize,
        output: &mut [Peak],
    ) -> usize {
        assert!(frame.len() <= self.noise_floor.len());
        self.residual_mask[..frame.len()].fill(true);
        let median_len = self.config.median_len;
        for block_start in (0..frame.len()).step_by(median_len) {
            let block_end = (block_start + median_len).min(frame.len());
            let count = block_end - block_start;
            for (slot, bin) in self.candidate_magnitudes[..count]
                .iter_mut()
                .zip(&frame[block_start..block_end])
            {
                *slot = bin.magnitude;
            }
            self.candidate_magnitudes[..count].sort_unstable_by(f32::total_cmp);
            let median = if count % 2 == 0 {
                (self.candidate_magnitudes[count / 2 - 1] + self.candidate_magnitudes[count / 2])
                    * 0.5
            } else {
                self.candidate_magnitudes[count / 2]
            };
            self.noise_floor[block_start..block_end].fill(median);
        }

        let mut candidate_count = 0;
        for index in 1..frame.len().saturating_sub(1) {
            if frame[index].magnitude > frame[index - 1].magnitude
                && frame[index].magnitude > frame[index + 1].magnitude
                && frame[index].magnitude > self.config.median_factor * self.noise_floor[index]
            {
                self.candidate_bins[candidate_count] = index;
                self.candidate_magnitudes[candidate_count] = frame[index].magnitude;
                candidate_count += 1;
            }
        }
        if candidate_count == 0 || output.is_empty() {
            return 0;
        }
        self.candidate_magnitudes[..candidate_count].sort_unstable_by(f32::total_cmp);
        let keep = candidate_count.min(self.config.max_peaks).min(output.len());
        let threshold = self.candidate_magnitudes[candidate_count - keep];
        let mut output_count = 0;
        for candidate_index in 0..candidate_count {
            let bin_index = self.candidate_bins[candidate_index];
            if frame[bin_index].magnitude < threshold || output_count == keep {
                continue;
            }
            let expected = TAU * bin_index as f32 * hop_size as f32 / fft_size as f32;
            let deviation = wrap_phase(frame[bin_index].phase_delta - expected);
            let phase_frequency = bin_index as f32 * sample_rate_hz as f32 / fft_size as f32
                + deviation * sample_rate_hz as f32 / (TAU * hop_size as f32);
            let denominator = frame[bin_index - 1].magnitude - 2.0 * frame[bin_index].magnitude
                + frame[bin_index + 1].magnitude;
            let magnitude_offset = if denominator.abs() > f32::EPSILON {
                (0.5 * (frame[bin_index - 1].magnitude - frame[bin_index + 1].magnitude)
                    / denominator)
                    .clamp(-0.5, 0.5)
            } else {
                0.0
            };
            let magnitude_frequency =
                (bin_index as f32 + magnitude_offset) * sample_rate_hz as f32 / fft_size as f32;
            let frequency = if deviation.abs() <= f32::EPSILON {
                magnitude_frequency
            } else {
                phase_frequency
            };
            output[output_count] = Peak {
                freq_hz: frequency,
                magnitude: frame[bin_index].magnitude,
                bin: bin_index,
                phase: frame[bin_index].phase,
            };
            self.residual_mask[bin_index] = false;
            output_count += 1;
        }
        output_count
    }
}

fn wrap_phase(phase: f32) -> f32 {
    (phase + PI).rem_euclid(TAU) - PI
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn configuration_is_bounded_to_supported_sizes() {
        assert!(Stft::new(2048, 48_000.0).is_ok());
        assert_eq!(
            Stft::new(1000, 48_000.0).err(),
            Some(StftError::UnsupportedSize)
        );
    }

    #[test]
    fn high_floor_factor_rejects_noise_peaks() {
        let mut stft = Stft::new(1024, 48_000.0).unwrap();
        let mut picker = PeakPicker::new(
            PeakPickerConfig {
                median_factor: 100.0,
                ..PeakPickerConfig::default()
            },
            stft.bin_count(),
        );
        let mut state = 7_u64;
        let mut peaks = [Peak::default(); 50];
        for _ in 0..2048 {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            if let Some(frame) = stft.push_sample((state as f64 / u64::MAX as f64) as f32) {
                assert_eq!(picker.pick(frame, 48_000.0, 1024, 256, &mut peaks), 0);
            }
        }
    }
}
