// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Control-plane handshake for the opt-in Jammer/Score link, layered over the
//! paired TLS transport in [`crate::score_tls`].
//!
//! This is deliberately a private, non-MIDI framing: the link's own identity,
//! protocol version and pairing bookkeeping must never depend on a MIDI-CI
//! manufacturer/profile identity (the existing note-data transport uses the
//! MIDI Association's reserved "development" SysEx ID, which is not a
//! shipping identity; that is a separate, pre-existing risk tracked outside
//! this module, not something this module relies on or routes around).
//!
//! Three things live here that [`crate::score_tls`] does not provide:
//! 1. A `Hello` exchanged first on every connection, carrying the link's own
//!    protocol version (independent of the MeloPresto(TM) Music System
//!    major.minor and of the MIDI-CI transport) and a display name.
//! 2. A short, human-comparable pairing code derived from both peers'
//!    already-exchanged TLS identities, for the "Score shows a code, the
//!    user confirms it once" flow — no secret has to travel out of band.
//! 3. A storage-agnostic record of devices the user has already confirmed,
//!    so a later reconnect can skip the code confirmation. This crate never
//!    touches disk or an OS keychain; host apps persist the opaque bytes
//!    from [`PairedDeviceRegistry::to_bytes`] wherever they already store
//!    settings.

use ring::rand::{SecureRandom, SystemRandom};
use serde::{Deserialize, Serialize};
use std::cell::Cell;
use std::io;
use std::time::{Duration, Instant};
use subtle::ConstantTimeEq;

/// The link's own protocol version. Bump this when the handshake, pairing
/// code derivation, or framing changes in a way either side must detect.
pub const LINK_PROTOCOL_VERSION: u16 = 1;
/// The oldest peer link-protocol version this side still negotiates with.
/// `pub` so the 2x2 Jammer-by-Score compatibility contract
/// (`tests/compatibility_2x2.rs`, `docs/RELEASE.md`) can exercise it
/// directly instead of duplicating the number.
pub const MIN_SUPPORTED_LINK_PROTOCOL_VERSION: u16 = 1;

/// A session stays open while idle; this is the default in req. (e) — 30
/// minutes since the last application activity, distinct from the transport
/// heartbeat/liveness timeout in [`crate::score_tls`].
pub const DEFAULT_IDLE_TIMEOUT: Duration = Duration::from_secs(30 * 60);

const MAX_HELLO_BYTES: usize = 512;
const MAX_DEVICE_NAME_CHARS: usize = 64;
const MAX_REGISTRY_BYTES: usize = 64 * 1024;
const PAIRING_CODE_MODULUS: u32 = 1_000_000; // 6 digits, left-zero-padded by the UI.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Role {
    Score,
    Jammer,
}

#[derive(Debug, Clone)]
pub struct Hello {
    pub link_protocol_version: u16,
    pub role: Role,
    pub device_name: String,
}

#[derive(Debug, PartialEq, Eq)]
pub enum DecodeError {
    InvalidSize,
    Malformed,
}

#[derive(Serialize, Deserialize)]
struct HelloWire {
    pv: u16,
    role: String,
    name: String,
}

pub fn encode_hello(hello: &Hello) -> Vec<u8> {
    let wire = HelloWire {
        pv: hello.link_protocol_version,
        role: match hello.role {
            Role::Score => "score",
            Role::Jammer => "jammer",
        }
        .to_string(),
        name: hello.device_name.chars().take(MAX_DEVICE_NAME_CHARS).collect(),
    };
    serde_json::to_vec(&wire).expect("Hello always serializes")
}

pub fn decode_hello(bytes: &[u8]) -> Result<Hello, DecodeError> {
    if bytes.is_empty() || bytes.len() > MAX_HELLO_BYTES {
        return Err(DecodeError::InvalidSize);
    }
    let wire: HelloWire = serde_json::from_slice(bytes).map_err(|_| DecodeError::Malformed)?;
    let role = match wire.role.as_str() {
        "score" => Role::Score,
        "jammer" => Role::Jammer,
        _ => return Err(DecodeError::Malformed),
    };
    Ok(Hello {
        link_protocol_version: wire.pv,
        role,
        device_name: wire.name.chars().take(MAX_DEVICE_NAME_CHARS).collect(),
    })
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum VersionCompatibility {
    Compatible,
    /// The remote peer's link protocol is older than this side supports.
    PeerTooOld,
    /// The remote peer's link protocol is newer; this side needs an update.
    LocalTooOld,
}

/// `local_version` is normally [`LINK_PROTOCOL_VERSION`]; it is a parameter
/// so tests (and a future side migrating versions) don't have to patch a
/// constant to exercise both directions.
pub fn check_compatibility(local_version: u16, peer_version: u16) -> VersionCompatibility {
    if peer_version < MIN_SUPPORTED_LINK_PROTOCOL_VERSION {
        VersionCompatibility::PeerTooOld
    } else if peer_version > local_version {
        VersionCompatibility::LocalTooOld
    } else {
        VersionCompatibility::Compatible
    }
}

/// A short, human-comparable code derived from both sides' already-exchanged
/// TLS identities (e.g. certificate DER bytes). Order-independent, so either
/// side computes the same code by passing `(own_identity, peer_identity)` or
/// `(peer_identity, own_identity)`. Nothing secret has to travel out of band
/// to produce it — only its on-screen confirmation authorizes pinning.
pub fn pairing_code(identity_a: &[u8], identity_b: &[u8]) -> u32 {
    let (first, second) = if identity_a <= identity_b {
        (identity_a, identity_b)
    } else {
        (identity_b, identity_a)
    };
    let mut buffer = Vec::with_capacity(first.len() + second.len() + 8);
    buffer.extend_from_slice(&(first.len() as u32).to_be_bytes());
    buffer.extend_from_slice(first);
    buffer.extend_from_slice(&(second.len() as u32).to_be_bytes());
    buffer.extend_from_slice(second);
    let hash = ring::digest::digest(&ring::digest::SHA256, &buffer);
    let bytes = hash.as_ref();
    let value = u32::from_be_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]);
    value % PAIRING_CODE_MODULUS
}

/// A fresh, unguessable long-lived credential issued to a device once its
/// pairing code is confirmed, so a later reconnect can skip confirmation.
pub fn generate_device_token() -> io::Result<[u8; 32]> {
    let rng = SystemRandom::new();
    let mut token = [0u8; 32];
    rng.fill(&mut token)
        .map_err(|_| io::Error::other("OS randomness unavailable"))?;
    Ok(token)
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct PairedDevice {
    pub token: [u8; 32],
    pub name: String,
    pub paired_at_epoch_seconds: u64,
}

/// Storage-agnostic record of confirmed devices. This crate never touches
/// disk, UserDefaults, the Keychain, or EncryptedSharedPreferences — the
/// host app persists [`to_bytes`](Self::to_bytes) wherever it already keeps
/// settings and reloads it with [`from_bytes`](Self::from_bytes).
#[derive(Debug, Serialize, Deserialize, Default)]
pub struct PairedDeviceRegistry {
    devices: Vec<PairedDevice>,
}

impl PairedDeviceRegistry {
    pub fn new() -> Self {
        Self::default()
    }

    /// Re-pairing the same device (same token) replaces its record rather
    /// than growing the list forever.
    pub fn remember(&mut self, device: PairedDevice) {
        self.devices.retain(|d| !token_eq(&d.token, &device.token));
        self.devices.push(device);
    }

    pub fn is_paired(&self, token: &[u8; 32]) -> bool {
        self.devices.iter().any(|d| token_eq(&d.token, token))
    }

    /// Unpairing (or a corrupt/replayed token with no matching record) must
    /// reject, not silently re-admit.
    pub fn forget(&mut self, token: &[u8; 32]) {
        self.devices.retain(|d| !token_eq(&d.token, token));
    }

    pub fn len(&self) -> usize {
        self.devices.len()
    }

    pub fn is_empty(&self) -> bool {
        self.devices.is_empty()
    }

    pub fn to_bytes(&self) -> Vec<u8> {
        serde_json::to_vec(self).unwrap_or_default()
    }

    pub fn from_bytes(bytes: &[u8]) -> Result<Self, DecodeError> {
        if bytes.len() > MAX_REGISTRY_BYTES {
            return Err(DecodeError::InvalidSize);
        }
        serde_json::from_slice(bytes).map_err(|_| DecodeError::Malformed)
    }
}

fn token_eq(a: &[u8; 32], b: &[u8; 32]) -> bool {
    bool::from(a.ct_eq(b))
}

/// An injectable source of monotonic time, so idle-timeout logic can be
/// tested without sleeping for 30 real minutes.
pub trait Clock {
    fn now(&self) -> Instant;
}

pub struct SystemClock;

impl Clock for SystemClock {
    fn now(&self) -> Instant {
        Instant::now()
    }
}

/// A fake clock that only moves when the test tells it to. Built on a real
/// `Instant` base so `Instant` arithmetic (which has no public constructor)
/// still works; `advance` can jump by any duration, including well past 30
/// minutes, without the test actually waiting.
pub struct TestClock {
    base: Instant,
    offset: Cell<Duration>,
}

impl TestClock {
    pub fn new() -> Self {
        Self {
            base: Instant::now(),
            offset: Cell::new(Duration::ZERO),
        }
    }

    pub fn advance(&self, by: Duration) {
        self.offset.set(self.offset.get() + by);
    }
}

impl Default for TestClock {
    fn default() -> Self {
        Self::new()
    }
}

impl Clock for TestClock {
    fn now(&self) -> Instant {
        self.base + self.offset.get()
    }
}

/// Tracks the 30-minute idle timeout (req. e). Reconnecting after this fires
/// does not need to repeat pairing-code confirmation — that is enforced by
/// keeping the device's [`PairedDeviceRegistry`] entry, not by this timer.
pub struct IdleTimer {
    last_activity: Cell<Instant>,
    timeout: Duration,
}

impl IdleTimer {
    pub fn new(clock: &dyn Clock, timeout: Duration) -> Self {
        Self {
            last_activity: Cell::new(clock.now()),
            timeout,
        }
    }

    pub fn touch(&self, clock: &dyn Clock) {
        self.last_activity.set(clock.now());
    }

    pub fn is_idle(&self, clock: &dyn Clock) -> bool {
        clock.now().saturating_duration_since(self.last_activity.get()) >= self.timeout
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::score_tls::PairingWindow;
    use std::net::{TcpListener, TcpStream};
    use std::thread;

    fn soon() -> Instant {
        Instant::now() + Duration::from_secs(3)
    }

    fn socket_pair() -> (TcpStream, TcpStream) {
        let listener = TcpListener::bind(("127.0.0.1", 0)).unwrap();
        let client = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        (client, listener.accept().unwrap().0)
    }

    /// Jammer-side and Score-side session in one process: pair over TLS,
    /// exchange `Hello`, derive and compare the pairing code, and remember
    /// the device — the full happy path for reqs. (b), (c) and (d).
    #[test]
    fn loopback_pair_success_then_code_matches_and_device_is_remembered() {
        let (mut window, invitation) = PairingWindow::open(soon(), 2).unwrap();
        let (score_identity, _secret) = invitation.pairing_parts();
        let score_identity = score_identity.to_vec();
        let jammer_identity = b"jammer-device-identity-demo".to_vec();

        let (client, server) = socket_pair();
        let score_side = thread::spawn(move || {
            let mut paired = window.accept(server, soon()).unwrap().into_polling().unwrap();
            paired
                .queue_frame(&encode_hello(&Hello {
                    link_protocol_version: LINK_PROTOCOL_VERSION,
                    role: Role::Score,
                    device_name: "Studio Mac".into(),
                }))
                .unwrap();
            paired.flush_pending().unwrap();
        });

        let mut jammer_paired = invitation.connect(client, soon()).unwrap().into_polling().unwrap();
        let deadline = soon();
        let frame = loop {
            assert!(Instant::now() < deadline, "Score's hello never arrived");
            if let Some(frame) = jammer_paired.poll_frame().unwrap() {
                break frame;
            }
            thread::yield_now();
        };
        score_side.join().unwrap();

        let hello = decode_hello(&frame).unwrap();
        assert_eq!(hello.role, Role::Score);
        assert_eq!(hello.device_name, "Studio Mac");
        assert_eq!(
            check_compatibility(LINK_PROTOCOL_VERSION, hello.link_protocol_version),
            VersionCompatibility::Compatible
        );

        let jammer_code = pairing_code(&jammer_identity, &score_identity);
        let score_code = pairing_code(&score_identity, &jammer_identity);
        assert_eq!(jammer_code, score_code, "both sides must show the same code");
        assert!(score_code < PAIRING_CODE_MODULUS);

        let mut registry = PairedDeviceRegistry::new();
        let token = generate_device_token().unwrap();
        registry.remember(PairedDevice {
            token,
            name: "Studio phone".into(),
            paired_at_epoch_seconds: 0,
        });
        assert!(registry.is_paired(&token));

        let reloaded = PairedDeviceRegistry::from_bytes(&registry.to_bytes()).unwrap();
        assert!(reloaded.is_paired(&token));
    }

    #[test]
    fn mismatched_identity_produces_a_different_code_so_the_user_will_not_confirm_it() {
        let jammer_identity = b"jammer-real".to_vec();
        let impostor_identity = b"jammer-impostor".to_vec();
        let score_identity = b"score-identity".to_vec();
        let real_code = pairing_code(&jammer_identity, &score_identity);
        let impostor_code = pairing_code(&impostor_identity, &score_identity);
        assert_ne!(real_code, impostor_code);
    }

    #[test]
    fn unpaired_and_replayed_tokens_are_rejected() {
        let mut registry = PairedDeviceRegistry::new();
        let token = [7u8; 32];
        let unknown = [9u8; 32];

        assert!(!registry.is_paired(&token), "never-paired token is rejected");

        registry.remember(PairedDevice {
            token,
            name: "phone".into(),
            paired_at_epoch_seconds: 0,
        });
        assert!(registry.is_paired(&token));
        assert!(!registry.is_paired(&unknown));

        registry.forget(&token);
        assert!(
            !registry.is_paired(&token),
            "a replayed token after unpairing must not be re-admitted"
        );
    }

    #[test]
    fn version_mismatches_are_distinguished_in_both_directions() {
        assert_eq!(
            check_compatibility(LINK_PROTOCOL_VERSION, LINK_PROTOCOL_VERSION),
            VersionCompatibility::Compatible
        );
        assert_eq!(check_compatibility(1, 0), VersionCompatibility::PeerTooOld);
        assert_eq!(check_compatibility(1, 2), VersionCompatibility::LocalTooOld);
    }

    #[test]
    fn idle_timer_only_fires_after_the_full_timeout_and_resets_on_touch() {
        let clock = TestClock::new();
        let timer = IdleTimer::new(&clock, DEFAULT_IDLE_TIMEOUT);
        assert!(!timer.is_idle(&clock));

        clock.advance(Duration::from_secs(29 * 60));
        assert!(!timer.is_idle(&clock), "not idle yet at 29 minutes");

        clock.advance(Duration::from_secs(2 * 60));
        assert!(timer.is_idle(&clock), "idle past 30 minutes with no activity");

        timer.touch(&clock);
        assert!(!timer.is_idle(&clock), "touching resets the idle clock");
    }

    #[test]
    fn malformed_hello_frames_never_panic_and_are_rejected() {
        let cases: &[&[u8]] = &[
            b"",
            b"\x00",
            b"not json at all",
            b"{\"pv\":1,\"role\":\"score\"",
            b"{\"pv\":1,\"role\":\"dragon\",\"name\":\"x\"}",
            b"{\"pv\":-1,\"role\":\"score\",\"name\":\"x\"}",
            b"null",
            b"[]",
        ];
        for case in cases {
            assert!(decode_hello(case).is_err(), "expected rejection of {case:?}");
        }
        let oversized = vec![b'a'; MAX_HELLO_BYTES * 4];
        assert_eq!(decode_hello(&oversized).unwrap_err(), DecodeError::InvalidSize);
    }

    #[test]
    fn malformed_registry_blobs_never_panic_and_are_rejected() {
        let cases: &[&[u8]] = &[b"", b"not json", b"[1,2,3]", b"{\"devices\": \"nope\"}"];
        for case in cases {
            assert!(PairedDeviceRegistry::from_bytes(case).is_err());
        }
        let oversized = vec![0xffu8; MAX_REGISTRY_BYTES + 1];
        assert_eq!(
            PairedDeviceRegistry::from_bytes(&oversized).unwrap_err(),
            DecodeError::InvalidSize
        );
    }

    #[test]
    fn overlong_device_names_are_truncated_not_rejected() {
        let long_name: String = std::iter::repeat('x').take(500).collect();
        let encoded = encode_hello(&Hello {
            link_protocol_version: LINK_PROTOCOL_VERSION,
            role: Role::Jammer,
            device_name: long_name,
        });
        let decoded = decode_hello(&encoded).unwrap();
        assert_eq!(decoded.device_name.chars().count(), MAX_DEVICE_NAME_CHARS);
    }
}
