// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! File-backed recording inspection. Listing never constructs capture arrays.
use serde::de::{DeserializeSeed,IgnoredAny,MapAccess,Visitor};
use serde_json::{Map,Value};
use std::{fmt,fs::File,io::{BufReader,Read,Write,Seek,SeekFrom,BufRead},path::Path};
use sha2::{Digest,Sha256};
use serde::{Deserialize,Serialize};

pub const MAX_RECORDING_BYTES:u64=4*1024*1024*1024;
pub const MAX_CAPTURE_ROWS:usize=4_000_000;
pub const MAX_CAPTURE_ROW_BYTES:u64=65536;
const MAX_SUMMARY_BYTES:usize=1024*1024;
const MAX_RESULT_BYTES:u64=128*1024*1024;

#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct Manifest {format_version:u32,capture_count:usize,result_sha256:String,captures_sha256:String}

fn archive(file:File)->Result<zip::ZipArchive<File>,String> {
    let mut zip=zip::ZipArchive::new(file).map_err(|e|e.to_string())?;
    if zip.len()!=3{return Err("Recording archive must contain exactly three entries".into());}
    let mut names=std::collections::BTreeSet::new();let mut total=0u64;
    for i in 0..zip.len() {
        let entry=zip.by_index(i).map_err(|e|e.to_string())?;
        let name=entry.name().map_err(|e|e.to_string())?.into_owned();
        let maximum=match name.as_str() {"manifest.json"=>16384,"result.json"=>MAX_RESULT_BYTES,"captures.jsonl"=>MAX_RECORDING_BYTES,_=>return Err("Unexpected recording archive entry".into())};
        if !names.insert(name) || entry.size()>maximum {return Err("Duplicate or oversized recording archive entry".into());}
        total=total.checked_add(entry.size()).ok_or("Recording size overflow")?;
        if total>MAX_RECORDING_BYTES{return Err("Recording exceeds 4 GiB".into());}
    }
    Ok(zip)
}
fn open(path:&Path)->Result<(File,bool),String> {
    let mut file=File::open(path).map_err(|e|e.to_string())?;
    if file.metadata().map_err(|e|e.to_string())?.len()>MAX_RECORDING_BYTES{return Err("Recording exceeds 4 GiB".into());}
    let mut magic=[0;4];let count=file.read(&mut magic).map_err(|e|e.to_string())?;
    file.seek(SeekFrom::Start(0)).map_err(|e|e.to_string())?;
    Ok((file,count==4 && magic==*b"PK\x03\x04"))
}

#[derive(Clone,Copy)]
enum Projection {Result,View,Replay,Game,Metadata}
impl Projection {
    fn keep(self,key:&str)->bool {
        match self {
            Self::Result=>matches!(key,"id"|"profile_id"|"song_sha256"|"arrangement"|"practice"|"created"|"view"|"replay"),
            Self::View=>matches!(key,"at_us"|"score_milli"|"maximum_milli"|"streak"|"best_streak"|"multiplier"|"stars"|"completed"),
            Self::Replay=>matches!(key,"game"|"capture_metadata"),
            Self::Game=>matches!(key,"rule_version"|"song_sha256"|"arrangement"|"settings"),
            Self::Metadata=>matches!(key,"version"|"interruptions"),
        }
    }
    fn child(self,key:&str)->Option<Self> {
        match (self,key) {
            (Self::Result,"view")=>Some(Self::View),
            (Self::Result,"replay")=>Some(Self::Replay),
            (Self::Replay,"game")=>Some(Self::Game),
            (Self::Replay,"capture_metadata")=>Some(Self::Metadata),
            _=>None,
        }
    }
}
impl<'de> DeserializeSeed<'de> for Projection {
    type Value=Value;
    fn deserialize<D:serde::Deserializer<'de>>(self,deserializer:D)->Result<Value,D::Error> {
        struct ProjectVisitor(Projection);
        impl<'de> Visitor<'de> for ProjectVisitor {
            type Value=Value;
            fn expecting(&self,f:&mut fmt::Formatter)->fmt::Result {f.write_str("a recording object")}
            fn visit_map<M:MapAccess<'de>>(self,mut map:M)->Result<Value,M::Error> {
                let mut result=Map::new();
                while let Some(key)=map.next_key::<String>()? {
                    if !self.0.keep(&key) {map.next_value::<IgnoredAny>()?;continue;}
                    if result.contains_key(&key){return Err(serde::de::Error::custom("Duplicate recording header field"));}
                    let value=if let Some(child)=self.0.child(&key){map.next_value_seed(child)?}else{map.next_value::<Value>()?};
                    result.insert(key,value);
                }
                Ok(Value::Object(result))
            }
        }
        deserializer.deserialize_map(ProjectVisitor(self))
    }
}

pub fn summary(path:&Path)->Result<String,String> {
    let(file,is_archive)=open(path)?;
    if is_archive {
        let mut zip=archive(file)?;
        let result=summary_reader(zip.by_name("result.json").map_err(|e|e.to_string())?);
        result
    }else{summary_reader(file)}
}
fn summary_reader(reader:impl Read)->Result<String,String> {
    let mut reader=serde_json::Deserializer::from_reader(BufReader::new(reader.take(MAX_RECORDING_BYTES+1)));
    let value=Projection::Result.deserialize(&mut reader).map_err(|e|e.to_string())?;
    reader.end().map_err(|e|e.to_string())?;
    let text=serde_json::to_string(&value).map_err(|e|e.to_string())?;
    if text.len()>MAX_SUMMARY_BYTES{return Err("Recording header exceeds 1 MiB".into());}
    Ok(text)
}

/// Creates an unpublished draft at a new path. The caller atomically publishes
/// it only after this method returns, preserving the previous library state.
pub fn write_draft(output:&Path,result:&str,captures:&Path,count:usize)->Result<(),String> {
    if result.len() as u64>MAX_RESULT_BYTES || count>MAX_CAPTURE_ROWS{return Err("Recording header or capture count exceeds bounds".into());}
    let root:Value=serde_json::from_str(result).map_err(|e|e.to_string())?;
    let m=root["replay"]["capture_metadata"].as_object().ok_or("Missing recording capture metadata")?;
    if m.contains_key("captures") || m.contains_key("anchors"){return Err("Archive also contains inline capture proof".into());}
    let file=std::fs::OpenOptions::new().write(true).create_new(true).open(output).map_err(|e|e.to_string())?;
    let written=(|| {
        let mut zip=zip::ZipWriter::new(file);
        let options=zip::write::SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated).compression_level(Some(1));
        zip.start_file("result.json",options).map_err(|e|e.to_string())?;zip.write_all(result.as_bytes()).map_err(|e|e.to_string())?;
        zip.start_file("captures.jsonl",options).map_err(|e|e.to_string())?;
        let mut input=BufReader::new(File::open(captures).map_err(|e|e.to_string())?);
        let mut digest=Sha256::new();let mut line=Vec::new();let mut rows=0;let mut bytes=result.len() as u64;
        loop {
            line.clear();let n=input.by_ref().take(MAX_CAPTURE_ROW_BYTES+1).read_until(b'\n',&mut line).map_err(|e|e.to_string())?;
            if n==0{break;}
            rows+=1;bytes+=n as u64;
            if n as u64>MAX_CAPTURE_ROW_BYTES || line.last()!=Some(&b'\n') || rows>count || bytes>MAX_RECORDING_BYTES-16384{return Err("Oversized, extra or truncated capture row".into());}
            digest.update(&line);zip.write_all(&line).map_err(|e|e.to_string())?;
        }
        if rows!=count{return Err("Capture stream ended early".into());}
        let manifest=Manifest{format_version:1,capture_count:count,result_sha256:format!("{:x}",Sha256::digest(result.as_bytes())),captures_sha256:format!("{:x}",digest.finalize())};
        zip.start_file("manifest.json",options).map_err(|e|e.to_string())?;serde_json::to_writer(&mut zip,&manifest).map_err(|e|e.to_string())?;
        zip.finish().map_err(|e|e.to_string())?.sync_all().map_err(|e|e.to_string())
    })();
    if written.is_err(){let _=std::fs::remove_file(output);}
    written
}

/// Returns only the result/replay header after checking every capture row.
/// The original JSON format remains supported without rewriting its files.
pub fn verify(source:&str,path:&Path)->Result<(Value,crate::capture::CaptureReceipt),String> {
    let(file,is_archive)=open(path)?;
    let(root,receipt)=if is_archive {
        let mut zip=archive(file)?;
        let manifest:Manifest=serde_json::from_reader(zip.by_name("manifest.json").map_err(|e|e.to_string())?).map_err(|e|e.to_string())?;
        if manifest.format_version!=1 || manifest.capture_count>MAX_CAPTURE_ROWS{return Err("Unsupported recording archive version or count".into());}
        let mut bytes=Vec::new();zip.by_name("result.json").map_err(|e|e.to_string())?.take(MAX_RESULT_BYTES+1).read_to_end(&mut bytes).map_err(|e|e.to_string())?;
        if bytes.len() as u64>MAX_RESULT_BYTES || format!("{:x}",Sha256::digest(&bytes))!=manifest.result_sha256{return Err("Recording header hash differs".into());}
        let root:Value=serde_json::from_slice(&bytes).map_err(|e|e.to_string())?;drop(bytes);
        // Hash in bounded blocks before adjudication; ZIP CRC also checks the
        // actual decompressed entry, including its final byte.
        let mut digest=Sha256::new();let mut block=[0u8;65536];let mut total=0u64;
        {let mut entry=zip.by_name("captures.jsonl").map_err(|e|e.to_string())?;loop {
            let n=entry.read(&mut block).map_err(|e|e.to_string())?;if n==0{break;}
            total+=n as u64;if total>MAX_RECORDING_BYTES{return Err("Capture stream exceeds 4 GiB".into());}digest.update(&block[..n]);
        }}
        if format!("{:x}",digest.finalize())!=manifest.captures_sha256{return Err("Capture stream hash differs".into());}
        let receipt=crate::capture::verify_capture_stream(source,&root["replay"].to_string(),BufReader::new(zip.by_name("captures.jsonl").map_err(|e|e.to_string())?),manifest.capture_count)?;
        (root,receipt)
    }else {
        let root:Value=serde_json::from_reader(BufReader::new(file)).map_err(|e|e.to_string())?;
        let receipt=crate::capture::verify_capture(source,&root["replay"].to_string())?;(root,receipt)
    };
    if root["song_sha256"]!=format!("{:x}",Sha256::digest(source.as_bytes())) ||
        root["arrangement"]!=root["replay"]["game"]["arrangement"] ||
        root["practice"]!=root["replay"]["game"]["settings"]["practice"] {
        return Err("Recording identity or settings differ from its replay".into());
    }
    let prepared=crate::practice::replay_song(source,&root["replay"])?;
    let game=crate::Game::replay(&prepared,&root["replay"]["game"].to_string())?;
    let expected:crate::GameView=serde_json::from_value(root["view"].clone()).map_err(|e|e.to_string())?;
    if !expected.completed || game.view()!=expected{return Err("Replayed score or judgements differ from the saved result".into());}
    Ok((root,receipt))
}
