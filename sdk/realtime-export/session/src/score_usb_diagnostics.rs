// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Stable diagnostic codes for the Jammer side of the USB link to
//! MeloPresto™ Score, one per approved diagnostic row that Jammer, rather
//! than Score, can show.
//!
//! The code strings are shared vocabulary with MeloPresto Score's own
//! `src/engraving/melo/score-usb/src/diagnostics.rs` (`usbmux.*` for the
//! iPhone `usbmuxd` tunnel, `usbmidi.*` for Android class-compliant
//! USB-MIDI, `transport.*` for transport-level states); only the message
//! text differs, because the two apps say different sentences about the
//! same condition. Every message names the exact OS component responsible
//! (usbmuxd, the "Trust This Computer" prompt, Android USB Preferences)
//! rather than "a driver" or "the system".

use crate::score_usb_transport::TransportState;
use serde::{Deserialize, Serialize};

/// Which mobile OS this build of Jammer runs on. Selected at compile time,
/// because the transport that is even possible differs per phone OS.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum PhoneOs {
    Ios,
    Android,
}

impl PhoneOs {
    pub const fn current() -> Self {
        #[cfg(target_os = "ios")]
        {
            Self::Ios
        }
        #[cfg(not(target_os = "ios"))]
        {
            Self::Android
        }
    }

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Ios => "iOS",
            Self::Android => "Android",
        }
    }

    /// The "nothing is attached" diagnostic for this phone's USB transport.
    pub const fn cable_not_detected(self) -> DiagnosticCode {
        match self {
            Self::Ios => DiagnosticCode::UsbmuxCableNotDetected,
            Self::Android => DiagnosticCode::UsbMidiCableNotDetected,
        }
    }
}

/// Which physical transport the diagnostic is about.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum DiagnosticTransport {
    /// The usbmuxd TCP tunnel, used by an iPhone.
    Usbmux,
    /// Class-compliant USB-MIDI, used by an Android phone.
    UsbMidi,
    Wifi,
}

impl DiagnosticTransport {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Usbmux => "usbmuxd",
            Self::UsbMidi => "USB-MIDI",
            Self::Wifi => "Wi-Fi",
        }
    }
}

/// The one action Jammer offers next to the diagnostic sentence. Mirrors
/// Score's `RemediationKind`; only the kinds Jammer can itself perform are
/// non-`None` here (Jammer never shows "Open Microsoft Store" or "Copy
/// command" — those are Score-side desktop fixes).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum RemediationKind {
    None,
    CheckAgain,
    OpenUsbSettings,
    RetryUsb,
    SwitchToWifi,
    UseUsb,
}

impl RemediationKind {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::None => "None",
            Self::CheckAgain => "CheckAgain",
            Self::OpenUsbSettings => "OpenUsbSettings",
            Self::RetryUsb => "RetryUsb",
            Self::SwitchToWifi => "SwitchToWifi",
            Self::UseUsb => "UseUsb",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Remediation {
    pub kind: RemediationKind,
}

impl Remediation {
    pub const fn none() -> Self {
        Self {
            kind: RemediationKind::None,
        }
    }

    pub const fn plain(kind: RemediationKind) -> Self {
        Self { kind }
    }
}

macro_rules! diagnostic_codes {
    ($($variant:ident => $code:literal),+ $(,)?) => {
        /// Stable, loggable identifiers shared with MeloPresto Score's own
        /// diagnostic catalogue.
        #[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
        pub enum DiagnosticCode {
            $($variant),+
        }

        impl DiagnosticCode {
            pub const ALL: &'static [DiagnosticCode] = &[$(DiagnosticCode::$variant),+];

            pub const fn as_str(self) -> &'static str {
                match self {
                    $(Self::$variant => $code),+
                }
            }

            pub fn parse(value: &str) -> Option<Self> {
                match value {
                    $($code => Some(Self::$variant),)+
                    _ => None,
                }
            }
        }
    };
}

diagnostic_codes! {
    // iPhone over the usbmuxd tunnel.
    UsbmuxCableNotDetected => "usbmux.cable-not-detected",
    UsbmuxChargeOnlyCable => "usbmux.charge-only-cable",
    UsbmuxDeviceNotTrusted => "usbmux.device-not-trusted",
    UsbmuxWindowsAppleDevicesMissing => "usbmux.windows-apple-devices-missing",
    UsbmuxLinuxServiceNotRunning => "usbmux.linux-service-not-running",
    UsbmuxJammerNotReady => "usbmux.jammer-not-ready",
    // Android over class-compliant USB-MIDI.
    UsbMidiAndroidUsbModeCharging => "usbmidi.android-usb-mode-charging",
    UsbMidiAndroidPortBusy => "usbmidi.android-port-busy",
    UsbMidiAndroidPermissionPending => "usbmidi.android-permission-pending",
    UsbMidiCableNotDetected => "usbmidi.cable-not-detected",
    UsbMidiChargeOnlyCable => "usbmidi.charge-only-cable",
    UsbMidiLinuxPermissionMissing => "usbmidi.linux-permission-missing",
    // Transport-level states that are not a per-OS setup problem.
    TransportUsbDisconnected => "transport.usb-disconnected",
    TransportUsbCableDetectedOffer => "transport.usb-cable-detected",
    TransportWifiDisconnected => "transport.wifi-disconnected",
    TransportUsbSelectedWaiting => "transport.usb-selected-waiting",
}

impl DiagnosticCode {
    pub const fn transport(self) -> DiagnosticTransport {
        match self {
            Self::UsbmuxCableNotDetected
            | Self::UsbmuxChargeOnlyCable
            | Self::UsbmuxDeviceNotTrusted
            | Self::UsbmuxWindowsAppleDevicesMissing
            | Self::UsbmuxLinuxServiceNotRunning
            | Self::UsbmuxJammerNotReady => DiagnosticTransport::Usbmux,
            Self::UsbMidiAndroidUsbModeCharging
            | Self::UsbMidiAndroidPortBusy
            | Self::UsbMidiAndroidPermissionPending
            | Self::UsbMidiCableNotDetected
            | Self::UsbMidiChargeOnlyCable
            | Self::UsbMidiLinuxPermissionMissing => DiagnosticTransport::UsbMidi,
            Self::TransportWifiDisconnected => DiagnosticTransport::Wifi,
            Self::TransportUsbDisconnected
            | Self::TransportUsbCableDetectedOffer
            | Self::TransportUsbSelectedWaiting => DiagnosticTransport::Usbmux,
        }
    }

    /// The state this diagnostic is shown in. A lost link is blocked, never
    /// disconnected, so a dropped cable can never look like an ordinary
    /// disconnect and invite an implicit Wi-Fi reconnect.
    pub const fn state(self) -> TransportState {
        match self {
            Self::TransportUsbDisconnected => TransportState::TransportMismatchBlocked,
            Self::TransportUsbCableDetectedOffer => TransportState::WifiConnected,
            Self::TransportWifiDisconnected => TransportState::Disconnected,
            _ => TransportState::UsbCableDetectedActionRequired,
        }
    }

    /// True where the code is only reachable on one phone OS.
    pub const fn restricted_to(self) -> Option<PhoneOs> {
        match self {
            Self::UsbmuxCableNotDetected
            | Self::UsbmuxChargeOnlyCable
            | Self::UsbmuxDeviceNotTrusted
            | Self::UsbmuxWindowsAppleDevicesMissing
            | Self::UsbmuxLinuxServiceNotRunning
            | Self::UsbmuxJammerNotReady => Some(PhoneOs::Ios),
            Self::UsbMidiAndroidUsbModeCharging
            | Self::UsbMidiAndroidPortBusy
            | Self::UsbMidiAndroidPermissionPending
            | Self::UsbMidiCableNotDetected
            | Self::UsbMidiChargeOnlyCable
            | Self::UsbMidiLinuxPermissionMissing => Some(PhoneOs::Android),
            _ => None,
        }
    }
}

/// One fully resolved row: what Jammer says about it and the single action
/// offered next to the sentence. Approved copy, Jammer's side of the
/// diagnostic catalogue.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Diagnostic {
    pub code: &'static str,
    pub state: &'static str,
    pub transport: &'static str,
    pub message: String,
    pub remediation: Remediation,
}

pub fn diagnostic(code: DiagnosticCode) -> Diagnostic {
    let (message, remediation): (String, Remediation) = match code {
        DiagnosticCode::UsbmuxCableNotDetected => (
            "Connect this iPhone to your computer with a USB cable.".to_owned(),
            Remediation::none(),
        ),
        DiagnosticCode::UsbmuxChargeOnlyCable => (
            "This cable only charges your iPhone. Use a cable that carries data.".to_owned(),
            Remediation::none(),
        ),
        DiagnosticCode::UsbmuxDeviceNotTrusted => (
            "Tap Trust on the \u{201c}Trust This Computer?\u{201d} prompt to connect over USB."
                .to_owned(),
            Remediation::plain(RemediationKind::CheckAgain),
        ),
        DiagnosticCode::UsbmuxWindowsAppleDevicesMissing => (
            "Your Windows computer needs Apple's \u{201c}Apple Devices\u{201d} app. Score on \
             Windows shows how."
                .to_owned(),
            Remediation::plain(RemediationKind::CheckAgain),
        ),
        DiagnosticCode::UsbmuxLinuxServiceNotRunning => (
            "Your Linux computer needs the usbmuxd service running. Score on Linux shows how."
                .to_owned(),
            Remediation::plain(RemediationKind::CheckAgain),
        ),
        DiagnosticCode::UsbmuxJammerNotReady => (
            "Choose USB to send notes to Score.".to_owned(),
            Remediation::none(),
        ),
        DiagnosticCode::UsbMidiAndroidUsbModeCharging => (
            "Your phone's USB mode is set to Charging. Switch it to MIDI in Android USB \
             Preferences to send notes over this cable."
                .to_owned(),
            Remediation::plain(RemediationKind::OpenUsbSettings),
        ),
        DiagnosticCode::UsbMidiAndroidPortBusy => (
            "Android's USB MIDI peripheral port is already in use by another app. Close the \
             other MIDI app, then retry USB."
                .to_owned(),
            Remediation::plain(RemediationKind::RetryUsb),
        ),
        DiagnosticCode::UsbMidiAndroidPermissionPending => (
            "Your phone is asking for permission to connect — check its screen.".to_owned(),
            Remediation::none(),
        ),
        DiagnosticCode::UsbMidiCableNotDetected => (
            "Connect this phone to your computer with a USB cable.".to_owned(),
            Remediation::none(),
        ),
        DiagnosticCode::UsbMidiChargeOnlyCable => (
            "This cable only charges your phone. Use a cable that carries data.".to_owned(),
            Remediation::none(),
        ),
        DiagnosticCode::UsbMidiLinuxPermissionMissing => (
            "Your Linux computer needs permission to use USB MIDI. Score on Linux shows how."
                .to_owned(),
            Remediation::plain(RemediationKind::CheckAgain),
        ),
        DiagnosticCode::TransportUsbDisconnected => (
            "USB disconnected. Notes are not reaching Score, and Jammer will not switch to \
             Wi-Fi on its own."
                .to_owned(),
            Remediation::plain(RemediationKind::RetryUsb),
        ),
        DiagnosticCode::TransportUsbCableDetectedOffer => (
            "USB cable detected.".to_owned(),
            Remediation::plain(RemediationKind::UseUsb),
        ),
        DiagnosticCode::TransportWifiDisconnected => (
            "Wi-Fi disconnected.".to_owned(),
            Remediation::plain(RemediationKind::CheckAgain),
        ),
        DiagnosticCode::TransportUsbSelectedWaiting => (
            "Waiting for MeloPresto Score over USB.".to_owned(),
            Remediation::plain(RemediationKind::CheckAgain),
        ),
    };
    Diagnostic {
        code: code.as_str(),
        state: code.state().as_str(),
        transport: code.transport().as_str(),
        message,
        remediation,
    }
}

/// The whole catalogue reachable on `phone`, for the test that asserts
/// every specified row exists and the documentation generator.
pub fn catalog(phone: PhoneOs) -> Vec<Diagnostic> {
    DiagnosticCode::ALL
        .iter()
        .filter(|code| code.restricted_to().is_none_or(|owner| owner == phone))
        .map(|code| diagnostic(*code))
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_code_round_trips_through_its_stable_string() {
        for code in DiagnosticCode::ALL {
            assert_eq!(DiagnosticCode::parse(code.as_str()), Some(*code));
        }
    }

    #[test]
    fn codes_are_namespaced_identically_to_scores_catalogue() {
        for code in DiagnosticCode::ALL {
            let prefix = code.as_str().split('.').next().unwrap();
            assert!(matches!(prefix, "usbmux" | "usbmidi" | "transport"));
        }
    }

    #[test]
    fn ios_catalogue_contains_no_android_only_code_and_vice_versa() {
        for phone in [PhoneOs::Ios, PhoneOs::Android] {
            for row in catalog(phone) {
                let code = DiagnosticCode::parse(row.code).unwrap();
                assert!(code.restricted_to().is_none_or(|owner| owner == phone));
            }
        }
    }

    #[test]
    fn no_row_blames_an_unnamed_driver_or_the_system() {
        for phone in [PhoneOs::Ios, PhoneOs::Android] {
            for row in catalog(phone) {
                let message = row.message.to_lowercase();
                assert!(!message.contains("a driver"), "{}: {}", row.code, row.message);
                assert!(!message.contains("the system"), "{}: {}", row.code, row.message);
            }
        }
    }

    #[test]
    fn a_fix_that_jammer_cannot_perform_offers_no_button() {
        for code in [
            DiagnosticCode::UsbmuxChargeOnlyCable,
            DiagnosticCode::UsbMidiChargeOnlyCable,
            DiagnosticCode::UsbMidiAndroidPermissionPending,
            DiagnosticCode::UsbmuxCableNotDetected,
            DiagnosticCode::UsbMidiCableNotDetected,
            DiagnosticCode::UsbmuxJammerNotReady,
        ] {
            assert_eq!(diagnostic(code).remediation.kind, RemediationKind::None);
        }
    }

    #[test]
    fn a_lost_link_is_blocked_and_never_disconnected() {
        let blocked = diagnostic(DiagnosticCode::TransportUsbDisconnected);
        assert_eq!(blocked.state, "Transport_Mismatch_Blocked");
        assert_eq!(blocked.remediation.kind, RemediationKind::RetryUsb);
        assert!(blocked.message.contains("will not switch to Wi-Fi on its own"));
    }

    #[test]
    fn android_port_busy_diagnostic_is_distinct_from_charging_mode() {
        let busy = diagnostic(DiagnosticCode::UsbMidiAndroidPortBusy);
        assert_eq!(busy.code, "usbmidi.android-port-busy");
        assert_eq!(busy.state, "USB_CableDetected_ActionRequired");
        assert_eq!(busy.transport, "USB-MIDI");
        assert_eq!(busy.remediation.kind, RemediationKind::RetryUsb);
        assert!(!busy.message.to_lowercase().contains("charging"));
        assert_eq!(DiagnosticCode::UsbMidiAndroidPortBusy.restricted_to(), Some(PhoneOs::Android));
    }

    #[test]
    fn no_row_says_i_tapped_trust_or_mentions_aoa() {
        for phone in [PhoneOs::Ios, PhoneOs::Android] {
            for row in catalog(phone) {
                let message = row.message.to_lowercase();
                assert!(!message.contains("i tapped trust"), "{}", row.code);
                assert!(!message.contains("aoa"), "{}", row.code);
                assert!(!message.contains("open accessory"), "{}", row.code);
            }
        }
    }
}
