// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{practice::*,Game,Input,Settings};
use serde_json::{json,Value};
fn song()->String {melo_api::import_v2_song_json(include_str!("../../../../Libraries/melo/crates/melo-api/tests/fixtures/song-v2/CMajor_Scale_Drill.melosong"),"scale").unwrap()}
fn request()->PracticeRequest {PracticeRequest {version:1,arrangement:"easy".into(),start_us:0,end_us:2_000_000,part_id:None}}

#[test]
fn preparation_is_faithful_and_recipe_reconstructs_the_same_document() {
    let original=song();let request=request();let prepared=prepare(&original,&request).unwrap();
    let doc=melo_api::parse_song(&prepared.song_json).unwrap();
    assert_eq!(doc.duration_us,2_000_000);assert_eq!(doc.parts,melo_api::parse_song(&original).unwrap().parts);
    let again=prepare(&original,&request).unwrap();assert_eq!(prepared,again);
    let mut invalid=request.clone();invalid.part_id=Some("missing".into());assert!(prepare(&original,&invalid).is_err());
    invalid=request.clone();invalid.version=2;assert!(prepare(&original,&invalid).is_err());
    let wrapper=json!({"practice_receipt":prepared.receipt(),"game":{"settings":{"practice":true},"arrangement":"easy"}});
    assert_eq!(replay_song(&original,&wrapper).unwrap(),prepared.song_json);
    let mut corrupt=wrapper.clone();corrupt["practice_receipt"]["request"]["end_us"]=json!(1_000_000);
    assert!(replay_song(&original,&corrupt).is_err());
    corrupt=wrapper;corrupt["game"]["settings"]["practice"]=json!(false);assert!(replay_song(&original,&corrupt).is_err());
}

#[test]
fn part_selection_keeps_other_parts_as_accompaniment() {
    let mut input:Value=serde_json::from_str(&song()).unwrap();
    input["parts"].as_array_mut().unwrap().push(json!({"id":"bass","name":"Bass","role":"bass"}));
    let mut extra=input["notes"][0].clone();extra["id"]="bass-1".into();extra["part_id"]="bass".into();
    input["notes"].as_array_mut().unwrap().insert(1,extra);input["arrangements"][0]["event_ids"].as_array_mut().unwrap().push("bass-1".into());
    let mut selection=request();selection.part_id=Some("instrument".into());
    let prepared=prepare(&input.to_string(),&selection).unwrap();let doc=melo_api::parse_song(&prepared.song_json).unwrap();
    assert!(doc.notes.iter().any(|n|n.id=="bass-1"));
    assert!(!doc.arrangements.iter().find(|a|a.id=="easy").unwrap().event_ids.contains(&"bass-1".to_string()));
}

#[test]
fn adaptive_catalog_accepts_authored_nested_levels_and_rejects_ambiguous_levels() {
    let mut input:Value=serde_json::from_str(&song()).unwrap();
    let mut harder=input["arrangements"][0].clone();harder["id"]="hard".into();harder["level"]="hard".into();
    input["arrangements"][0]["event_ids"].as_array_mut().unwrap().truncate(3);
    input["arrangements"].as_array_mut().unwrap().push(harder.clone());
    let found=catalog(&input.to_string(),None).unwrap();assert_eq!(found.sections[0].levels.len(),2);assert!(found.sections[0].issue.is_none());
    harder["id"]="another-hard".into();input["arrangements"].as_array_mut().unwrap().push(harder);
    assert!(catalog(&input.to_string(),None).unwrap().sections[0].issue.is_some());
}

#[test]
fn evaluation_includes_release_accuracy_and_is_not_a_ranked_score() {
    let original=song();let prepared=prepare(&original,&request()).unwrap();let doc=melo_api::parse_song(&prepared.song_json).unwrap();
    for full_hold in [false,true] {
        let mut game=Game::new(&prepared.song_json,"easy",Settings{practice:true,speed_milli:1000}).unwrap();
        let mut sequence=0;
        for note in &doc.notes {
            sequence+=1;game.input(Input::NoteOn{sequence,voice:sequence,at_us:note.onset_us,n_per:note.note.n_per,n_gen:note.note.n_gen,state_revision:doc.state_at(note.onset_us).revision}).unwrap();
            let voice=sequence;sequence+=1;game.input(Input::NoteOff{sequence,voice,at_us:note.onset_us+if full_hold {note.duration_us}else{1}}).unwrap();
        }
        game.advance(doc.duration_us).unwrap();
        let feedback=evaluate(&prepared.song_json,&game.replay_json().unwrap()).unwrap();
        assert_eq!(feedback.timing_permille,1000);
        assert_eq!(feedback.mastered,full_hold);assert_eq!(game.view().score_milli,0);
        if full_hold {assert_eq!(feedback.hold_permille,1000);assert!(feedback.review_event_ids.is_empty());}
        else {assert_eq!(feedback.review_event_ids.len(),doc.notes.len());}
    }
}

#[test]
fn adaptation_requires_two_mastered_attempts_and_stays_inside_authored_levels() {
    let policy=AdaptivePolicy::default();let mut progress=AdaptiveProgress::default();
    let mastered=PracticeFeedback{timing_permille:1000,hold_permille:1000,mastered:true,timing_assisted:false,review_event_ids:vec![],wrong_notes:0};
    assert_eq!(progress.record(&mastered,3,&policy).unwrap(),0);
    assert_eq!(progress.record(&mastered,3,&policy).unwrap(),1);
    let poor=PracticeFeedback{timing_permille:0,hold_permille:0,mastered:false,timing_assisted:false,review_event_ids:vec!["n".into()],wrong_notes:2};
    assert_eq!(progress.record(&poor,3,&policy).unwrap(),0);
    assert_eq!(progress.record(&poor,3,&policy).unwrap(),0);
    assert!(progress.record(&poor,0,&policy).is_err());
}

#[test]
fn saved_adaptive_decision_replays_and_a_changed_next_level_is_rejected() {
    let original=song();let doc=melo_api::parse_song(&original).unwrap();
    let request=PracticeRequest{end_us:doc.duration_us,..request()};
    let prepared=prepare(&original,&request).unwrap();
    let mut game=Game::new(&prepared.song_json,"easy",Settings{practice:true,speed_milli:1000}).unwrap();
    game.advance(doc.duration_us).unwrap();let replay=game.replay_json().unwrap();
    let decision=next_selection(&original,&request,&replay,None).unwrap();
    assert_eq!(decision.next_request.arrangement,"easy");assert_eq!(decision.after.attempts,1);
    let wrapper=json!({"practice_adaptation":decision,"practice_receipt":prepared.receipt(),"game":serde_json::from_str::<Value>(&replay).unwrap()});
    verify_adaptation(&original,&wrapper).unwrap();
    let mut corrupt=wrapper;corrupt["practice_adaptation"]["next_request"]["arrangement"]="hard".into();
    assert!(verify_adaptation(&original,&corrupt).is_err());
}

#[test]
fn two_complete_accurate_replays_promote_to_the_authored_harder_section() {
    let mut input:Value=serde_json::from_str(&song()).unwrap();
    let mut harder=input["arrangements"][0].clone();harder["id"]="hard".into();harder["level"]="hard".into();
    input["arrangements"][0]["event_ids"].as_array_mut().unwrap().truncate(3);
    input["arrangements"].as_array_mut().unwrap().push(harder);
    let source=input.to_string();let source_doc=melo_api::parse_song(&source).unwrap();
    let selection=PracticeRequest{end_us:source_doc.duration_us,..request()};
    let prepared=prepare(&source,&selection).unwrap();let doc=melo_api::parse_song(&prepared.song_json).unwrap();
    let selected=&doc.arrangements.iter().find(|a|a.id=="easy").unwrap().event_ids;
    let mut game=Game::new(&prepared.song_json,"easy",Settings{practice:true,speed_milli:1000}).unwrap();
    let mut sequence=0;
    for note in doc.notes.iter().filter(|n|selected.contains(&n.id)) {
        sequence+=1;let voice=sequence;
        game.input(Input::NoteOn{sequence,voice,at_us:note.onset_us,n_per:note.note.n_per,n_gen:note.note.n_gen,state_revision:doc.state_at(note.onset_us).revision}).unwrap();
        sequence+=1;game.input(Input::NoteOff{sequence,voice,at_us:note.onset_us+note.duration_us}).unwrap();
    }
    game.advance(doc.duration_us).unwrap();
    let replay=game.replay_json().unwrap();
    let first=next_selection(&source,&selection,&replay,None).unwrap();assert_eq!(first.next_request.arrangement,"easy");
    let second=next_selection(&source,&selection,&replay,Some(first.after)).unwrap();assert_eq!(second.next_request.arrangement,"hard");
    let next=prepare(&source,&second.next_request).unwrap();let next=melo_api::parse_song(&next.song_json).unwrap();
    assert_eq!(next.arrangements.iter().find(|a|a.id=="hard").unwrap().event_ids.len(),source_doc.notes.len());
}
