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

use std::io;
use std::net::{TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::thread;
use std::time::{Duration, Instant};

/// The fixed loopback port Jammer listens on for the `usbmuxd` tunnel.
/// MeloPresto Score's `usbmux::ProbeOptions::port` must match this exactly.
pub const USBMUX_LOOPBACK_PORT: u16 = 49_283;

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
}
