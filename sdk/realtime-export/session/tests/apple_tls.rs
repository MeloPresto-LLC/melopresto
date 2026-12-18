// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
#![cfg(all(target_os = "macos", feature = "score-tls"))]

use melo_realtime_session::score_tls::PairingWindow;
use std::io::Write;
use std::net::TcpListener;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

#[test]
fn apple_client_checks_the_pin_before_offering_the_secret() {
    let probe = std::path::Path::new(env!("OUT_DIR")).join("apple-client-probe");
    assert!(Command::new("xcrun")
        .args([
            "swiftc",
            "src/score_tls/AppleClient.swift",
            "tests/AppleProbe.swift",
            "-o"
        ])
        .arg(&probe)
        .status()
        .unwrap()
        .success());

    for mismatch in [true, false] {
        let deadline = Instant::now() + Duration::from_secs(8);
        let (mut host, invite) = PairingWindow::open(deadline, 1).unwrap();
        let (_, other) = PairingWindow::open(deadline, 1).unwrap();
        let pin = if mismatch { &other } else { &invite };
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        listener.set_nonblocking(true).unwrap();
        let mut child = Command::new(&probe).stdin(Stdio::piped()).spawn().unwrap();
        // Keep the one-use secret out of process arguments and logs.
        let input = serde_json::json!({
            "port": listener.local_addr().unwrap().port(), "pin": pin.pairing_parts().0,
            "code": pin.display_code(), "secret": invite.pairing_parts().1, "mismatch": mismatch
        });
        child
            .stdin
            .take()
            .unwrap()
            .write_all(input.to_string().as_bytes())
            .unwrap();
        let socket = loop {
            if let Ok((socket, _)) = listener.accept() {
                break socket;
            }
            assert!(Instant::now() < deadline, "Apple client did not connect");
            std::thread::sleep(Duration::from_millis(5));
        };
        socket.set_nonblocking(false).unwrap();
        let result = host.accept(socket, deadline);
        if mismatch {
            assert!(result.is_err());
        } else {
            let mut paired = result.unwrap();
            assert_eq!(paired.read_frame(deadline).unwrap(), b"ping");
            paired.write_frame(deadline, b"pong").unwrap();
        }
        assert!(child.wait().unwrap().success());
    }
}
