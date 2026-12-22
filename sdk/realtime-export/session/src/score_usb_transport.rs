// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! The explicit active-transport state machine, mirrored on the Jammer side
//! from MeloPresto Score's own `src/engraving/melo/score-usb/src/transport.rs`
//! so both ends of the USB link show the same five state names and enforce
//! the same zero-silent-fallback rule.
//!
//! Five states are exposed, and only five.
//! "USB connecting" and "Wi-Fi pairing" are transient *conditions* carried
//! alongside a state (the `connecting` field), never a sixth state.
//!
//! The one rule this module exists to enforce: while USB is the selected
//! transport, Jammer opens no Wi-Fi socket. A dropped cable goes to
//! `Transport_Mismatch_Blocked` immediately — never to `Disconnected`,
//! which could be mistaken for an ordinary disconnect and invite an
//! implicit Wi-Fi reconnect. Only a deliberate "Switch to Wi-Fi" grants
//! Wi-Fi, and a deliberate switch is not a block.

use crate::score_usb_diagnostics::{diagnostic, Diagnostic, DiagnosticCode};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// The five exposed states, named exactly as the UX specification names them.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum TransportState {
    Disconnected,
    UsbCableDetectedActionRequired,
    UsbConnected,
    WifiConnected,
    TransportMismatchBlocked,
}

impl TransportState {
    pub const ALL: &'static [TransportState] = &[
        Self::Disconnected,
        Self::UsbCableDetectedActionRequired,
        Self::UsbConnected,
        Self::WifiConnected,
        Self::TransportMismatchBlocked,
    ];

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Disconnected => "Disconnected",
            Self::UsbCableDetectedActionRequired => "USB_CableDetected_ActionRequired",
            Self::UsbConnected => "USB_Connected",
            Self::WifiConnected => "WiFi_Connected",
            Self::TransportMismatchBlocked => "Transport_Mismatch_Blocked",
        }
    }

    pub fn parse(value: &str) -> Option<Self> {
        Self::ALL.iter().copied().find(|state| state.as_str() == value)
    }
}

/// Which transport the *user* chose. Stored separately from the connection
/// state, because "USB is selected" stays true across a cable drop.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum SelectedTransport {
    None,
    Usb,
    Wifi,
}

impl SelectedTransport {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::None => "None",
            Self::Usb => "USB",
            Self::Wifi => "Wi-Fi",
        }
    }
}

/// The actions Jammer may offer in the current state. The set is derived
/// from the state, never assembled by the view.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Action {
    RetryUsb,
    SwitchToWifi,
    CheckAgain,
    Disconnect,
    UseUsb,
}

/// Mirrors a `TransportEvent` for the FFI boundary: Kotlin (JNI, Android)
/// and the `melo_ios_audio_*` C ABI (iOS) both send one JSON object shaped
/// `{"event":"<name>"}` or, for the three events that carry a diagnostic
/// reason, `{"event":"<name>","diagnostic_code":"<code>"}`. Keeping the
/// wire shape and its parser here, beside the machine, means both platform
/// bindings stay thin pass-throughs rather than each re-encoding the event
/// catalogue.
#[derive(Debug, Clone, Deserialize)]
struct WireEvent {
    event: String,
    #[serde(default)]
    diagnostic_code: Option<String>,
}

impl TransportEvent {
    /// Parses one wire event. Returns `Err` naming exactly what was wrong,
    /// never a silent `None`, so a platform binding can surface a real
    /// error instead of a frozen UI.
    pub fn from_json(json: &str) -> Result<Self, String> {
        let wire: WireEvent =
            serde_json::from_str(json).map_err(|e| format!("malformed transport event: {e}"))?;
        let code = || {
            wire.diagnostic_code
                .as_deref()
                .and_then(DiagnosticCode::parse)
                .ok_or_else(|| format!("{} requires a known diagnostic_code", wire.event))
        };
        match wire.event.as_str() {
            "SelectUsb" => Ok(Self::SelectUsb),
            "SelectWifi" => Ok(Self::SelectWifi),
            "UsbLinkVerified" => Ok(Self::UsbLinkVerified),
            "UsbCableUnusable" => Ok(Self::UsbCableUnusable(code()?)),
            "UsbNoCableAfterWait" => Ok(Self::UsbNoCableAfterWait(code()?)),
            "UsbCableUnplugged" => Ok(Self::UsbCableUnplugged),
            "UsbTransportError" => Ok(Self::UsbTransportError(code()?)),
            "CableAttached" => Ok(Self::CableAttached),
            "CableDetached" => Ok(Self::CableDetached),
            "WifiPaired" => Ok(Self::WifiPaired),
            "WifiDropped" => Ok(Self::WifiDropped),
            "RetryUsb" => Ok(Self::RetryUsb),
            "SwitchToWifi" => Ok(Self::SwitchToWifi),
            "CheckAgain" => Ok(Self::CheckAgain),
            "UseUsb" => Ok(Self::UseUsb),
            "Disconnect" => Ok(Self::Disconnect),
            other => Err(format!("unknown transport event {other:?}")),
        }
    }
}

impl Action {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::RetryUsb => "RetryUsb",
            Self::SwitchToWifi => "SwitchToWifi",
            Self::CheckAgain => "CheckAgain",
            Self::Disconnect => "Disconnect",
            Self::UseUsb => "UseUsb",
        }
    }
}

/// Everything that can move the machine. Each variant names a real event in
/// the transport layer or a real button the user pressed — nothing is
/// inferred from the absence of something else.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TransportEvent {
    /// The user picked the USB segment.
    SelectUsb,
    /// The user picked the Wi-Fi segment.
    SelectWifi,
    /// A MIDI-CI exchange completed over USB. Cable presence alone never
    /// reaches `USB_Connected`.
    UsbLinkVerified,
    /// A cable or device is attached but the link is not usable, for the
    /// named reason.
    UsbCableUnusable(DiagnosticCode),
    /// The short wait after selecting USB elapsed with nothing attached.
    UsbNoCableAfterWait(DiagnosticCode),
    /// The cable went away.
    UsbCableUnplugged,
    /// The USB transport failed while carrying the link.
    UsbTransportError(DiagnosticCode),
    /// A device re-enumerated on USB.
    CableAttached,
    /// A device disappeared from USB.
    CableDetached,
    /// Wi-Fi pairing completed.
    WifiPaired,
    /// The Wi-Fi link dropped.
    WifiDropped,
    RetryUsb,
    SwitchToWifi,
    CheckAgain,
    UseUsb,
    Disconnect,
}

/// Remembered per paired desktop, so a restart comes back on the transport
/// the user chose — and never starts on Wi-Fi merely because USB is
/// unavailable.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct TransportPreferences {
    #[serde(default)]
    last_selected: BTreeMap<String, SelectedTransport>,
}

impl TransportPreferences {
    pub fn remember(&mut self, device_key: &str, transport: SelectedTransport) {
        if device_key.is_empty() {
            return;
        }
        self.last_selected.insert(device_key.to_owned(), transport);
    }

    pub fn recall(&self, device_key: &str) -> SelectedTransport {
        self.last_selected.get(device_key).copied().unwrap_or(SelectedTransport::None)
    }

    pub fn to_json(&self) -> String {
        serde_json::to_string(self).unwrap_or_else(|_| "{}".to_owned())
    }

    pub fn from_json(text: &str) -> Self {
        serde_json::from_str(text).unwrap_or_default()
    }
}

/// A flattened view of the machine, the exact shape the Compose/SwiftUI
/// view layer binds to.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct TransportSnapshot {
    pub state: &'static str,
    pub selected_transport: &'static str,
    pub active_transport: &'static str,
    pub connecting: bool,
    pub cable_present: bool,
    pub usb_offer: bool,
    pub wifi_socket_permitted: bool,
    pub usb_listener_permitted: bool,
    pub diagnostic: Option<Diagnostic>,
    pub actions: Vec<&'static str>,
}

#[derive(Debug, Clone)]
pub struct TransportMachine {
    device_key: String,
    state: TransportState,
    selected: SelectedTransport,
    diagnostic: Option<DiagnosticCode>,
    connecting: bool,
    cable_present: bool,
    usb_offer: bool,
    preferences: TransportPreferences,
}

impl TransportMachine {
    /// A machine with no transport selected yet.
    pub fn new(device_key: impl Into<String>) -> Self {
        Self {
            device_key: device_key.into(),
            state: TransportState::Disconnected,
            selected: SelectedTransport::None,
            diagnostic: None,
            connecting: false,
            cable_present: false,
            usb_offer: false,
            preferences: TransportPreferences::default(),
        }
    }

    /// Restores the transport the user last chose for this paired desktop.
    ///
    /// Restoration reads the stored preference and nothing else. It never
    /// probes USB first and never downgrades a remembered USB choice to
    /// Wi-Fi because USB happens to be unavailable right now; an
    /// unavailable USB link surfaces as an action-required state on USB,
    /// which is the honest answer.
    pub fn restored(device_key: impl Into<String>, preferences: TransportPreferences) -> Self {
        let mut machine = Self::new(device_key);
        let remembered = preferences.recall(&machine.device_key);
        machine.preferences = preferences;
        match remembered {
            SelectedTransport::Usb => machine.begin_usb(),
            SelectedTransport::Wifi => machine.begin_wifi(),
            SelectedTransport::None => {}
        }
        machine
    }

    pub fn state(&self) -> TransportState {
        self.state
    }

    pub fn selected(&self) -> SelectedTransport {
        self.selected
    }

    /// The transport actually carrying notes right now, which is `None`
    /// whenever nothing is connected — including while USB is blocked.
    pub fn active(&self) -> SelectedTransport {
        match self.state {
            TransportState::UsbConnected => SelectedTransport::Usb,
            TransportState::WifiConnected => SelectedTransport::Wifi,
            _ => SelectedTransport::None,
        }
    }

    pub fn preferences(&self) -> &TransportPreferences {
        &self.preferences
    }

    pub fn connecting(&self) -> bool {
        self.connecting
    }

    pub fn cable_present(&self) -> bool {
        self.cable_present
    }

    pub fn usb_offer(&self) -> bool {
        self.usb_offer
    }

    /// The zero-silent-fallback gate. Nothing in this crate, and nothing
    /// above it, may open a Wi-Fi socket while this reads false.
    pub fn wifi_socket_permitted(&self) -> bool {
        self.selected == SelectedTransport::Wifi
    }

    /// The matching gate for the USB side.
    pub fn usb_listener_permitted(&self) -> bool {
        self.selected == SelectedTransport::Usb
    }

    pub fn diagnostic_code(&self) -> Option<DiagnosticCode> {
        self.diagnostic
    }

    pub fn actions(&self) -> Vec<Action> {
        let mut actions = Vec::new();
        match self.state {
            TransportState::Disconnected => {
                if self.selected != SelectedTransport::None {
                    actions.push(Action::CheckAgain);
                }
                if self.usb_offer {
                    actions.push(Action::UseUsb);
                }
            }
            TransportState::UsbCableDetectedActionRequired => {
                actions.push(Action::RetryUsb);
                actions.push(Action::CheckAgain);
                actions.push(Action::SwitchToWifi);
            }
            TransportState::UsbConnected => actions.push(Action::Disconnect),
            TransportState::WifiConnected => {
                actions.push(Action::Disconnect);
                if self.usb_offer {
                    actions.push(Action::UseUsb);
                }
            }
            TransportState::TransportMismatchBlocked => {
                actions.push(Action::RetryUsb);
                actions.push(Action::SwitchToWifi);
            }
        }
        actions
    }

    pub fn snapshot(&self) -> TransportSnapshot {
        TransportSnapshot {
            state: self.state.as_str(),
            selected_transport: self.selected.as_str(),
            active_transport: self.active().as_str(),
            connecting: self.connecting,
            cable_present: self.cable_present,
            usb_offer: self.usb_offer,
            wifi_socket_permitted: self.wifi_socket_permitted(),
            usb_listener_permitted: self.usb_listener_permitted(),
            diagnostic: self.diagnostic.map(diagnostic),
            actions: self.actions().into_iter().map(Action::as_str).collect(),
        }
    }

    fn begin_usb(&mut self) {
        let key = self.device_key.clone();
        self.selected = SelectedTransport::Usb;
        self.preferences.remember(&key, SelectedTransport::Usb);
        self.connecting = true;
        self.usb_offer = false;
        // "USB selected, waiting" is shown as action-required with the
        // waiting reason, so `Disconnected` keeps its single meaning of "no
        // transport selected" (UX spec note 5).
        self.state = TransportState::UsbCableDetectedActionRequired;
        self.diagnostic = Some(DiagnosticCode::TransportUsbSelectedWaiting);
    }

    fn begin_wifi(&mut self) {
        let key = self.device_key.clone();
        self.selected = SelectedTransport::Wifi;
        self.preferences.remember(&key, SelectedTransport::Wifi);
        self.connecting = true;
        self.usb_offer = false;
        self.diagnostic = None;
        self.state = TransportState::Disconnected;
    }

    fn block(&mut self) {
        self.state = TransportState::TransportMismatchBlocked;
        self.diagnostic = Some(DiagnosticCode::TransportUsbDisconnected);
        self.connecting = false;
        self.usb_offer = false;
        debug_assert_eq!(
            self.selected,
            SelectedTransport::Usb,
            "blocking is only ever reached with USB selected"
        );
    }

    fn require_action(&mut self, code: DiagnosticCode) {
        self.state = TransportState::UsbCableDetectedActionRequired;
        self.diagnostic = Some(code);
        self.connecting = false;
        self.usb_offer = false;
    }

    /// The FFI entry point: parses one wire event, applies it, and returns
    /// the resulting snapshot as JSON — the exact shape both the Kotlin
    /// (JNI) and the `melo_ios_audio_*` (C ABI) bindings hand to their
    /// view layer, so neither platform touches `TransportEvent` directly.
    pub fn apply_json(&mut self, event_json: &str) -> Result<String, String> {
        let event = TransportEvent::from_json(event_json)?;
        self.apply(event);
        serde_json::to_string(&self.snapshot()).map_err(|e| e.to_string())
    }

    /// The FFI entry point for reading the current state without moving
    /// it — polled after a diagnostic clears or a cable re-enumerates.
    pub fn snapshot_json(&self) -> String {
        serde_json::to_string(&self.snapshot()).unwrap_or_else(|_| "{}".to_owned())
    }

    /// Applies one event. Returns true when anything the view binds to moved.
    pub fn apply(&mut self, event: TransportEvent) -> bool {
        let before = self.snapshot();
        self.transition(event);
        debug_assert!(
            !(self.selected == SelectedTransport::Usb && self.state == TransportState::WifiConnected),
            "USB selected must never present as connected over Wi-Fi"
        );
        self.snapshot() != before
    }

    fn transition(&mut self, event: TransportEvent) {
        use TransportEvent as E;
        match event {
            E::SelectUsb | E::UseUsb => self.begin_usb(),
            E::SelectWifi | E::SwitchToWifi => self.begin_wifi(),

            E::UsbLinkVerified => {
                // Only a MIDI-CI exchange on the selected USB transport
                // reaches connected. A late reply from a worker started
                // before the user switched away is ignored.
                if self.selected == SelectedTransport::Usb {
                    self.state = TransportState::UsbConnected;
                    self.diagnostic = None;
                    self.connecting = false;
                    self.cable_present = true;
                    self.usb_offer = false;
                }
            }

            E::UsbCableUnusable(code) | E::UsbNoCableAfterWait(code) => {
                if self.selected == SelectedTransport::Usb {
                    self.cable_present = matches!(event, E::UsbCableUnusable(_));
                    self.require_action(code);
                }
            }

            E::UsbTransportError(code) => {
                if self.selected != SelectedTransport::Usb {
                    return;
                }
                match self.state {
                    // A link that was carrying notes and then failed is
                    // blocked, immediately and persistently.
                    TransportState::UsbConnected => self.block(),
                    // A link that never came up stays action-required with
                    // the named reason; nothing was lost.
                    _ => self.require_action(code),
                }
            }

            E::UsbCableUnplugged | E::CableDetached => {
                self.cable_present = false;
                self.usb_offer = false;
                if self.selected == SelectedTransport::Usb && self.state == TransportState::UsbConnected {
                    self.block();
                } else if self.selected == SelectedTransport::Usb
                    && self.state == TransportState::UsbCableDetectedActionRequired
                {
                    self.require_action(crate::score_usb_diagnostics::PhoneOs::current().cable_not_detected());
                }
            }

            E::CableAttached => {
                self.cable_present = true;
                match self.state {
                    // Offer, never force: Wi-Fi was a deliberate choice.
                    TransportState::WifiConnected => {
                        self.usb_offer = true;
                        self.diagnostic = Some(DiagnosticCode::TransportUsbCableDetectedOffer);
                    }
                    // Automatic recovery to USB is allowed; it is not a
                    // fallback to Wi-Fi. The state only moves once the link
                    // is verified.
                    TransportState::TransportMismatchBlocked => {
                        if self.selected == SelectedTransport::Usb {
                            self.connecting = true;
                        }
                    }
                    TransportState::UsbCableDetectedActionRequired => {
                        if self.selected == SelectedTransport::Usb {
                            self.connecting = true;
                            // A cable or Android USB-MIDI peripheral port is
                            // present again, so any prior "cable not detected"
                            // or open-failure diagnostic is stale until Score
                            // verifies the link or a fresh error is reported.
                            self.diagnostic = Some(DiagnosticCode::TransportUsbSelectedWaiting);
                        }
                    }
                    TransportState::Disconnected => {
                        if self.selected != SelectedTransport::Usb {
                            self.usb_offer = true;
                        }
                    }
                    TransportState::UsbConnected => {}
                }
            }

            E::WifiPaired => {
                // Pairing can only complete for a transport the user chose.
                if self.selected == SelectedTransport::Wifi {
                    self.state = TransportState::WifiConnected;
                    self.connecting = false;
                    self.usb_offer = self.cable_present;
                    self.diagnostic = if self.cable_present {
                        Some(DiagnosticCode::TransportUsbCableDetectedOffer)
                    } else {
                        None
                    };
                }
            }

            E::WifiDropped => {
                if self.selected == SelectedTransport::Wifi {
                    self.state = TransportState::Disconnected;
                    self.diagnostic = Some(DiagnosticCode::TransportWifiDisconnected);
                    self.connecting = false;
                    self.usb_offer = self.cable_present;
                }
            }

            E::RetryUsb => {
                // Retrying from a blocked link re-enters the waiting
                // condition; it resolves to connected or to a named reason.
                let key = self.device_key.clone();
                self.selected = SelectedTransport::Usb;
                self.preferences.remember(&key, SelectedTransport::Usb);
                self.connecting = true;
                self.usb_offer = false;
                self.state = TransportState::UsbCableDetectedActionRequired;
                self.diagnostic = Some(DiagnosticCode::TransportUsbSelectedWaiting);
            }

            E::CheckAgain => {
                if self.selected != SelectedTransport::None {
                    self.connecting = true;
                }
            }

            E::Disconnect => {
                // The live selection clears, but the remembered preference
                // stays, so the next launch still opens on this transport.
                self.state = TransportState::Disconnected;
                self.selected = SelectedTransport::None;
                self.diagnostic = None;
                self.connecting = false;
                self.usb_offer = false;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::score_usb_diagnostics::PhoneOs;

    #[test]
    fn selecting_usb_never_opens_a_wifi_socket_even_after_a_cable_drop() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectUsb);
        assert!(!machine.wifi_socket_permitted());
        machine.apply(TransportEvent::UsbLinkVerified);
        assert_eq!(machine.state(), TransportState::UsbConnected);
        machine.apply(TransportEvent::UsbCableUnplugged);
        assert_eq!(machine.state(), TransportState::TransportMismatchBlocked);
        assert!(!machine.wifi_socket_permitted(), "USB selected must never permit a Wi-Fi socket");
        assert_eq!(
            machine.diagnostic_code(),
            Some(DiagnosticCode::TransportUsbDisconnected)
        );
    }

    #[test]
    fn a_dropped_cable_blocks_rather_than_disconnecting() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectUsb);
        machine.apply(TransportEvent::UsbLinkVerified);
        machine.apply(TransportEvent::UsbCableUnplugged);
        assert_eq!(machine.state(), TransportState::TransportMismatchBlocked);
        assert_ne!(machine.state(), TransportState::Disconnected);
    }

    #[test]
    fn a_deliberate_switch_to_wifi_is_not_a_block() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectUsb);
        machine.apply(TransportEvent::UsbLinkVerified);
        machine.apply(TransportEvent::SelectWifi);
        assert_ne!(machine.state(), TransportState::TransportMismatchBlocked);
        machine.apply(TransportEvent::WifiPaired);
        assert_eq!(machine.state(), TransportState::WifiConnected);
    }

    #[test]
    fn plugging_in_a_cable_while_on_wifi_offers_but_never_forces_usb() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectWifi);
        machine.apply(TransportEvent::WifiPaired);
        machine.apply(TransportEvent::CableAttached);
        assert_eq!(machine.state(), TransportState::WifiConnected);
        assert!(machine.usb_offer());
        assert_eq!(machine.selected(), SelectedTransport::Wifi);
    }

    #[test]
    fn preference_restoration_never_falls_back_to_wifi_because_usb_is_unavailable() {
        let mut preferences = TransportPreferences::default();
        preferences.remember("desktop-1", SelectedTransport::Usb);
        let machine = TransportMachine::restored("desktop-1", preferences);
        assert_eq!(machine.selected(), SelectedTransport::Usb);
        assert_eq!(machine.state(), TransportState::UsbCableDetectedActionRequired);
    }

    #[test]
    fn cable_presence_alone_never_reaches_usb_connected() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectUsb);
        machine.apply(TransportEvent::CableAttached);
        assert_ne!(machine.state(), TransportState::UsbConnected);
    }

    #[test]
    fn disconnect_clears_the_live_state_but_keeps_the_remembered_preference() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectUsb);
        machine.apply(TransportEvent::UsbLinkVerified);
        machine.apply(TransportEvent::Disconnect);
        assert_eq!(machine.state(), TransportState::Disconnected);
        assert_eq!(machine.selected(), SelectedTransport::None);
        assert_eq!(machine.preferences().recall("desktop-1"), SelectedTransport::Usb);
    }

    #[test]
    fn retry_usb_from_blocked_resolves_to_connected_or_a_named_reason() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectUsb);
        machine.apply(TransportEvent::UsbLinkVerified);
        machine.apply(TransportEvent::UsbCableUnplugged);
        machine.apply(TransportEvent::RetryUsb);
        assert_eq!(machine.state(), TransportState::UsbCableDetectedActionRequired);
        machine.apply(TransportEvent::UsbLinkVerified);
        assert_eq!(machine.state(), TransportState::UsbConnected);
    }

    #[test]
    fn every_state_names_an_action_set_consistent_with_the_ux_spec() {
        let mut machine = TransportMachine::new("desktop-1");
        assert!(machine.actions().is_empty() || machine.actions() == vec![]);
        machine.apply(TransportEvent::SelectUsb);
        assert_eq!(
            machine.actions(),
            vec![Action::RetryUsb, Action::CheckAgain, Action::SwitchToWifi]
        );
        machine.apply(TransportEvent::UsbLinkVerified);
        assert_eq!(machine.actions(), vec![Action::Disconnect]);
        machine.apply(TransportEvent::UsbCableUnplugged);
        assert_eq!(machine.actions(), vec![Action::RetryUsb, Action::SwitchToWifi]);
    }

    #[test]
    fn apply_json_round_trips_the_exact_ffi_contract_both_platforms_send() {
        let mut machine = TransportMachine::new("desktop-1");
        let text = machine.apply_json(r#"{"event":"SelectUsb"}"#).unwrap();
        let value: serde_json::Value = serde_json::from_str(&text).unwrap();
        assert_eq!(value["state"], "USB_CableDetected_ActionRequired");

        let text = machine
            .apply_json(r#"{"event":"UsbCableUnusable","diagnostic_code":"usbmidi.android-usb-mode-charging"}"#)
            .unwrap();
        let value: serde_json::Value = serde_json::from_str(&text).unwrap();
        assert_eq!(value["diagnostic"]["code"], "usbmidi.android-usb-mode-charging");
        assert_eq!(machine.snapshot_json(), text, "snapshot_json must agree with the last apply_json result");
    }

    #[test]
    fn apply_json_names_the_exact_problem_rather_than_failing_silently() {
        let mut machine = TransportMachine::new("desktop-1");
        let error = machine.apply_json(r#"{"event":"NotARealEvent"}"#).unwrap_err();
        assert!(error.contains("NotARealEvent"), "{error}");
        let error = machine.apply_json(r#"{"event":"UsbCableUnusable"}"#).unwrap_err();
        assert!(error.contains("diagnostic_code"), "{error}");
        let error = machine.apply_json("not json").unwrap_err();
        assert!(error.contains("malformed"), "{error}");
    }

    #[test]
    fn android_and_ios_catalogues_resolve_through_the_same_state_machine() {
        for phone in [PhoneOs::Ios, PhoneOs::Android] {
            let mut machine = TransportMachine::new("desktop-1");
            machine.apply(TransportEvent::SelectUsb);
            machine.apply(TransportEvent::UsbCableUnusable(phone.cable_not_detected()));
            assert_eq!(machine.state(), TransportState::UsbCableDetectedActionRequired);
        }
    }

    #[test]
    fn cable_attached_clears_cable_not_detected_back_to_waiting_after_detach() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectUsb);
        assert_eq!(
            machine.diagnostic_code(),
            Some(DiagnosticCode::TransportUsbSelectedWaiting)
        );

        machine.apply(TransportEvent::CableDetached);
        assert!(!machine.cable_present());
        assert_eq!(
            machine.diagnostic_code(),
            Some(PhoneOs::current().cable_not_detected())
        );

        machine.apply(TransportEvent::CableAttached);
        assert!(machine.cable_present());
        assert!(machine.connecting());
        assert_eq!(machine.state(), TransportState::UsbCableDetectedActionRequired);
        assert_eq!(
            machine.diagnostic_code(),
            Some(DiagnosticCode::TransportUsbSelectedWaiting)
        );
        assert!(!machine.wifi_socket_permitted());
    }

    #[test]
    fn cable_attached_clears_no_cable_after_wait_diagnostic() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectUsb);
        machine.apply(TransportEvent::UsbNoCableAfterWait(
            DiagnosticCode::UsbMidiCableNotDetected,
        ));
        assert!(!machine.cable_present());
        assert_eq!(
            machine.diagnostic_code(),
            Some(DiagnosticCode::UsbMidiCableNotDetected)
        );

        machine.apply(TransportEvent::CableAttached);
        assert!(machine.cable_present());
        assert!(machine.connecting());
        assert_eq!(machine.state(), TransportState::UsbCableDetectedActionRequired);
        assert_eq!(
            machine.diagnostic_code(),
            Some(DiagnosticCode::TransportUsbSelectedWaiting)
        );
        assert!(!machine.wifi_socket_permitted());
    }

    #[test]
    fn usb_transport_error_with_waiting_blocks_verified_link_without_saying_no_cable() {
        let mut machine = TransportMachine::new("desktop-1");
        machine.apply(TransportEvent::SelectUsb);
        machine.apply(TransportEvent::CableAttached);

        // Before verification, a transport error while the cable is still
        // present keeps the waiting diagnostic rather than cable-not-detected.
        machine.apply(TransportEvent::UsbTransportError(
            DiagnosticCode::TransportUsbSelectedWaiting,
        ));
        assert!(machine.cable_present());
        assert_eq!(machine.state(), TransportState::UsbCableDetectedActionRequired);
        assert_eq!(
            machine.diagnostic_code(),
            Some(DiagnosticCode::TransportUsbSelectedWaiting)
        );
        assert!(!machine.wifi_socket_permitted());

        // Once verified, a transport error moves to TransportMismatchBlocked
        // (zero silent fallback to Wi-Fi) and still allows automatic recovery.
        machine.apply(TransportEvent::UsbLinkVerified);
        assert_eq!(machine.state(), TransportState::UsbConnected);
        machine.apply(TransportEvent::UsbTransportError(
            DiagnosticCode::TransportUsbSelectedWaiting,
        ));
        assert_eq!(machine.state(), TransportState::TransportMismatchBlocked);
        assert_eq!(
            machine.diagnostic_code(),
            Some(DiagnosticCode::TransportUsbDisconnected)
        );
        assert!(!machine.wifi_socket_permitted());

        machine.apply(TransportEvent::CableAttached);
        assert!(machine.connecting());
        assert_eq!(machine.state(), TransportState::TransportMismatchBlocked);
        machine.apply(TransportEvent::UsbLinkVerified);
        assert_eq!(machine.state(), TransportState::UsbConnected);
        assert_eq!(machine.diagnostic_code(), None);
    }
}
