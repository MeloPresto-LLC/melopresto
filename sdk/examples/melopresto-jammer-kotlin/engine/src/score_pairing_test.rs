// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

use super::*;
use crate::jammer_audio::JammerAudioCore;
use crate::sound_library::test_library;
use melo_musescore_bridge::{melo_musescore_bridge_free, melo_musescore_bridge_request};
use serde_json::{json, Value};
use std::ffi::{CStr, CString};

fn score(mut request: Value) -> Value {
    request["abi"] = json!(2);
    let input = CString::new(request.to_string()).unwrap();
    let reply = melo_musescore_bridge_request(input.as_ptr());
    assert!(!reply.is_null());
    // SAFETY: the bridge owns this terminated string until the matching free.
    let value: Value = unsafe {
        let parsed = serde_json::from_slice(CStr::from_ptr(reply).to_bytes());
        melo_musescore_bridge_free(reply);
        parsed.unwrap()
    };
    assert_eq!(value["ok"], true, "{}", value["error"]);
    value["result"].clone()
}

#[test]
fn paired_staff_accepts_the_playing_tuning_then_disconnect_restores_the_live_key() {
    // The bridge owns one active pairing window, so exercise both endings serially.
    for remote_close in [false, true] {
        check_session(remote_close);
    }
}

fn check_session(remote_close: bool) {
    let control = Arc::new(AudioSharedControl::new());
    let mut core = JammerAudioCore::new(48000.0, test_library()).unwrap();
    let initial = core.stated.state().clone();
    control.enqueue_reference_transpose_at(0, 1, 1);
    core.process_controls(&control);
    let original = core.stated.state().tuning;
    assert_ne!(original.reference_tone_hz, initial.tuning.reference_tone_hz);
    let original_position = control.reference.position();

    let start = json!({"numerator":0,"denominator":1});
    let mut config: Value =
        serde_json::from_str(&melo_api::melo_staff_default_configuration_v3_json().unwrap())
            .unwrap();
    config["generator_cents"] = json!(694.736842);
    let mut timeline: Value =
        serde_json::from_str(&melo_api::melo_staff_default_reference_timeline_v1_json().unwrap())
            .unwrap();
    timeline["initial"]["step"] = json!("E");
    let state: Value = serde_json::from_str(
        &melo_api::melo_staff_request_v3_json(
            &json!([{"at":start,"configuration":config}]).to_string(),
            &timeline.to_string(),
            &start.to_string(),
        )
        .unwrap(),
    )
    .unwrap();
    let metrics = score(json!({"op":"staff_metrics", "state":state}));
    let armed = score(
        json!({"op":"native_score_paired_arm_development","bind":"127.0.0.1:0","muid":0x123457}),
    );
    let handle = &armed["handle"];
    let invitation = melo_realtime_session::score_tls::PairingInvitation::from_parts(
        serde_json::from_value(armed["certificate_der"].clone()).unwrap(),
        serde_json::from_value(armed["pairing_secret"].clone()).unwrap(),
    )
    .unwrap();
    let destination = Destination::from_invitation_json(
        &json!({
            "version":1, "host":armed["bound"], "certificate_der":armed["certificate_der"],
            "pairing_secret":armed["pairing_secret"], "pairing_code":invitation.display_code(),
            "staff_tuning":metrics
        })
        .to_string(),
    )
    .unwrap();
    let sender = ScoreSender::open(control.clone(), destination, initial).unwrap();
    let deadline = Instant::now() + Duration::from_secs(8);
    let mut confirmed = false;
    let mut sent = false;
    loop {
        core.process_controls(&control);
        let status = sender.status();
        assert!(
            Instant::now() < deadline && !status.contains("error"),
            "{status}"
        );
        let reply = score(json!({"op":"native_score_paired_poll","handle":handle}));
        if reply["snapshot"].is_object() {
            let received: DtSnapshotDto =
                serde_json::from_value(reply["snapshot"].clone()).unwrap();
            assert_eq!(received.tuning, core.stated.state().tuning);
            assert_ne!(received.tuning.generator_cents, original.generator_cents);
            assert_ne!(
                received.tuning.reference_tone_hz,
                original.reference_tone_hz
            );
            assert_eq!(
                score(json!({"op":"native_score_match_staff","state":state,"snapshot":received})),
                true
            );
            score(json!({"op":"native_score_paired_confirm","handle":handle}));
            confirmed = true;
        }
        if !sent && control.port_active.load(Ordering::Acquire) {
            assert!(confirmed);
            control.enqueue_note_on_2032(50, 0.8);
            control.enqueue_note_off_at(50, 3);
            sent = true;
        }
        if let Some(events) = reply["events"].as_array() {
            if events.iter().any(|event| event["kind"] == "note_off") {
                assert!(sent);
                break;
            }
        }
        thread::sleep(Duration::from_millis(1));
    }
    if remote_close {
        score(json!({"op":"native_score_paired_close","handle":handle}));
        // No UI status polling is required to undo the match on a dropped socket.
        while control.continuous.read().unwrap().tuning != original {
            assert!(Instant::now() < deadline, "{}", sender.status());
            core.process_controls(&control);
            thread::sleep(Duration::from_millis(1));
        }
    }
    drop(sender);
    core.process_controls(&control);
    assert_eq!(control.continuous.read().unwrap().tuning, original);
    assert_eq!(control.reference.position(), original_position);
    score(json!({"op":"native_score_paired_close","handle":handle}));
}

#[cfg(all(feature = "score-usb", not(target_os = "ios")))]
#[test]
fn usb_loopback_listener_returns_to_waiting_on_score_quit_and_auto_reconnects_on_restart() {
    use melo_realtime_session::score_tls::PairingWindow;
    use melo_realtime_session::score_usb_loopback::encode_usb_invitation_preamble;
    use std::io::Write;
    use std::net::TcpStream;

    let control = Arc::new(AudioSharedControl::new());
    let mut core = JammerAudioCore::new(48000.0, test_library()).unwrap();
    let initial = core.stated.state().clone();

    let Destination::UsbLoopbackListen { listener } =
        Destination::usb_loopback_listen(0).unwrap()
    else {
        panic!("expected UsbLoopbackListen");
    };
    let port = listener.local_addr().unwrap().port();
    let sender = ScoreSender::open(
        control.clone(),
        Destination::UsbLoopbackListen { listener },
        initial,
    )
    .unwrap();

    // Run two full Score sessions sequentially against the same bound listener
    // without re-creating ScoreSender (simulating Score quit + Score restart).
    for session_idx in 0..2 {
        let deadline = Instant::now() + Duration::from_secs(8);
        let (mut window, invite) = PairingWindow::open(deadline, 1).unwrap();
        let (cert, secret) = invite.pairing_parts();
        let wire_invitation = json!({
            "version": 1,
            "certificate_der": cert.to_vec(),
            "pairing_secret": secret.to_vec(),
            "pairing_code": invite.display_code(),
            "staff_tuning": {
                "generator_cents": 700.0,
                "period_cents": 1200.0,
                "reference_frequency_hz": 293.6647679174076
            }
        })
        .to_string();
        let preamble = encode_usb_invitation_preamble(wire_invitation.as_bytes()).unwrap();

        let mut raw = TcpStream::connect(("127.0.0.1", port)).unwrap();
        raw.write_all(&preamble).unwrap();
        raw.flush().unwrap();

        let server = window.accept(raw, deadline).unwrap();
        let mut polling = server.into_polling().unwrap();
        let opened = score(json!({"op":"native_score_open", "muid": 0x223456 + session_idx}));
        let native_handle = opened["handle"].clone();

        let mut confirmed = false;
        let mut sent = false;
        let mut saw_note_off = false;
        while Instant::now() < deadline {
            core.process_controls(&control);
            polling.flush_pending().unwrap();
            if let Some(frame) = polling.poll_frame().unwrap() {
                let bytes: Vec<u8> = frame;
                let reply = score(json!({
                    "op": "native_score_receive",
                    "handle": native_handle,
                    "bytes": bytes,
                }));
                for out in reply["outgoing"].as_array().into_iter().flatten() {
                    let out_bytes: Vec<u8> = serde_json::from_value(out.clone()).unwrap();
                    polling.queue_frame(&out_bytes).unwrap();
                }
                if reply["snapshot"].is_object() && !confirmed {
                    let conf = score(json!({"op": "native_score_confirm", "handle": native_handle}));
                    for out in conf["outgoing"].as_array().into_iter().flatten() {
                        let out_bytes: Vec<u8> = serde_json::from_value(out.clone()).unwrap();
                        polling.queue_frame(&out_bytes).unwrap();
                    }
                    confirmed = true;
                }
                if let Some(events) = reply["events"].as_array() {
                    if events.iter().any(|e| e["kind"] == "note_off") {
                        saw_note_off = true;
                        break;
                    }
                }
            }
            if !sent && control.port_active.load(Ordering::Acquire) {
                assert!(confirmed);
                assert!(sender.status().contains(crate::score_link_strings::USB_READY));
                control.enqueue_note_on_2032(50, 0.8);
                control.enqueue_note_off_at(50, 3);
                sent = true;
            }
            thread::sleep(Duration::from_millis(1));
        }
        assert!(
            saw_note_off,
            "session {session_idx} did not deliver notes over USB loopback: {}",
            sender.status()
        );
        score(json!({"op": "native_score_close", "handle": native_handle}));
        // Simulate Score quitting cleanly: drop the paired socket.
        drop(polling);

        // Jammer must promptly leave Ready and return to Waiting on the same listener.
        let wait_deadline = Instant::now() + Duration::from_secs(4);
        while Instant::now() < wait_deadline {
            core.process_controls(&control);
            let status = sender.status();
            if status.contains(r#""state":"connecting""#)
                && status.contains(crate::score_link_strings::USB_WAITING)
            {
                break;
            }
            thread::sleep(Duration::from_millis(5));
        }
        let status = sender.status();
        assert!(
            status.contains(r#""state":"connecting""#)
                && status.contains(crate::score_link_strings::USB_WAITING),
            "after Score quit (session {session_idx}), expected connecting/waiting; got {status}"
        );
    }

    drop(sender);
}
