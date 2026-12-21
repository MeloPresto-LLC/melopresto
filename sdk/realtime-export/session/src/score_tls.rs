// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! A bounded transport adapter for an opt-in Jammer/Score connection.
//!
//! Neither endpoint creates a listener, discovers a host, or generates musical
//! data. The application must own socket creation/cancellation and run this
//! adapter on its network worker, never on an audio callback or the UI thread.

#[cfg(not(target_os = "ios"))]
use rcgen::generate_simple_self_signed;
#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
use rustls::pki_types::{CertificateDer, ServerName};
#[cfg(not(target_os = "ios"))]
use rustls::pki_types::{PrivateKeyDer, PrivatePkcs8KeyDer};
use rustls::Connection;
#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
use rustls::{ClientConfig, ClientConnection, RootCertStore};
#[cfg(not(target_os = "ios"))]
use rustls::{ServerConfig, ServerConnection};
use std::collections::VecDeque;
use std::io;
use std::io::{Read, Write};
use std::net::TcpStream;
#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
use std::sync::Arc;
use std::time::{Duration, Instant};
#[cfg(not(target_os = "ios"))]
use subtle::ConstantTimeEq;
use zeroize::Zeroizing;

#[cfg(target_os = "ios")]
mod apple;

// On iOS with `score-tls` but not `score-usb` (Wi-Fi only, no rustls
// consumer at all — the Wi-Fi path there is `apple::Client`), these and
// `PairedTransport::Tls` are unreachable; `score-usb` is the mobile default
// (see the Jammer engine's `Cargo.toml`), so this combination is a
// deliberately narrow, non-shipping configuration.
#[cfg_attr(target_os = "ios", allow(dead_code))]
const TLS_NAME: &str = "score-pairing.invalid";
#[cfg_attr(target_os = "ios", allow(dead_code))]
const ALPN: &[u8] = b"melopresto-score/2";
const PAIRING_SECRET_BYTES: usize = 32;
const MAX_CERT_DER: usize = 4096;
const MAX_FRAME: usize = 16_384;
// Silence while the player is thinking is normal; missing authenticated
// transport traffic is not. Score's separate musical idle clock is unchanged.
const HEARTBEAT_INTERVAL: Duration = Duration::from_secs(2);
const PEER_TIMEOUT: Duration = Duration::from_secs(8);

// This certificate is a public key binding, not a network destination.
// The host socket is opened separately by the application.
pub struct PairingInvitation {
    certificate: Vec<u8>,
    secret: Zeroizing<[u8; PAIRING_SECRET_BYTES]>,
}

impl PairingInvitation {
    /// Both fields must reach the phone through a trusted out-of-band channel.
    pub fn from_parts(
        certificate: Vec<u8>,
        secret: [u8; PAIRING_SECRET_BYTES],
    ) -> io::Result<Self> {
        let secret = Zeroizing::new(secret);
        if certificate.is_empty() || certificate.len() > MAX_CERT_DER {
            return Err(invalid("invalid pairing certificate size"));
        }
        Ok(Self {
            certificate,
            secret,
        })
    }

    /// The six decimal digits Score displays for this window's certificate.
    /// This comparison supplements the TLS pin and never replaces it.
    #[cfg(not(target_os = "ios"))]
    pub fn display_code(&self) -> String {
        let hash = ring::digest::digest(&ring::digest::SHA256, self.certificate.as_ref());
        let prefix = u32::from_be_bytes(hash.as_ref()[..4].try_into().unwrap());
        format!("{:06}", prefix % 1_000_000)
    }

    /// Treat the secret as sensitive; never write the complete invitation to logs.
    pub fn pairing_parts(&self) -> (&[u8], &[u8; PAIRING_SECRET_BYTES]) {
        (self.certificate.as_ref(), &self.secret)
    }

    /// TLS *client* role over any already-connected stream, independent of
    /// which side dialed the TCP connection. The iOS usbmuxd USB tunnel
    /// needs exactly this: Jammer listens on a loopback socket and accepts
    /// the desktop's incoming usbmuxd-tunnelled connection, yet must still
    /// play the TLS client here (Score plays TLS server over that same
    /// tunnel, unchanged from the Wi-Fi case) — a role/direction split that
    /// Apple's `Network.framework` TLS integration does not expose a public
    /// API to request, which is why this rustls path (already used for
    /// every non-iOS dial) is also compiled for iOS behind `score-usb`,
    /// alongside the existing `apple::Client` Wi-Fi dial-out path.
    #[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
    pub fn connect(self, mut socket: TcpStream, deadline: Instant) -> io::Result<PairedSocket> {
        let mut pinned = RootCertStore::empty();
        pinned
            .add(CertificateDer::from(self.certificate.clone()))
            .map_err(other)?;
        let mut config = ClientConfig::builder_with_provider(provider())
            .with_protocol_versions(&[&rustls::version::TLS13])
            .map_err(other)?
            .with_root_certificates(pinned)
            .with_no_client_auth();
        config.alpn_protocols = vec![ALPN.to_vec()];
        config.resumption = rustls::client::Resumption::disabled();
        let name = ServerName::try_from(TLS_NAME).map_err(other)?;
        let client = ClientConnection::new(Arc::new(config), name).map_err(other)?;
        let mut connection = Connection::Client(client);
        handshake(&mut connection, &mut socket, deadline)?;
        let leaf = connection
            .peer_certificates()
            .and_then(|certs| certs.first());
        if leaf.map(AsRef::as_ref) != Some(self.certificate.as_slice()) {
            return Err(denied());
        }
        let mut stream = tls_stream(&mut connection, &mut socket, deadline);
        stream.write_all(self.secret.as_ref())?;
        stream.flush()?;
        let mut ack = [0u8; 1];
        stream.read_exact(&mut ack)?;
        if ack != [1] {
            return Err(denied());
        }
        Ok(PairedSocket {
            connection: PairedTransport::Tls { socket, connection },
            failed: false,
        })
    }
}

/// The desktop owns this state only while its pairing window is open.
#[cfg(not(target_os = "ios"))]
pub struct PairingWindow {
    config: Arc<ServerConfig>,
    secret: Zeroizing<[u8; PAIRING_SECRET_BYTES]>,
    expires: Instant,
    attempts_left: u8,
}

#[cfg(not(target_os = "ios"))]
impl PairingWindow {
    pub fn open(expires: Instant, attempts: u8) -> io::Result<(Self, PairingInvitation)> {
        if expires <= Instant::now() || attempts == 0 {
            return Err(invalid("invalid pairing window"));
        }
        let identity = generate_simple_self_signed(vec![TLS_NAME.to_owned()]).map_err(other)?;
        let mut secret = Zeroizing::new([0; PAIRING_SECRET_BYTES]);
        let provider = provider();
        provider
            .secure_random
            .fill(secret.as_mut())
            .map_err(|_| other("OS randomness unavailable"))?;
        let key = PrivateKeyDer::Pkcs8(PrivatePkcs8KeyDer::from(
            identity.signing_key.serialize_der(),
        ));
        let certificate = identity.cert.der().clone();
        let invite = PairingInvitation {
            certificate: certificate.to_vec(),
            secret: secret.clone(),
        };
        let mut config = ServerConfig::builder_with_provider(provider)
            .with_protocol_versions(&[&rustls::version::TLS13])
            .map_err(other)?
            .with_no_client_auth()
            .with_single_cert(vec![certificate], key)
            .map_err(other)?;
        config.alpn_protocols = vec![ALPN.to_vec()];
        config.send_tls13_tickets = 0;
        Ok((
            Self {
                config: Arc::new(config),
                secret,
                expires,
                attempts_left: attempts,
            },
            invite,
        ))
    }

    pub(crate) fn has_attempts(&self) -> bool {
        self.attempts_left > 0
    }

    /// Every accepted socket consumes a bounded attempt. Success burns the
    /// invitation before acknowledging it. The application supplies the
    /// smaller per-attempt deadline and must stop accepting after success.
    pub fn accept(&mut self, mut socket: TcpStream, deadline: Instant) -> io::Result<PairedSocket> {
        let deadline = deadline.min(self.expires);
        if self.attempts_left == 0 || deadline <= Instant::now() {
            return Err(denied());
        }
        self.attempts_left -= 1;
        let server = ServerConnection::new(self.config.clone()).map_err(other)?;
        let mut connection = Connection::Server(server);
        handshake(&mut connection, &mut socket, deadline)?;
        let mut stream = tls_stream(&mut connection, &mut socket, deadline);
        let mut offered = Zeroizing::new([0; PAIRING_SECRET_BYTES]);
        stream.read_exact(offered.as_mut())?;
        if !bool::from(offered.ct_eq(self.secret.as_ref())) || Instant::now() >= deadline {
            return Err(denied());
        }
        self.attempts_left = 0;
        self.secret.as_mut().fill(0);
        stream.write_all(&[1])?;
        stream.flush()?;
        Ok(PairedSocket {
            connection: PairedTransport::Tls { socket, connection },
            failed: false,
        })
    }
}

/// Which concrete backend carries this paired connection's TLS-protected
/// byte stream: the rustls client/server used by every non-iOS dial and,
/// behind `score-usb`, the iOS usbmuxd USB tunnel's accepted socket; or the
/// `Network.framework`-backed `apple::Client` used only for the iOS Wi-Fi
/// dial-out path. Both can be compiled into the same iOS build at once.
enum PairedTransport {
    #[cfg_attr(target_os = "ios", allow(dead_code))]
    Tls { socket: TcpStream, connection: Connection },
    #[cfg(target_os = "ios")]
    Apple(apple::Client),
}

/// Only a successfully paired connection can read or write a frame.
pub struct PairedSocket {
    connection: PairedTransport,
    failed: bool,
}

impl PairedSocket {
    /// Move the authenticated socket onto a regularly polled network worker.
    pub fn into_polling(self) -> io::Result<PollingPairedSocket> {
        if self.failed {
            return Err(io::ErrorKind::NotConnected.into());
        }
        // Refutable only on iOS, where `PairedTransport::Apple` also exists.
        #[allow(irrefutable_let_patterns)]
        if let PairedTransport::Tls { socket, .. } = &self.connection {
            socket.set_nonblocking(true)?;
        }
        let now = Instant::now();
        Ok(PollingPairedSocket {
            inner: self,
            send_queue: VecDeque::new(),
            send_bytes: 0,
            receive: Vec::with_capacity(2),
            last_received: now,
            last_output: now,
        })
    }

    #[cfg(not(target_os = "ios"))]
    pub fn read_frame(&mut self, deadline: Instant) -> io::Result<Vec<u8>> {
        self.frame_io(deadline, |stream| {
            let mut header = [0; 2];
            stream.read_exact(&mut header)?;
            let length = usize::from(u16::from_be_bytes(header));
            if length == 0 || length > MAX_FRAME {
                return Err(invalid("invalid paired frame size"));
            }
            let mut frame = vec![0; length];
            stream.read_exact(&mut frame)?;
            Ok(frame)
        })
    }

    #[cfg(not(target_os = "ios"))]
    pub fn write_frame(&mut self, deadline: Instant, frame: &[u8]) -> io::Result<()> {
        if frame.is_empty() || frame.len() > MAX_FRAME {
            return Err(invalid("invalid paired frame size"));
        }
        self.frame_io(deadline, |stream| {
            stream.write_all(&(frame.len() as u16).to_be_bytes())?;
            stream.write_all(frame)?;
            stream.flush()
        })
    }

    #[cfg(not(target_os = "ios"))]
    fn frame_io<T>(
        &mut self,
        deadline: Instant,
        f: impl FnOnce(&mut dyn Duplex) -> io::Result<T>,
    ) -> io::Result<T> {
        if self.failed {
            return Err(io::Error::new(
                io::ErrorKind::NotConnected,
                "paired socket closed",
            ));
        }
        if deadline <= Instant::now() {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "paired operation expired",
            ));
        }
        let PairedTransport::Tls { socket, connection } = &mut self.connection;
        let result = f(&mut tls_stream(connection, socket, deadline));
        if result.is_err() {
            // An error after a partial frame cannot safely be retried.
            self.failed = true;
            let PairedTransport::Tls { socket, .. } = &self.connection;
            let _ = socket.shutdown(std::net::Shutdown::Both);
        }
        result
    }
}

/// Small bounded queues for the host's nonblocking event loop. It is the
/// caller's job to close the socket and release notes on a terminal error.
pub struct PollingPairedSocket {
    inner: PairedSocket,
    send_queue: VecDeque<Vec<u8>>,
    send_bytes: usize,
    receive: Vec<u8>,
    last_received: Instant,
    last_output: Instant,
}

enum PairedRead {
    Pending,
    Heartbeat,
    Frame(Vec<u8>),
}

/// One raw-byte read attempt against whichever `PairedTransport` backs this
/// socket, kept free of any borrow on `self` so the boundary scan in
/// [`PollingPairedSocket::read_once`] can call back into `self` between
/// attempts.
enum ReadStep {
    Data(usize),
    Pending,
    /// The TLS record layer consumed raw bytes but produced no application
    /// data yet (rustls-backed transport only); try decoding again.
    Retry,
}

impl PollingPairedSocket {
    const MAX_QUEUED_BYTES: usize = 64 * 1024;
    const MAX_QUEUED_FRAMES: usize = 64;

    pub fn queue_frame(&mut self, frame: &[u8]) -> io::Result<()> {
        self.ensure_connected()?;
        if frame.is_empty() || frame.len() > MAX_FRAME {
            return Err(invalid("invalid paired frame size"));
        }
        let bytes = frame.len() + 2;
        if self.send_bytes + bytes > Self::MAX_QUEUED_BYTES
            || self.send_queue.len() >= Self::MAX_QUEUED_FRAMES
        {
            return Err(io::Error::new(
                io::ErrorKind::WouldBlock,
                "paired send queue full",
            ));
        }
        let mut encoded = Vec::with_capacity(bytes);
        encoded.extend_from_slice(&(frame.len() as u16).to_be_bytes());
        encoded.extend_from_slice(frame);
        self.send_queue.push_back(encoded);
        self.send_bytes += bytes;
        Ok(())
    }

    /// Send at most eight TLS writes per poll. Preserve queued frames and
    /// partial writes when the peer cannot receive yet.
    pub fn flush_pending(&mut self) -> io::Result<()> {
        self.flush_pending_at(Instant::now())
    }

    fn flush_pending_at(&mut self, now: Instant) -> io::Result<()> {
        self.ensure_connected()?;
        // If music or a previous control record is queued, drain it first.
        // At most one heartbeat is ever queued; it cannot crowd out music.
        let pending = self.has_pending_writes();
        if !pending && now.saturating_duration_since(self.last_output) >= HEARTBEAT_INTERVAL {
            self.send_queue.push_back(vec![0, 0]);
            self.send_bytes += 2;
        }
        if pending || !self.send_queue.is_empty() {
            self.last_output = now;
        }
        let result = self.flush_once();
        self.close_on_failure(result)
    }

    fn flush_once(&mut self) -> io::Result<()> {
        match &mut self.inner.connection {
            PairedTransport::Tls { socket, connection } => {
                for _ in 0..8 {
                    if !connection.wants_write() {
                        let Some(frame) = self.send_queue.pop_front() else {
                            break;
                        };
                        self.send_bytes -= frame.len();
                        connection.writer().write_all(&frame)?;
                    }
                    if connection.wants_write() {
                        match connection.write_tls(socket) {
                            Ok(0) => return Err(io::ErrorKind::WriteZero.into()),
                            Ok(_) => {}
                            Err(e) if e.kind() == io::ErrorKind::WouldBlock => break,
                            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                            Err(e) => return Err(e),
                        }
                    }
                }
                Ok(())
            }
            #[cfg(target_os = "ios")]
            PairedTransport::Apple(client) => {
                if client.writable()? {
                    if let Some(frame) = self.send_queue.pop_front() {
                        self.send_bytes -= frame.len();
                        client.send(&frame)?;
                    }
                }
                Ok(())
            }
        }
    }

    pub fn has_pending_writes(&self) -> bool {
        let busy = match &self.inner.connection {
            PairedTransport::Tls { connection, .. } => connection.wants_write(),
            #[cfg(target_os = "ios")]
            PairedTransport::Apple(client) => !client.writable().unwrap_or(false),
        };
        !self.send_queue.is_empty() || busy
    }

    /// Read at most one frame; an incomplete frame survives this poll. Never
    /// allocate using an unvalidated frame length.
    pub fn poll_frame(&mut self) -> io::Result<Option<Vec<u8>>> {
        self.poll_frame_at(Instant::now())
    }

    fn poll_frame_at(&mut self, now: Instant) -> io::Result<Option<Vec<u8>>> {
        self.ensure_connected()?;
        let incoming = self.read_once();
        match self.close_on_failure(incoming)? {
            PairedRead::Frame(frame) => {
                self.last_received = now;
                Ok(Some(frame))
            }
            PairedRead::Heartbeat => {
                self.last_received = now;
                Ok(None)
            }
            PairedRead::Pending
                if now.saturating_duration_since(self.last_received) >= PEER_TIMEOUT =>
            {
                self.close_on_failure(Err(io::Error::new(
                    io::ErrorKind::TimedOut,
                    "Paired connection stopped responding.",
                )))
            }
            PairedRead::Pending => Ok(None),
        }
    }

    fn ensure_connected(&self) -> io::Result<()> {
        if self.inner.failed {
            Err(io::ErrorKind::NotConnected.into())
        } else {
            Ok(())
        }
    }

    fn close_on_failure<T>(&mut self, result: io::Result<T>) -> io::Result<T> {
        if result.is_err() {
            self.inner.failed = true;
            // Refutable only on iOS, where `PairedTransport::Apple` also exists.
            #[allow(irrefutable_let_patterns)]
            if let PairedTransport::Tls { socket, .. } = &self.inner.connection {
                let _ = socket.shutdown(std::net::Shutdown::Both);
            }
        }
        result
    }

    /// The next frame-boundary byte count needed from `self.receive`, or a
    /// terminal `Heartbeat`/`Frame` result when enough is already buffered.
    fn next_boundary(&mut self) -> io::Result<Result<usize, PairedRead>> {
        if self.receive.len() < 2 {
            return Ok(Ok(2));
        }
        let n = usize::from(u16::from_be_bytes([self.receive[0], self.receive[1]]));
        if n == 0 {
            self.receive.clear();
            return Ok(Err(PairedRead::Heartbeat));
        }
        if n > MAX_FRAME {
            return Err(invalid("invalid paired frame size"));
        }
        if self.receive.len() == n + 2 {
            let decoded = self.receive[2..].to_vec();
            self.receive.clear();
            return Ok(Err(PairedRead::Frame(decoded)));
        }
        Ok(Ok(n + 2))
    }

    /// One raw read, kept free of any `self` borrow across the call so the
    /// boundary scan can still call back into `self` between attempts.
    fn read_step(
        connection: &mut PairedTransport,
        block: &mut [u8],
        may_read_socket: &mut bool,
    ) -> io::Result<ReadStep> {
        match connection {
            PairedTransport::Tls { socket, connection } => match connection.reader().read(block) {
                Ok(0) => Err(io::ErrorKind::UnexpectedEof.into()),
                Ok(n) => Ok(ReadStep::Data(n)),
                Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
                    if !*may_read_socket {
                        return Ok(ReadStep::Pending);
                    }
                    *may_read_socket = false;
                    match connection.read_tls(socket) {
                        Ok(0) => Err(io::ErrorKind::UnexpectedEof.into()),
                        Ok(_) => {
                            connection.process_new_packets().map_err(other)?;
                            Ok(ReadStep::Retry)
                        }
                        Err(e)
                            if matches!(
                                e.kind(),
                                io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
                            ) =>
                        {
                            Ok(ReadStep::Pending)
                        }
                        Err(e) => Err(e),
                    }
                }
                Err(e) => Err(e),
            },
            #[cfg(target_os = "ios")]
            PairedTransport::Apple(client) => match client.read(block) {
                Err(e) if e.kind() == io::ErrorKind::WouldBlock => Ok(ReadStep::Pending),
                Ok(0) => Err(io::ErrorKind::UnexpectedEof.into()),
                Ok(n) => Ok(ReadStep::Data(n)),
                Err(e) => Err(e),
            },
        }
    }

    fn read_once(&mut self) -> io::Result<PairedRead> {
        // Only meaningful for the `Tls` variant: at most one socket-level
        // TLS record pump per `read_once` call, so a peer with nothing new
        // to say yields `Pending` instead of spinning.
        let mut may_read_socket = true;
        loop {
            let expected = match self.next_boundary()? {
                Err(done) => return Ok(done),
                Ok(expected) => expected,
            };
            let mut block = [0u8; 4096];
            let count = (expected - self.receive.len()).min(block.len());
            match Self::read_step(&mut self.inner.connection, &mut block[..count], &mut may_read_socket)? {
                ReadStep::Data(n) => self.receive.extend_from_slice(&block[..n]),
                ReadStep::Pending => return Ok(PairedRead::Pending),
                ReadStep::Retry => {}
            }
        }
    }
}

#[cfg(not(target_os = "ios"))]
trait Duplex: Read + Write {}
#[cfg(not(target_os = "ios"))]
impl<T: Read + Write> Duplex for T {}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
fn provider() -> Arc<rustls::crypto::CryptoProvider> {
    // Ring is the prototype's cross-platform provider, not a shipping decision.
    #[allow(deprecated)]
    Arc::new(rustls::crypto::ring::default_provider())
}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
fn handshake(
    connection: &mut Connection,
    socket: &mut TcpStream,
    deadline: Instant,
) -> io::Result<()> {
    socket.set_nodelay(true)?;
    while connection.is_handshaking() {
        connection.complete_io(&mut DeadlineIo { socket, deadline })?;
    }
    if connection.alpn_protocol() != Some(ALPN) || Instant::now() >= deadline {
        return Err(denied());
    }
    Ok(())
}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
fn tls_stream<'a>(
    connection: &'a mut Connection,
    socket: &'a mut TcpStream,
    deadline: Instant,
) -> RoleStream<'a> {
    RoleStream {
        connection,
        io: DeadlineIo { socket, deadline },
    }
}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
struct RoleStream<'a> {
    connection: &'a mut Connection,
    io: DeadlineIo<'a>,
}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
impl Read for RoleStream<'_> {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        match self.connection {
            Connection::Client(client) => rustls::Stream::new(client, &mut self.io).read(buffer),
            Connection::Server(server) => rustls::Stream::new(server, &mut self.io).read(buffer),
        }
    }
}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
impl Write for RoleStream<'_> {
    fn write(&mut self, buffer: &[u8]) -> io::Result<usize> {
        match self.connection {
            Connection::Client(client) => rustls::Stream::new(client, &mut self.io).write(buffer),
            Connection::Server(server) => rustls::Stream::new(server, &mut self.io).write(buffer),
        }
    }

    fn flush(&mut self) -> io::Result<()> {
        match self.connection {
            Connection::Client(client) => rustls::Stream::new(client, &mut self.io).flush(),
            Connection::Server(server) => rustls::Stream::new(server, &mut self.io).flush(),
        }
    }
}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
struct DeadlineIo<'a> {
    socket: &'a mut TcpStream,
    deadline: Instant,
}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
impl DeadlineIo<'_> {
    fn remaining(&self) -> io::Result<Duration> {
        self.deadline
            .checked_duration_since(Instant::now())
            .filter(|d| !d.is_zero())
            .ok_or_else(|| io::Error::new(io::ErrorKind::TimedOut, "paired operation expired"))
    }
}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
impl Read for DeadlineIo<'_> {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        self.socket.set_read_timeout(Some(self.remaining()?))?;
        self.socket.read(buffer)
    }
}

#[cfg(any(not(target_os = "ios"), feature = "score-usb"))]
impl Write for DeadlineIo<'_> {
    fn write(&mut self, buffer: &[u8]) -> io::Result<usize> {
        self.socket.set_write_timeout(Some(self.remaining()?))?;
        self.socket.write(buffer)
    }

    fn flush(&mut self) -> io::Result<()> {
        self.remaining()?;
        self.socket.flush()
    }
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn denied() -> io::Error {
    io::Error::new(io::ErrorKind::PermissionDenied, "pairing not accepted")
}

// Always compiled: `PairedTransport::Tls`'s read/write arms in
// `PollingPairedSocket` call this unconditionally (every target has the
// `Tls` variant in scope, even on iOS without `score-usb`, where it is
// simply never constructed).
fn other(error: impl std::fmt::Display) -> io::Error {
    io::Error::other(error.to_string())
}

#[cfg(all(test, not(target_os = "ios")))]
mod tests {
    use super::*;
    use std::net::TcpListener;
    use std::thread;

    fn soon() -> Instant {
        Instant::now() + Duration::from_secs(3)
    }

    fn socket_pair() -> (TcpStream, TcpStream) {
        let listener = TcpListener::bind(("127.0.0.1", 0)).unwrap();
        let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        (client, listener.accept().unwrap().0)
    }

    fn duplicate(invite: &PairingInvitation) -> PairingInvitation {
        let (certificate, secret) = invite.pairing_parts();
        PairingInvitation::from_parts(certificate.to_vec(), *secret).unwrap()
    }

    #[test]
    fn authorized_frames_in_both_directions_and_invitation_is_single_use() {
        let (mut window, invitation) = PairingWindow::open(soon(), 4).unwrap();
        let duplicate = duplicate(&invitation);
        let (client, server) = socket_pair();
        let worker = thread::spawn(move || {
            let mut paired = window.accept(server, soon()).unwrap();
            assert_eq!(paired.read_frame(soon()).unwrap(), b"test frame");
            paired.write_frame(soon(), b"test reply").unwrap();
            window
        });
        let mut paired = invitation.connect(client, soon()).unwrap();
        assert!(paired.write_frame(soon(), &[]).is_err());
        assert!(paired.write_frame(soon(), &vec![0; MAX_FRAME + 1]).is_err());
        paired.write_frame(soon(), b"test frame").unwrap();
        assert_eq!(paired.read_frame(soon()).unwrap(), b"test reply");
        let mut window = worker.join().unwrap();

        let (client, server) = socket_pair();
        assert!(window.accept(server, soon()).is_err());
        assert!(duplicate.connect(client, soon()).is_err());
    }

    #[test]
    fn mismatched_certificate_and_pairing_secret_do_not_admit_application_frames() {
        let (mut window, correct) = PairingWindow::open(soon(), 3).unwrap();
        let (_, another) = PairingWindow::open(soon(), 3).unwrap();
        let (cert, secret) = correct.pairing_parts();
        let wrong_cert =
            PairingInvitation::from_parts(another.pairing_parts().0.to_vec(), *secret).unwrap();
        let mut changed = *secret;
        changed[0] ^= 1;
        let wrong_secret = PairingInvitation::from_parts(cert.to_vec(), changed).unwrap();

        for bad in [wrong_cert, wrong_secret] {
            let (client, server) = socket_pair();
            thread::scope(|s| {
                let check = s.spawn(|| assert!(window.accept(server, soon()).is_err()));
                assert!(bad.connect(client, soon()).is_err());
                check.join().unwrap();
            });
        }
        let (client, server) = socket_pair();
        thread::scope(|s| {
            let check = s.spawn(|| assert!(window.accept(server, soon()).is_ok()));
            assert!(correct.connect(client, soon()).is_ok());
            check.join().unwrap();
        });
    }

    #[test]
    fn polling_preserves_order_across_multiple_tls_records_and_bounds_queue() {
        let (mut window, invite) = PairingWindow::open(soon(), 2).unwrap();
        let (client, server) = socket_pair();
        let worker = thread::spawn(move || window.accept(server, soon()).unwrap());
        let mut sender = invite
            .connect(client, soon())
            .unwrap()
            .into_polling()
            .unwrap();
        let mut receiver = worker.join().unwrap().into_polling().unwrap();
        assert!(receiver.poll_frame().unwrap().is_none());
        let expected = [vec![1; MAX_FRAME], vec![2; MAX_FRAME], vec![3; MAX_FRAME]];
        for frame in &expected {
            sender.queue_frame(frame).unwrap();
        }
        assert_eq!(
            sender.queue_frame(&vec![4; MAX_FRAME]).unwrap_err().kind(),
            io::ErrorKind::WouldBlock
        );
        let deadline = soon();
        let mut frames = Vec::new();
        while frames.len() < expected.len() {
            assert!(Instant::now() < deadline);
            sender.flush_pending().unwrap();
            if let Some(frame) = receiver.poll_frame().unwrap() {
                frames.push(frame);
            }
            thread::yield_now();
        }
        assert_eq!(frames, expected);
        assert!(!sender.has_pending_writes());
        drop(sender);
        loop {
            assert!(Instant::now() < deadline);
            if receiver.poll_frame().is_err() {
                break;
            }
            thread::yield_now();
        }
        assert_eq!(
            receiver.queue_frame(b"after EOF").unwrap_err().kind(),
            io::ErrorKind::NotConnected
        );
    }

    #[test]
    fn idle_peers_exchange_hidden_heartbeats_and_detect_a_silent_peer() {
        let (mut window, invite) = PairingWindow::open(soon(), 2).unwrap();
        let (client, server) = socket_pair();
        let worker = thread::spawn(move || window.accept(server, soon()).unwrap());
        let mut sender = invite
            .connect(client, soon())
            .unwrap()
            .into_polling()
            .unwrap();
        let mut receiver = worker.join().unwrap().into_polling().unwrap();
        let start = Instant::now();
        let pulse = start + HEARTBEAT_INTERVAL;
        sender.flush_pending_at(pulse).unwrap();
        let deadline = soon();
        while receiver.last_received < pulse {
            assert!(Instant::now() < deadline, "heartbeat never arrived");
            assert!(
                receiver.poll_frame_at(pulse).unwrap().is_none(),
                "transport heartbeat must not appear as music"
            );
            thread::yield_now();
        }
        assert!(receiver
            .poll_frame_at(pulse + PEER_TIMEOUT - Duration::from_millis(1))
            .unwrap()
            .is_none());
        // Hold the real authenticated TCP peer open, but stop pumping it.
        let error = receiver.poll_frame_at(pulse + PEER_TIMEOUT).unwrap_err();
        assert_eq!(error.kind(), io::ErrorKind::TimedOut);
        assert_eq!(
            receiver.queue_frame(b"after timeout").unwrap_err().kind(),
            io::ErrorKind::NotConnected
        );
        drop(sender);
    }

    #[test]
    fn pairing_attempts_and_deadline_are_bounded() {
        let (mut window, correct) = PairingWindow::open(soon(), 1).unwrap();
        let (idle_client, server) = socket_pair();
        let started = Instant::now();
        assert!(window
            .accept(server, started + Duration::from_millis(80))
            .is_err());
        assert!(started.elapsed() < Duration::from_secs(2));
        drop(idle_client);
        let (_client, server) = socket_pair();
        assert!(window.accept(server, soon()).is_err());

        let expiration = Instant::now() + Duration::from_millis(30);
        let (mut window, _) = PairingWindow::open(expiration, 2).unwrap();
        thread::sleep(Duration::from_millis(40));
        let (client, server) = socket_pair();
        assert!(window.accept(server, soon()).is_err());
        assert!(correct.connect(client, soon()).is_err());
    }

    #[test]
    fn frame_read_timeout_does_not_leave_a_partially_read_connection_reusable() {
        let (mut window, invite) = PairingWindow::open(soon(), 2).unwrap();
        let (client, server) = socket_pair();
        let worker = thread::spawn(move || {
            let mut paired = window.accept(server, soon()).unwrap();
            let start = Instant::now();
            assert!(paired
                .read_frame(start + Duration::from_millis(80))
                .is_err());
            assert!(start.elapsed() < Duration::from_secs(2));
            assert_eq!(
                paired.read_frame(soon()).err().unwrap().kind(),
                io::ErrorKind::NotConnected
            );
        });
        let _keep_open = invite.connect(client, soon()).unwrap();
        worker.join().unwrap();
    }
}
