// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::{demos,preparation,practice,state_program,scene,Settings};
#[test]
fn authored_demo_catalog_covers_polyphony_context_tuning_and_nested_parts() {
    let entries=demos::catalog().unwrap();
    assert_eq!(entries.len(),3);
    for entry in &entries {
        let song=melo_api::parse_song(&entry.song).unwrap();
        assert_eq!(song.license,"Apache-2.0");
        assert_eq!(song.provenance.len(),1);
        assert_eq!(song.provenance[0].sha256.len(),64);
        let levels=practice::catalog(&entry.song,None).unwrap();
        assert!(levels.sections.iter().all(|s|s.issue.is_none() && s.levels.len()==3));
        for arrangement in &song.arrangements {
            let manifest=preparation::manifest(&entry.song,&arrangement.id,Settings::default(),"00000000-0000-0000-0000-000000000001").unwrap();
            assert!(manifest.required_polyphony<=4);
        }
        for index in 0..song.state_map.len(){scene::state_timeline(&entry.song).unwrap();assert!(state_program::prepare(&entry.song,None).unwrap().steps[index].revision>0);}
    }
    let trio=melo_api::parse_song(&entries[0].song).unwrap();
    assert_eq!(trio.state_map[0].mode,"Re");assert_eq!(trio.state_map[0].tonic.n_gen,0);
    assert_eq!(preparation::manifest(&entries[0].song,"hard",Settings::default(),"00000000-0000-0000-0000-000000000001").unwrap().required_polyphony,3);
    let choir=melo_api::parse_song(&entries[1].song).unwrap();assert_eq!(choir.parts.len(),4);
    assert_eq!(melo_api::canonical_note_class_name(choir.state_map[0].tonic.n_gen).unwrap(),"Do");
    assert!((choir.state_map[0].snapshot.tuning.reference_tone_hz-440.0).abs()<1e-9);
    for part in &choir.parts {
        let selected=practice::prepare(&entries[1].song,&practice::PracticeRequest{version:1,arrangement:"hard".into(),start_us:0,end_us:choir.duration_us,part_id:Some(part.id.clone())}).unwrap();
        let result=melo_api::parse_song(&selected.song_json).unwrap();
        assert_eq!(result.notes.len(),choir.notes.len(),"Other parts remain accompaniment");
        let hard=result.arrangements.iter().find(|a|a.id=="hard").unwrap();
        assert!(result.notes.iter().filter(|n|hard.event_ids.contains(&n.id)).all(|n|n.part_id==part.id));
    }
    let tuning=melo_api::parse_song(&entries[2].song).unwrap();
    assert_eq!(tuning.state_map.len(),2);assert!(tuning.state_map[1].require_gesture);
    assert_eq!(tuning.state_map[1].snapshot.tuning.generator_cents,720.0);
    assert_eq!(state_program::prepare(&entries[2].song,None).unwrap().presets.len(),2);
}

#[test]
fn every_demo_level_can_be_played_exactly_and_reproduced_at_all_supported_speeds() {
    use jammer_shujaa_core::{Game,Input,Grade};
    for demo in demos::catalog().unwrap() {
        let song=melo_api::parse_song(&demo.song).unwrap();
        for arrangement in &song.arrangements {
            for speed in [500,750,1000] {
                let mut game=Game::new(&demo.song,&arrangement.id,Settings{practice:speed!=1000,speed_milli:speed}).unwrap();
                game.state_change(-100000,1,vec![1],false).unwrap();
                let mut events=Vec::new();
                for (index,state) in song.state_map.iter().enumerate().skip(1){events.push((state.at_us*1000/i64::from(speed),1,index));}
                for(index,note)in song.notes.iter().enumerate().filter(|(_,n)|arrangement.event_ids.contains(&n.id)) {
                    events.push((note.onset_us*1000/i64::from(speed),2,index));events.push(((note.onset_us+note.duration_us)*1000/i64::from(speed),0,index));
                }
                events.sort();let mut sequence=0;
                for (at,kind,index) in events {
                    if kind==1 {let state=&song.state_map[index];game.state_change(at,state.revision,vec![state.revision],state.require_gesture).unwrap();continue;}
                    sequence+=1;let note=&song.notes[index];
                    let input=if kind==2 {Input::NoteOn{sequence,voice:index as u64+1,at_us:at,n_per:note.note.n_per,n_gen:note.note.n_gen,state_revision:song.state_at(note.onset_us).revision}}else{Input::NoteOff{sequence,voice:index as u64+1,at_us:at}};
                    game.input(input).unwrap();
                }
                game.advance(song.duration_us*1000/i64::from(speed)).unwrap();
                assert!(game.view().judgements.iter().all(|j|j.grade==Grade::Perfect));
                assert!(game.view().state_judgements.iter().all(|j|j.grade==Grade::Perfect));
                assert_eq!(Game::replay(&demo.song,&game.replay_json().unwrap()).unwrap().view(),game.view());
            }
            for index in 0..song.state_map.len(){scene::song_scene(&demo.song,&arrangement.id,index).unwrap();}
            let audio=jammer_shujaa_core::audio::audio_plan(&demo.song,&arrangement.id,1000,false,48000).unwrap();
            assert_eq!(audio.events.iter().filter(|e|e.kind==1).count(),4+song.notes.len()-arrangement.event_ids.len());
        }
    }
}
