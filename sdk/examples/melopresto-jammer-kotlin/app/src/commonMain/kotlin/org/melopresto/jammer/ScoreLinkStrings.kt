// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

/**
 * Editable user-visible copy for the secured Jammer-to-Score link.
 * `™` stays on the top `MeloPresto™ Jammer` header alone; every lower
 * heading, helper line, and button here is plain "MeloPresto Score".
 */
internal object ScoreLinkStrings {
    const val sectionTitle = "MeloPresto Score"
    const val destinationLabel = "MeloPresto Score (native MIDI 2.0)"
    const val discoveredComputersLabel = "MeloPresto Score on your computer"
    const val invitationLabel = "Pairing invitation from your computer"
    const val invitationHelp = "Paste the invitation from MeloPresto Score on your computer."
    const val manualAddressLabel = "MeloPresto Score on your computer"
    const val manualAddressHelp = "Enter your computer’s local hostname or IP address."
    const val connect = "Connect to Score"
    const val pasteInvitation = "Paste invitation…"
    const val chooseComputer = "Choose your computer"
    const val playTuningNote = "Jammer matches the staff’s tuning and reference pitch while connected. Disconnecting restores your settings."
    const val pairingTitle = "Pair with Score"
    const val pair = "Pair with Score"
    const val disconnect = "Disconnect from Score"
    const val invalidInvitation = "Invalid MeloPresto Score invitation. Copy a fresh invitation from your computer."
    const val noPhoneAudio = "Phone audio is unavailable."
    const val discoveryLooking = "Looking for MeloPresto Score on your computer…"
    const val discoveryFound = "MeloPresto Score computer found."
    const val discoveryStopped = "MeloPresto Score discovery stopped."
    const val discoveryUnavailable = "Automatic discovery is unavailable. Enter your computer’s address below."
    const val discoveryWaiting = "Waiting for your computer to advertise MeloPresto Score…"
    const val discoveryNone = "No MeloPresto Score computer found yet."
    const val confirmCode = "Confirm pairing code"
    fun computerShowsCode(code: String) = "Your computer shows pairing code $code."
    const val pairingCodeUnavailable = "Waiting for your computer to show a pairing code."
    const val pairingCodeMismatch = "The code didn’t match. Try pairing again."
    const val tooOldComputer = "The MeloPresto app on your computer is too old. Update it to connect."
    const val tooOldPhone = "The MeloPresto app on your phone is too old. Update it to connect."
    const val disconnected = "Disconnected from MeloPresto Score."
}
