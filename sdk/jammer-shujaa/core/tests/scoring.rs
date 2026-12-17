// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{Game, Grade, Input, Settings};
use serde_json::json;

fn song(repeats: usize) -> String {
    let notation: serde_json::Value = serde_json::from_str(
        &melo_api::diatonic_song_notation_json("C".into(), 0, 4, 0, "[{\"n_per\":0,\"n_gen\":0}]")
            .unwrap(),
    )
    .unwrap();
    let notes:Vec<_>=(0..repeats).map(|i| json!({"id":format!("n{i}"),"part_id":"melody","onset_us":1000000+i as i64*1000000,"duration_us":500000,"note":{"n_per":0,"n_gen":0},"strength":0.8})).collect();
    let mut song=json!({"format_version":4,"song_id":"test","title":"Test","artist":"MeloPresto","license":"CC0-1.0","duration_us":(repeats+2) as i64*1000000,
      "parts":[{"id":"melody","name":"Melody","role":"melody"}],"notes":notes,
      "sections":[{"id":"all","name":"All","start_us":0,"end_us":(repeats+2) as i64*1000000}],
      "arrangements":[{"id":"easy","name":"Easy","level":"easy","event_ids":(0..repeats).map(|i|format!("n{i}")).collect::<Vec<_>>() }],
      "tempo_map":[{"at_us":0,"bpm":120.0,"numerator":4,"denominator":4}],
      "provenance":[]});
    let context:serde_json::Value=serde_json::from_str(&melo_api::song_initial_context_json(&notation.to_string(),(repeats+2) as i64*1000000).unwrap()).unwrap();
    song.as_object_mut().unwrap().extend(context.as_object().unwrap().clone());
    melo_api::song_validate_json(&song.to_string()).unwrap()
}
fn on(sequence: u64, voice: u64, at: i64) -> Input {
    Input::NoteOn {
        sequence,
        voice,
        at_us: at,
        n_per: 0,
        n_gen: 0,
        state_revision: 1,
    }
}

#[test]
fn late_live_updates_do_not_copy_the_complete_result() {
    let source=song(6000);
    let mut game=Game::new(&source,"easy",Settings::default()).unwrap();
    game.advance(5_990_000_000).unwrap();
    let started=std::time::Instant::now();
    let frame=game.live_view();
    let live=serde_json::to_string(&frame).unwrap();
    eprintln!("LONG_GAME live_bytes={} elapsed_us={}",live.len(),started.elapsed().as_micros());
    assert!(live.len()<64*1024,"Live updates must contain a bounded time window, not all historical judgements");
    let full=game.view();
    assert_eq!(full.judgements.len(),5989);
    assert!(frame.status.judgements.is_empty());
    for (id,grade) in frame.target_grades {let index=id[1..].parse::<usize>().unwrap();assert_eq!(grade,full.target_states[index]);}
    assert_eq!(Game::replay(&source,&game.replay_json().unwrap()).unwrap().view(),full);
}

#[test]
fn long_perfect_performance_keeps_every_judgement_and_replays_identically() {
    let source=song(6000);
    let mut game=Game::new(&source,"easy",Settings::default()).unwrap();
    let started=std::time::Instant::now();
    for i in 0..6000u64 {
        let at=(i as i64+1)*1_000_000;
        game.input(on(i*2+1,i+1,at)).unwrap();
        for step in 1..=25 {game.advance(at+step*20_000).unwrap();}
        game.input(Input::NoteOff{sequence:i*2+2,voice:i+1,at_us:at+500_000}).unwrap();
    }
    game.advance(6_002_000_000).unwrap();
    eprintln!("LONG_GAME notes=6000 inputs=12000 watermarks=150001 elapsed_ms={}",started.elapsed().as_millis());
    let full=game.view();assert_eq!(full.score_milli,full.maximum_milli);assert_eq!(full.judgements.len(),6000);
    assert_eq!(Game::replay(&source,&game.replay_json().unwrap()).unwrap().view(),full);
}

#[test]
fn resumed_hold_retains_earned_duration_without_duplicate_onset_or_free_gap() {
    let source=song(1);
    let mut game=Game::new(&source,"easy",Settings::default()).unwrap();
    game.input(on(1,91,1_000_000)).unwrap();
    game.suspend(1_250_000).unwrap();
    assert_eq!(game.view().score_milli,125_000);
    assert!(game.input(on(2,92,1_250_000)).is_err());
    assert!(game.advance(1_300_000).is_err());
    assert!(game.suspend(1_250_000).is_err());
    game.resume().unwrap();
    assert!(game.input(Input::NoteOff{sequence:2,voice:91,at_us:1_250_000}).is_err());
    game.advance(1_350_000).unwrap();
    assert_eq!(game.view().score_milli,125_000);
    game.input(on(2,92,1_350_000)).unwrap();
    game.input(Input::NoteOff{sequence:3,voice:92,at_us:1_500_000}).unwrap();
    game.advance(3_000_000).unwrap();
    assert_eq!(game.view().score_milli,140_000);
    assert_eq!(game.view().judgements.len(),1);
    assert_eq!(Game::replay(&source,&game.replay_json().unwrap()).unwrap().view(),game.view());
}

#[test]
fn the_first_note_has_the_same_early_window_as_later_notes() {
    let mut value:serde_json::Value=serde_json::from_str(&song(1)).unwrap();
    value["notes"][0]["onset_us"]=json!(0);
    let mut game=Game::new(&value.to_string(),"easy",Settings::default()).unwrap();
    game.input(on(1,1,-30_000)).unwrap();
    assert_eq!(game.view().judgements[0].grade,Grade::Perfect);
}

#[test]
fn exact_windows_are_inclusive_and_scaled_once() {
    for (offset, grade) in [
        (30000, Grade::Perfect),
        (30001, Grade::Great),
        (60000, Grade::Great),
        (60001, Grade::Good),
        (100000, Grade::Good),
        (100001, Grade::Wrong),
    ] {
        for speed in [500, 1000] {
            let mut game = Game::new(
                &song(1),
                "easy",
                Settings {
                    speed_milli: speed,
                    ..Settings::default()
                },
            )
            .unwrap();
            let onset = 1_000_000 * 1000 / i64::from(speed);
            game.input(on(1, 1, onset + offset)).unwrap();
            assert_eq!(
                game.view().judgements.last().unwrap().grade,
                grade,
                "offset={offset} speed={speed}"
            );
        }
    }
}
#[test]
fn hold_does_not_farm_repeated_notes_and_duplicate_packets_do_not_score() {
    let mut game = Game::new(&song(2), "easy", Settings::default()).unwrap();
    game.input(on(1, 1, 1000000)).unwrap();
    game.input(on(1, 1, 1000000)).unwrap();
    game.advance(4000000).unwrap();
    let view = game.view();
    assert_eq!(
        view.judgements
            .iter()
            .filter(|j| j.grade == Grade::Perfect)
            .count(),
        1
    );
    assert_eq!(
        view.judgements
            .iter()
            .filter(|j| j.grade == Grade::Miss)
            .count(),
        1
    );
    assert_eq!(view.score_milli, 150000);
}
#[test]
fn early_release_awards_only_actual_overlap() {
    let mut game = Game::new(&song(1), "easy", Settings::default()).unwrap();
    game.input(on(1, 1, 1000000)).unwrap();
    game.input(Input::NoteOff {
        sequence: 2,
        voice: 1,
        at_us: 1250000,
    })
    .unwrap();
    assert_eq!(game.view().score_milli, 125000);
}
#[test]
fn state_mismatch_and_enharmonic_collision_cannot_hit_target() {
    for (n_per, n_gen, revision) in [(0, 0, 2), (7, -12, 1)] {
        let mut game = Game::new(&song(1), "easy", Settings::default()).unwrap();
        game.input(Input::NoteOn {
            sequence: 1,
            voice: 1,
            at_us: 1000000,
            n_per,
            n_gen,
            state_revision: revision,
        })
        .unwrap();
        assert_eq!(game.view().score_milli, 0);
        assert_eq!(game.view().judgements[0].grade, Grade::Wrong);
    }
}
#[test]
fn perfect_run_reaches_theoretical_max_and_replays_identically() {
    let mut game = Game::new(&song(55), "easy", Settings::default()).unwrap();
    for i in 0..55 {
        game.input(on(2 * i + 1, i + 1, 1000000 + i as i64 * 1000000))
            .unwrap();
        game.input(Input::NoteOff {
            sequence: 2 * i + 2,
            voice: i + 1,
            at_us: 1500000 + i as i64 * 1000000,
        })
        .unwrap();
    }
    let view = game.view();
    assert_eq!(view.score_milli, view.maximum_milli);
    assert_eq!(view.stars, 5);
    let replay = game.replay_json().unwrap();
    assert_eq!(Game::replay(&song(55), &replay).unwrap().view(), view);
}

#[test]
fn frame_rate_does_not_change_fractional_hold_awards() {
    let mut results = vec![];
    for fps in [30, 60, 120] {
        let mut game = Game::new(&song(1), "easy", Settings::default()).unwrap();
        game.input(on(1, 1, 1000000)).unwrap();
        for frame in 1..fps / 2 {
            game.advance(1000000 + frame * 1000000 / fps).unwrap();
        }
        game.input(Input::NoteOff {
            sequence: 2,
            voice: 1,
            at_us: 1500000,
        })
        .unwrap();
        game.advance(3000000).unwrap();
        results.push(game.view());
    }
    assert_eq!(results[0], results[1]);
    assert_eq!(results[1], results[2]);
}

#[test]
fn bad_packet_is_transactional_and_gap_must_be_recovered() {
    let mut game = Game::new(&song(1), "easy", Settings::default()).unwrap();
    let original = game.view();
    assert!(game.input(on(2, 1, 1000000)).is_err());
    assert_eq!(game.view(), original);
    game.input(on(1, 1, 1000000)).unwrap();
    let held = game.view();
    assert!(game.input(on(1, 1, 1000010)).is_err());
    assert_eq!(game.view(), held);
}

#[test]
fn practice_records_feedback_without_score_or_stars() {
    let mut game = Game::new(
        &song(1),
        "easy",
        Settings {
            practice: true,
            ..Settings::default()
        },
    )
    .unwrap();
    game.input(on(1, 1, 1000000)).unwrap();
    game.input(Input::NoteOff {
        sequence: 2,
        voice: 1,
        at_us: 1500000,
    })
    .unwrap();
    assert_eq!(game.view().score_milli, 0);
    assert_eq!(game.view().stars, 0);
    assert_eq!(game.view().judgements[0].grade, Grade::Perfect);
}
