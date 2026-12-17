// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use super::*;
use roxmltree::Node;
use std::collections::BTreeMap;

fn child<'a, 'input>(node: Node<'a, 'input>, name: &str) -> Option<Node<'a, 'input>> {
    node.children().find(|n| n.has_tag_name(name))
}
fn value<'a, 'input>(node: Node<'a, 'input>, name: &str) -> Option<&'a str> {
    child(node, name).and_then(|n| n.text())
}
fn number(node: Node<'_, '_>, name: &str) -> Result<i32, String> {
    value(node, name)
        .ok_or_else(|| format!("MusicXML needs {name}"))?
        .parse()
        .map_err(|_| format!("Invalid MusicXML {name}"))
}
fn duration(node: Node<'_, '_>, divisions: i32) -> Result<f64, String> {
    let n = number(node, "duration")?;
    if n <= 0 {
        return Err("MusicXML duration must be positive".into());
    }
    Ok(f64::from(n) / f64::from(divisions))
}

pub(super) fn parse(bytes: &[u8]) -> Result<Raw, String> {
    let text = std::str::from_utf8(bytes).map_err(|_| "Convert MusicXML to UTF-8 before import")?;
    // No entity expansion or network/entity resolver. Ordinary public MusicXML
    // DOCTYPE declarations have no semantic role and are removed explicitly.
    let owned;
    let text = if let Some(start) = text.find("<!DOCTYPE") {
        let end = text[start..]
            .find('>')
            .ok_or("Unterminated MusicXML DOCTYPE")?
            + start;
        if text[start..=end].contains('[') {
            return Err("MusicXML internal DTD/entity declarations are not accepted".into());
        }
        owned = format!("{}{}", &text[..start], &text[end + 1..]);
        owned.as_str()
    } else {
        text
    };
    let document = roxmltree::Document::parse_with_options(
        text,
        roxmltree::ParsingOptions {
            allow_dtd: false,
            nodes_limit: 2_000_000,
            ..Default::default()
        },
    )
    .map_err(|e| format!("Invalid MusicXML: {e}"))?;
    let root = document.root_element();
    if !root.has_tag_name("score-partwise") {
        return Err("MusicXML import requires score-partwise; convert score-timewise first".into());
    }
    // These alter performed pitch or the traversal/time graph. Reporting a
    // blocking conversion requirement is safer than silently flattening them.
    for node in root.descendants().filter(|n| n.is_element()) {
        if [
            "repeat",
            "ending",
            "grace",
            "unpitched",
            "glissando",
            "slide",
            "bend",
            "scordatura",
            "tremolo",
            "swing",
            "ornaments",
        ]
        .contains(&node.tag_name().name())
        {
            return Err(format!(
                "MusicXML {} requires an explicit performed-note expansion before import",
                node.tag_name().name()
            ));
        }
        if node.has_tag_name("sound")
            && ["dacapo", "dalsegno", "tocoda", "fine", "segno", "coda"]
                .iter()
                .any(|name| node.attribute(*name).is_some())
        {
            return Err(
                "MusicXML navigation requires a linear performed-note expansion before import"
                    .into(),
            );
        }
        if node.has_tag_name("transpose") && node.attribute("number").is_some() {
            return Err("MusicXML staff-specific transposition needs explicit part separation before import".into());
        }
        if node
            .tag_name()
            .namespace()
            .is_some_and(|ns| ns.contains("melo"))
        {
            return Err("MeloPresto MusicXML analysis must be imported through its canonical annotated-state adapter, not reanalysed as stock MusicXML".into());
        }
    }
    // Shared measure starts prevent a sparse part from racing ahead of another
    // part with more written duration. Pickup measures use their actual extent.
    let mut lengths = Vec::<f64>::new();
    let mut measure_count = None;
    for part in root.children().filter(|n| n.has_tag_name("part")) {
        let mut divisions = 1;
        let mut count = 0;
        for (index, measure) in part
            .children()
            .filter(|n| n.has_tag_name("measure"))
            .enumerate()
        {
            count += 1;
            let (mut cursor, mut extent, mut previous) = (0.0f64, 0.0f64, None);
            for node in measure.children().filter(|n| n.is_element()) {
                match node.tag_name().name() {
                    "attributes" => {
                        if child(node, "divisions").is_some() {
                            divisions = number(node, "divisions")?;
                            if divisions <= 0 {
                                return Err("MusicXML divisions must be positive".into());
                            }
                        }
                    }
                    "backup" => {
                        cursor -= duration(node, divisions)?;
                        if cursor < -1e-10 {
                            return Err("MusicXML backup crosses a measure boundary".into());
                        }
                        previous = None;
                    }
                    "forward" => {
                        cursor += duration(node, divisions)?;
                        extent = extent.max(cursor);
                        previous = None;
                    }
                    "note" => {
                        let len = duration(node, divisions)?;
                        let at = if child(node, "chord").is_some() {
                            previous.ok_or("MusicXML chord has no preceding note")?
                        } else {
                            let at = cursor;
                            cursor += len;
                            previous = Some(at);
                            at
                        };
                        extent = extent.max(at + len);
                    }
                    _ => {}
                }
            }
            if index == lengths.len() {
                lengths.push(extent);
            } else {
                lengths[index] = lengths[index].max(extent);
            }
        }
        if measure_count.is_some_and(|previous| previous != count) {
            return Err("MusicXML parts have different measure counts; expand condensed rests or repair missing measures before import".into());
        }
        measure_count = Some(count);
    }
    let mut starts = vec![0.0];
    for length in lengths {
        if length <= 0.0 {
            return Err("Empty MusicXML measures need explicit rest durations".into());
        }
        starts.push(starts.last().unwrap() + length);
    }
    let mut raw = Raw {
        notes: vec![],
        parts: vec![],
        tempo: vec![],
        markers: vec![],
        title: root
            .descendants()
            .find(|n| n.has_tag_name("work-title") || n.has_tag_name("movement-title"))
            .and_then(|n| n.text())
            .unwrap_or("")
            .into(),
        artist: root
            .descendants()
            .find(|n| n.has_tag_name("creator") && n.attribute("type") == Some("composer"))
            .and_then(|n| n.text())
            .unwrap_or("")
            .into(),
        review: vec![],
        end: *starts.last().unwrap(),
        absolute_seconds: false,
        source_context: None,
    };
    let names: BTreeMap<_, _> = root
        .descendants()
        .filter(|n| n.has_tag_name("score-part"))
        .map(|n| {
            (
                n.attribute("id").unwrap_or("").to_string(),
                value(n, "part-name").unwrap_or("Part").to_string(),
            )
        })
        .collect();
    for part in root.children().filter(|n| n.has_tag_name("part")) {
        let id = part
            .attribute("id")
            .ok_or("MusicXML part has no id")?
            .to_string();
        if raw.parts.iter().any(|p| p.id == id) {
            return Err("Duplicate MusicXML part id".into());
        }
        raw.parts.push(Part {
            id: id.clone(),
            name: names.get(&id).cloned().unwrap_or_else(|| id.clone()),
        });
        let (mut divisions, mut transpose) = (1, (0, 0));
        let mut ties = BTreeMap::<String, usize>::new();
        for (measure_index, measure) in part
            .children()
            .filter(|n| n.has_tag_name("measure"))
            .enumerate()
        {
            let measure_start = starts[measure_index];
            let (mut cursor, mut furthest, mut previous_onset) =
                (measure_start, measure_start, None);
            for node in measure.children().filter(|n| n.is_element()) {
                match node.tag_name().name() {
                    "attributes"=>{
                        if child(node,"divisions").is_some(){divisions=number(node,"divisions")?;if divisions<=0{return Err("MusicXML divisions must be positive".into());}}
                        if let Some(t)=child(node,"time") {let n=number(t,"beats")?;let d=number(t,"beat-type")?;if n<=0 || n>u16::MAX as i32 || d<=0 || d>64 {return Err("MusicXML meter requires review".into());}raw.tempo.push(RawTempo{at:cursor,bpm:None,meter:Some((n as u16,d as u16))});}
                        if let Some(t)=child(node,"transpose") {let oct=value(t,"octave-change").unwrap_or("0").parse::<i32>().map_err(|_|"Invalid octave transposition")?;let steps=number(t,"diatonic")?;let keys=number(t,"chromatic")?;transpose=(steps.checked_add(oct.checked_mul(7).ok_or("Transpose overflow")?).ok_or("Transpose overflow")?,keys.checked_add(oct.checked_mul(12).ok_or("Transpose overflow")?).ok_or("Transpose overflow")?);}
                        if child(node,"key").is_some(){raw.review.push("Written key signatures are preserved in the original; confirm the concert tonic, MeloPresto mode and melody part.".into());}
                    },
                    "backup"=>{cursor-=duration(node,divisions)?;if cursor<measure_start-1e-10{return Err("MusicXML backup crosses a measure boundary".into());}previous_onset=None;},
                    "forward"=>{cursor+=duration(node,divisions)?;furthest=furthest.max(cursor);previous_onset=None;},
                    "note"=>{
                        let length=duration(node,divisions)?;
                        let chord=child(node,"chord").is_some();
                        let at=if chord {previous_onset.ok_or("MusicXML chord has no preceding note")?}else{cursor};
                        if !chord{cursor+=length;previous_onset=Some(at);}furthest=furthest.max(at+length);
                        if child(node,"rest").is_some(){continue;}
                        let p=child(node,"pitch").ok_or("MusicXML note has neither pitch nor rest")?;
                        let step=value(p,"step").and_then(|v|if v.len()==1{v.chars().next()}else{None}).ok_or("MusicXML pitch step requires A–G")?;
                        let alter=value(p,"alter").unwrap_or("0").parse::<i32>().map_err(|_|"Microtonal MusicXML alteration needs a supplied MeloPresto tuning analysis")?;
                        let octave=number(p,"octave")?;
                        let pitch=Pitch::Spelled{step,alter,octave,transpose_steps:transpose.0,transpose_keys:transpose.1};
                        let key=format!("{}:{}:{step}:{alter}:{octave}:{transpose:?}",value(node,"voice").unwrap_or("1"),value(node,"staff").unwrap_or("1"));
                        let start=node.children().any(|n|n.has_tag_name("tie")&&n.attribute("type")==Some("start"));
                        let stop=node.children().any(|n|n.has_tag_name("tie")&&n.attribute("type")==Some("stop"));
                        if stop {
                            let index=ties.remove(&key).ok_or("MusicXML tie stop has no matching start")?;
                            let previous=&mut raw.notes[index];
                            if (previous.end-at).abs()>1e-9{return Err("MusicXML tie has a temporal gap or overlap".into());}previous.end=at+length;
                            if start{ties.insert(key,index);}
                        }else{
                            if ties.contains_key(&key){return Err("MusicXML tie is interrupted by a new attack".into());}
                            let strength=node.attribute("dynamics").map(|v|v.parse::<f32>().map(|v|v/100.0)).transpose().map_err(|_|"Invalid MusicXML dynamics")?.unwrap_or(0.8);
                            if !strength.is_finite() || !(0.0..=1.0).contains(&strength) || strength==0.0{return Err("MusicXML note dynamics require correction to the supported 0–100 range".into());}
                            if start{ties.insert(key,raw.notes.len());}
                            raw.notes.push(RawNote{part_id:id.clone(),at,end:at+length,pitch,strength});
                        }
                        if node.descendants().any(|n|n.has_tag_name("articulations")||n.has_tag_name("lyric")){raw.review.push("Articulation and lyrics are preserved in the original; review this sustained-note arrangement.".into());}
                    },
                    "direction"=>{
                        let offset=value(node,"offset").unwrap_or("0").parse::<i32>().map_err(|_|"Invalid MusicXML direction offset")?;
                        let at=cursor+f64::from(offset)/f64::from(divisions);
                        let sound=child(node,"sound").and_then(|n|n.attribute("tempo"));
                        let metronome=node.descendants().find(|n|n.has_tag_name("metronome"));
                        let bpm=if let Some(v)=sound {Some(v.parse::<f64>().map_err(|_|"Invalid MusicXML tempo")?)}else if let Some(m)=metronome {
                            let unit=match value(m,"beat-unit").unwrap_or(""){"whole"=>4.0,"half"=>2.0,"quarter"=>1.0,"eighth"=>0.5,"16th"=>0.25,_=>return Err("MusicXML metronome unit requires review".into())};
                            let dots=m.children().filter(|n|n.has_tag_name("beat-unit-dot")).count();if dots>3{return Err("MusicXML metronome has too many dots".into());}
                            let multiplier=2.0-2f64.powi(-(dots as i32));
                            Some(value(m,"per-minute").ok_or("MusicXML tempo is missing")?.parse::<f64>().map_err(|_|"MusicXML tempo range requires one chosen tempo")?*unit*multiplier)
                        }else{None};
                        if bpm.is_some(){raw.tempo.push(RawTempo{at,bpm,meter:None});}
                        for n in node.descendants().filter(|n|n.has_tag_name("rehearsal")){raw.markers.push((at,n.text().unwrap_or("Section").into()));}
                        if node.descendants().any(|n|n.has_tag_name("dynamics")||n.has_tag_name("wedge")||n.has_tag_name("pedal")){raw.review.push("MusicXML dynamic/pedal directions remain in the original; this proposal uses written note durations and note-specific dynamics.".into());}
                    },
                    "harmony"=>raw.review.push("Harmony annotations remain in the original; no chord analysis or difficulty reduction is inferred.".into()),
                    "barline"|"print"=>{},
                    name=>raw.review.push(format!("MusicXML {name} remains in the original and is outside this note arrangement.")),
                }
                if raw.notes.len() > MAX_NOTES {
                    return Err("MusicXML exceeds 250000 notes".into());
                }
            }
        }
        if !ties.is_empty() {
            return Err("MusicXML ends with unresolved ties".into());
        }
    }
    raw.review.push("Confirm source rights, concert tonic, mode, selected melody analysis and the proposed full-note difficulty before saving.".into());
    Ok(raw)
}
