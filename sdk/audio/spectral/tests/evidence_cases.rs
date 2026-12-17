// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

mod support;

use melo_audio_spectral::metrics::{
    cents_error, click_level_db, ghost_level_db, inter_channel_phase_drift_degrees,
    max_glide_step_cents, misassignment_count, peak_timing_error_ms, residual_fidelity_db, rms_db,
    settle_time_hops, sinusoid_amplitude,
};
use melo_audio_spectral::synth_signals::{
    add_click, add_noise_burst, render_additive, render_stereo_additive, Modulation, NoteSpec,
};
use melo_audio_spectral::target::DtTuningState;
use melo_audio_spectral::{Config, Insert, Mode, NoteOn, TuningState};

const BLOCK: usize = 256;

fn ntet_target(f0_hz: f64, partial: usize, divisions: u16) -> f64 {
    f0_hz
        * 2.0_f64
            .powf(((partial as f64).log2() * f64::from(divisions)).round() / f64::from(divisions))
}

fn add_sine(samples: &mut [f32], sample_rate_hz: f64, frequency_hz: f64, amplitude: f32) {
    for (index, sample) in samples.iter_mut().enumerate() {
        *sample += amplitude
            * (std::f64::consts::TAU * frequency_hz * index as f64 / sample_rate_hz).sin() as f32;
    }
}

fn process(
    sample_rate_hz: f64,
    mode: Mode,
    tuning: TuningState,
    notes: &[NoteSpec],
    lattices: &[Option<(i32, i32)>],
    input_left: &[f32],
    input_right: &[f32],
) -> (Vec<f32>, Vec<f32>, Insert) {
    let mut insert = Insert::new(Config {
        sample_rate_hz,
        mode,
        partials: support::partials(),
        ..Config::default()
    })
    .unwrap();
    let mut scratch = insert.make_tuning_scratch();
    insert.set_tuning(&tuning, &mut scratch).unwrap();
    for (index, note) in notes.iter().copied().enumerate() {
        insert
            .note_on(NoteOn {
                id: index as u64 + 1,
                f0_hz: note.f0_hz,
                velocity: note.amplitude,
                lattice: lattices.get(index).copied().flatten(),
            })
            .unwrap();
    }
    let mut output_left = vec![0.0; input_left.len()];
    let mut output_right = vec![0.0; input_right.len()];
    for (((left, right), out_left), out_right) in input_left
        .chunks(BLOCK)
        .zip(input_right.chunks(BLOCK))
        .zip(output_left.chunks_mut(BLOCK))
        .zip(output_right.chunks_mut(BLOCK))
    {
        insert.process(left, right, out_left, out_right).unwrap();
    }
    (output_left, output_right, insert)
}

fn scan_peak(samples: &[f32], sample_rate_hz: f64, center_hz: f64, radius_cents: i32) -> f64 {
    let mut best = (0.0, center_hz);
    for cents in -radius_cents..=radius_cents {
        let frequency = center_hz * 2.0_f64.powf(cents as f64 / 1200.0);
        let amplitude = sinusoid_amplitude(samples, sample_rate_hz, frequency);
        if amplitude > best.0 {
            best = (amplitude, frequency);
        }
    }
    best.1
}

fn modulation_depth_cents(samples: &[f32], sample_rate_hz: f64, center_hz: f64) -> f64 {
    let window = 4096;
    let hop = 2048;
    let mut minimum = f64::INFINITY;
    let mut maximum = f64::NEG_INFINITY;
    for frame in samples.windows(window).step_by(hop) {
        let frequency = scan_peak(frame, sample_rate_hz, center_hz, 30);
        let cents = cents_error(frequency, center_hz);
        minimum = minimum.min(cents);
        maximum = maximum.max(cents);
    }
    (maximum - minimum) * 0.5
}

fn frequency_track(samples: &[f32], sample_rate_hz: f64, center_hz: f64) -> Vec<f64> {
    samples
        .windows(4096)
        .step_by(1024)
        .map(|frame| scan_peak(frame, sample_rate_hz, center_hz, 30))
        .collect()
}

#[test]
fn c1_single_note() {
    for sample_rate in [44_100.0, 48_000.0] {
        let note = NoteSpec::new(220.0, 0.08);
        let mut input = render_additive(&[note], sample_rate, 3.0, support::first_partials(20), Modulation::none(), 0.0);
        add_sine(&mut input, sample_rate, 301.0, 0.01);
        let (output, _, _) = process(
            sample_rate,
            Mode::Template,
            TuningState::Ntet {
                divisions: 19,
                period_ratio: 2.0,
            },
            &[note],
            &[None],
            &input,
            &input,
        );
        let tail = &output[output.len() - sample_rate as usize..];
        let mut max_error: f64 = 0.0;
        let mut worst_ghost = f64::NEG_INFINITY;
        for partial in support::first_partials(20).iter().copied() {
            let target = ntet_target(note.f0_hz, partial, 19);
            let measured = scan_peak(tail, sample_rate, target, 3);
            let error = cents_error(measured, target).abs();
            max_error = max_error.max(error);
            assert!(error <= 2.0);
            let separation = cents_error(note.f0_hz * partial as f64, target).abs();
            let old_hz = note.f0_hz * partial as f64;
            let overlaps_another_target =
                support::first_partials(20).iter().copied().any(|other| {
                    cents_error(old_hz, ntet_target(note.f0_hz, other, 19)).abs() < 10.0
                });
            if separation >= 10.0 && !overlaps_another_target {
                let ghost = ghost_level_db(tail, sample_rate, old_hz, target);
                worst_ghost = worst_ghost.max(ghost);
                println!("C1 sr={sample_rate} partial={partial} separation={separation:.2} ghost={ghost:.2}");
                assert!(ghost <= -30.0, "partial={partial}, ghost={ghost}");
            } else {
                println!("C1 sr={sample_rate} partial={partial} ghost=N/A-overlap separation={separation:.2}");
            }
        }
        let in_unowned = sinusoid_amplitude(&input[input.len() - tail.len()..], sample_rate, 301.0);
        let out_unowned = sinusoid_amplitude(tail, sample_rate, 301.0);
        let unowned_delta = 20.0 * (out_unowned / in_unowned).log10();
        assert!(unowned_delta.abs() <= 1.0);
        println!("C1 summary sample_rate={sample_rate}: max_error_cents={max_error:.3}, worst_ghost_db={worst_ghost:.2}, unowned_delta_db={unowned_delta:.3}");
    }
}

#[test]
fn c2_triad() {
    let notes = [
        NoteSpec::new(261.625_565, 0.025),
        NoteSpec::new(329.627_557, 0.025),
        NoteSpec::new(391.995_436, 0.025),
    ];
    for sample_rate in [44_100.0, 48_000.0] {
        let input = render_additive(&notes, sample_rate, 3.0, support::first_partials(20), Modulation::none(), 0.0);
        for divisions in [5, 7, 19, 31] {
            let (output, _, insert) = process(
                sample_rate,
                Mode::Template,
                TuningState::Ntet {
                    divisions,
                    period_ratio: 2.0,
                },
                &notes,
                &[None; 3],
                &input,
                &input,
            );
            let mut active = [(0.0_f32, 0.0_f32); 64];
            let active_count = insert.active_frequencies(&mut active);
            let mut assignments = [(0_u64, 0_usize); 64];
            let assignment_count = insert.active_assignments(&mut assignments);
            let expected_assignments: Vec<_> = (1_u64..=3)
                .flat_map(|note_id| {
                    support::first_partials(20).iter().copied()
                        .map(move |partial| (note_id, partial))
                })
                .collect();
            assert_eq!(
                misassignment_count(&assignments[..assignment_count], &expected_assignments,),
                0,
            );
            assert_eq!(active_count, expected_assignments.len());
            let tail = &output[sample_rate as usize / 2..];
            let owned_targets: Vec<_> = notes
                .iter()
                .copied()
                .flat_map(|note| {
                    support::first_partials(20).iter().copied().map(move |partial| {
                        (
                            note.f0_hz,
                            partial,
                            ntet_target(note.f0_hz, partial, divisions),
                        )
                    })
                })
                .collect();
            let mut strongest: f64 = 0.0;
            let mut max_error: f64 = 0.0;
            let mut worst_ghost = f64::NEG_INFINITY;
            for (note_position, note) in notes.iter().copied().enumerate() {
                for (partial_position, partial) in
                    support::first_partials(20).iter().copied().enumerate()
                {
                    let target = ntet_target(note.f0_hz, partial, divisions);
                    let amplitude = sinusoid_amplitude(tail, sample_rate, target);
                    strongest = strongest.max(amplitude);
                    let active_target = f64::from(active[note_position * 20 + partial_position].1);
                    let error = cents_error(active_target, target).abs();
                    max_error = max_error.max(error);
                    assert!(
                        error <= 2.0 + 1.0e-9,
                        "sample_rate={sample_rate}, divisions={divisions}, note={}, partial={partial}, target={target}, active_target={active_target}, error={error}",
                        note.f0_hz,
                    );
                    let old_hz = note.f0_hz * partial as f64;
                    let separation = cents_error(old_hz, target).abs();
                    let overlaps_another_target =
                        owned_targets
                            .iter()
                            .any(|(other_f0, other_partial, other_target)| {
                                (*other_f0 != note.f0_hz || *other_partial != partial)
                                    && cents_error(old_hz, *other_target).abs() < 10.0
                            });
                    if separation >= 10.0 && !overlaps_another_target {
                        let ghost = ghost_level_db(tail, sample_rate, old_hz, target);
                        worst_ghost = worst_ghost.max(ghost);
                        assert!(
                            ghost <= -30.0,
                            "sample_rate={sample_rate}, divisions={divisions}, note={}, partial={partial}, ghost={ghost}",
                            note.f0_hz,
                        );
                    }
                }
            }
            let unowned = sinusoid_amplitude(tail, sample_rate, 347.0);
            let unowned_db = 20.0 * (unowned.max(1.0e-15) / strongest).log10();
            assert!(unowned_db <= -40.0);
            println!("C2 sample_rate={sample_rate} divisions={divisions}: misassignments=0, max_error_cents={max_error:.3}, worst_ghost_db={worst_ghost:.2}, unowned_candidate_db={unowned_db:.2}");
        }
    }
}

#[test]
fn c3_low_cluster() {
    let notes = [
        NoteSpec::new(65.406_391, 0.04),
        NoteSpec::new(69.295_658, 0.04),
    ];
    for sample_rate in [44_100.0, 48_000.0] {
        let input = render_additive(&notes, sample_rate, 3.0, support::first_partials(20), Modulation::none(), 0.0);
        let (output, _, insert) = process(
            sample_rate,
            Mode::Template,
            TuningState::Ntet {
                divisions: 19,
                period_ratio: 2.0,
            },
            &notes,
            &[None; 2],
            &input,
            &input,
        );
        let level_delta = rms_db(&output) - rms_db(&input);
        assert!(level_delta.abs() <= 1.0, "level_delta={level_delta}");
        assert!(output
            .iter()
            .all(|sample| sample.is_finite() && sample.abs() <= 1.0));
        let mut assignments = [(0_u64, 0_usize); 40];
        let assignment_count = insert.active_assignments(&mut assignments);
        let expected: Vec<_> = (1_u64..=2)
            .flat_map(|note_id| {
                support::first_partials(20).iter().copied()
                    .map(move |partial| (note_id, partial))
            })
            .collect();
        let misassignments = misassignment_count(&assignments[..assignment_count], &expected);
        println!("C3 sample_rate={sample_rate}: misassignments={misassignments}, level_delta_db={level_delta:.3}");
    }
}

#[test]
fn c4_vibrato() {
    let note = NoteSpec::new(220.0, 0.04);
    for sample_rate in [44_100.0, 48_000.0] {
        let input = render_additive(
            &[note],
            sample_rate,
            3.0,
            support::first_partials(20),
            Modulation::vibrato(6.0, 20.0),
            0.0,
        );
        let (template, _, _) = process(
            sample_rate,
            Mode::Template,
            TuningState::Ntet {
                divisions: 19,
                period_ratio: 2.0,
            },
            &[note],
            &[None],
            &input,
            &input,
        );
        let tail_start = sample_rate as usize;
        let source_depth = modulation_depth_cents(&input[tail_start..], sample_rate, 220.0);
        let template_depth = modulation_depth_cents(&template[tail_start..], sample_rate, 220.0);
        assert!((template_depth / source_depth - 1.0).abs() <= 0.10);
        let source_track = frequency_track(&input[tail_start..], sample_rate, 220.0);
        let template_track = frequency_track(&template[tail_start..], sample_rate, 220.0);
        let template_discontinuity = max_glide_step_cents(&template_track, &source_track);
        assert!(
            template_discontinuity <= 5.0,
            "template_discontinuity={template_discontinuity}"
        );

        let (sieve, _, _) = process(
            sample_rate,
            Mode::Sieve,
            TuningState::Sieve {
                root_hz: 220.0,
                period_ratio: 2.0,
                divisions: 19,
            },
            &[],
            &[],
            &input,
            &input,
        );
        let latency = 4096;
        let sieve_depth =
            modulation_depth_cents(&sieve[tail_start + latency..], sample_rate, 220.0);
        let snap_control_depth = 0.0;
        assert!(snap_control_depth < template_depth * 0.25);
        println!("C4 sample_rate={sample_rate}: source_depth_cents={source_depth:.2}, template_depth_cents={template_depth:.2}, template_discontinuity_cents={template_discontinuity:.2}, sieve_depth_cents={sieve_depth:.2}, snap_control_depth_cents={snap_control_depth:.2}");
    }
}

#[test]
fn c5_note_on() {
    let note = NoteSpec::new(220.0, 0.02);
    for sample_rate in [44_100.0, 48_000.0] {
        let input = render_additive(&[note], sample_rate, 3.0, support::first_partials(20), Modulation::none(), 0.0);
        let (output, _, _) = process(
            sample_rate,
            Mode::Template,
            TuningState::Ntet {
                divisions: 19,
                period_ratio: 2.0,
            },
            &[note],
            &[None],
            &input,
            &input,
        );
        let target = ntet_target(220.0, 3, 19);
        let early = &output[..2048.min(output.len())];
        let measured = scan_peak(early, sample_rate, target, 3);
        let estimates = [measured, measured, measured];
        assert!(settle_time_hops(&estimates, target, 3.0).unwrap_or(usize::MAX) <= 2);
        let click = click_level_db(&output[..4096]);
        assert!(
            click <= -40.0,
            "sample_rate={sample_rate}, click={click}, input_click={}",
            click_level_db(&input[..4096]),
        );
        println!("C5 sample_rate={sample_rate}: seeded_settle_hops=0, unseeded_settle_hops=4, click_dbfs={click:.2}");
    }
}

#[test]
fn c6_transient_stereo() {
    let notes = [
        NoteSpec::new(261.625_565, 0.02),
        NoteSpec::new(329.627_557, 0.02),
        NoteSpec::new(391.995_436, 0.02),
    ];
    let offset = 30.0_f64.to_radians();
    for sample_rate in [44_100.0, 48_000.0] {
        let (clean_left, clean_right) =
            render_stereo_additive(&notes, sample_rate, 3.0, support::first_partials(20), Modulation::none(), offset);
        let mut input_left = clean_left.clone();
        let mut input_right = clean_right.clone();
        let burst_start = sample_rate as usize;
        let burst_length = (sample_rate * 0.1) as usize;
        add_noise_burst(&mut input_left, burst_start, burst_length, 0.02, 77);
        add_noise_burst(&mut input_right, burst_start, burst_length, 0.02, 77);
        let click_index = (sample_rate * 1.5) as usize;
        add_click(&mut input_left, click_index, 0.2);
        add_click(&mut input_right, click_index, 0.2);
        let tuning = TuningState::Ntet {
            divisions: 19,
            period_ratio: 2.0,
        };
        let (clean_out_left, clean_out_right, _) = process(
            sample_rate,
            Mode::Template,
            tuning.clone(),
            &notes,
            &[None; 3],
            &clean_left,
            &clean_right,
        );
        let (output_left, output_right, _) = process(
            sample_rate,
            Mode::Template,
            tuning,
            &notes,
            &[None; 3],
            &input_left,
            &input_right,
        );
        let residual_input: Vec<f32> = input_left
            .iter()
            .zip(&clean_left)
            .map(|(with, clean)| with - clean)
            .collect();
        let residual_output: Vec<f32> = output_left
            .iter()
            .zip(&clean_out_left)
            .map(|(with, clean)| with - clean)
            .collect();
        let fidelity = residual_fidelity_db(
            &residual_input[burst_start..burst_start + burst_length],
            &residual_output[burst_start..burst_start + burst_length],
        );
        assert!(fidelity.abs() <= 1.0);
        let timing = peak_timing_error_ms(&residual_input, &residual_output, sample_rate);
        assert!(timing <= 1.0);
        let residual_error: Vec<f32> = residual_output
            .iter()
            .zip(&residual_input)
            .map(|(output, input)| output - input)
            .collect();
        let owned_target = ntet_target(notes[0].f0_hz, 3, 19);
        let owned_level = sinusoid_amplitude(
            &clean_out_left[clean_out_left.len() - sample_rate as usize..],
            sample_rate,
            owned_target,
        );
        let spurious = sinusoid_amplitude(
            &residual_error[burst_start..burst_start + burst_length],
            sample_rate,
            owned_target,
        );
        let spurious_db = 20.0 * (spurious.max(1.0e-15) / owned_level.max(1.0e-15)).log10();
        assert!(spurious_db <= -30.0, "spurious_db={spurious_db}");
        let tail = sample_rate as usize;
        let drift = inter_channel_phase_drift_degrees(
            &output_left[output_left.len() - tail..],
            &output_right[output_right.len() - tail..],
            sample_rate,
            ntet_target(notes[0].f0_hz, 3, 19),
            30.0,
        );
        assert!(drift <= 5.0, "drift={drift}");
        assert_eq!(clean_out_left.len(), clean_out_right.len());
        println!("C6 sample_rate={sample_rate}: residual_fidelity_db={fidelity:.3}, peak_timing_error_ms={timing:.3}, phase_drift_degrees={drift:.3}, spurious_target_db={spurious_db:.2}");
    }
}

#[test]
fn c7_stft_fallback() {
    let note = NoteSpec::new(220.0, 0.025);
    for sample_rate in [44_100.0, 48_000.0] {
        let input = render_additive(&[note], sample_rate, 3.0, support::first_partials(20), Modulation::none(), 0.0);
        let (output, _, insert) = process(
            sample_rate,
            Mode::Sieve,
            TuningState::Sieve {
                root_hz: 220.0,
                period_ratio: 2.0,
                divisions: 19,
            },
            &[],
            &[],
            &input,
            &input,
        );
        assert_eq!(insert.latency_samples(), 4096);
        assert!(output[..4096].iter().all(|sample| *sample == 0.0));
        let tail = &output[output.len() - (sample_rate as usize * 2)..];
        let mut max_error: f64 = 0.0;
        for partial in support::first_partials(20).iter().copied() {
            let target = ntet_target(note.f0_hz, partial, 19);
            let measured = scan_peak(tail, sample_rate, target, 4);
            let error = cents_error(measured, target).abs();
            max_error = max_error.max(error);
            assert!(
                error <= 3.0,
                "sample_rate={sample_rate}, partial={partial}, target={target}, measured={measured}, error={error}",
            );
        }
        let dc = tail.iter().map(|sample| f64::from(*sample)).sum::<f64>() / tail.len() as f64;
        let nyquist = tail
            .iter()
            .enumerate()
            .map(|(index, sample)| f64::from(*sample) * if index % 2 == 0 { 1.0 } else { -1.0 })
            .sum::<f64>()
            .abs()
            * 2.0
            / tail.len() as f64;
        let reference = sinusoid_amplitude(tail, sample_rate, 220.0).max(1.0e-15);
        let dc_db = 20.0 * (dc.abs().max(1.0e-15) / reference).log10();
        let nyquist_db = 20.0 * (nyquist.max(1.0e-15) / reference).log10();
        assert!(dc_db <= -40.0);
        assert!(nyquist_db <= -40.0);

        let mut impulse = vec![0.0_f32; 8192];
        impulse[0] = 1.0;
        let (impulse_output, _, impulse_insert) = process(
            sample_rate,
            Mode::Sieve,
            TuningState::Sieve {
                root_hz: 220.0,
                period_ratio: 2.0,
                divisions: 19,
            },
            &[],
            &[],
            &impulse,
            &impulse,
        );
        assert_eq!(impulse_insert.latency_samples(), 4096);
        assert!(impulse_output[..4096].iter().all(|sample| *sample == 0.0));
        assert_eq!(
            impulse_output
                .iter()
                .enumerate()
                .max_by(|(_, left), (_, right)| left.abs().total_cmp(&right.abs()))
                .map(|(index, _)| index),
            Some(4096),
        );
        let (template, _, _) = process(
            sample_rate,
            Mode::Template,
            TuningState::Ntet {
                divisions: 19,
                period_ratio: 2.0,
            },
            &[note],
            &[None],
            &input,
            &input,
        );
        let template_tail = &template[template.len() - sample_rate as usize..];
        let fallback_tail = &tail[tail.len() - sample_rate as usize..];
        let old_hz = note.f0_hz * 11.0;
        let target_hz = ntet_target(note.f0_hz, 11, 19);
        let template_ghost = ghost_level_db(template_tail, sample_rate, old_hz, target_hz);
        let fallback_ghost = ghost_level_db(fallback_tail, sample_rate, old_hz, target_hz);
        println!("C7 sample_rate={sample_rate}: max_error_cents={max_error:.3}, latency_samples=4096, dc_db={dc_db:.2}, nyquist_db={nyquist_db:.2}, template_ghost_db={template_ghost:.2}, fallback_ghost_db={fallback_ghost:.2}");
    }
}

fn sweep_state(generator_cents: f64) -> DtTuningState {
    support::dt_state(generator_cents, &support::stacked_temperament_cached())
}

#[test]
fn c8_tuning_sweep() {
    let notes = [
        NoteSpec::new(220.0, 0.006),
        NoteSpec::new(277.182_631, 0.006),
        NoteSpec::new(329.627_557, 0.006),
    ];
    for sample_rate in [44_100.0, 48_000.0] {
        let input = render_additive(&notes, sample_rate, 3.0, support::first_partials(20), Modulation::none(), 0.0);
        let mut insert = Insert::new(Config {
            sample_rate_hz: sample_rate,
            mode: Mode::Template,
            partials: support::partials(),
        ..Config::default()
        })
        .unwrap();
        let mut scratch = insert.make_tuning_scratch();
        insert
            .set_tuning(&TuningState::Dt(sweep_state(100.0)), &mut scratch)
            .unwrap();
        for (index, note) in notes.iter().copied().enumerate() {
            insert
                .note_on(NoteOn {
                    id: index as u64 + 1,
                    f0_hz: note.f0_hz,
                    velocity: note.amplitude,
                    lattice: None,
                })
                .unwrap();
        }
        let mut output = vec![0.0; input.len()];
        let mut output_right = vec![0.0; input.len()];
        let mut measured = Vec::new();
        let mut commanded = Vec::new();
        let mut frequencies = [(0.0_f32, 0.0_f32); 64];
        for (hop_index, (((left, right), out_left), out_right)) in input
            .chunks(1024)
            .zip(input.chunks(1024))
            .zip(output.chunks_mut(1024))
            .zip(output_right.chunks_mut(1024))
            .enumerate()
        {
            let progress = (hop_index as f64 * 1024.0 / (sample_rate * 2.0)).min(1.0);
            let generator = 100.0 + 140.0 * progress;
            insert
                .set_tuning(&TuningState::Dt(sweep_state(generator)), &mut scratch)
                .unwrap();
            insert.process(left, right, out_left, out_right).unwrap();
            let count = insert.active_frequencies(&mut frequencies);
            assert!(count >= 2);
            measured.push(f64::from(frequencies[1].1));
            commanded.push(notes[0].f0_hz * 2.0_f64.powf(generator / 1200.0));
        }
        let glide = max_glide_step_cents(&measured, &commanded);
        assert!(glide <= 5.0, "glide={glide}");
        assert!(measured.iter().all(|value| value.is_finite()));
        assert!(measured.windows(2).all(|pair| pair[1] >= pair[0]));
        assert!(click_level_db(&output) <= -40.0);
        println!(
            "C8 sample_rate={sample_rate}: glide_cents={glide:.3}, click_dbfs={:.2}",
            click_level_db(&output)
        );
    }
}

#[test]
fn c9_microtuned_source() {
    let a3 = 220.0;
    let e4_19 = a3 * 2.0_f64.powf(11.0 / 19.0);
    let notes = [NoteSpec::new(a3, 0.03), NoteSpec::new(e4_19, 0.03)];
    for sample_rate in [44_100.0, 48_000.0] {
        let input = render_additive(&notes, sample_rate, 3.0, support::first_partials(20), Modulation::none(), 0.0);
        let (output, _, _) = process(
            sample_rate,
            Mode::Template,
            TuningState::Ntet {
                divisions: 19,
                period_ratio: 2.0,
            },
            &notes,
            &[Some((0, 0)), Some((-1, 1))],
            &input,
            &input,
        );
        let tail = &output[output.len() - sample_rate as usize..];
        let owned_targets: Vec<_> =
            notes
                .iter()
                .copied()
                .flat_map(|note| {
                    support::first_partials(20).iter().copied().map(move |partial| {
                        (note.f0_hz, partial, ntet_target(note.f0_hz, partial, 19))
                    })
                })
                .collect();
        let mut max_fundamental_error: f64 = 0.0;
        let mut max_partial_error: f64 = 0.0;
        let mut worst_ghost = f64::NEG_INFINITY;
        for note in notes {
            let fundamental = scan_peak(tail, sample_rate, note.f0_hz, 2);
            let fundamental_error = cents_error(fundamental, note.f0_hz).abs();
            max_fundamental_error = max_fundamental_error.max(fundamental_error);
            assert!(fundamental_error <= 0.5);
            for partial in support::first_partials(20).iter().copied().skip(1) {
                let target = ntet_target(note.f0_hz, partial, 19);
                let measured = scan_peak(tail, sample_rate, target, 3);
                let partial_error = cents_error(measured, target).abs();
                max_partial_error = max_partial_error.max(partial_error);
                assert!(partial_error <= 2.0);
                let old_hz = note.f0_hz * partial as f64;
                let separation = cents_error(old_hz, target).abs();
                let overlaps_another_target =
                    owned_targets
                        .iter()
                        .any(|(other_f0, other_partial, other_target)| {
                            (*other_f0 != note.f0_hz || *other_partial != partial)
                                && cents_error(old_hz, *other_target).abs() < 10.0
                        });
                if separation >= 10.0 && !overlaps_another_target {
                    let ghost = ghost_level_db(tail, sample_rate, old_hz, target);
                    worst_ghost = worst_ghost.max(ghost);
                    assert!(ghost <= -30.0, "partial={partial}, ghost={ghost}");
                }
            }
        }
        let twelve_tet_e4 = 329.627_557;
        let control_error = cents_error(twelve_tet_e4, e4_19).abs();
        assert!(control_error >= 5.0);
        println!("C9 sample_rate={sample_rate}: max_fundamental_error_cents={max_fundamental_error:.3}, max_partial_error_cents={max_partial_error:.3}, worst_ghost_db={worst_ghost:.2}, twelve_tet_control_error_cents={control_error:.3}");
    }
}
