// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use super::*;
use midly::{MetaMessage, MidiMessage, TrackEventKind};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn parse(bytes: &[u8]) -> Result<Raw, String> {
    let file = midly::Smf::parse(bytes).map_err(|e| format!("Invalid MIDI: {e}"))?;
    if file.header.format == midly::Format::Sequential {
        return Err(
            "MIDI format 2 contains independent songs; split the sequences before import".into(),
        );
    }
    let ppq = match file.header.timing {
        midly::Timing::Metrical(v) if v.as_int() > 0 => f64::from(v.as_int()),
        _ => {
            return Err(
                "SMPTE MIDI timing requires an explicit musical tempo map before import".into(),
            )
        }
    };
    // A channel is a shared MIDI voice/control namespace, even across tracks.
    // Require normalization when a source spreads it across tracks; otherwise a
    // track-local pedal or note-off could silently alter another part's notes.
    let mut channel_tracks = BTreeMap::new();
    for (track_index, track) in file.tracks.iter().enumerate() {
        for event in track {
            if let TrackEventKind::Midi { channel, .. } = event.kind {
                if channel_tracks
                    .insert(channel.as_int(), track_index)
                    .is_some_and(|old| old != track_index)
                {
                    return Err("A MIDI channel is split across tracks; normalize each channel into one track before import so shared note releases and controls remain exact".into());
                }
            }
        }
    }
    let mut raw = Raw {
        notes: vec![],
        parts: vec![],
        tempo: vec![],
        markers: vec![],
        title: String::new(),
        artist: String::new(),
        review: vec![],
        end: 0.0,
        absolute_seconds: false,
        source_context: None,
    };
    for (track_index, track) in file.tracks.iter().enumerate() {
        let mut tick = 0u64;
        let mut track_name = format!("Track {}", track_index + 1);
        let mut channels = BTreeSet::new();
        let mut active = BTreeMap::<(u8, u8), (f64, u8, bool)>::new();
        let mut sustain = [false; 16];
        let mut close = |channel: u8, key: u8, end: f64, note: (f64, u8, bool)| {
            raw.notes.push(RawNote {
                part_id: format!("track-{track_index}-channel-{channel}"),
                at: note.0,
                end,
                pitch: Pitch::Midi { key },
                strength: f32::from(note.1) / 127.0,
            });
        };
        for event in track {
            tick = tick
                .checked_add(u64::from(event.delta.as_int()))
                .ok_or("MIDI tick overflow")?;
            let at = tick as f64 / ppq;
            raw.end = raw.end.max(at);
            match event.kind {
                TrackEventKind::Meta(meta)=>match meta {
                    MetaMessage::TrackName(value)=>{track_name=text(value)?;if track_name.starts_with("PART ") || ["T1 GEMS","EVENTS","BEAT"].contains(&track_name.as_str()) {return Err("Controller-lane charts cannot supply sounding pitches; supply a separate pitched score".into());}if track_index==0 {raw.title=track_name.clone();}},
                    MetaMessage::Tempo(v)=>{if v.as_int()==0{return Err("MIDI tempo is zero".into());}raw.tempo.push(RawTempo{at,bpm:Some(60_000_000.0/f64::from(v.as_int())),meter:None});},
                    MetaMessage::TimeSignature(n,d,_,_)=>{if d>6{return Err("MIDI time-signature denominator exceeds 64".into());}raw.tempo.push(RawTempo{at,bpm:None,meter:Some((u16::from(n),1u16<<d))});},
                    MetaMessage::Marker(value)|MetaMessage::CuePoint(value)=>raw.markers.push((at,text(value)?)),
                    MetaMessage::KeySignature(_,_)=>raw.review.push("MIDI key signature is source evidence, not a complete MeloPresto analysis; confirm the tonic, mode and melody part.".into()),
                    MetaMessage::Copyright(value)=>raw.review.push(format!("Source copyright: {}. Confirm your usage rights.",text(value)?)),
                    MetaMessage::EndOfTrack=>{},
                    other=>raw.review.push(format!("MIDI metadata retained in the original, outside the note arrangement: {other:?}")),
                },
                TrackEventKind::Midi{channel,message}=>{
                    let c=channel.as_int();
                    if c==9 {return Err("Unpitched MIDI percussion requires a separately authored pitched arrangement".into());}
                    match message {
                        MidiMessage::NoteOn{key,vel} if vel.as_int()>0=>{
                            let k=key.as_int();channels.insert(c);
                            if active.contains_key(&(c,k)) {return Err("Overlapping same-key MIDI voices, including pedal-held repeats, require explicit voice separation before import".into());}
                            active.insert((c,k),(at,vel.as_int(),false));
                        },
                        MidiMessage::NoteOn{key,..}|MidiMessage::NoteOff{key,..}=>{
                            let k=key.as_int();let previous=active.get_mut(&(c,k)).ok_or("Unmatched MIDI note-off requires source correction")?;
                            if previous.2 {return Err("Repeated MIDI note-off requires source correction".into());}
                            if sustain[c as usize] {previous.2=true;} else {close(c,k,at,active.remove(&(c,k)).unwrap());}
                        },
                        MidiMessage::Controller{controller,value} if controller.as_int()==64=>{
                            sustain[c as usize]=value.as_int()>=64;
                            if !sustain[c as usize] {let released:Vec<_>=active.iter().filter(|((ch,_),n)|*ch==c && n.2).map(|(key,_)|*key).collect();for (ch,k) in released {close(ch,k,at,active.remove(&(ch,k)).unwrap());}}
                        },
                        MidiMessage::PitchBend{..}=>return Err("MIDI pitch bend requires a rendered pitch/gesture transcription before import".into()),
                        MidiMessage::Controller{controller,..}=>raw.review.push(format!("MIDI controller {} is retained in the original; the proposed note arrangement omits its expression.",controller.as_int())),
                        MidiMessage::ProgramChange{program}=>raw.review.push(format!("Source program {} is retained as evidence; choose the MeloPresto instrument for playback.",program.as_int()+1)),
                        _=>raw.review.push("MIDI pressure expression is retained in the original and omitted from this note arrangement.".into()),
                    }
                },
                TrackEventKind::SysEx(_)|TrackEventKind::Escape(_)=>return Err("MIDI system-exclusive data may change tuning; resolve it before pitched import".into()),
            }
        }
        if !active.is_empty() {
            return Err("MIDI ends with held notes or sustain; supply their releases".into());
        }
        for channel in channels {
            raw.parts.push(Part {
                id: format!("track-{track_index}-channel-{channel}"),
                name: format!("{track_name} · channel {}", channel + 1),
            });
        }
    }
    Ok(raw)
}
fn text(bytes: &[u8]) -> Result<String, String> {
    String::from_utf8(bytes.to_vec())
        .map_err(|_| "MIDI text encoding requires conversion to UTF-8".into())
}
