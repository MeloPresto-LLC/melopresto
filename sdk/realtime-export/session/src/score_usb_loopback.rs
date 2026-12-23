// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! The iOS side of the `usbmuxd` tunnel (architecture proposal §3 Option B,
//! §5.1; MeloPresto Score's own `src/engraving/melo/score-usb/src/usbmux.rs`).
//!
//! Jammer binds a loopback TCP listener; the phone's `usbmuxd` daemon
//! multiplexes that local port over the USB cable so the desktop's own
//! `usbmuxd` can reach it with an ordinary `Connect` RPC, without any
//! Bonjour/mDNS advertisement (there is none over USB). **MeloPresto Score
//! still generates the pairing invitation and plays the TLS *server* role,
//! exactly as it does over Wi-Fi** (`melo_score_link_usb_arm` adopts the
//! already-connected `usbmuxd` socket and "runs the unchanged TLS 1.3 +
//! pairing-secret server handshake", per Score's `usb-transport-backend.md`
//! §1) — only the socket's origin changes. Jammer is therefore still the
//! TLS *client* here, even though it is the TCP listener/acceptor: once a
//! connection arrives, the caller hands the accepted stream to the same
//! `PairingInvitation::connect` the Wi-Fi path already uses.
//!
//! `USBMUX_LOOPBACK_PORT` is the one new fact this module adds to the
//! shipping protocol: a fixed port Score's `usbmux::ProbeOptions::port`
//! must be set to, since there is no USB-side rendezvous to discover an
//! ephemeral one. Chosen from the IANA dynamic/private port range
//! (49152-65535) specifically so it does not collide with a well-known or
//! commonly-registered service.

use std::io::{self, Read};
use std::net::{TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::thread;
use std::time::{Duration, Instant};

/// The fixed loopback port Jammer listens on for the `usbmuxd` tunnel.
/// MeloPresto Score's `usbmux::ProbeOptions::port` must match this exactly.
pub const USBMUX_LOOPBACK_PORT: u16 = 49_283;

/// Wire magic prefix for the plaintext USB invitation preamble sent by
/// MeloPresto Score on the `usbmuxd` TCP stream immediately before the
/// TLS 1.3 handshake (`b"MPUI"`, 0x4D 0x50 0x55 0x49).
pub const USB_INVITATION_PREAMBLE_MAGIC: [u8; 4] = *b"MPUI";

/// Wire version byte for the USB invitation preamble.
pub const USB_INVITATION_PREAMBLE_VERSION: u8 = 0x01;

/// Fixed byte length of the preamble header: 4-byte magic + 1-byte version +
/// 4-byte big-endian payload length.
pub const USB_INVITATION_PREAMBLE_HEADER_LEN: usize = 9;

/// Maximum permitted byte length of the UTF-8 JSON invitation payload in the
/// preamble.
pub const USB_INVITATION_PREAMBLE_MAX_LEN: usize = 65_536;

/// Bounded read timeout for receiving the complete USB invitation preamble
/// after a connection arrives on `127.0.0.1:49283`.
pub const USB_INVITATION_PREAMBLE_READ_TIMEOUT: Duration = Duration::from_secs(5);

/// Encodes a UTF-8 USB invitation payload into the `MPUI` v1 length-prefixed
/// wire preamble (`b"MPUI" || 0x01 || u32_be(len) || payload`).
pub fn encode_usb_invitation_preamble(payload: &[u8]) -> io::Result<Vec<u8>> {
    if payload.is_empty() || payload.len() > USB_INVITATION_PREAMBLE_MAX_LEN {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "USB invitation preamble payload length out of range",
        ));
    }
    let mut framed = Vec::with_capacity(USB_INVITATION_PREAMBLE_HEADER_LEN + payload.len());
    framed.extend_from_slice(&USB_INVITATION_PREAMBLE_MAGIC);
    framed.push(USB_INVITATION_PREAMBLE_VERSION);
    framed.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    framed.extend_from_slice(payload);
    Ok(framed)
}

fn parse_preamble_header(header: &[u8; USB_INVITATION_PREAMBLE_HEADER_LEN]) -> io::Result<usize> {
    if header[0..4] != USB_INVITATION_PREAMBLE_MAGIC {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "invalid USB invitation preamble magic",
        ));
    }
    if header[4] != USB_INVITATION_PREAMBLE_VERSION {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "unsupported USB invitation preamble version",
        ));
    }
    let len = u32::from_be_bytes([header[5], header[6], header[7], header[8]]) as usize;
    if len == 0 || len > USB_INVITATION_PREAMBLE_MAX_LEN {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "invalid USB invitation preamble length",
        ));
    }
    Ok(len)
}

/// Reads and validates one `MPUI` v1 length-prefixed UTF-8 USB invitation
/// preamble from `reader`.
pub fn read_usb_invitation_preamble<R: Read>(reader: &mut R) -> io::Result<String> {
    let mut header = [0u8; USB_INVITATION_PREAMBLE_HEADER_LEN];
    reader.read_exact(&mut header)?;
    let len = parse_preamble_header(&header)?;
    let mut payload = vec![0u8; len];
    reader.read_exact(&mut payload)?;
    String::from_utf8(payload).map_err(|_| {
        io::Error::new(
            io::ErrorKind::InvalidData,
            "USB invitation preamble is not valid UTF-8",
        )
    })
}

fn read_exact_cancellable(
    stream: &mut TcpStream,
    buf: &mut [u8],
    cancel: &AtomicBool,
    deadline: Instant,
) -> io::Result<bool> {
    let mut offset = 0;
    while offset < buf.len() {
        if cancel.load(Ordering::Acquire) {
            return Ok(false);
        }
        let Some(remaining) = deadline.checked_duration_since(Instant::now()) else {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "USB invitation preamble timed out",
            ));
        };
        if remaining.is_zero() {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "USB invitation preamble timed out",
            ));
        }
        let slice_timeout = remaining.min(Duration::from_millis(50));
        stream.set_read_timeout(Some(slice_timeout))?;
        match stream.read(&mut buf[offset..]) {
            Ok(0) => {
                return Err(io::Error::new(
                    io::ErrorKind::UnexpectedEof,
                    "USB invitation preamble truncated",
                ));
            }
            Ok(n) => offset += n,
            Err(e)
                if matches!(
                    e.kind(),
                    io::ErrorKind::WouldBlock
                        | io::ErrorKind::TimedOut
                        | io::ErrorKind::Interrupted
                ) =>
            {
                continue;
            }
            Err(e) => return Err(e),
        }
    }
    Ok(true)
}

/// Reads one `MPUI` v1 USB invitation preamble from an accepted loopback
/// `TcpStream` within a total bounded `timeout`, returning `Ok(None)` if
/// `cancel` is signalled first.
pub fn read_usb_invitation_preamble_cancellable(
    stream: &mut TcpStream,
    cancel: &AtomicBool,
    timeout: Duration,
) -> io::Result<Option<String>> {
    let deadline = Instant::now() + timeout;
    let mut header = [0u8; USB_INVITATION_PREAMBLE_HEADER_LEN];
    if !read_exact_cancellable(stream, &mut header, cancel, deadline)? {
        return Ok(None);
    }
    let len = parse_preamble_header(&header)?;
    let mut payload = vec![0u8; len];
    if !read_exact_cancellable(stream, &mut payload, cancel, deadline)? {
        return Ok(None);
    }
    let _ = stream.set_read_timeout(None);
    let json = String::from_utf8(payload).map_err(|_| {
        io::Error::new(
            io::ErrorKind::InvalidData,
            "USB invitation preamble is not valid UTF-8",
        )
    })?;
    Ok(Some(json))
}

/// Binds `127.0.0.1:port`. Production callers pass [`USBMUX_LOOPBACK_PORT`];
/// tests pass `0` (an OS-assigned ephemeral port) so parallel test runs never
/// contend for one fixed port. Split from [`accept_usbmux_loopback`] so a
/// caller — or a test — learns the bound port before anything tries to
/// connect to it.
pub fn bind_usbmux_loopback(port: u16) -> io::Result<TcpListener> {
    let listener = TcpListener::bind(("127.0.0.1", port))?;
    listener.set_nonblocking(true)?;
    Ok(listener)
}

/// Accepts the one incoming connection Score's `usbmuxd` `Connect` RPC
/// tunnels through, or `Ok(None)` if `cancel` is set or `timeout` elapses
/// first.
pub fn accept_usbmux_loopback(
    listener: &TcpListener,
    cancel: &AtomicBool,
    timeout: Duration,
) -> io::Result<Option<TcpStream>> {
    let deadline = Instant::now() + timeout;
    while !cancel.load(Ordering::Acquire) {
        match listener.accept() {
            Ok((stream, _)) => {
                stream.set_nonblocking(false)?;
                return Ok(Some(stream));
            }
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
                if Instant::now() >= deadline {
                    return Ok(None);
                }
                thread::sleep(Duration::from_millis(5));
            }
            Err(e) => return Err(e),
        }
    }
    Ok(None)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_fixed_port_is_in_the_iana_dynamic_private_range() {
        assert!((49_152..=65_535).contains(&USBMUX_LOOPBACK_PORT));
    }

    #[test]
    fn accepts_a_real_loopback_connection_and_the_client_sees_the_same_bytes_it_sent() {
        use std::io::{Read, Write};
        let listener = bind_usbmux_loopback(0).unwrap();
        let port = listener.local_addr().unwrap().port();
        let cancel = AtomicBool::new(false);
        let accept = thread::spawn(move || accept_usbmux_loopback(&listener, &cancel, Duration::from_secs(2)));
        let mut client = TcpStream::connect(("127.0.0.1", port)).unwrap();
        client.write_all(b"hello from Score's usbmuxd tunnel").unwrap();

        let mut server = accept.join().unwrap().unwrap().unwrap();
        let mut buf = [0u8; 33];
        server.read_exact(&mut buf).unwrap();
        assert_eq!(&buf, b"hello from Score's usbmuxd tunnel");
    }

    #[test]
    fn cancellation_returns_none_promptly_rather_than_waiting_out_the_timeout() {
        let listener = bind_usbmux_loopback(0).unwrap();
        let cancel = AtomicBool::new(true);
        let result = accept_usbmux_loopback(&listener, &cancel, Duration::from_secs(30));
        assert!(result.unwrap().is_none());
    }

    #[test]
    fn a_timeout_with_no_connection_returns_none_rather_than_erroring() {
        let listener = bind_usbmux_loopback(0).unwrap();
        let cancel = AtomicBool::new(false);
        let result = accept_usbmux_loopback(&listener, &cancel, Duration::from_millis(50));
        assert!(result.unwrap().is_none());
    }

    #[test]
    fn preamble_encode_and_read_round_trip_with_exact_mpui_v1_wire_bytes() {
        let payload = br#"{"version":1,"certificate_der":[1,2],"pairing_secret":[0],"pairing_code":"000000"}"#;
        let wire = encode_usb_invitation_preamble(payload).unwrap();
        assert_eq!(&wire[0..4], b"MPUI");
        assert_eq!(wire[4], 0x01);
        assert_eq!(
            u32::from_be_bytes([wire[5], wire[6], wire[7], wire[8]]) as usize,
            payload.len()
        );
        assert_eq!(&wire[9..], payload);

        let decoded = read_usb_invitation_preamble(&mut &wire[..]).unwrap();
        assert_eq!(decoded.as_bytes(), payload);
    }

    #[test]
    fn preamble_rejects_invalid_magic_version_length_truncation_and_bad_utf8() {
        // Empty and oversized encodes are refused.
        assert!(encode_usb_invitation_preamble(&[]).is_err());
        assert!(encode_usb_invitation_preamble(&vec![b'a'; USB_INVITATION_PREAMBLE_MAX_LEN + 1]).is_err());

        // Wrong magic.
        let mut bad_magic = encode_usb_invitation_preamble(b"{}").unwrap();
        bad_magic[0] = b'X';
        assert_eq!(
            read_usb_invitation_preamble(&mut &bad_magic[..]).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );

        // Wrong version.
        let mut bad_version = encode_usb_invitation_preamble(b"{}").unwrap();
        bad_version[4] = 0x02;
        assert_eq!(
            read_usb_invitation_preamble(&mut &bad_version[..]).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );

        // Zero payload length.
        let zero_len = [b'M', b'P', b'U', b'I', 0x01, 0, 0, 0, 0];
        assert_eq!(
            read_usb_invitation_preamble(&mut &zero_len[..]).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );

        // Oversized payload length (> 65536).
        let mut oversized = [b'M', b'P', b'U', b'I', 0x01, 0, 0, 0, 0];
        oversized[5..9].copy_from_slice(&((USB_INVITATION_PREAMBLE_MAX_LEN as u32) + 1).to_be_bytes());
        assert_eq!(
            read_usb_invitation_preamble(&mut &oversized[..]).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );

        // Truncated header and truncated payload.
        assert_eq!(
            read_usb_invitation_preamble(&mut &b"MPUI\x01"[..]).unwrap_err().kind(),
            io::ErrorKind::UnexpectedEof
        );
        let valid = encode_usb_invitation_preamble(b"{\"hello\":1}").unwrap();
        assert_eq!(
            read_usb_invitation_preamble(&mut &valid[..valid.len() - 2]).unwrap_err().kind(),
            io::ErrorKind::UnexpectedEof
        );

        // Invalid UTF-8 payload.
        let invalid_utf8 = encode_usb_invitation_preamble(&[0xFF, 0xFE, 0xFD]).unwrap();
        assert_eq!(
            read_usb_invitation_preamble(&mut &invalid_utf8[..]).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }

    #[test]
    fn cancellable_preamble_read_times_out_cleanly_on_stalled_peer() {
        let listener = bind_usbmux_loopback(0).unwrap();
        let port = listener.local_addr().unwrap().port();
        let cancel = AtomicBool::new(false);
        let accept = thread::spawn(move || {
            let mut stream = accept_usbmux_loopback(&listener, &cancel, Duration::from_secs(2))
                .unwrap()
                .unwrap();
            read_usb_invitation_preamble_cancellable(&mut stream, &cancel, Duration::from_millis(120))
        });
        let _silent_peer = TcpStream::connect(("127.0.0.1", port)).unwrap();
        let err = accept.join().unwrap().unwrap_err();
        assert_eq!(err.kind(), io::ErrorKind::TimedOut);
    }

    #[cfg(not(target_os = "ios"))]
    #[test]
    fn loopback_listener_reads_mpui_preamble_and_completes_tls_handshake_on_same_stream() {
        use crate::score_tls::{PairingInvitation, PairingWindow};
        use std::io::Write;

        let listener = bind_usbmux_loopback(0).unwrap();
        let port = listener.local_addr().unwrap().port();
        let cancel = AtomicBool::new(false);

        let jammer = thread::spawn(move || {
            let mut stream = accept_usbmux_loopback(&listener, &cancel, Duration::from_secs(3))
                .unwrap()
                .unwrap();
            let json = read_usb_invitation_preamble_cancellable(
                &mut stream,
                &cancel,
                USB_INVITATION_PREAMBLE_READ_TIMEOUT,
            )
            .unwrap()
            .unwrap();
            let parsed: serde_json::Value = serde_json::from_str(&json).unwrap();
            let cert: Vec<u8> = parsed["certificate_der"]
                .as_array()
                .unwrap()
                .iter()
                .map(|v| v.as_u64().unwrap() as u8)
                .collect();
            let secret: [u8; 32] = parsed["pairing_secret"]
                .as_array()
                .unwrap()
                .iter()
                .map(|v| v.as_u64().unwrap() as u8)
                .collect::<Vec<_>>()
                .try_into()
                .unwrap();
            let invitation = PairingInvitation::from_parts(cert, secret).unwrap();
            let mut paired = invitation
                .connect(stream, Instant::now() + Duration::from_secs(3))
                .unwrap();
            paired
                .write_frame(Instant::now() + Duration::from_secs(3), b"hello-over-usb")
                .unwrap();
            paired
                .read_frame(Instant::now() + Duration::from_secs(3))
                .unwrap()
        });

        let deadline = Instant::now() + Duration::from_secs(5);
        let (mut window, invite) = PairingWindow::open(deadline, 1).unwrap();
        let (cert, secret) = invite.pairing_parts();
        let invitation_json = serde_json::json!({
            "version": 1,
            "certificate_der": cert.to_vec(),
            "pairing_secret": secret.to_vec(),
            "pairing_code": invite.display_code(),
            "staff_tuning": {
                "generator_cents": 700.0,
                "period_cents": 1200.0,
                "reference_frequency_hz": 293.6647679174076,
            }
        })
        .to_string();
        let preamble = encode_usb_invitation_preamble(invitation_json.as_bytes()).unwrap();

        let mut score_stream = TcpStream::connect(("127.0.0.1", port)).unwrap();
        score_stream.write_all(&preamble).unwrap();
        score_stream.flush().unwrap();

        let mut server = window.accept(score_stream, deadline).unwrap();
        let from_jammer = server.read_frame(deadline).unwrap();
        assert_eq!(from_jammer, b"hello-over-usb");
        server.write_frame(deadline, b"score-usb-ready").unwrap();

        let from_score = jammer.join().unwrap();
        assert_eq!(from_score, b"score-usb-ready");
    }
}
