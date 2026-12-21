// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * The per-platform native calls behind the USB-vs-Wi-Fi transport state
 * machine (`USB_TRANSPORT_UX_SPEC.md` §4): Android implements this over JNI
 * (`JammerAudioEngine`'s `nativeUsbTransport*`), iOS over the
 * `melo_ios_audio_usb_transport_*` C ABI (`IosAudioOutput`). Both call
 * through to the one `TransportMachine` the Rust engine owns, so Jammer's
 * shared Compose UI never re-derives the state machine itself.
 */
interface JammerScoreUsbPort {
    /** The current snapshot, read without moving the machine. */
    fun transportSnapshotJson(): String

    /** Applies one event; `eventJson` is `{"event":"...","diagnostic_code":"..."}`. */
    fun applyTransportEvent(eventJson: String): String
}

/** One of the five states `USB_TRANSPORT_UX_SPEC.md` §3.2/§4.1 names, and only five. */
enum class TransportUiState {
    Disconnected,
    UsbCableDetectedActionRequired,
    UsbConnected,
    WifiConnected,
    TransportMismatchBlocked,
}

enum class SelectedTransportUi { None, Usb, Wifi }

data class TransportDiagnosticUi(val code: String, val message: String, val remediationKind: String)

/** The flattened view `TransportMachine::snapshot` projects as JSON; see `score_usb_transport.rs`. */
data class TransportSnapshotUi(
    val state: TransportUiState,
    val selectedTransport: SelectedTransportUi,
    val connecting: Boolean,
    val cablePresent: Boolean,
    val usbOffer: Boolean,
    val diagnostic: TransportDiagnosticUi?,
    val actions: List<String>,
) {
    companion object {
        val initial = TransportSnapshotUi(
            state = TransportUiState.Disconnected,
            selectedTransport = SelectedTransportUi.None,
            connecting = false,
            cablePresent = false,
            usbOffer = false,
            diagnostic = null,
            actions = emptyList(),
        )
    }
}

private fun parseTransportState(value: String): TransportUiState = when (value) {
    "Disconnected" -> TransportUiState.Disconnected
    "USB_CableDetected_ActionRequired" -> TransportUiState.UsbCableDetectedActionRequired
    "USB_Connected" -> TransportUiState.UsbConnected
    "WiFi_Connected" -> TransportUiState.WifiConnected
    "Transport_Mismatch_Blocked" -> TransportUiState.TransportMismatchBlocked
    else -> TransportUiState.Disconnected
}

private fun parseSelectedTransport(value: String): SelectedTransportUi = when (value) {
    "USB" -> SelectedTransportUi.Usb
    "Wi-Fi" -> SelectedTransportUi.Wifi
    else -> SelectedTransportUi.None
}

/**
 * Parses one `TransportSnapshot` JSON object from the native port. An
 * `{"error":"..."}` response (a malformed event, or the handle being
 * unavailable) is surfaced as `Disconnected` with that message as the
 * diagnostic, never silently dropped.
 */
fun parseTransportSnapshot(json: String): TransportSnapshotUi {
    val root = Json.parseToJsonElement(json).jsonObject
    root["error"]?.jsonPrimitive?.contentOrNull?.let { message ->
        return TransportSnapshotUi.initial.copy(
            diagnostic = TransportDiagnosticUi(code = "", message = message, remediationKind = "None"),
        )
    }
    val diagnostic: JsonElement? = root["diagnostic"]
    return TransportSnapshotUi(
        state = parseTransportState(root.getValue("state").jsonPrimitive.content),
        selectedTransport = parseSelectedTransport(root.getValue("selected_transport").jsonPrimitive.content),
        connecting = root.getValue("connecting").jsonPrimitive.boolean,
        cablePresent = root.getValue("cable_present").jsonPrimitive.boolean,
        usbOffer = root.getValue("usb_offer").jsonPrimitive.boolean,
        diagnostic = diagnostic?.takeIf { it !is kotlinx.serialization.json.JsonNull }?.jsonObject?.let {
            TransportDiagnosticUi(
                code = it.getValue("code").jsonPrimitive.content,
                message = it.getValue("message").jsonPrimitive.content,
                remediationKind = it.getValue("remediation").jsonObject.getValue("kind").jsonPrimitive.content,
            )
        },
        actions = root.getValue("actions").jsonArray.map { it.jsonPrimitive.content },
    )
}

/** One state's pill anatomy: label, glyph and border never rely on colour alone (§3.2). */
internal data class TransportPillAppearance(
    val label: String,
    val glyph: String,
    val borderColor: Color,
    val borderDashed: Boolean,
    val borderWidth: androidx.compose.ui.unit.Dp,
)

internal fun transportPillAppearance(snapshot: TransportSnapshotUi): TransportPillAppearance = when (snapshot.state) {
    TransportUiState.Disconnected -> TransportPillAppearance(
        label = "Not connected", glyph = "○", borderColor = JammerPalette.Muted, borderDashed = true, borderWidth = 1.5.dp,
    )
    TransportUiState.UsbCableDetectedActionRequired -> TransportPillAppearance(
        label = "USB · Fix needed", glyph = "△", borderColor = JammerPalette.ActionInk, borderDashed = false, borderWidth = 2.dp,
    )
    TransportUiState.UsbConnected -> TransportPillAppearance(
        label = "USB", glyph = "✓", borderColor = JammerPalette.Rosewood, borderDashed = false, borderWidth = 1.5.dp,
    )
    TransportUiState.WifiConnected -> TransportPillAppearance(
        label = "Wi-Fi", glyph = "✓", borderColor = JammerPalette.Rosewood, borderDashed = false, borderWidth = 1.5.dp,
    )
    TransportUiState.TransportMismatchBlocked -> TransportPillAppearance(
        label = "USB disconnected", glyph = "✕", borderColor = JammerPalette.BlockedInk, borderDashed = true, borderWidth = 2.dp,
    )
}

/**
 * The persistent pill (`USB_TRANSPORT_UX_SPEC.md` §3): `deviceLabel` names
 * the *other* device ("Score" on Jammer, "Jammer" on Score), so the full
 * accessible name reads e.g. "Score, USB disconnected". Never a tooltip,
 * never auto-dismissing; state changes announce politely (§3.5) rather than
 * stealing focus.
 */
@Composable
fun ScoreTransportPill(snapshot: TransportSnapshotUi, deviceLabel: String, modifier: Modifier = Modifier) {
    val appearance = transportPillAppearance(snapshot)
    val accessibleName = "$deviceLabel, ${appearance.label}"
    Surface(
        color = JammerPalette.Bone,
        contentColor = JammerPalette.Rosewood,
        shape = RoundedCornerShape(50),
        border = BorderStroke(appearance.borderWidth, appearance.borderColor),
        modifier = modifier
            .semantics {
                contentDescription = accessibleName
                liveRegion = LiveRegionMode.Polite
            },
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp),
        ) {
            Text(appearance.glyph, fontSize = 14.sp)
            Text("$deviceLabel · ${appearance.label}", fontSize = 14.sp)
        }
    }
}

/**
 * The compact, display-only badge for the Jammer play screen's button-field
 * interstice (§3.4). It never takes touches — the button-field stays edge
 * to edge — and carries no text of its own; its accessible name is the full
 * pill label.
 */
@Composable
fun ScoreTransportBadge(snapshot: TransportSnapshotUi, deviceLabel: String, modifier: Modifier = Modifier) {
    val appearance = transportPillAppearance(snapshot)
    val accessibleName = "$deviceLabel, ${appearance.label}"
    Surface(
        color = JammerPalette.Bone,
        contentColor = JammerPalette.Rosewood,
        shape = RoundedCornerShape(50),
        border = BorderStroke(appearance.borderWidth, appearance.borderColor),
        modifier = modifier.semantics {
            contentDescription = accessibleName
            liveRegion = LiveRegionMode.Polite
        },
    ) {
        Text(appearance.glyph, fontSize = 14.sp, modifier = Modifier.padding(6.dp))
    }
}

/**
 * The USB | Wi-Fi segmented control (§2.1). Selecting a segment starts that
 * transport immediately — there is no separate "Connect" button for the
 * common path (UX review note 10).
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ScoreTransportSegmentedControl(
    selected: SelectedTransportUi,
    onSelectUsb: () -> Unit,
    onSelectWifi: () -> Unit,
    modifier: Modifier = Modifier,
) {
    SingleChoiceSegmentedButtonRow(modifier = modifier) {
        SegmentedButton(
            selected = selected == SelectedTransportUi.Usb,
            onClick = onSelectUsb,
            shape = SegmentedButtonDefaults.itemShape(index = 0, count = 2),
            modifier = Modifier.semantics { contentDescription = "USB" },
        ) { Text("USB") }
        SegmentedButton(
            selected = selected == SelectedTransportUi.Wifi,
            onClick = onSelectWifi,
            shape = SegmentedButtonDefaults.itemShape(index = 1, count = 2),
            modifier = Modifier.semantics { contentDescription = "Wi-Fi" },
        ) { Text("Wi-Fi") }
    }
}

/** One diagnostic row: a sentence of cause and at most one fix button (§5). */
@Composable
fun ScoreTransportDiagnostic(
    diagnostic: TransportDiagnosticUi,
    onRetryUsb: () -> Unit,
    onSwitchToWifi: () -> Unit,
    onCheckAgain: () -> Unit,
    onOpenUsbSettings: () -> Unit,
    onUseUsb: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(modifier = modifier) {
        Text(diagnostic.message, fontSize = 14.sp, color = JammerPalette.Rosewood)
    }
    val action = when (diagnostic.remediationKind) {
        "RetryUsb" -> "Retry USB" to onRetryUsb
        "SwitchToWifi" -> "Switch to Wi-Fi" to onSwitchToWifi
        "CheckAgain" -> "Check again" to onCheckAgain
        "OpenUsbSettings" -> "Open USB settings" to onOpenUsbSettings
        "UseUsb" -> "Use USB" to onUseUsb
        else -> null
    }
    action?.let { (label, onClick) ->
        OutlinedButton(onClick = onClick, modifier = Modifier.padding(top = 4.dp)) { Text(label) }
    }
}
