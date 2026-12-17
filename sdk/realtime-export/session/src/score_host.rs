// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Host-side socket lifecycle for an explicitly armed Score receive window.
//! Call from the desktop control path, never from an audio callback (RT-001).
//! The application owns the score identity, note-idle clock and voice cleanup.

use crate::score_tls::{PairingInvitation, PairingWindow, PollingPairedSocket};
use std::io;
use std::net::{Shutdown, SocketAddr, TcpListener, TcpStream};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

type AttemptResult = (PairingWindow, io::Result<PollingPairedSocket>);

struct Attempt {
    cancel: TcpStream,
    worker: JoinHandle<AttemptResult>,
}

/// Events for the host. Closed is terminal, including when transport fails.
/// Callers must stop held voices and discard their score session on closure.
pub enum ScoreHostEvent {
    Waiting,
    Frame(Vec<u8>),
    Closed,
}

pub struct ScoreHost {
    listener: Option<TcpListener>,
    window: Option<PairingWindow>,
    attempt: Option<Attempt>,
    peer: Option<PollingPairedSocket>,
    local_addr: SocketAddr,
    expires: Instant,
    attempt_timeout: Duration,
    closed: bool,
}

impl ScoreHost {
    /// Nothing listens until called. Bind to one explicitly selected address,
    /// never all interfaces. The invitation belongs to this window only.
    pub fn arm(
        address: SocketAddr,
        expires: Instant,
        attempts: u8,
        attempt_timeout: Duration,
    ) -> io::Result<(Self, PairingInvitation)> {
        if address.ip().is_unspecified() || address.ip().is_multicast() || attempt_timeout.is_zero()
        {
            return Err(io::ErrorKind::InvalidInput.into());
        }
        let (window, invitation) = PairingWindow::open(expires, attempts)?;
        let listener = TcpListener::bind(address)?;
        listener.set_nonblocking(true)?;
        let local_addr = listener.local_addr()?;
        Ok((
            Self {
                listener: Some(listener),
                window: Some(window),
                attempt: None,
                peer: None,
                local_addr,
                expires,
                attempt_timeout,
                closed: false,
            },
            invitation,
        ))
    }

    pub fn local_addr(&self) -> SocketAddr {
        self.local_addr
    }

    /// Stop immediately, including while an unauthenticated TCP peer is waiting.
    /// Shutting down the cloned descriptor wakes the worker without joining it
    /// on the control thread. It cannot publish a result after this instance closes.
    pub fn stop(&mut self) {
        self.closed = true;
        self.listener = None;
        if let Some(attempt) = self.attempt.take() {
            let _ = attempt.cancel.shutdown(Shutdown::Both);
        }
        self.window = None;
        self.peer = None;
    }

    /// Poll at most one application frame. A handshake runs on one worker;
    /// neither polling nor a stopped receive window waits for an unpaired peer.
    pub fn poll(&mut self) -> io::Result<ScoreHostEvent> {
        let result = self.poll_inner();
        if result.is_err() {
            self.stop();
        }
        result
    }

    fn poll_inner(&mut self) -> io::Result<ScoreHostEvent> {
        if self.closed || (self.peer.is_none() && Instant::now() >= self.expires) {
            self.stop();
            return Ok(ScoreHostEvent::Closed);
        }
        if self
            .attempt
            .as_ref()
            .is_some_and(|a| a.worker.is_finished())
        {
            let attempt = self.attempt.take().expect("checked for finished attempt");
            let (window, result) = attempt
                .worker
                .join()
                .map_err(|_| io::Error::other("Score handshake worker failed"))?;
            match result {
                Ok(peer) => {
                    // A paired listener admits no second peer. The invitation
                    // deadline no longer applies; the owner controls capture.
                    self.listener = None;
                    self.peer = Some(peer);
                }
                Err(_) if window.has_attempts() => self.window = Some(window),
                Err(_) => {
                    self.stop();
                    return Ok(ScoreHostEvent::Closed);
                }
            }
        }
        if let Some(peer) = &mut self.peer {
            peer.flush_pending()?;
            return Ok(match peer.poll_frame()? {
                Some(frame) => ScoreHostEvent::Frame(frame),
                None => ScoreHostEvent::Waiting,
            });
        }
        if self.attempt.is_some() {
            return Ok(ScoreHostEvent::Waiting);
        }
        let listener = self.listener.as_ref().expect("listener while pairing");
        match listener.accept() {
            Ok((socket, _)) => {
                socket.set_nonblocking(false)?;
                let cancel = socket.try_clone()?;
                let mut window = self.window.take().expect("window while pairing");
                let deadline = Instant::now()
                    .checked_add(self.attempt_timeout)
                    .unwrap_or(self.expires)
                    .min(self.expires);
                let worker = thread::Builder::new()
                    .name("score-tls-handshake".into())
                    .spawn(move || {
                        let result = window
                            .accept(socket, deadline)
                            .and_then(|s| s.into_polling());
                        (window, result)
                    })?;
                self.attempt = Some(Attempt { cancel, worker });
            }
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => {}
            Err(e) => return Err(e),
        }
        Ok(ScoreHostEvent::Waiting)
    }

    /// Queue a reply only for a paired peer; failure is terminal to avoid
    /// dropping a musical command silently. Calling before pairing changes nothing.
    pub fn reply(&mut self, frame: &[u8]) -> io::Result<()> {
        if self.closed || (self.peer.is_none() && Instant::now() >= self.expires) {
            self.stop();
            return Err(io::ErrorKind::NotConnected.into());
        }
        let peer = self.peer.as_mut().ok_or(io::ErrorKind::NotConnected)?;
        let result = peer.queue_frame(frame);
        if result.is_err() {
            self.stop();
        }
        result
    }
}

impl Drop for ScoreHost {
    fn drop(&mut self) {
        self.stop();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Read;

    fn soon() -> Instant {
        Instant::now() + Duration::from_secs(5)
    }

    fn host(expires: Instant, attempts: u8) -> (ScoreHost, PairingInvitation) {
        ScoreHost::arm(
            "127.0.0.1:0".parse().unwrap(),
            expires,
            attempts,
            Duration::from_secs(2),
        )
        .unwrap()
    }

    fn until_event(host: &mut ScoreHost) -> io::Result<ScoreHostEvent> {
        let deadline = soon();
        loop {
            match host.poll()? {
                ScoreHostEvent::Waiting => {
                    assert!(Instant::now() < deadline);
                    thread::sleep(Duration::from_millis(2));
                }
                event => return Ok(event),
            }
        }
    }

    #[test]
    fn a_paired_peer_can_exchange_frames_and_the_listener_is_closed() {
        let (mut host, invitation) = host(soon(), 2);
        assert_eq!(
            host.reply(b"not sent").unwrap_err().kind(),
            io::ErrorKind::NotConnected
        );
        let address = host.local_addr();
        let client = thread::spawn(move || {
            let socket = TcpStream::connect(address).unwrap();
            let mut socket = invitation.connect(socket, soon()).unwrap();
            socket.write_frame(soon(), b"note command").unwrap();
            socket.read_frame(soon()).unwrap()
        });
        let ScoreHostEvent::Frame(frame) = until_event(&mut host).unwrap() else {
            panic!("expected the authenticated command");
        };
        assert_eq!(frame, b"note command");
        assert!(TcpStream::connect_timeout(&address, Duration::from_millis(200)).is_err());
        host.reply(b"confirmed").unwrap();
        let mut terminal = until_event(&mut host);
        assert_eq!(client.join().unwrap(), b"confirmed");
        assert!(terminal.is_err());
        terminal = host.poll();
        assert!(matches!(terminal, Ok(ScoreHostEvent::Closed)));
    }

    #[test]
    fn consuming_the_invitation_removes_its_deadline_from_the_paired_peer() {
        let (mut host, invitation) = host(soon(), 2);
        let address = host.local_addr();
        let client = thread::spawn(move || {
            let mut peer = invitation.connect(TcpStream::connect(address).unwrap(), soon()).unwrap();
            peer.write_frame(soon(), b"before").unwrap();
            assert_eq!(peer.read_frame(soon()).unwrap(), b"after expiry");
            peer.write_frame(soon(), b"still paired").unwrap();
        });
        let ScoreHostEvent::Frame(first) = until_event(&mut host).unwrap() else {
            panic!("not paired");
        };
        assert_eq!(first, b"before");
        // Advance the invitation deadline without making the handshake race a timer.
        host.expires = Instant::now() - Duration::from_millis(1);
        assert!(matches!(host.poll().unwrap(), ScoreHostEvent::Waiting));
        host.reply(b"after expiry").unwrap();
        let ScoreHostEvent::Frame(second) = until_event(&mut host).unwrap() else {
            panic!("expired live session");
        };
        assert_eq!(second, b"still paired");
        client.join().unwrap();
    }

    #[test]
    fn stop_closes_listener_and_interrupts_pending_handshake() {
        let (mut host, _) = host(soon(), 2);
        let address = host.local_addr();
        let mut unpaired = TcpStream::connect(address).unwrap();
        unpaired
            .set_read_timeout(Some(Duration::from_secs(1)))
            .unwrap();
        let deadline = Instant::now() + Duration::from_secs(1);
        while host.attempt.is_none() {
            assert!(matches!(host.poll().unwrap(), ScoreHostEvent::Waiting));
            assert!(Instant::now() < deadline);
            thread::sleep(Duration::from_millis(2));
        }
        host.stop();
        assert!(matches!(host.poll().unwrap(), ScoreHostEvent::Closed));
        assert!(TcpStream::connect_timeout(&address, Duration::from_millis(200)).is_err());
        match unpaired.read(&mut [0]) {
            Ok(0) => (),
            Err(e) if e.kind() == io::ErrorKind::ConnectionReset => (),
            other => panic!("expected immediate closure, got {other:?}"),
        }
    }

    #[test]
    fn exhausted_attempts_and_expired_window_are_terminal() {
        let (mut exhausted, _) = host(soon(), 1);
        drop(TcpStream::connect(exhausted.local_addr()).unwrap());
        assert!(matches!(
            until_event(&mut exhausted).unwrap(),
            ScoreHostEvent::Closed
        ));
        let (mut expiring, _) = host(Instant::now() + Duration::from_millis(100), 2);
        assert!(matches!(
            until_event(&mut expiring).unwrap(),
            ScoreHostEvent::Closed
        ));
    }

    #[test]
    fn rejects_wildcard_interface() {
        assert!(ScoreHost::arm(
            "0.0.0.0:0".parse().unwrap(),
            soon(),
            2,
            Duration::from_secs(1)
        )
        .is_err());
        assert!(
            ScoreHost::arm("[::]:0".parse().unwrap(), soon(), 2, Duration::from_secs(1)).is_err()
        );
    }
}
