// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Rebuild/check original demonstration content and the complete desktop bundle.
use std::{path::Path,fs};
fn main()->Result<(),Box<dyn std::error::Error>> {
    let args:Vec<_>=std::env::args().collect();
    if args.len()!=3 || !["--write","--check"].contains(&args[1].as_str()){return Err("Usage: shujaa_demo_catalog --write|--check REPOSITORY_ROOT".into());}
    let root=Path::new(&args[2]);let check=args[1]=="--check";
    let resources=root.join("sdk/apps/jammer-shujaa/desktop/src/desktopMain/resources/songs");
    let mut names=vec!["CMajor_Scale_Drill".to_owned(),"Mary_Had_a_Little_Lamb".to_owned(),"Twinkle_Twinkle".to_owned()];
    let mut files=Vec::new();
    for name in &names {files.push((resources.join(format!("{name}.melosong")),fs::read(root.join(format!("Songs/{name}.melosong")))?));}
    for demo in jammer_shujaa_core::demos::catalog()? {
        let bytes=demo.song.into_bytes();
        files.push((root.join(format!("Songs/demos/{}.melosong",demo.name)),bytes.clone()));
        files.push((resources.join(format!("{}.melosong",demo.name)),bytes));names.push(demo.name.into());
    }
    files.push((resources.join("catalog.json"),serde_json::to_vec(&serde_json::json!({"version":1,"songs":names}))?));
    for(path,bytes)in files {
        if check {if fs::read(&path).ok().as_deref()!=Some(bytes.as_slice()){return Err(format!("Catalog differs: {}",path.display()).into());}}
        else {fs::create_dir_all(path.parent().unwrap())?;fs::write(&path,bytes)?;}
    }
    println!("{} six canonical starter songs and catalog",if check{"Verified"}else{"Generated"});Ok(())
}
