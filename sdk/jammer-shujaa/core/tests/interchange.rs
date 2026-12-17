// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use jammer_shujaa_core::interchange::inspect;
use jammer_shujaa_core::interchange::{finish, Acceptance, Context};
use serde_json::json;

fn midi_file(track: &[u8]) -> Vec<u8> {
    let mut bytes = b"MThd\0\0\0\x06\0\0\0\x01\x01\xe0MTrk".to_vec();
    bytes.extend((track.len() as u32).to_be_bytes());
    bytes.extend(track);
    bytes
}

#[test]
fn midi_spelling_requires_acceptance_and_sustain_is_retained() {
    let bytes = midi_file(&[
        0, 0x90, 60, 100, 0, 0xb0, 64, 127, 0x83, 0x60, 0x80, 60, 0, 0x83, 0x60, 0xb0, 64, 0, 0,
        0xff, 0x2f, 0,
    ]);
    let draft = inspect(&bytes, "pedal.mid").unwrap();
    assert_eq!(draft.notes[0].duration_us, 1_000_000);
    let mut request = Acceptance {
        context: Context {
            tonic_step: "C".into(),
            tonic_alter: 0,
            tonic_octave: 4,
            mode_rotation: 0,
        },
        title: "Pedal".into(),
        artist: "Test".into(),
        license: "CC0-1.0".into(),
        melody_part: draft.parts[0].id.clone(),
        level: "easy".into(),
        choices: Default::default(),
        reviewed_source_omissions: true,
    };
    assert!(finish(&bytes, "pedal.mid", &request)
        .unwrap_err()
        .contains("spelling"));
    let preview = jammer_shujaa_core::interchange::candidates(&draft, &request.context).unwrap();
    let natural = preview["notes"][0]["options"]
        .as_array()
        .unwrap()
        .iter()
        .find(|v| v["projection"]["alter"] == 0)
        .unwrap();
    request.choices.insert(
        draft.notes[0].id.clone(),
        serde_json::from_value(natural["note"].clone()).unwrap(),
    );
    assert_eq!(
        melo_api::parse_song(&finish(&bytes, "pedal.mid", &request).unwrap())
            .unwrap()
            .notes[0]
            .duration_us,
        1_000_000
    );
    request.choices.get_mut(&draft.notes[0].id).unwrap().n_per += 1;
    assert!(finish(&bytes, "pedal.mid", &request).is_err());
    let chart = midi_file(&[
        0, 0xff, 3, 11, b'P', b'A', b'R', b'T', b' ', b'G', b'U', b'I', b'T', b'A', b'R', 0, 0x90,
        96, 127, 0x83, 0x60, 0x80, 96, 0, 0, 0xff, 0x2f, 0,
    ]);
    assert!(inspect(&chart, "chart.mid")
        .unwrap_err()
        .contains("Controller-lane"));
}

#[test]
fn osc_preserves_all_35_identities_stacked_voices_and_absolute_times() {
    let mut messages = vec![
        json!({"address":"/jims/global/tonic-pitch-class/set","type":"s","args":["C"]}),
        json!({"address":"/jims/global/mode/set","type":"s","args":["Do"]}),
    ];
    let mut releases = vec![];
    for g in -17..=17 {
        let p = -melo_api::octave_offset(g);
        messages.push(json!({"address":"/jims/player_01/note/on","type":"iif","args":[p,g,0.8]}));
        releases.push(json!({"address":"/jims/player_01/note/off","type":"ii","args":[p,g]}));
    }
    let source=json!({"format":"JiMSchema/JSON","version":"0.1","bundles":[{"time":0,"messages":messages},{"time":0.25,"messages":[{"address":"/jims/global/tempo/set","type":"f","args":[60]}]},{"time":0.5,"messages":releases}]}).to_string();
    let draft = inspect(source.as_bytes(), "structural.jimseq").unwrap();
    assert_eq!(draft.notes.len(), 35);
    assert!(draft.notes.iter().all(|n| n.duration_us == 500_000));
    let request = Acceptance {
        context: draft.source_context.clone().unwrap(),
        title: "All structural classes".into(),
        artist: "Test".into(),
        license: "CC0-1.0".into(),
        melody_part: "player_01".into(),
        level: "hard".into(),
        choices: Default::default(),
        reviewed_source_omissions: true,
    };
    let song =
        melo_api::parse_song(&finish(source.as_bytes(), "structural.jimseq", &request).unwrap())
            .unwrap();
    assert_eq!(
        song.notes.iter().map(|n| n.note.n_gen).collect::<Vec<_>>(),
        (-17..=17).collect::<Vec<_>>()
    );
    let mut stacked: serde_json::Value = serde_json::from_str(&source).unwrap();
    stacked["bundles"] = json!([
        {"time":0,"messages":[messages_header("tonic-pitch-class","C"),messages_header("mode","Do"),{"address":"/jims/player_01/note/on","type":"iif","args":[0,0,0.8]}]},
        {"time":0.1,"messages":[{"address":"/jims/player_01/note/on","type":"iif","args":[0,0,0.7]}]},
        {"time":0.2,"messages":[{"address":"/jims/player_01/note/off","type":"ii","args":[0,0]}]},
        {"time":0.3,"messages":[{"address":"/jims/player_01/note/off","type":"ii","args":[0,0]}]}]);
    let parsed = inspect(stacked.to_string().as_bytes(), "stacked.jimseq").unwrap();
    assert_eq!(parsed.notes[0].duration_us, 300_000);
    assert_eq!(parsed.notes[1].duration_us, 100_000);
}
fn messages_header(field: &str, value: &str) -> serde_json::Value {
    json!({"address":format!("/jims/global/{field}/set"),"type":"s","args":[value]})
}

#[test]
fn transposing_musicxml_part_preserves_sounding_spelling() {
    let source=br#"<score-partwise><part id="clarinet"><measure><attributes><divisions>1</divisions><transpose><diatonic>-1</diatonic><chromatic>-2</chromatic></transpose></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration></note></measure></part></score-partwise>"#;
    let context=Context{tonic_step:"C".into(),tonic_alter:0,tonic_octave:4,mode_rotation:0};
    let draft=inspect(source,"clarinet.musicxml").unwrap();
    let view=jammer_shujaa_core::interchange::candidates(&draft,&context).unwrap();
    let pitch=&view["notes"][0]["options"][0]["projection"];
    assert_eq!(pitch["key_number"],58);assert_eq!(pitch["step"],"B");assert_eq!(pitch["alter"],-1);assert_eq!(pitch["octave"],3);
    let request=Acceptance{context,title:"Transposing fixture".into(),artist:"Test".into(),license:"CC0-1.0".into(),melody_part:"clarinet".into(),level:"easy".into(),choices:Default::default(),reviewed_source_omissions:true};
    assert!(melo_api::parse_song(&finish(source,"clarinet.musicxml",&request).unwrap()).is_ok());
}

#[test]
fn compressed_musicxml_reads_declared_root_without_extracting_paths() {
    use std::io::{Cursor, Write};
    let mut writer = zip::ZipWriter::new(Cursor::new(Vec::new()));
    let options = zip::write::SimpleFileOptions::default()
        .compression_method(zip::CompressionMethod::Deflated);
    writer
        .start_file("META-INF/container.xml", options)
        .unwrap();
    writer.write_all(br#"<container><rootfiles><rootfile full-path="scores/test.musicxml"/></rootfiles></container>"#).unwrap();
    writer.start_file("scores/test.musicxml", options).unwrap();
    writer.write_all(br#"<score-partwise><part id="P1"><measure><note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration></note></measure></part></score-partwise>"#).unwrap();
    let bytes = writer.finish().unwrap().into_inner();
    let draft = inspect(&bytes, "test.mxl").unwrap();
    assert_eq!(draft.notes.len(), 1);
    assert_eq!(draft.format, "Compressed MusicXML");
    assert!(inspect(&bytes[..bytes.len() - 40], "truncated.mxl").is_err());
}

#[test]
fn sparse_musicxml_parts_keep_shared_measure_starts_and_final_rests() {
    let xml=br#"<score-partwise><part id="P1"><measure><note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration></note></measure><measure><note><rest/><duration>4</duration></note></measure></part><part id="P2"><measure><note><pitch><step>G</step><octave>3</octave></pitch><duration>1</duration></note></measure><measure><note><pitch><step>A</step><octave>3</octave></pitch><duration>1</duration></note></measure></part></score-partwise>"#;
    let draft = inspect(xml, "sparse.xml").unwrap();
    assert_eq!(draft.notes[2].onset_us, 2_000_000);
    assert_eq!(draft.duration_us, 4_000_000);
}

#[test]
fn reviewed_spelled_import_is_canonical_and_records_the_source() {
    let xml=br#"<score-partwise><part-list><score-part id="P1"><part-name>Melody</part-name></score-part></part-list><part id="P1"><measure><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes><direction><sound tempo="100"/></direction><note><pitch><step>D</step><octave>4</octave></pitch><duration>1</duration></note><note><pitch><step>E</step><octave>4</octave></pitch><duration>1</duration></note></measure></part></score-partwise>"#;
    let mut request = Acceptance {
        context: Context {
            tonic_step: "D".into(),
            tonic_alter: 0,
            tonic_octave: 4,
            mode_rotation: 0,
        },
        title: "Authored test".into(),
        artist: "Test".into(),
        license: "CC0-1.0".into(),
        melody_part: "P1".into(),
        level: "medium".into(),
        choices: Default::default(),
        reviewed_source_omissions: false,
    };
    assert!(finish(xml, "authored.musicxml", &request).is_err());
    request.reviewed_source_omissions = true;
    let source = finish(xml, "authored.musicxml", &request).unwrap();
    let song = melo_api::parse_song(&source).unwrap();
    assert_eq!(song.notes.len(), 2);
    assert_eq!(song.notes[0].duration_us, 600_000);
    assert_eq!(song.state_map[0].notation.configuration.tonic_ambit.is_some(), true);
    assert_eq!(
        song.provenance[0].sha256,
        inspect(xml, "authored.musicxml").unwrap().source_sha256
    );
    assert!(song.provenance[0]
        .transformation
        .contains("no difficulty reduction"));
    let notation = serde_json::to_string(&song.state_map[0].notation).unwrap();
    let sounding: serde_json::Value = serde_json::from_str(
        &melo_api::melo_staff_state_v1_note_sounding_pitch_json(
            &notation,
            song.notes[0].note.n_per,
            song.notes[0].note.n_gen,
        )
        .unwrap(),
    )
    .unwrap();
    assert_eq!(sounding["key_number"], 62);
}

#[test]
fn midi_retains_simultaneous_parts_and_tempo_change() {
    // Format 1, 480 ticks/quarter. Two notes span the tempo change at tick 480.
    let mut bytes = b"MThd\0\0\0\x06\0\x01\0\x03\x01\xe0".to_vec();
    let tracks: &[&[u8]] = &[
        &[
            0, 0xff, 0x51, 3, 7, 0xa1, 0x20, 0x83, 0x60, 0xff, 0x51, 3, 0x0f, 0x42, 0x40, 0, 0xff,
            0x2f, 0,
        ],
        &[0, 0x90, 60, 100, 0x87, 0x40, 0x80, 60, 0, 0, 0xff, 0x2f, 0],
        &[0, 0x91, 64, 80, 0x87, 0x40, 0x81, 64, 0, 0, 0xff, 0x2f, 0],
    ];
    for track in tracks {
        bytes.extend(b"MTrk");
        bytes.extend((track.len() as u32).to_be_bytes());
        bytes.extend(*track);
    }
    let draft = inspect(&bytes, "poly.mid").unwrap();
    assert_eq!(draft.notes.len(), 2);
    assert_eq!(draft.parts.len(), 2);
    assert!(draft
        .notes
        .iter()
        .all(|n| n.onset_us == 0 && n.duration_us == 1_500_000));
    assert_eq!(draft.tempo_map.len(), 2);
    assert_eq!(draft.tempo_map[1].at_us, 500_000);
}

#[test]
fn musicxml_chords_backup_forward_and_ties_preserve_timing() {
    let xml = r#"<score-partwise><part-list><score-part id="P1"><part-name>Keyboard</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>2</divisions></attributes><direction><sound tempo="120"/></direction><note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><tie type="start"/></note><note><chord/><pitch><step>E</step><octave>4</octave></pitch><duration>2</duration></note><note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><tie type="stop"/></note><backup><duration>4</duration></backup><forward><duration>2</duration></forward><note><pitch><step>G</step><octave>3</octave></pitch><duration>2</duration><voice>2</voice></note></measure></part></score-partwise>"#;
    let draft = inspect(xml.as_bytes(), "chords.musicxml").unwrap();
    assert_eq!(draft.notes.len(), 3);
    assert_eq!(
        (draft.notes[0].onset_us, draft.notes[0].duration_us),
        (0, 1_000_000)
    );
    assert_eq!(
        (draft.notes[1].onset_us, draft.notes[1].duration_us),
        (0, 500_000)
    );
    assert_eq!(
        (draft.notes[2].onset_us, draft.notes[2].duration_us),
        (500_000, 500_000)
    );
}

#[test]
fn corrupt_and_controller_lane_sources_do_not_become_pitched_songs() {
    assert!(inspect(b"MThd", "broken.mid").is_err());
    assert!(inspect(b"<!DOCTYPE x [<!ENTITY x SYSTEM 'file:///etc/passwd'>]><score-partwise>&x;</score-partwise>","bad.xml").is_err());
    let bytes=b"MThd\0\0\0\x06\0\0\0\x01\x01\xe0MTrk\0\0\0\x20\0\xff\x03\x0bPART GUITAR\0\x90\x60\x7f\x83\x60\x80\x60\0\0\xff\x2f\0";
    // Even malformed chart data must not be accepted by an automatic fallback.
    assert!(inspect(bytes, "chart.mid").is_err());
}
