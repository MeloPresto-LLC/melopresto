// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Consumes the Jammer's existing ordered MIDI-output event ring. Only this
//! thread handles network I/O. The same audio callback keeps sounding locally.
use super::{score_reference::StaffTuning, AudioSharedControl};
use melo_api::{DtSnapshotDto, ExportEventDto, ExportEventKindDto};
use melo_realtime_session::score_network::{ScoreLink, ScorePhase};
use std::collections::BTreeSet;
use std::net::SocketAddr;
#[cfg(any(test, feature = "score-link-development"))]
use std::net::ToSocketAddrs;
use std::sync::{
    atomic::{AtomicBool, Ordering},
    Arc, Mutex,
};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

#[derive(Clone)]
struct Status {
    phase: &'static str,
    message: String,
}

impl Status {
    fn new(phase: &'static str, message: impl Into<String>) -> Self {
        Self {
            phase,
            message: message.into(),
        }
    }

    fn json(&self) -> String {
        serde_json::json!({"state":self.phase,"message":self.message,"ready":self.phase=="ready"})
            .to_string()
    }
}

pub(super) fn error(message: impl Into<String>) -> String {
    Status::new("error", message).json()
}
pub(super) fn closed() -> String {
    Status::new("closed", crate::score_link_strings::DISCONNECTED).json()
}

pub(super) enum Destination {
    #[cfg(any(test, feature = "score-link-development"))]
    LocalPrototype(String),
    #[cfg(feature = "score-pairing")]
    Paired {
        peer: SocketAddr,
        staff: StaffTuning,
        invitation: melo_realtime_session::score_tls::PairingInvitation,
    },
    /// The iOS `usbmuxd` tunnel: Jammer listens on
    /// [`melo_realtime_session::score_usb_loopback::USBMUX_LOOPBACK_PORT`]
    /// instead of dialing a LAN peer; Score still generates the invitation
    /// and reaches this listener through its own `usbmuxd` client. See
    /// `PairingInvitation::connect`'s doc comment for why Jammer is still
    /// the TLS client despite being the TCP acceptor here.
    // Constructed only from `ios_audio.rs`'s `melo_ios_audio_score_usb_pair_json`,
    // which does not build on Android or the host test target; the variant
    // and its constructor below are real and tested (see `score_pairing_test`
    // and this file's `#[cfg(feature = "score-usb")]` tests), just unreachable
    // from a non-iOS build's own code, hence the targeted dead-code allowance.
    #[cfg(feature = "score-usb")]
    #[cfg_attr(not(any(target_os = "ios", test)), allow(dead_code))]
    UsbLoopback {
        staff: StaffTuning,
        invitation: melo_realtime_session::score_tls::PairingInvitation,
    },
    /// Android's class-compliant USB-MIDI transport: `pipe` carries whole
    /// ScoreWire-reassembled messages in place of a socket, fed and drained
    /// across the JNI boundary by `ScoreUsbMidiTransport.kt`. Unlike the
    /// Wi-Fi and `usbmuxd` destinations, this one needs no pairing
    /// invitation or TLS handshake: the physical USB cable is the trust
    /// boundary, matching the diagnostics catalogue, which has no
    /// "not trusted" row for this path.
    #[cfg(feature = "score-usb")]
    UsbMidi {
        pipe: melo_realtime_session::score_usb_midi::UsbMidiPipe,
    },
}

#[cfg(feature = "score-pairing")]
impl Destination {
    /// Both mobile apps decode the display token and pass its versioned JSON.
    /// Never reflect the supplied token, host, or secret into user-facing errors.
    pub(super) fn from_invitation_json(json: &str) -> Result<Self, String> {
        const ERR: &str = crate::score_link_strings::INVALID_INVITATION;
        if json.len() > 20_000 {
            return Err(ERR.into());
        }
        let value: serde_json::Value = serde_json::from_str(json).map_err(|_| ERR)?;
        let object = value.as_object().ok_or(ERR)?;
        if object.len() != 5 + usize::from(object.contains_key("staff_tuning"))
            || value["version"].as_u64() != Some(1)
        {
            return Err(ERR.into());
        }
        let peer = value["host"]
            .as_str()
            .and_then(|host| host.parse::<SocketAddr>().ok())
            .ok_or(ERR)?;
        if peer.port() == 0 || peer.ip().is_unspecified() || peer.ip().is_multicast() {
            return Err(ERR.into());
        }
        fn bytes(value: &serde_json::Value, min: usize, max: usize) -> Option<Vec<u8>> {
            let input = value.as_array()?;
            if !(min..=max).contains(&input.len()) {
                return None;
            }
            input
                .iter()
                .map(|value| value.as_u64().and_then(|n| u8::try_from(n).ok()))
                .collect()
        }
        let cert = bytes(&value["certificate_der"], 1, 4096).ok_or(ERR)?;
        let secret = bytes(&value["pairing_secret"], 32, 32)
            .ok_or(ERR)?
            .try_into()
            .map_err(|_| ERR)?;
        let invitation =
            melo_realtime_session::score_tls::PairingInvitation::from_parts(cert, secret)
                .map_err(|_| ERR)?;
        if value["pairing_code"].as_str() != Some(invitation.display_code().as_str()) {
            return Err(crate::score_link_strings::CODE_MISMATCH.into());
        }
        let staff = StaffTuning::from_invitation(object.get("staff_tuning"))?;
        Ok(Self::Paired {
            peer,
            staff,
            invitation,
        })
    }

    /// The `usbmuxd` counterpart of [`Self::from_invitation_json`]: the same
    /// invitation shape, minus `host` (there is no LAN address; Score
    /// reaches the fixed `USBMUX_LOOPBACK_PORT` through its own `usbmuxd`
    /// client instead).
    // Called only from `ios_audio.rs`; see `Destination::UsbLoopback`'s
    // matching dead-code note just above.
    #[cfg(feature = "score-usb")]
    #[cfg_attr(not(any(target_os = "ios", test)), allow(dead_code))]
    pub(super) fn from_usb_invitation_json(json: &str) -> Result<Self, String> {
        const ERR: &str = crate::score_link_strings::INVALID_INVITATION;
        if json.len() > 20_000 {
            return Err(ERR.into());
        }
        let value: serde_json::Value = serde_json::from_str(json).map_err(|_| ERR)?;
        let object = value.as_object().ok_or(ERR)?;
        if object.len() != 4 + usize::from(object.contains_key("staff_tuning"))
            || value["version"].as_u64() != Some(1)
        {
            return Err(ERR.into());
        }
        fn bytes(value: &serde_json::Value, min: usize, max: usize) -> Option<Vec<u8>> {
            let input = value.as_array()?;
            if !(min..=max).contains(&input.len()) {
                return None;
            }
            input
                .iter()
                .map(|value| value.as_u64().and_then(|n| u8::try_from(n).ok()))
                .collect()
        }
        let cert = bytes(&value["certificate_der"], 1, 4096).ok_or(ERR)?;
        let secret = bytes(&value["pairing_secret"], 32, 32)
            .ok_or(ERR)?
            .try_into()
            .map_err(|_| ERR)?;
        let invitation =
            melo_realtime_session::score_tls::PairingInvitation::from_parts(cert, secret)
                .map_err(|_| ERR)?;
        if value["pairing_code"].as_str() != Some(invitation.display_code().as_str()) {
            return Err(crate::score_link_strings::CODE_MISMATCH.into());
        }
        let staff = StaffTuning::from_invitation(object.get("staff_tuning"))?;
        Ok(Self::UsbLoopback { staff, invitation })
    }
}

#[cfg(all(feature = "score-pairing", target_os = "ios"))]
fn connect_paired(
    peer: SocketAddr,
    invitation: melo_realtime_session::score_tls::PairingInvitation,
    cancel: &Arc<AtomicBool>,
) -> Result<Option<melo_realtime_session::score_tls::PairedSocket>, String> {
    invitation
        .connect_apple(peer, cancel, Instant::now() + Duration::from_secs(4))
        .map_err(|_| crate::score_link_strings::COULD_NOT_PAIR.into())
}

#[cfg(all(feature = "score-pairing", not(target_os = "ios")))]
fn connect_paired(
    peer: SocketAddr,
    invitation: melo_realtime_session::score_tls::PairingInvitation,
    cancel: &Arc<AtomicBool>,
) -> Result<Option<melo_realtime_session::score_tls::PairedSocket>, String> {
    use melo_realtime_session::score_tls::PairedSocket;
    use std::net::{Shutdown, TcpStream};
    enum Progress {
        Cancellable(TcpStream),
        Done(std::io::Result<PairedSocket>),
    }
    let (tx, rx) = std::sync::mpsc::sync_channel(2);
    let worker_cancel = Arc::clone(cancel);
    thread::Builder::new()
        .name("Jammer Score pairing".into())
        .spawn(move || {
            let result = (|| {
                if worker_cancel.load(Ordering::Acquire) {
                    return Err(std::io::ErrorKind::Interrupted.into());
                }
                let socket = TcpStream::connect_timeout(&peer, Duration::from_secs(1))?;
                if worker_cancel.load(Ordering::Acquire) {
                    return Err(std::io::ErrorKind::Interrupted.into());
                }
                tx.send(Progress::Cancellable(socket.try_clone()?))
                    .map_err(|_| std::io::ErrorKind::Interrupted)?;
                if worker_cancel.load(Ordering::Acquire) {
                    return Err(std::io::ErrorKind::Interrupted.into());
                }
                invitation.connect(socket, Instant::now() + Duration::from_secs(3))
            })();
            let _ = tx.send(Progress::Done(result));
        })
        .map_err(|_| crate::score_link_strings::COULD_NOT_START)?;
    let mut interrupt = None::<TcpStream>;
    while !cancel.load(Ordering::Acquire) {
        match rx.recv_timeout(Duration::from_millis(5)) {
            Ok(Progress::Cancellable(socket)) => interrupt = Some(socket),
            Ok(Progress::Done(result)) => {
                if cancel.load(Ordering::Acquire) {
                    return Ok(None);
                }
                return result
                    .map(Some)
                    .map_err(|_| crate::score_link_strings::COULD_NOT_PAIR.into());
            }
            Err(std::sync::mpsc::RecvTimeoutError::Timeout) => {}
            Err(_) => return Err(crate::score_link_strings::PAIRING_STOPPED.into()),
        }
    }
    // If Stop raced with publication of the interrupt descriptor, pick up
    // the queued descriptor here. Otherwise the helper observes cancellation
    // after publishing it and never begins the handshake.
    if interrupt.is_none() {
        if let Ok(Progress::Cancellable(socket)) = rx.try_recv() {
            interrupt = Some(socket);
        }
    }
    if let Some(socket) = interrupt {
        let _ = socket.shutdown(Shutdown::Both);
    }
    Ok(None)
}

/// How long Jammer's loopback listener waits for Score's `usbmuxd` tunnel
/// before giving up this attempt. Not the user-facing "no cable" timeout —
/// that transition belongs to the platform code driving `TransportMachine`,
/// one layer above this call.
#[cfg(feature = "score-usb")]
const USB_LOOPBACK_ACCEPT_TIMEOUT: Duration = Duration::from_secs(120);

/// Binds [`melo_realtime_session::score_usb_loopback::USBMUX_LOOPBACK_PORT`],
/// accepts Score's tunnelled connection, and runs the TLS *client* role over
/// it (see [`Destination::UsbLoopback`] and `PairingInvitation::connect`'s
/// doc comment for why). One implementation serves both mobile platforms:
/// the accept loop is plain `std::net`, needing no `target_os` split.
#[cfg(feature = "score-usb")]
fn accept_usb_loopback(
    invitation: melo_realtime_session::score_tls::PairingInvitation,
    cancel: &Arc<AtomicBool>,
) -> Result<Option<melo_realtime_session::score_tls::PairedSocket>, String> {
    use melo_realtime_session::score_usb_loopback::{
        accept_usbmux_loopback, bind_usbmux_loopback, USBMUX_LOOPBACK_PORT,
    };
    let listener = bind_usbmux_loopback(USBMUX_LOOPBACK_PORT)
        .map_err(|_| crate::score_link_strings::COULD_NOT_START.to_string())?;
    let Some(socket) =
        accept_usbmux_loopback(&listener, cancel, USB_LOOPBACK_ACCEPT_TIMEOUT)
            .map_err(|_| crate::score_link_strings::COULD_NOT_PAIR.to_string())?
    else {
        return Ok(None);
    };
    if cancel.load(Ordering::Acquire) {
        return Ok(None);
    }
    invitation
        .connect(socket, Instant::now() + Duration::from_secs(3))
        .map(Some)
        .map_err(|_| crate::score_link_strings::COULD_NOT_PAIR.into())
}

pub(super) struct ScoreSender {
    cancel: Arc<AtomicBool>,
    status: Arc<Mutex<Status>>,
    worker: Option<JoinHandle<()>>,
}

impl ScoreSender {
    pub(super) fn open(
        control: Arc<AudioSharedControl>,
        destination: Destination,
        snapshot: DtSnapshotDto,
    ) -> Result<Self, String> {
        let status = Arc::new(Mutex::new(Status::new(
            "connecting",
            crate::score_link_strings::CONNECTING,
        )));
        let cancel = Arc::new(AtomicBool::new(false));
        let worker_cancel = Arc::clone(&cancel);
        let worker_status = Arc::clone(&status);
        let worker = thread::Builder::new()
            .name("Jammer Score MIDI".into())
            .spawn(move || {
                let result = run(
                    &control,
                    destination,
                    snapshot,
                    &worker_cancel,
                    &worker_status,
                );
                control.port_active.store(false, Ordering::Release);
                control.staff_request.end();
                if let Err(why) = result {
                    *worker_status.lock().unwrap() = Status::new("error", why);
                }
            })
            .map_err(|e| e.to_string())?;
        Ok(Self {
            cancel,
            status,
            worker: Some(worker),
        })
    }

    #[cfg(target_os = "ios")]
    pub(super) fn invalidate(&mut self, reason: &str) {
        self.stop();
        *self.status.lock().unwrap() = Status::new("error", reason);
    }

    fn stop(&mut self) {
        self.cancel.store(true, Ordering::Release);
        // A new output can acquire the single-reader ring after this join.
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }

    pub(super) fn status(&self) -> String {
        self.status.lock().unwrap().json()
    }
}

impl Drop for ScoreSender {
    fn drop(&mut self) {
        self.stop();
    }
}

// DNS resolution can outlast a view or a network connection. Never let it
// delay closing an output or moving Play back to the local instrument.
#[cfg(any(test, feature = "score-link-development"))]
fn resolve(address: &str, cancel: &AtomicBool) -> Result<Option<SocketAddr>, String> {
    if let Ok(peer) = address.parse() {
        return Ok(Some(peer));
    }
    let (tx, rx) = std::sync::mpsc::channel();
    let host = address.to_owned();
    thread::Builder::new()
        .name("Score address".into())
        .spawn(move || {
            let result = host
                .to_socket_addrs()
                .map_err(|e| e.to_string())
                .and_then(|addresses| {
                    let all: Vec<_> = addresses.collect();
                    // The current desktop receiver listens on AnyIPv4.
                    all.iter()
                        .find(|a| a.is_ipv4())
                        .or(all.first())
                        .copied()
                        .ok_or(crate::score_link_strings::NO_ADDRESS.into())
                });
            let _ = tx.send(result);
        })
        .map_err(|e| e.to_string())?;
    let deadline = Instant::now() + Duration::from_secs(10);
    while !cancel.load(Ordering::Acquire) {
        match rx.recv_timeout(Duration::from_millis(5)) {
            Ok(result) => return result.map(Some),
            Err(std::sync::mpsc::RecvTimeoutError::Timeout) if Instant::now() < deadline => {}
            _ => return Err(crate::score_link_strings::RESOLVE_FAILED.into()),
        }
    }
    Ok(None)
}

fn link_error(phase: ScorePhase, error: Box<dyn std::error::Error>) -> String {
    use std::io::{Error, ErrorKind};
    // Score can close the paired socket without sending a reason. Preserve
    // explicit protocol errors and distinguish a stale staff from a dropped link.
    match error.downcast_ref::<Error>().map(Error::kind) {
        Some(
            ErrorKind::UnexpectedEof
            | ErrorKind::ConnectionReset
            | ErrorKind::BrokenPipe
            | ErrorKind::ConnectionAborted,
        ) => match phase {
            ScorePhase::Staff => crate::score_link_strings::STAFF_NOT_CONFIRMED,
            ScorePhase::Ready => crate::score_link_strings::RECONNECT,
            _ => crate::score_link_strings::COULD_NOT_PAIR,
        }
        .into(),
        _ => error.to_string(),
    }
}

fn run(
    control: &AudioSharedControl,
    destination: Destination,
    mut snapshot: DtSnapshotDto,
    cancel: &Arc<AtomicBool>,
    status: &Mutex<Status>,
) -> Result<(), String> {
    // Wait for the playing state itself to adopt the target before sending
    // any snapshot. Never retune on an unauthenticated invitation.
    let align = |staff: StaffTuning, snapshot: &mut DtSnapshotDto| -> Result<bool, String> {
        let deadline = Instant::now() + Duration::from_secs(2);
        control.staff_request.begin(staff);
        while !cancel.load(Ordering::Acquire) {
            if control.staff_request.applied() {
                if let Some((revision, state)) = control.continuous.read_stated() {
                    if revision != 0
                        && revision == control.performance_revision.load(Ordering::Acquire)
                        && state.tuning == staff.apply(state.tuning)
                    {
                        snapshot.tuning = state.tuning;
                        snapshot.revision = revision;
                        snapshot.effective_sequence = state.effective_sequence.max(1);
                        return Ok(true);
                    }
                }
            }
            if Instant::now() >= deadline {
                return Err("The Jammer has no current playing state.".into());
            }
            thread::sleep(Duration::from_millis(2));
        }
        Ok(false)
    };
    let mut link = match destination {
        #[cfg(any(test, feature = "score-link-development"))]
        Destination::LocalPrototype(address) => {
            let Some(peer) = resolve(&address, cancel)? else {
                return Ok(());
            };
            if !align(StaffTuning::standard()?, &mut snapshot)? {
                return Ok(());
            }
            ScoreLink::connect(peer, snapshot.clone())
        }
        #[cfg(feature = "score-pairing")]
        Destination::Paired {
            peer,
            staff,
            invitation,
        } => {
            let Some(socket) = connect_paired(peer, invitation, cancel)? else {
                return Ok(());
            };
            if !align(staff, &mut snapshot)? {
                return Ok(());
            }
            ScoreLink::connect_paired_development(socket, snapshot.clone())
        }
        #[cfg(feature = "score-usb")]
        Destination::UsbLoopback { staff, invitation } => {
            let Some(socket) = accept_usb_loopback(invitation, cancel)? else {
                return Ok(());
            };
            if !align(staff, &mut snapshot)? {
                return Ok(());
            }
            ScoreLink::connect_paired_development(socket, snapshot.clone())
        }
        #[cfg(feature = "score-usb")]
        Destination::UsbMidi { pipe } => {
            if !align(StaffTuning::standard()?, &mut snapshot)? {
                return Ok(());
            }
            ScoreLink::connect_usb_midi(pipe, snapshot.clone())
        }
    }
    .map_err(|e| e.to_string())?;
    let mut voices = ScoreVoices::new(&snapshot);
    let mut previous = ScorePhase::Inviting;
    let result = (|| {
        while !cancel.load(Ordering::Acquire) {
            link.poll().map_err(|e| link_error(link.phase(), e))?;
            if snapshot.revision != control.performance_revision.load(Ordering::Acquire) {
                return Err("The Jammer tuning changed. Reconnect to Score.".into());
            }
            let phase = link.phase();
            if phase != previous {
                previous = phase;
                match phase {
                    ScorePhase::Staff => {
                        *status.lock().unwrap() = Status::new(
                            "waiting_for_staff",
                            crate::score_link_strings::WAITING_STAFF,
                        )
                    }
                    ScorePhase::Ready => {
                        while control.port_events.pop().is_some() {}
                        control.port_events.overflow.store(false, Ordering::Release);
                        control.port_active.store(true, Ordering::Release);
                        *status.lock().unwrap() =
                            Status::new("ready", crate::score_link_strings::READY);
                    }
                    _ => {}
                }
            }
            if phase == ScorePhase::Ready {
                if control.port_events.overflow.swap(false, Ordering::AcqRel) {
                    return Err(crate::score_link_strings::RECONNECT.into());
                }
                while let Some(captured) = control.port_events.pop() {
                    voices.forward(captured.event, |event| {
                        link.send_event(event)
                            .map_err(|e| link_error(link.phase(), e))
                    })?;
                }
            }
            thread::sleep(Duration::from_millis(1));
        }
        Ok(())
    })();
    control.port_active.store(false, Ordering::Release);
    let _ = link.close(); // Score resets the connection generation and active voices.
    result
}

struct ScoreVoices {
    active: BTreeSet<u64>,
    sequence: u64,
    revision: u64,
}
impl ScoreVoices {
    fn new(snapshot: &DtSnapshotDto) -> Self {
        Self {
            active: BTreeSet::new(),
            sequence: snapshot.effective_sequence.saturating_sub(1),
            revision: snapshot.revision,
        }
    }

    fn forward(
        &mut self,
        mut event: ExportEventDto,
        mut send: impl FnMut(ExportEventDto) -> Result<(), String>,
    ) -> Result<(), String> {
        if event.snapshot_revision != self.revision {
            return Err("The Jammer tuning changed during Score entry.".into());
        }
        match event.kind {
            ExportEventKindDto::NoteStart => {
                self.active
                    .insert(event.voice_token.ok_or("Missing Jammer voice token")?);
            }
            ExportEventKindDto::NoteEnd => {
                // A key may have been held before Score finished preparation.
                if !self
                    .active
                    .remove(&event.voice_token.ok_or("Missing Jammer voice token")?)
                {
                    return Ok(());
                }
            }
            ExportEventKindDto::Reset | ExportEventKindDto::Panic => {
                for voice in std::mem::take(&mut self.active) {
                    self.sequence = event.sequence.max(self.sequence + 1);
                    send(crate::stated_tuning::note_end_event(
                        self.sequence,
                        voice,
                        self.revision,
                    ))?;
                }
                return Ok(());
            }
            ExportEventKindDto::Expression => return Ok(()),
            ExportEventKindDto::Snapshot => {
                return Err("Reconnect after changing the Jammer tuning.".into())
            }
        }
        self.sequence = event.sequence.max(self.sequence + 1);
        event.sequence = self.sequence;
        send(event)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn staff_rejection_requests_a_fresh_invitation_only_at_staff_approval() {
        use std::io::{Error, ErrorKind};
        for kind in [
            ErrorKind::UnexpectedEof,
            ErrorKind::ConnectionReset,
            ErrorKind::BrokenPipe,
        ] {
            let message = link_error(ScorePhase::Staff, Box::new(Error::from(kind)));
            assert!(
                message.contains("Score") && message.contains("fresh invitation"),
                "{message}"
            );
            assert_eq!(
                link_error(ScorePhase::Definition, Box::new(Error::from(kind))),
                crate::score_link_strings::COULD_NOT_PAIR
            );
            assert_eq!(
                link_error(ScorePhase::Ready, Box::new(Error::from(kind))),
                crate::score_link_strings::RECONNECT
            );
        }
        let reason = "Timed out preparing Score. Check the address and the selected staff.";
        assert_eq!(link_error(ScorePhase::Staff, reason.into()), reason);
    }

    #[cfg(feature = "score-pairing")]
    #[test]
    fn score_v1_factory_invitation_preserves_tuning_and_authentication() {
        // The signed Score candidate sends six fields. Keep the tuning in
        // place while checking the certificate code and one-use secret.
        let mut token = serde_json::json!({
            "version": 1, "host": "127.0.0.1:60794", "pairing_code": "782398",
            "certificate_der": [1, 2], "pairing_secret": vec![1; 32],
            "staff_tuning": {
                "generator_cents": 700.0, "period_cents": 1200.0,
                "reference_frequency_hz": 293.6647679174076
            }
        });
        let Destination::Paired {
            staff, invitation, ..
        } = Destination::from_invitation_json(&token.to_string()).unwrap()
        else {
            panic!("expected paired Score destination");
        };
        let live = melo_api::realtime_export_conformance_snapshot(1, false).unwrap();
        let snapshot: DtSnapshotDto = (&live).into();
        let tuning = staff.apply(snapshot.tuning);
        assert_eq!(tuning.generator_cents, 700.0);
        assert_eq!(tuning.period_cents, 1200.0);
        assert_eq!(tuning.reference_tone_hz, f64::from(293.6647679174076_f32));
        assert_eq!(invitation.pairing_parts().1, &[1; 32]);
        token["certificate_der"] = serde_json::json!([1, 3]);
        assert!(Destination::from_invitation_json(&token.to_string()).is_err());
    }

    #[cfg(feature = "score-usb")]
    #[test]
    fn usb_invitation_has_no_host_field_and_still_preserves_tuning_and_authentication() {
        let token = serde_json::json!({
            "version": 1, "pairing_code": "782398",
            "certificate_der": [1, 2], "pairing_secret": vec![1; 32],
            "staff_tuning": {
                "generator_cents": 700.0, "period_cents": 1200.0,
                "reference_frequency_hz": 293.6647679174076
            }
        });
        let Destination::UsbLoopback { staff, invitation } =
            Destination::from_usb_invitation_json(&token.to_string()).unwrap()
        else {
            panic!("expected a USB loopback destination");
        };
        let live = melo_api::realtime_export_conformance_snapshot(1, false).unwrap();
        let snapshot: DtSnapshotDto = (&live).into();
        let tuning = staff.apply(snapshot.tuning);
        assert_eq!(tuning.generator_cents, 700.0);
        assert_eq!(invitation.pairing_parts().1, &[1; 32]);
    }

    #[cfg(feature = "score-usb")]
    #[test]
    fn usb_invitation_with_a_host_field_is_refused_as_an_unknown_extra_field() {
        let token = serde_json::json!({
            "version": 1, "host": "127.0.0.1:60794", "pairing_code": "782398",
            "certificate_der": [1, 2], "pairing_secret": vec![1; 32],
        });
        assert!(Destination::from_usb_invitation_json(&token.to_string()).is_err());
    }

    #[cfg(feature = "score-pairing")]
    #[test]
    fn invitation_rejects_incomplete_json_and_out_of_range_bytes() {
        use serde_json::json;
        let mut value = json!({
            "version": 1, "host": "127.0.0.1:1234", "pairing_code": "782398",
            "certificate_der": [1, 2], "pairing_secret": vec![1; 32],
        });
        let text = value.to_string();
        for end in 0..text.len() {
            assert!(Destination::from_invitation_json(&text[..end]).is_err());
        }
        let padded = format!("{text:20000}");
        assert!(Destination::from_invitation_json(&padded).is_ok());
        assert!(Destination::from_invitation_json(&(padded + " ")).is_err());
        for index in 0..32 {
            for invalid in [json!(-1), json!(256), json!(0.5), json!(null), json!("1")] {
                value["pairing_secret"][index] = invalid;
                let result = Destination::from_invitation_json(&value.to_string());
                assert_eq!(
                    result.err().unwrap(),
                    crate::score_link_strings::INVALID_INVITATION
                );
            }
            value["pairing_secret"][index] = json!(1);
        }
    }

    #[cfg(feature = "score-pairing")]
    #[test]
    fn invitation_decoder_checks_shape_version_endpoint_and_sizes() {
        use serde_json::json;
        let mut invitation = json!({
            "version": 1, "host": "127.0.0.1:1234", "pairing_code": "782398",
            "certificate_der": [1, 2], "pairing_secret": vec![1; 32],
        });
        assert!(matches!(
            Destination::from_invitation_json(&invitation.to_string()),
            Ok(Destination::Paired { .. })
        ));
        invitation["staff_tuning"] = json!({
            "generator_cents": 694.736842, "period_cents": 1200.0, "reference_frequency_hz": 301.25
        });
        assert!(Destination::from_invitation_json(&invitation.to_string()).is_ok());
        for bad in [
            json!(null),
            json!({}),
            json!("301.25"),
            json!(-1.0),
            json!(1e100),
        ] {
            let mut malformed = invitation.clone();
            malformed["staff_tuning"]["reference_frequency_hz"] = bad;
            assert!(Destination::from_invitation_json(&malformed.to_string()).is_err());
        }
        invitation["pairing_code"] = json!("782399");
        assert!(Destination::from_invitation_json(&invitation.to_string()).is_err());
        invitation["pairing_code"] = json!("782398");
        invitation["extra"] = json!(true);
        assert!(Destination::from_invitation_json(&invitation.to_string()).is_err());
        invitation.as_object_mut().unwrap().remove("extra");
        for host in [
            "0.0.0.0:1234",
            "239.1.2.3:1234",
            "127.0.0.1:0",
            "example.test:1234",
        ] {
            invitation["host"] = json!(host);
            assert!(Destination::from_invitation_json(&invitation.to_string()).is_err());
        }
        invitation["host"] = json!("127.0.0.1:1234");
        invitation["pairing_secret"] = json!(vec![1; 31]);
        assert!(Destination::from_invitation_json(&invitation.to_string()).is_err());
        invitation["pairing_secret"] = json!(vec![1; 32]);
        invitation["version"] = json!(2);
        assert!(Destination::from_invitation_json(&invitation.to_string()).is_err());
        assert!(Destination::from_invitation_json(&" ".repeat(20_001)).is_err());
    }

    #[cfg(feature = "score-pairing")]
    #[test]
    fn paired_worker_can_connect_and_interrupt_an_unfinished_handshake() {
        use melo_realtime_session::score_tls::PairingWindow;
        use std::io::Read;
        use std::net::TcpListener;

        let deadline = Instant::now() + Duration::from_secs(4);
        let (mut window, invite) = PairingWindow::open(deadline, 1).unwrap();
        let cancel = Arc::new(AtomicBool::new(false));
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let peer = listener.local_addr().unwrap();
        let server = thread::spawn(move || {
            window
                .accept(listener.accept().unwrap().0, deadline)
                .unwrap()
        });
        assert!(connect_paired(peer, invite, &cancel).unwrap().is_some());
        server.join().unwrap();

        let (_, invite) = PairingWindow::open(deadline, 1).unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let peer = listener.local_addr().unwrap();
        let cancel_control = Arc::clone(&cancel);
        let worker = thread::spawn(move || connect_paired(peer, invite, &cancel_control));
        let mut pending = listener.accept().unwrap().0;
        pending
            .set_read_timeout(Some(Duration::from_secs(1)))
            .unwrap();
        let mut first = [0u8; 1];
        pending.read_exact(&mut first).unwrap();
        let start = Instant::now();
        cancel.store(true, Ordering::Release);
        assert!(worker.join().unwrap().unwrap().is_none());
        assert!(start.elapsed() < Duration::from_millis(200));
        let mut rest = Vec::new();
        pending.read_to_end(&mut rest).unwrap();
    }

    #[test]
    fn reset_releases_only_voices_score_received_and_retrigger_preserves_order() {
        let mut snapshot: DtSnapshotDto =
            (&melo_api::realtime_export_conformance_snapshot(1, false).unwrap()).into();
        snapshot.effective_sequence = 1;
        let mut voices = ScoreVoices::new(&snapshot);
        let mut events = vec![];
        let mut forward = |event| {
            voices
                .forward(event, |record| {
                    events.push(record);
                    Ok(())
                })
                .unwrap()
        };
        let base = crate::stated_tuning::note_end_event(1, 40, snapshot.revision);
        forward(base); // Held before the link became ready.
        forward(ExportEventDto {
            sequence: 2,
            kind: ExportEventKindDto::NoteStart,
            ..base
        });
        forward(ExportEventDto {
            sequence: 3,
            kind: ExportEventKindDto::NoteStart,
            voice_token: Some(41),
            ..base
        });
        forward(ExportEventDto {
            sequence: 4,
            kind: ExportEventKindDto::Reset,
            voice_token: None,
            ..base
        });
        forward(ExportEventDto {
            sequence: 5,
            kind: ExportEventKindDto::NoteStart,
            ..base
        });
        assert_eq!(
            events
                .iter()
                .map(|e| (e.kind, e.voice_token, e.sequence))
                .collect::<Vec<_>>(),
            [
                (ExportEventKindDto::NoteStart, Some(40), 2),
                (ExportEventKindDto::NoteStart, Some(41), 3),
                (ExportEventKindDto::NoteEnd, Some(40), 4),
                (ExportEventKindDto::NoteEnd, Some(41), 5),
                (ExportEventKindDto::NoteStart, Some(40), 6)
            ]
        );
    }
}

#[cfg(all(test, feature = "score-pairing"))]
#[path = "score_pairing_test.rs"]
mod score_pairing_test;
