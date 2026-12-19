// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Control-thread JSON seam for the desktop prototype. Raw receive requests
//! cannot reach this separate MIDI session. Only the authenticated host feeds it.
//!
//! The caller owns consent and the selected document/staff. On Stop, idle,
//! document/staff change, error or a closed result, tear down capture and
//! release any held voices. Call close even if the transport failed first.
//! Confirm only after comparing the snapshot with the selected staff. The
//! development-only arming result contains a secret and must never be logged.

use super::{confirm_session, development_session, handle, Session, MAX_COMMAND_BYTES, NEXT_HANDLE};
use crate::BridgeError;
use melo_realtime_session::score_host::{ScoreHost, ScoreHostEvent};
use serde_json::{json, Value};
use std::net::SocketAddr;
use std::sync::atomic::Ordering;
use std::sync::Mutex;
use std::time::{Duration, Instant};

static ACTIVE: Mutex<Option<(u64, PairedCapture)>> = Mutex::new(None);

struct PairedCapture {
    host: ScoreHost,
    session: Session,
}

pub(crate) fn arm_development(request: &Value) -> Result<Value, BridgeError> {
    let address = request["bind"]
        .as_str()
        .and_then(|s| s.parse::<SocketAddr>().ok())
        .ok_or_else(|| BridgeError::from("paired Score input needs a concrete bind address"))?;
    let mut active = ACTIVE
        .lock()
        .map_err(|_| BridgeError::from("paired Score input lock failed"))?;
    if active.is_some() {
        return Err(BridgeError::from(
            "stop the current paired Score input window first",
        ));
    }
    let session = development_session(request)?;
    let (host, invite) = ScoreHost::arm(
        address,
        Instant::now() + Duration::from_secs(600),
        5,
        Duration::from_secs(4),
    )
    .map_err(|_| BridgeError::from("could not open the paired Score listener"))?;
    let id = NEXT_HANDLE.fetch_add(1, Ordering::Relaxed);
    let (certificate, secret) = invite.pairing_parts();
    // Sensitive result: display its invitation out of band; never log it.
    let response = json!({
        "handle": id, "bound": host.local_addr().to_string(),
        "certificate_der": certificate, "pairing_secret": secret,
    });
    *active = Some((id, PairedCapture { host, session }));
    Ok(response)
}

fn against_window(
    request: &Value,
    action: impl FnOnce(&mut PairedCapture) -> Result<Value, BridgeError>,
) -> Result<Value, BridgeError> {
    let id = handle(request)?;
    let mut active = ACTIVE
        .lock()
        .map_err(|_| BridgeError::from("paired Score input lock failed"))?;
    let (current, capture) = active
        .as_mut()
        .ok_or_else(|| BridgeError::from("paired Score input is closed"))?;
    if *current != id {
        return Err(BridgeError::from("paired Score input window is stale"));
    }
    let result = action(capture);
    if result
        .as_ref()
        .map_or(true, |response| response["closed"] == true)
    {
        *active = None;
    }
    result
}

pub(crate) fn poll(request: &Value) -> Result<Value, BridgeError> {
    against_window(request, |capture| {
        match capture.host.poll() {
            Ok(ScoreHostEvent::Waiting) => Ok(json!({ "waiting": true })),
            // All terminal transport outcomes require the UI to release held
            // notes and stop capture. Return no network or peer details.
            Ok(ScoreHostEvent::Closed) | Err(_) => Ok(json!({ "closed": true })),
            Ok(ScoreHostEvent::Frame(frame)) => {
                if frame.len() > MAX_COMMAND_BYTES {
                    return Err(BridgeError::from(
                        "paired Score input command exceeds 256 bytes",
                    ));
                }
                let result = capture.session.ingest(&frame)?;
                route_replies(capture, result)
            }
        }
    })
}

pub(crate) fn confirm(request: &Value) -> Result<Value, BridgeError> {
    against_window(request, |capture| {
        let result = confirm_session(&mut capture.session)?;
        route_replies(capture, result)
    })
}

fn route_replies(capture: &mut PairedCapture, mut result: Value) -> Result<Value, BridgeError> {
    let replies = result
        .as_object_mut()
        .and_then(|object| object.remove("outgoing"))
        .ok_or_else(|| BridgeError::from("paired Score command returned no reply state"))?;
    let replies: Vec<Vec<u8>> = serde_json::from_value(replies)
        .map_err(|_| BridgeError::from("paired Score command returned invalid replies"))?;
    for reply in replies {
        capture
            .host
            .reply(&reply)
            .map_err(|_| BridgeError::from("paired Score connection closed while replying"))?;
    }
    Ok(result)
}

pub(crate) fn close(request: &Value) -> Result<Value, BridgeError> {
    let id = handle(request)?;
    let mut active = ACTIVE
        .lock()
        .map_err(|_| BridgeError::from("paired Score input lock failed"))?;
    if active.as_ref().is_some_and(|(current, _)| *current == id) {
        *active = None;
    }
    Ok(json!({ "closed": true }))
}

#[cfg(test)]
mod tests {
    use super::*;
    use melo_api::NativeMidiCi;
    use melo_realtime_session::score_tls::PairingInvitation;
    use std::net::TcpStream;
    use std::thread;

    static TEST_WINDOWS: Mutex<()> = Mutex::new(());

    #[test]
    fn authenticated_midi_discovery_replies_over_tls_and_raw_input_cannot_reach_it() {
        let _test_window = TEST_WINDOWS.lock().unwrap();
        let armed = arm_development(&json!({"bind": "127.0.0.1:0", "muid": 0x123456})).unwrap();
        let request = json!({ "handle": armed["handle"] });
        assert!(super::super::receive(
            &json!({"handle": armed["handle"], "bytes": [64, 0, 0, 0, 0, 0, 0, 0]})
        )
        .is_err());
        let bound: SocketAddr = armed["bound"].as_str().unwrap().parse().unwrap();
        let invite = PairingInvitation::from_parts(
            serde_json::from_value(armed["certificate_der"].clone()).unwrap(),
            serde_json::from_value(armed["pairing_secret"].clone()).unwrap(),
        )
        .unwrap();
        let deadline = Instant::now() + Duration::from_secs(5);
        let client = thread::spawn(move || {
            let mut paired = invite
                .connect(TcpStream::connect(bound).unwrap(), deadline)
                .unwrap();
            let mut midi = NativeMidiCi::development(0x654321, true).unwrap();
            let discovery = midi.begin().unwrap();
            for packet in discovery.chunks_exact(8) {
                paired.write_frame(deadline, packet).unwrap();
            }
            let first = paired.read_frame(deadline).unwrap();
            midi.receive(&first).unwrap();
            // No snapshot or staff confirmation: this must stop capture.
            paired
                .write_frame(deadline, &[0x40, 0, 0, 0, 0, 0, 0, 0])
                .unwrap();
            let end = loop {
                if let Err(error) = paired.read_frame(deadline) {
                    break error.kind();
                }
            };
            assert_ne!(end, std::io::ErrorKind::TimedOut);
        });
        let refusal = loop {
            assert!(Instant::now() < deadline);
            match poll(&request) {
                Ok(result) => {
                    assert_ne!(result["closed"], true);
                    thread::sleep(Duration::from_millis(2));
                }
                Err(error) => break error,
            }
        };
        assert_eq!(
            refusal.message,
            "native Score note arrived before state preparation"
        );
        client.join().unwrap();
        assert!(poll(&request).is_err());
        assert_eq!(close(&request).unwrap()["closed"], true);
        assert!(TcpStream::connect_timeout(&bound, Duration::from_millis(200)).is_err());
    }
    #[test]
    fn actual_score_link_and_bridge_share_the_wire_through_staff_confirm_and_note_release() {
        use melo_api::{
            DtSnapshotDto, ExportEventDto, ExportEventKindDto, LatticePointDto, SoundingPitchDto,
        };
        use melo_realtime_session::score_network::{ScoreLink, ScorePhase};
        let _test_window = TEST_WINDOWS.lock().unwrap();
        let armed = arm_development(&json!({"bind": "127.0.0.1:0", "muid": 0x123457})).unwrap();
        let request = json!({ "handle": armed["handle"] });
        let bound: SocketAddr = armed["bound"].as_str().unwrap().parse().unwrap();
        let invitation = PairingInvitation::from_parts(
            serde_json::from_value(armed["certificate_der"].clone()).unwrap(),
            serde_json::from_value(armed["pairing_secret"].clone()).unwrap(),
        )
        .unwrap();
        let deadline = Instant::now() + Duration::from_secs(16);
        let client = thread::spawn(move || {
            let socket = invitation
                .connect(TcpStream::connect(bound).unwrap(), deadline)
                .unwrap();
            let snapshot: DtSnapshotDto =
                (&melo_api::realtime_export_conformance_snapshot(1, false).unwrap()).into();
            ScoreLink::connect_paired_development(socket, snapshot).unwrap()
        });
        while !client.is_finished() {
            assert!(Instant::now() < deadline);
            let result = poll(&request).unwrap();
            assert_ne!(result["closed"], true);
            thread::sleep(Duration::from_millis(1));
        }
        let mut sender = client.join().unwrap();
        let mut confirmed = false;
        let mut played = false;
        // Longer than the liveness timeout. Authenticated control frames must
        // keep both real adapters connected without triggering a note.
        let mut ready_since = None;
        let mut events = Vec::new();
        while events.len() < 2 {
            assert!(Instant::now() < deadline, "stalled in {:?}", sender.phase());
            sender.poll().unwrap();
            let reply = poll(&request).unwrap();
            assert_ne!(reply["closed"], true);
            if !reply["snapshot"].is_null() {
                assert_eq!(sender.phase(), ScorePhase::Staff);
                assert!(!confirmed);
                assert_eq!(confirm(&request).unwrap()["ready"], true);
                confirmed = true;
            }
            if let Some(delivered) = reply["events"].as_array() {
                events.extend(delivered.iter().cloned());
            }
            if sender.phase() == ScorePhase::Ready && !played {
                assert!(confirmed);
                let ready = ready_since.get_or_insert_with(Instant::now);
                if ready.elapsed() < Duration::from_secs(9) {
                    assert!(events.is_empty(), "liveness traffic is not a note");
                    thread::sleep(Duration::from_millis(4));
                    continue;
                }
                played = true;
                let note = ExportEventDto {
                    sequence: 10,
                    kind: ExportEventKindDto::NoteStart,
                    voice_token: Some(1),
                    lattice: Some(LatticePointDto { nPer: 0, nGen: 0 }),
                    sounding_pitch: Some(SoundingPitchDto {
                        frequency_hz: 293.6647679174,
                    }),
                    strength: Some(0.6),
                    expression: None,
                    snapshot_revision: 1,
                };
                sender.send_event(note).unwrap();
                sender
                    .send_event(ExportEventDto {
                        sequence: 11,
                        kind: ExportEventKindDto::NoteEnd,
                        lattice: None,
                        sounding_pitch: None,
                        strength: None,
                        ..note
                    })
                    .unwrap();
            }
            thread::sleep(Duration::from_millis(1));
        }
        assert_eq!(events[0]["kind"], "note_on");
        assert_eq!(events[1]["kind"], "note_off");
        assert_eq!(events[0]["voice"], events[1]["voice"]);
        drop(sender);
        loop {
            assert!(Instant::now() < deadline);
            if poll(&request).unwrap()["closed"] == true {
                break;
            }
            thread::sleep(Duration::from_millis(1));
        }
        assert!(poll(&request).is_err());
    }
}
