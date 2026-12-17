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
