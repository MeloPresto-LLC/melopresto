// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Renders the sung notes of the lesson pages of
//! `Lessons/jammer_first_lessons/` with MeloSinger's
//! own core, through the any-pitch entry MeloPresto Jammer uses
//! (`Singer::on_pitch`): each note is sung at the frequency the Kernel gives
//! and with the syllable of its note-class.
//!
//! Standard input: a JSON list of `{"file", "hz", "nGen", "seconds"}`.
//! Argument: a directory, which receives one 48 kHz mono WAV per note.
//! Run: `cargo run --release --manifest-path tools/jammer_lessons_voice/Cargo.toml -- <directory> < notes.json`.
#![allow(non_snake_case)]

use melosinger::Singer;
use std::io::{Read, Write};

const RATE: f64 = 48000.0;
/// How long the release is rendered after the note ends.
const TAIL_SECONDS: f64 = 0.30;
const VELOCITY: f32 = 0.7;

fn write_wav(path: &std::path::Path, samples: &[f32]) {
    let mut file = std::io::BufWriter::new(std::fs::File::create(path).expect("WAV file"));
    let data = (samples.len() * 4) as u32;
    file.write_all(b"RIFF").unwrap();
    file.write_all(&(36 + data).to_le_bytes()).unwrap();
    file.write_all(b"WAVEfmt ").unwrap();
    // IEEE float, mono, 48 kHz, 4 bytes per frame, 32 bits.
    file.write_all(&16u32.to_le_bytes()).unwrap();
    file.write_all(&3u16.to_le_bytes()).unwrap();
    file.write_all(&1u16.to_le_bytes()).unwrap();
    file.write_all(&48000u32.to_le_bytes()).unwrap();
    file.write_all(&192000u32.to_le_bytes()).unwrap();
    file.write_all(&4u16.to_le_bytes()).unwrap();
    file.write_all(&32u16.to_le_bytes()).unwrap();
    file.write_all(b"data").unwrap();
    file.write_all(&data.to_le_bytes()).unwrap();
    for sample in samples {
        file.write_all(&sample.to_le_bytes()).unwrap();
    }
}

fn main() {
    let out = std::path::PathBuf::from(std::env::args().nth(1).expect("output directory"));
    std::fs::create_dir_all(&out).expect("output directory");
    let mut text = String::new();
    std::io::stdin().read_to_string(&mut text).expect("notes on standard input");
    let notes: serde_json::Value = serde_json::from_str(&text).expect("notes JSON");
    for note in notes.as_array().expect("a list of notes") {
        let file = note["file"].as_str().expect("file");
        let hz = note["hz"].as_f64().expect("hz");
        let nGen = note["nGen"].as_i64().expect("nGen") as i32;
        let seconds = note["seconds"].as_f64().expect("seconds");
        let mut singer = Singer::new(RATE);
        if let Err(refusal) = singer.on_pitch(1, hz, nGen, VELOCITY) {
            eprintln!("jammer-lessons-voice: MeloSinger refuses {file} at {hz} Hz: {refusal:?}");
            std::process::exit(1);
        }
        let mut samples: Vec<f32> = (0..(seconds * RATE) as usize).map(|_| singer.sample()).collect();
        singer.off(1, 0);
        samples.extend((0..(TAIL_SECONDS * RATE) as usize).map(|_| singer.sample()));
        write_wav(&out.join(format!("{file}.wav")), &samples);
    }
}
