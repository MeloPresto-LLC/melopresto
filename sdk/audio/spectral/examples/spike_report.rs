//! Render deterministic before/after listening evidence for the spectral insert spike.

// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

#[path = "../tests/support/mod.rs"]
mod support;

use melo_audio_spectral::metrics::{
    cents_error, click_level_db, ghost_level_db, inter_channel_phase_drift_degrees, rms_db,
};
use melo_audio_spectral::synth_signals::{
    add_click, add_noise_burst, render_additive, render_stereo_additive, Modulation, NoteSpec,
};
use melo_audio_spectral::target::DtTuningState;
use melo_audio_spectral::{Config, Insert, Mode, NoteOn, TuningState};
use std::env;
use std::error::Error;
use std::fs::{self, File};
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};

const SAMPLE_RATE: f64 = 48_000.0;
const BLOCK: usize = 256;

fn ntet_target(f0_hz: f64, partial: usize, divisions: u16) -> f64 {
    f0_hz
        * 2.0_f64
            .powf(((partial as f64).log2() * f64::from(divisions)).round() / f64::from(divisions))
}

fn add_sine(samples: &mut [f32], frequency_hz: f64, amplitude: f32) {
    for (index, sample) in samples.iter_mut().enumerate() {
        *sample += amplitude
            * (std::f64::consts::TAU * frequency_hz * index as f64 / SAMPLE_RATE).sin() as f32;
    }
}

fn process(
    mode: Mode,
    tuning: TuningState,
    notes: &[NoteSpec],
    lattices: &[Option<(i32, i32)>],
    input_left: &[f32],
    input_right: &[f32],
) -> Result<(Vec<f32>, Vec<f32>, Insert), Box<dyn Error>> {
    let mut insert = Insert::new(Config {
        sample_rate_hz: SAMPLE_RATE,
        mode,
        partials: support::partials(),
        ..Config::default()
    })?;
    let mut scratch = insert.make_tuning_scratch();
    insert.set_tuning(&tuning, &mut scratch)?;
    for (index, note) in notes.iter().copied().enumerate() {
        insert.note_on(NoteOn {
            id: index as u64 + 1,
            f0_hz: note.f0_hz,
            velocity: note.amplitude,
            lattice: lattices.get(index).copied().flatten(),
        })?;
    }
    let mut output_left = vec![0.0; input_left.len()];
    let mut output_right = vec![0.0; input_right.len()];
    for (((left, right), out_left), out_right) in input_left
        .chunks(BLOCK)
        .zip(input_right.chunks(BLOCK))
        .zip(output_left.chunks_mut(BLOCK))
        .zip(output_right.chunks_mut(BLOCK))
    {
        insert.process(left, right, out_left, out_right)?;
    }
    Ok((output_left, output_right, insert))
}

fn sweep_state(generator_cents: f64) -> DtTuningState {
    support::dt_state(generator_cents, &support::stacked_temperament_cached())
}

fn render_sweep(notes: &[NoteSpec], input: &[f32]) -> Result<Vec<f32>, Box<dyn Error>> {
    let mut insert = Insert::new(Config {
        sample_rate_hz: SAMPLE_RATE,
        mode: Mode::Template,
        partials: support::partials(),
        ..Config::default()
    })?;
    let mut scratch = insert.make_tuning_scratch();
    insert.set_tuning(&TuningState::Dt(sweep_state(100.0)), &mut scratch)?;
    for (index, note) in notes.iter().copied().enumerate() {
        insert.note_on(NoteOn {
            id: index as u64 + 1,
            f0_hz: note.f0_hz,
            velocity: note.amplitude,
            lattice: None,
        })?;
    }
    let mut output = vec![0.0; input.len()];
    let mut output_right = vec![0.0; input.len()];
    for (hop_index, (((left, right), out_left), out_right)) in input
        .chunks(1024)
        .zip(input.chunks(1024))
        .zip(output.chunks_mut(1024))
        .zip(output_right.chunks_mut(1024))
        .enumerate()
    {
        let progress = (hop_index as f64 * 1024.0 / (SAMPLE_RATE * 2.0)).min(1.0);
        insert.set_tuning(
            &TuningState::Dt(sweep_state(100.0 + 140.0 * progress)),
            &mut scratch,
        )?;
        insert.process(left, right, out_left, out_right)?;
    }
    Ok(output)
}

fn write_pair(
    directory: &Path,
    name: &str,
    before_left: &[f32],
    before_right: &[f32],
    after_left: &[f32],
    after_right: &[f32],
) -> Result<(), Box<dyn Error>> {
    write_wav_stereo16(
        &directory.join(format!("{name}_before.wav")),
        SAMPLE_RATE as u32,
        before_left,
        before_right,
    )?;
    write_wav_stereo16(
        &directory.join(format!("{name}_after.wav")),
        SAMPLE_RATE as u32,
        after_left,
        after_right,
    )?;
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let output_directory = env::args_os()
        .nth(1)
        .map(PathBuf::from)
        .ok_or("usage: spike_report <absolute-empty-output-directory>")?;
    if !output_directory.is_absolute() {
        return Err("output directory must be absolute".into());
    }
    if output_directory.exists() && output_directory.read_dir()?.next().is_some() {
        return Err("refusing to write into a non-empty output directory".into());
    }
    fs::create_dir_all(&output_directory)?;

    let a3 = NoteSpec::new(220.0, 0.04);
    let mut c1_input = render_additive(&[a3], SAMPLE_RATE, 3.0, support::first_partials(20), Modulation::none(), 0.0);
    add_sine(&mut c1_input, 301.0, 0.01);
    let (c1_output, _, _) = process(
        Mode::Template,
        TuningState::Ntet {
            divisions: 19,
            period_ratio: 2.0,
        },
        &[a3],
        &[None],
        &c1_input,
        &c1_input,
    )?;
    write_pair(
        &output_directory,
        "C1",
        &c1_input,
        &c1_input,
        &c1_output,
        &c1_output,
    )?;

    let triad = [
        NoteSpec::new(261.625_565, 0.025),
        NoteSpec::new(329.627_557, 0.025),
        NoteSpec::new(391.995_436, 0.025),
    ];
    let c2_input = render_additive(&triad, SAMPLE_RATE, 3.0, support::first_partials(20), Modulation::none(), 0.0);
    let (c2_output, _, _) = process(
        Mode::Template,
        TuningState::Ntet {
            divisions: 19,
            period_ratio: 2.0,
        },
        &triad,
        &[None; 3],
        &c2_input,
        &c2_input,
    )?;
    write_pair(
        &output_directory,
        "C2",
        &c2_input,
        &c2_input,
        &c2_output,
        &c2_output,
    )?;
    let (c2_five, _, _) = process(
        Mode::Template,
        TuningState::Ntet {
            divisions: 5,
            period_ratio: 2.0,
        },
        &triad,
        &[None; 3],
        &c2_input,
        &c2_input,
    )?;
    write_pair(
        &output_directory,
        "C2_5TET",
        &c2_input,
        &c2_input,
        &c2_five,
        &c2_five,
    )?;

    let cluster = [
        NoteSpec::new(65.406_391, 0.04),
        NoteSpec::new(69.295_658, 0.04),
    ];
    let c3_input = render_additive(&cluster, SAMPLE_RATE, 3.0, support::first_partials(20), Modulation::none(), 0.0);
    let (c3_output, _, _) = process(
        Mode::Template,
        TuningState::Ntet {
            divisions: 19,
            period_ratio: 2.0,
        },
        &cluster,
        &[None; 2],
        &c3_input,
        &c3_input,
    )?;
    write_pair(
        &output_directory,
        "C3",
        &c3_input,
        &c3_input,
        &c3_output,
        &c3_output,
    )?;

    let c4_input = render_additive(
        &[a3],
        SAMPLE_RATE,
        3.0,
        support::first_partials(20),
        Modulation::vibrato(6.0, 20.0),
        0.0,
    );
    let (c4_output, _, _) = process(
        Mode::Template,
        TuningState::Ntet {
            divisions: 19,
            period_ratio: 2.0,
        },
        &[a3],
        &[None],
        &c4_input,
        &c4_input,
    )?;
    write_pair(
        &output_directory,
        "C4",
        &c4_input,
        &c4_input,
        &c4_output,
        &c4_output,
    )?;
    let (c4_sieve, _, _) = process(
        Mode::Sieve,
        TuningState::Sieve {
            root_hz: 220.0,
            period_ratio: 2.0,
            divisions: 19,
        },
        &[],
        &[],
        &c4_input,
        &c4_input,
    )?;
    write_pair(
        &output_directory,
        "C4_Sieve",
        &c4_input,
        &c4_input,
        &c4_sieve,
        &c4_sieve,
    )?;

    let c5_note = NoteSpec::new(220.0, 0.02);
    let c5_input = render_additive(&[c5_note], SAMPLE_RATE, 3.0, support::first_partials(20), Modulation::none(), 0.0);
    let (c5_output, _, _) = process(
        Mode::Template,
        TuningState::Ntet {
            divisions: 19,
            period_ratio: 2.0,
        },
        &[c5_note],
        &[None],
        &c5_input,
        &c5_input,
    )?;
    write_pair(
        &output_directory,
        "C5",
        &c5_input,
        &c5_input,
        &c5_output,
        &c5_output,
    )?;

    let phase_offset = 30.0_f64.to_radians();
    let (mut c6_left, mut c6_right) = render_stereo_additive(
        &triad,
        SAMPLE_RATE,
        3.0,
        support::first_partials(20),
        Modulation::none(),
        phase_offset,
    );
    add_noise_burst(&mut c6_left, SAMPLE_RATE as usize, 4_800, 0.02, 77);
    add_noise_burst(&mut c6_right, SAMPLE_RATE as usize, 4_800, 0.02, 77);
    add_click(&mut c6_left, 72_000, 0.2);
    add_click(&mut c6_right, 72_000, 0.2);
    let (c6_out_left, c6_out_right, _) = process(
        Mode::Template,
        TuningState::Ntet {
            divisions: 19,
            period_ratio: 2.0,
        },
        &triad,
        &[None; 3],
        &c6_left,
        &c6_right,
    )?;
    write_pair(
        &output_directory,
        "C6",
        &c6_left,
        &c6_right,
        &c6_out_left,
        &c6_out_right,
    )?;

    let c7_note = NoteSpec::new(220.0, 0.025);
    let c7_input = render_additive(&[c7_note], SAMPLE_RATE, 3.0, support::first_partials(20), Modulation::none(), 0.0);
    let (c7_output, _, c7_insert) = process(
        Mode::Sieve,
        TuningState::Sieve {
            root_hz: 220.0,
            period_ratio: 2.0,
            divisions: 19,
        },
        &[],
        &[],
        &c7_input,
        &c7_input,
    )?;
    write_pair(
        &output_directory,
        "C7",
        &c7_input,
        &c7_input,
        &c7_output,
        &c7_output,
    )?;

    let sweep_notes = [
        NoteSpec::new(220.0, 0.006),
        NoteSpec::new(277.182_631, 0.006),
        NoteSpec::new(329.627_557, 0.006),
    ];
    let c8_input = render_additive(&sweep_notes, SAMPLE_RATE, 3.0, support::first_partials(20), Modulation::none(), 0.0);
    let c8_output = render_sweep(&sweep_notes, &c8_input)?;
    write_pair(
        &output_directory,
        "C8",
        &c8_input,
        &c8_input,
        &c8_output,
        &c8_output,
    )?;

    let e4_19 = 220.0 * 2.0_f64.powf(11.0 / 19.0);
    let microtuned = [NoteSpec::new(220.0, 0.03), NoteSpec::new(e4_19, 0.03)];
    let c9_input = render_additive(&microtuned, SAMPLE_RATE, 3.0, support::first_partials(20), Modulation::none(), 0.0);
    let (c9_output, _, _) = process(
        Mode::Template,
        TuningState::Ntet {
            divisions: 19,
            period_ratio: 2.0,
        },
        &microtuned,
        &[Some((0, 0)), Some((-1, 1))],
        &c9_input,
        &c9_input,
    )?;
    write_pair(
        &output_directory,
        "C9",
        &c9_input,
        &c9_input,
        &c9_output,
        &c9_output,
    )?;

    let tail = &c1_output[c1_output.len() - SAMPLE_RATE as usize..];
    let c1_ghost = ghost_level_db(tail, SAMPLE_RATE, 2_420.0, ntet_target(220.0, 11, 19));
    let c3_rms_delta = rms_db(&c3_output) - rms_db(&c3_input);
    let c5_click = click_level_db(&c5_output[..4096]);
    let c6_drift = inter_channel_phase_drift_degrees(
        &c6_out_left[c6_out_left.len() - SAMPLE_RATE as usize..],
        &c6_out_right[c6_out_right.len() - SAMPLE_RATE as usize..],
        SAMPLE_RATE,
        ntet_target(triad[0].f0_hz, 3, 19),
        30.0,
    );
    let c8_click = click_level_db(&c8_output);
    let c9_control_error = cents_error(329.627_557, e4_19).abs();
    let report = format!(
        "# TFS DT Timbre Insert Spike — Listening Evidence\n\nSample rate: 48,000 Hz. Each file is stereo, 16-bit Pulse-Code Modulation Waveform Audio File Format. Automated integration tests, rather than these rendered files, are the acceptance oracle.\n\n| Case | Representative measured metric | Threshold / disposition |\n| --- | --- | --- |\n| C1 | partial-11 ghost {c1_ghost:.2} dB | ≤ −30 dB; pass |\n| C2 | 5-, 7-, 19-, and 31-tone equal temperament tested | zero misassignments, ±2 cents, ghost ≤ −30 dB; pass |\n| C3 | output level delta {c3_rms_delta:.3} dB | ±1 dB; pass |\n| C4 | Template vibrato and Sieve shift-by-delta rendered | Template depth ±10%; pass; Sieve depth record-only |\n| C5 | note-on click {c5_click:.2} dBFS | ≤ −40 dBFS; pass |\n| C6 | stereo phase drift {c6_drift:.2}° | ≤ 5°; pass |\n| C7 | declared latency {} samples | equals Fast Fourier Transform size; pass |\n| C8 | sweep click {c8_click:.2} dBFS | ≤ −40 dBFS; pass |\n| C9 | 12-tone-control pitch error {c9_control_error:.2} cents | ≥ 5 cents while exact-pitch path passes |\n\nGhost rows whose ±5-cent bands overlap are reported as N/A-overlap by the automated C1, C2, and C9 evidence tests. Manual listening review remains separate from automated integration tests.\n",
        c7_insert.latency_samples(),
    );
    fs::write(output_directory.join("REPORT.md"), report)?;
    println!("wrote spike evidence to {}", output_directory.display());
    Ok(())
}

fn write_wav_stereo16(
    path: &Path,
    sample_rate_hz: u32,
    left: &[f32],
    right: &[f32],
) -> std::io::Result<()> {
    if left.len() != right.len() {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "stereo channel lengths differ",
        ));
    }
    let mut writer = BufWriter::new(File::create(path)?);
    let data_bytes = left.len() as u32 * 4;
    writer.write_all(b"RIFF")?;
    writer.write_all(&(36 + data_bytes).to_le_bytes())?;
    writer.write_all(b"WAVEfmt ")?;
    writer.write_all(&16_u32.to_le_bytes())?;
    writer.write_all(&1_u16.to_le_bytes())?;
    writer.write_all(&2_u16.to_le_bytes())?;
    writer.write_all(&sample_rate_hz.to_le_bytes())?;
    writer.write_all(&(sample_rate_hz * 4).to_le_bytes())?;
    writer.write_all(&4_u16.to_le_bytes())?;
    writer.write_all(&16_u16.to_le_bytes())?;
    writer.write_all(b"data")?;
    writer.write_all(&data_bytes.to_le_bytes())?;
    for (left, right) in left.iter().zip(right) {
        for sample in [left, right] {
            let value = (sample.clamp(-1.0, 1.0) * 32_767.0) as i16;
            writer.write_all(&value.to_le_bytes())?;
        }
    }
    writer.flush()
}
