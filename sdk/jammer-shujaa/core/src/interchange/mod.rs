// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! File-format evidence stays above the Kernel. An inspection is not a playable
//! song: musical context, absent spelling and source rights require review.
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
mod midi;
mod musicxml;
mod mxl;
mod osc;
mod review;
pub use review::{candidates, finish, Acceptance, Choice, Context};

const MAX_BYTES: usize = 32 * 1024 * 1024;
const MAX_NOTES: usize = 250_000;
const MAX_US: i64 = 86_400_000_000;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Pitch {
    Midi {
        key: u8,
    },
    Structural {
        n_per: i32,
        n_gen: i32,
    },
    Spelled {
        step: char,
        alter: i32,
        octave: i32,
        transpose_steps: i32,
        transpose_keys: i32,
    },
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Note {
    pub id: String,
    pub part_id: String,
    pub onset_us: i64,
    pub duration_us: i64,
    pub pitch: Pitch,
    pub strength: f32,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Part {
    pub id: String,
    pub name: String,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Tempo {
    pub at_us: i64,
    pub bpm: f64,
    pub numerator: u16,
    pub denominator: u16,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Section {
    pub id: String,
    pub name: String,
    pub start_us: i64,
    pub end_us: i64,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Draft {
    pub format: String,
    pub source_name: String,
    pub source_sha256: String,
    pub title: String,
    pub artist: String,
    pub notes: Vec<Note>,
    pub parts: Vec<Part>,
    pub tempo_map: Vec<Tempo>,
    pub sections: Vec<Section>,
    pub duration_us: i64,
    /// Explicit omissions or source defaults shown before the owner accepts.
    pub review: Vec<String>,
    pub source_context: Option<Context>,
}
struct RawNote {
    part_id: String,
    at: f64,
    end: f64,
    pitch: Pitch,
    strength: f32,
}
struct RawTempo {
    at: f64,
    bpm: Option<f64>,
    meter: Option<(u16, u16)>,
}
struct Raw {
    notes: Vec<RawNote>,
    parts: Vec<Part>,
    tempo: Vec<RawTempo>,
    markers: Vec<(f64, String)>,
    title: String,
    artist: String,
    review: Vec<String>,
    end: f64,
    absolute_seconds: bool,
    source_context: Option<Context>,
}

pub fn inspect(bytes: &[u8], name: &str) -> Result<Draft, String> {
    if bytes.len() > MAX_BYTES || name.is_empty() || name.len() > 1024 {
        return Err("Source file or name exceeds import bounds".into());
    }
    let (format, raw) = if bytes.starts_with(b"MThd") {
        ("Standard MIDI File", midi::parse(bytes)?)
    } else if bytes.starts_with(b"PK\x03\x04") {
        (
            "Compressed MusicXML",
            musicxml::parse(&mxl::unpack(bytes)?)?,
        )
    } else if matches!(
        name.rsplit('.')
            .next()
            .unwrap_or("")
            .to_ascii_lowercase()
            .as_str(),
        "xml" | "musicxml"
    ) {
        ("MusicXML", musicxml::parse(bytes)?)
    } else if matches!(
        name.rsplit('.')
            .next()
            .unwrap_or("")
            .to_ascii_lowercase()
            .as_str(),
        "json" | "jimseq" | "melosong"
    ) {
        ("JiMSchema OSC event JSON", osc::parse(bytes)?)
    } else {
        return Err("Choose a pitched MIDI or MusicXML file".into());
    };
    normalize(raw, format, bytes, name)
}

fn normalize(mut raw: Raw, format: &str, bytes: &[u8], name: &str) -> Result<Draft, String> {
    if raw.notes.is_empty() || raw.notes.len() > MAX_NOTES {
        return Err("Import requires 1–250000 pitched notes".into());
    }
    raw.tempo.sort_by(|a, b| a.at.total_cmp(&b.at));
    let mut tempo = Vec::<(f64, Tempo)>::new();
    let (mut bpm, mut meter, mut last_beat, mut elapsed) = (120.0, (4, 4), 0.0, 0.0);
    if !raw.tempo.iter().any(|t| t.at == 0.0 && t.bpm.is_some()) {
        raw.review.push("No initial tempo: Standard MIDI/MusicXML import proposal uses 120 beats per minute; review before saving.".into());
    }
    if !raw.tempo.iter().any(|t| t.at == 0.0 && t.meter.is_some()) {
        raw.review
            .push("No initial meter: review the proposed 4/4 time signature before saving.".into());
    }
    raw.tempo.insert(
        0,
        RawTempo {
            at: 0.0,
            bpm: None,
            meter: None,
        },
    );
    let mut index = 0;
    while index < raw.tempo.len() {
        let at = raw.tempo[index].at;
        if !at.is_finite() || at < last_beat {
            return Err("Invalid tempo time".into());
        }
        elapsed = if raw.absolute_seconds {
            at * 1_000_000.0
        } else {
            elapsed + (at - last_beat) * 60_000_000.0 / bpm
        };
        last_beat = at;
        let (mut next_bpm, mut next_meter) = (None, None);
        while index < raw.tempo.len() && raw.tempo[index].at == at {
            let t = &raw.tempo[index];
            if let Some(value) = t.bpm {
                if next_bpm.is_some_and(|previous| previous != value) {
                    return Err("Conflicting simultaneous tempos require source correction".into());
                }
                next_bpm = Some(value);
            }
            if let Some(value) = t.meter {
                if next_meter.is_some_and(|previous| previous != value) {
                    return Err("Conflicting simultaneous meters require source correction".into());
                }
                next_meter = Some(value);
            }
            index += 1;
        }
        bpm = next_bpm.unwrap_or(bpm);
        meter = next_meter.unwrap_or(meter);
        if !bpm.is_finite()
            || !(1.0..=1000.0).contains(&bpm)
            || meter.0 == 0
            || !meter.1.is_power_of_two()
            || meter.1 > 64
        {
            return Err("Tempo or meter outside the supported document range".into());
        }
        tempo.push((
            at,
            Tempo {
                at_us: time(elapsed)?,
                bpm,
                numerator: meter.0,
                denominator: meter.1,
            },
        ));
    }
    let at_us = |beat: f64| -> Result<i64, String> {
        if !beat.is_finite() || beat < 0.0 {
            return Err("Negative or nonfinite source time".into());
        }
        if raw.absolute_seconds {
            return time(beat * 1_000_000.0);
        }
        let entry = &tempo[tempo.partition_point(|t| t.0 <= beat) - 1];
        time(entry.1.at_us as f64 + (beat - entry.0) * 60_000_000.0 / entry.1.bpm)
    };
    let mut notes = Vec::with_capacity(raw.notes.len());
    for (i, note) in raw.notes.into_iter().enumerate() {
        let onset_us = at_us(note.at)?;
        let end = at_us(note.end)?;
        if end <= onset_us {
            return Err("A zero-length or reversed note requires source correction".into());
        }
        notes.push(Note {
            id: format!("note-{}", i + 1),
            part_id: note.part_id,
            onset_us,
            duration_us: end - onset_us,
            pitch: note.pitch,
            strength: note.strength,
        });
    }
    notes.sort_by_key(|n| n.onset_us);
    let duration_us = notes
        .iter()
        .map(|n| n.onset_us + n.duration_us)
        .max()
        .unwrap()
        .max(at_us(raw.end)?);
    raw.markers.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut starts = Vec::new();
    for (beat, label) in raw.markers {
        let at = at_us(beat)?;
        if at < duration_us {
            if starts.last().is_some_and(|(t, _)| *t == at) {
                let (_, old) = starts.last_mut().unwrap();
                *old = format!("{old} / {label}");
            } else {
                starts.push((at, label));
            }
        }
    }
    if starts.first().is_none_or(|(at, _)| *at > 0) {
        starts.insert(0, (0, "Opening".into()));
    }
    let sections = starts
        .iter()
        .enumerate()
        .map(|(i, (at, label))| Section {
            id: format!("section-{}", i + 1),
            name: label.clone(),
            start_us: *at,
            end_us: starts.get(i + 1).map_or(duration_us, |s| s.0),
        })
        .collect();
    raw.review.sort();
    raw.review.dedup();
    Ok(Draft {
        format: format.into(),
        source_name: name.into(),
        source_sha256: format!("{:x}", Sha256::digest(bytes)),
        title: if raw.title.is_empty() {
            name.rsplit_once('.').map_or(name, |v| v.0).into()
        } else {
            raw.title
        },
        artist: raw.artist,
        notes,
        parts: raw.parts,
        tempo_map: tempo
            .into_iter()
            .map(|t| t.1)
            .filter(|t| t.at_us < duration_us)
            .collect(),
        sections,
        duration_us,
        review: raw.review,
        source_context: raw.source_context,
    })
}
fn time(value: f64) -> Result<i64, String> {
    if value.is_finite() && (0.0..=MAX_US as f64).contains(&value) {
        Ok(value.round() as i64)
    } else {
        Err("Source exceeds the 24-hour time domain".into())
    }
}
