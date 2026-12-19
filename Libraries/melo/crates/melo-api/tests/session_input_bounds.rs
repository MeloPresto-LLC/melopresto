// SPDX-FileCopyrightText: 2026 MeloPresto LLC
// SPDX-License-Identifier: Apache-2.0

use melo_api::{sysex8_encode_bytes, MidiSysex8Decoder, NativeMidiCi};
use melo_midi::SYSEX8_SESSION_PAYLOAD_CAPACITY;

#[test]
fn discovery_rejects_invalid_envelopes_and_accepts_packet_splits() {
    let mut seed = 0x5eed_0001u32;
    for index in 0..1024 {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        let source = NativeMidiCi::development(1024 + (seed & 0x00ff_ffff), true).unwrap();
        let mut receiver = NativeMidiCi::development(456, false).unwrap();
        let discovery = source.begin().unwrap();
        let mut invalid = discovery.clone();
        invalid[1] |= 0x0f; // SysEx7 carries at most six bytes per packet.
        assert!(receiver.receive(&invalid).is_err());
        let end = discovery.len() - 1 - index % 7;
        let error = receiver.receive(&discovery[..end]).err().unwrap();
        assert_eq!(error.code_text(), "midi.ci_stream.misaligned");

        let split = 8 * (index % (discovery.len() / 8));
        assert!(receiver
            .receive(&discovery[..split])
            .unwrap()
            .outgoing
            .is_empty());
        let reply = receiver.receive(&discovery[split..]).unwrap();
        assert_eq!(reply.outgoing.len(), 1);
        assert!(reply.outgoing[0].len() <= 256);
        assert!(!reply.profile_enabled && reply.definition.is_none());
    }
    let mut receiver = NativeMidiCi::development(456, false).unwrap();
    for size in [65_537, 65_544, 131_072] {
        let error = receiver.receive(&vec![0; size]).err().unwrap();
        assert_eq!(error.code_text(), "midi.ci_stream.too_large");
    }
}

#[test]
fn session_reassembly_accepts_the_limit_and_resets_on_one_byte_overflow() {
    let mut decoder = MidiSysex8Decoder::default();
    let body = vec![42; SYSEX8_SESSION_PAYLOAD_CAPACITY];
    let mut packets = sysex8_encode_bytes(&body, 0, 1).unwrap();
    assert_eq!(packets.len(), 4096);
    assert_eq!(decoder.receive(&packets.concat()).unwrap(), [body]);

    // Keep the full payload open, then terminate with one additional byte.
    packets.last_mut().unwrap()[1] = 0x2e;
    assert!(decoder.receive(&packets.concat()).unwrap().is_empty());
    let mut last = sysex8_encode_bytes(&[7], 0, 1).unwrap().concat();
    last[1] = 0x32;
    let error = decoder.receive(&last).unwrap_err();
    assert_eq!(error.code_text(), "midi.queue.full");
    assert_eq!(error.fields_json(), r#"{"max":53248}"#);
    last[1] = 0x02;
    assert_eq!(decoder.receive(&last).unwrap(), [vec![7]]);
}
