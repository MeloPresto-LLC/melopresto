// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import Foundation

/// Editable user-visible copy for the secured Jammer-to-Score link.
/// `™` stays on the top `MeloPresto™ Jammer` header alone; every lower
/// heading, helper line, and button here is plain "MeloPresto Score".
enum ScoreLinkStrings {
    static let destinationLabel = "MeloPresto Score (native MIDI 2.0)"
    static let discoveryLooking = "Looking for MeloPresto Score on your computer…"
    static let discoveryUnavailable = "Automatic discovery is unavailable. Enter your computer’s address below."
    static let discoveryWaiting = "Waiting for your computer to advertise MeloPresto Score…"
    static let discoveryNone = "No MeloPresto Score computer found yet."
    static let discoveryLocalNetworkDenied = "iOS Local Network access is off for MeloPresto Jammer, so it cannot find MeloPresto Score on your computer. Turn it on in Settings → Privacy & Security → Local Network, or enter your computer’s address below."
    static let discoveryFound = "MeloPresto Score computer found."
    static let invitationTitle = "Pair with Score"
    static let invitationInstructions = "Confirm the code shown on your computer, then paste the invitation from MeloPresto Score on your computer."
    static let pairingCodeUnavailable = "Waiting for your computer to show a pairing code."
    static let tooOldComputer = "The MeloPresto app on your computer is too old. Update it to connect."
    static let tooOldPhone = "The MeloPresto app on your phone is too old. Update it to connect."
    static let pairingCodeMismatch = "The code didn’t match. Try pairing again."
    static let connectionPaused = "MeloPresto Score connection paused."
    static let invitationNeeded = "Paste a fresh invitation from your computer."
    static let statusUnavailable = "MeloPresto Score connection status unavailable."
    static let manualAddressNeeded = "Enter your computer’s address to connect."
    static let invalidInvitation = "Invalid MeloPresto Score invitation. Copy a fresh invitation from your computer."
    static let usbWaiting = "Waiting for MeloPresto Score over USB."
    static let usbConnected = "Connected to MeloPresto Score over USB."
}
