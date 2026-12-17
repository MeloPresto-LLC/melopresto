// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

mod support;

use melo_api::NotePartialsStorage;
use melo_audio_spectral::model::{NoteModel, Template};
use melo_audio_spectral::target::{DtTuningTargets, NtetTargets, TargetMap, TargetScratch};

#[test]
fn template_and_ntet_targets_use_partial_indices_not_positions() {
    let partials = support::partials();
    let note = NoteModel::new(7, 100.0, 1.0, None).unwrap();
    let template = Template::new(note, &partials, 14, 35.0).unwrap();
    assert_eq!(template.partials()[12].partial_index, 14);
    let mut targets = NtetTargets::new(19, 2.0, partials).unwrap();
    let mut scratch = TargetScratch::new(41);
    let filled = targets.fill_targets(&note, 14, 48_000.0, &mut scratch);
    assert_eq!(filled[12].partial_index, 14);
}

#[test]
fn dt_tuning_targets_match_melo_api_note_partials() {
    let temperament = support::stacked_temperament(&[]);
    let state = support::dt_state(100.0, &temperament);
    let partials = support::partials();
    let note = NoteModel::new(1, 220.0, 1.0, None).unwrap();
    let mut targets = DtTuningTargets::new(state.clone(), partials).unwrap();
    let mut scratch = TargetScratch::new(41);
    let actual = targets.fill_targets(&note, 20, 48_000.0, &mut scratch);
    let mut storage = NotePartialsStorage::new();
    let tracked = partials.first(20);
    let expected: Vec<_> = melo_api::note_partials(
        220.0,
        &state.state,
        &state.temperament,
        None,
        &mut storage,
    )
    .unwrap()
    .iter()
    .filter(|partial| {
        tracked.contains(&(partial.partial as usize)) && partial.frequency_hz < 24_000.0
    })
    .copied()
    .collect();
    assert_eq!(actual.len(), expected.len());
    for (actual, expected) in actual.iter().zip(expected) {
        assert_eq!(actual.partial_index, expected.partial as usize);
        assert_eq!(actual.target_hz, expected.frequency_hz);
    }
}

#[test]
fn lattice_and_frequency_fallback_recognize_the_fifth_coincidence() {
    let temperament = support::stacked_temperament(&[(2, 1, 0), (3, 0, 1)]);
    let targets =
        DtTuningTargets::new(support::dt_state(100.0, &temperament), support::partials())
            .unwrap();
    let c = NoteModel::new(1, 100.0, 1.0, Some((0, 0))).unwrap();
    let g = NoteModel::new(2, 150.0, 1.0, Some((-1, 1))).unwrap();
    assert!(targets.coincident(&c, 3, &g, 2, 1.0));
    let c_fallback = NoteModel::new(1, 100.0, 1.0, None).unwrap();
    let g_fallback = NoteModel::new(2, 150.0, 1.0, None).unwrap();
    assert!(targets.coincident(&c_fallback, 3, &g_fallback, 2, 1.0));
}
