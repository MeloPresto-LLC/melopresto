// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

mod support;

use melo_audio_spectral::SpectralProcessor;

fn processor() -> SpectralProcessor {
    SpectralProcessor::prepare(
        48_000.0,
        256,
        &support::syntonic_text(),
        support::syntonic_state(700.0),
    )
    .unwrap()
}

fn targets(processor: &SpectralProcessor) -> [(f32, f32); 41] {
    let mut output = [(0.0_f32, 0.0_f32); 41];
    let count = processor.inspect_active_frequencies(&mut output);
    assert!(count > 0);
    output
}

#[test]
fn exact_fundamental_and_present_lattice_coordinates_drive_spectral_targets() {
    let mut first = processor();
    first.note_on(1, 263.0, 0.75, 0, 0).unwrap();
    let first_targets = targets(&first);
    assert!(first_targets
        .iter()
        .any(|(_, target)| (*target - 263.0).abs() < 0.01));
    let mut assignments = [(0_u64, 0_usize, None); 41];
    let count = first.inspect_active_lattice_assignments(&mut assignments);
    assert!(count > 0);
    assert!(assignments[..count]
        .iter()
        .all(|(id, _, lattice)| *id == 1 && *lattice == Some((0, 0))));
}

#[test]
fn retune_updates_the_existing_note_without_retriggering_or_allocating_storage() {
    let mut processor = processor();
    processor.note_on(9, 220.0, 0.5, 0, 0).unwrap();
    let before_count = processor.active_partial_count();
    processor.retune(9, 233.081_881, 0, 1).unwrap();
    let after = targets(&processor);
    assert_eq!(processor.active_partial_count(), before_count);
    assert!(
        after
            .iter()
            .any(|(_, target)| (*target - 233.081_881).abs() < 0.01),
        "{after:?}"
    );
    let mut assignments = [(0_u64, 0_usize, None); 41];
    let count = processor.inspect_active_lattice_assignments(&mut assignments);
    assert!(assignments[..count]
        .iter()
        .all(|(id, _, lattice)| *id == 9 && *lattice == Some((0, 1))));
    processor.note_off(9).unwrap();
    assert_eq!(processor.active_partial_count(), 0);
}
