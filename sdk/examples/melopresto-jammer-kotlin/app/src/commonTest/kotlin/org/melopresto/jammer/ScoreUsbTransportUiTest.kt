// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

class ScoreUsbTransportUiTest {
    @Test
    fun parsesEveryStateTheRustMachineCanSnapshot() {
        val disconnected = parseTransportSnapshot(
            """{"state":"Disconnected","selected_transport":"None","active_transport":"None","connecting":false,"cable_present":false,"usb_offer":false,"wifi_socket_permitted":false,"usb_listener_permitted":false,"diagnostic":null,"actions":[]}""",
        )
        assertEquals(TransportUiState.Disconnected, disconnected.state)
        assertEquals(SelectedTransportUi.None, disconnected.selectedTransport)
        assertNull(disconnected.diagnostic)

        val actionRequired = parseTransportSnapshot(
            """{"state":"USB_CableDetected_ActionRequired","selected_transport":"USB","active_transport":"None","connecting":false,"cable_present":true,"usb_offer":false,"wifi_socket_permitted":false,"usb_listener_permitted":true,"diagnostic":{"code":"usbmidi.android-usb-mode-charging","state":"USB_CableDetected_ActionRequired","transport":"USB-MIDI","message":"Your phone's USB mode is set to Charging. Switch it to MIDI in Android USB Preferences to send notes over this cable.","remediation":{"kind":"OpenUsbSettings"}},"actions":["RetryUsb","CheckAgain","SwitchToWifi"]}""",
        )
        assertEquals(TransportUiState.UsbCableDetectedActionRequired, actionRequired.state)
        assertEquals("usbmidi.android-usb-mode-charging", actionRequired.diagnostic?.code)
        assertEquals("OpenUsbSettings", actionRequired.diagnostic?.remediationKind)
        assertEquals(listOf("RetryUsb", "CheckAgain", "SwitchToWifi"), actionRequired.actions)

        val connected = parseTransportSnapshot(
            """{"state":"USB_Connected","selected_transport":"USB","active_transport":"USB","connecting":false,"cable_present":true,"usb_offer":false,"wifi_socket_permitted":false,"usb_listener_permitted":true,"diagnostic":null,"actions":["Disconnect"]}""",
        )
        assertEquals(TransportUiState.UsbConnected, connected.state)

        val wifi = parseTransportSnapshot(
            """{"state":"WiFi_Connected","selected_transport":"Wi-Fi","active_transport":"Wi-Fi","connecting":false,"cable_present":false,"usb_offer":false,"wifi_socket_permitted":true,"usb_listener_permitted":false,"diagnostic":null,"actions":["Disconnect"]}""",
        )
        assertEquals(TransportUiState.WifiConnected, wifi.state)
        assertEquals(SelectedTransportUi.Wifi, wifi.selectedTransport)

        val blocked = parseTransportSnapshot(
            """{"state":"Transport_Mismatch_Blocked","selected_transport":"USB","active_transport":"None","connecting":false,"cable_present":false,"usb_offer":false,"wifi_socket_permitted":false,"usb_listener_permitted":true,"diagnostic":{"code":"transport.usb-disconnected","state":"Transport_Mismatch_Blocked","transport":"usbmuxd","message":"USB disconnected. Notes are not reaching Score, and Jammer will not switch to Wi-Fi on its own.","remediation":{"kind":"RetryUsb"}},"actions":["RetryUsb","SwitchToWifi"]}""",
        )
        assertEquals(TransportUiState.TransportMismatchBlocked, blocked.state)
        assertEquals("RetryUsb", blocked.diagnostic?.remediationKind)
    }

    @Test
    fun anErrorResponseSurfacesAsADisconnectedDiagnosticRatherThanThrowing() {
        val snapshot = parseTransportSnapshot("""{"error":"Phone audio is unavailable."}""")
        assertEquals(TransportUiState.Disconnected, snapshot.state)
        assertEquals("Phone audio is unavailable.", snapshot.diagnostic?.message)
    }

    @Test
    fun everyStateIsDistinguishedByShapeOrWordingNeverColourAlone() {
        val appearances = TransportUiState.entries.map { state ->
            transportPillAppearance(TransportSnapshotUi.initial.copy(state = state))
        }
        // USB_Connected and WiFi_Connected deliberately share glyph and border
        // (both are a verified link, §3.2) and are told apart only by label
        // wording ("USB" vs "Wi-Fi") — itself a non-colour differentiator, so
        // the full (glyph, border, label) triple must still be unique per state.
        val identities = appearances.map { Triple(it.glyph, it.borderDashed to it.borderWidth, it.label) }
        assertEquals(identities.size, identities.toSet().size, "every state must be fully distinguishable without colour")
        val labels = appearances.map { it.label }
        assertEquals(labels.size, labels.toSet().size, "every state must have distinct label wording")
    }

    @Test
    fun pillAccessibleNameNamesTheOtherDeviceAndTheState() {
        val appearance = transportPillAppearance(TransportSnapshotUi.initial.copy(state = TransportUiState.TransportMismatchBlocked))
        assertEquals("USB disconnected", appearance.label)
        assertTrue(appearance.borderDashed)
    }

    @Test
    fun stateSentenceReflectsSelectedWifiWhileDisconnected() {
        assertEquals(
            "Choose USB or Wi-Fi to connect to MeloPresto Score.",
            scoreUsbStateSentence(TransportSnapshotUi.initial),
        )
        assertEquals(
            "Pair with MeloPresto Score over Wi-Fi.",
            scoreUsbStateSentence(TransportSnapshotUi.initial.copy(selectedTransport = SelectedTransportUi.Wifi)),
        )
    }

    @Test
    fun transportVectorIconsBuildWithExpectedViewportSize() {
        assertEquals("UsbTransport", UsbTransportIcon.name)
        assertEquals("WifiTransport", WifiTransportIcon.name)
        assertEquals(24f, UsbTransportIcon.viewportWidth)
        assertEquals(24f, WifiTransportIcon.viewportWidth)
    }
}
