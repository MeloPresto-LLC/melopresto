// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use std::io::{Cursor, Read};

/// Read only the declared MusicXML root, without extracting filesystem paths.
pub(super) fn unpack(bytes: &[u8]) -> Result<Vec<u8>, String> {
    let mut archive = zip::ZipArchive::new(Cursor::new(bytes))
        .map_err(|e| format!("Invalid MXL archive: {e}"))?;
    if archive.len() > 4096 {
        return Err("MXL archive has too many entries".into());
    }
    let read = |archive: &mut zip::ZipArchive<Cursor<&[u8]>>,
                name: &str,
                limit: usize|
     -> Result<Vec<u8>, String> {
        let entry = archive
            .by_name(name)
            .map_err(|e| format!("MXL {name}: {e}"))?;
        if entry.size() > limit as u64 {
            return Err("Expanded MXL entry exceeds import bounds".into());
        }
        let mut data = Vec::new();
        entry
            .take(limit as u64 + 1)
            .read_to_end(&mut data)
            .map_err(|e| e.to_string())?;
        if data.len() > limit {
            return Err("Expanded MXL entry exceeds import bounds".into());
        }
        Ok(data)
    };
    let container = read(&mut archive, "META-INF/container.xml", 64 * 1024)?;
    let xml = std::str::from_utf8(&container).map_err(|_| "MXL container is not UTF-8")?;
    let document = roxmltree::Document::parse_with_options(
        xml,
        roxmltree::ParsingOptions {
            allow_dtd: false,
            nodes_limit: 1024,
            ..Default::default()
        },
    )
    .map_err(|e| format!("MXL container: {e}"))?;
    if !document.root_element().has_tag_name("container") {
        return Err("MXL container root is invalid".into());
    }
    let root = document
        .descendants()
        .find(|n| n.has_tag_name("rootfile"))
        .ok_or("MXL container has no rootfile")?;
    if root
        .attribute("media-type")
        .is_some_and(|v| v != "application/vnd.recordare.musicxml+xml")
    {
        return Err("First MXL rootfile is not MusicXML".into());
    }
    let path = root
        .attribute("full-path")
        .ok_or("MXL rootfile has no full-path")?;
    if path.is_empty()
        || path.starts_with('/')
        || path.contains('\\')
        || path.split('/').any(|c| c == ".." || c == ".")
    {
        return Err("MXL rootfile path is invalid".into());
    }
    read(&mut archive, path, super::MAX_BYTES)
}
