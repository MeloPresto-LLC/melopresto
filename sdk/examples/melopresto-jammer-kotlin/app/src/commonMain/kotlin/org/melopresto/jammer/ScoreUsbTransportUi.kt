// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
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
import androidx.compose.ui.text.font.FontWeight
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
 * machine: Android implements this over JNI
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

/** One of the five named transport states, and only five. */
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
 * The persistent pill: `deviceLabel` names the *other* device ("Score" on
 * Jammer, "Jammer" on Score), so the full accessible name reads e.g.
 * "Score, USB disconnected". Never a tooltip, never auto-dismissing; state
 * changes announce politely rather than stealing focus.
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
 * common path (UX review note 10). Active segment: Rosewood fill, Bone text
 * and check glyph. Inactive segment: Bone fill, Rosewood text, a 1.5.dp
 * Rosewood border. Colour never stands alone: the check glyph on the
 * active segment and the "USB"/"Wi-Fi" wording both carry the state too.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ScoreTransportSegmentedControl(
    selected: SelectedTransportUi,
    onSelectUsb: () -> Unit,
    onSelectWifi: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = SegmentedButtonDefaults.colors(
        activeContainerColor = JammerPalette.Rosewood,
        activeContentColor = JammerPalette.Bone,
        activeBorderColor = JammerPalette.Rosewood,
        inactiveContainerColor = JammerPalette.Bone,
        inactiveContentColor = JammerPalette.Rosewood,
        inactiveBorderColor = JammerPalette.Rosewood,
    )
    SingleChoiceSegmentedButtonRow(modifier = modifier) {
        SegmentedButton(
            selected = selected == SelectedTransportUi.Usb,
            onClick = onSelectUsb,
            shape = SegmentedButtonDefaults.itemShape(index = 0, count = 2),
            colors = colors,
            icon = {},
            modifier = Modifier.semantics { contentDescription = "USB" },
        ) { Text(if (selected == SelectedTransportUi.Usb) "✓ USB" else "USB") }
        SegmentedButton(
            selected = selected == SelectedTransportUi.Wifi,
            onClick = onSelectWifi,
            shape = SegmentedButtonDefaults.itemShape(index = 1, count = 2),
            colors = colors,
            icon = {},
            modifier = Modifier.semantics { contentDescription = "Wi-Fi" },
        ) { Text(if (selected == SelectedTransportUi.Wifi) "✓ Wi-Fi" else "Wi-Fi") }
    }
}

/**
 * A warning card for a USB condition the jammist can fix right now: Bone
 * fill, a 2.dp [JammerPalette.ActionInk] border, 12.dp corners, 16.dp
 * internal padding, Rosewood text (Connect › External MIDI state B, and
 * reused as-is for Score's own USB-mode-charging diagnostic).
 */
@Composable
fun ActionRequiredCard(
    headline: String,
    modifier: Modifier = Modifier,
    steps: List<String> = emptyList(),
    caption: String? = null,
    buttonLabel: String? = null,
    onButtonClick: (() -> Unit)? = null,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .background(JammerPalette.Bone, RoundedCornerShape(12.dp))
            .border(2.dp, JammerPalette.ActionInk, RoundedCornerShape(12.dp))
            .padding(16.dp),
    ) {
        Text("△ $headline", color = JammerPalette.Rosewood, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
        if (steps.isNotEmpty()) {
            Column(Modifier.padding(top = 6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                steps.forEachIndexed { index, step ->
                    Text("${index + 1}. $step", color = JammerPalette.Rosewood, fontSize = 14.sp)
                }
            }
        }
        if (buttonLabel != null && onButtonClick != null) {
            Button(onClick = onButtonClick, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).padding(top = 12.dp)) {
                Text(buttonLabel)
            }
        }
        caption?.let {
            Text(it, color = JammerPalette.Rosewood, fontSize = 12.sp, modifier = Modifier.padding(top = 8.dp))
        }
    }
}

/**
 * The blocked-transport card: a dashed [JammerPalette.BlockedInk] border and
 * a ⊗ glyph, with both "Retry USB" and "Switch to Wi-Fi" offered together —
 * the one diagnostic that calls for two buttons rather than §5's usual
 * "at most one fix button" rule, since a lost link is not a problem a
 * single action resolves (retry the same transport, or use the other one).
 */
@Composable
private fun BlockedDiagnosticCard(
    diagnostic: TransportDiagnosticUi,
    onRetryUsb: () -> Unit,
    onSwitchToWifi: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .background(JammerPalette.Bone, RoundedCornerShape(12.dp))
            .border(BorderStroke(2.dp, JammerPalette.BlockedInk), RoundedCornerShape(12.dp))
            .padding(16.dp),
    ) {
        Text("⊗ ${diagnostic.message}", color = JammerPalette.Rosewood, fontSize = 14.sp)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 10.dp)) {
            OutlinedButton(onClick = onRetryUsb) { Text("Retry USB") }
            OutlinedButton(onClick = onSwitchToWifi) { Text("Switch to Wi-Fi") }
        }
    }
}

/**
 * One diagnostic row. [TransportUiState.TransportMismatchBlocked] renders as
 * [BlockedDiagnosticCard] (always both actions); every other diagnostic
 * state renders as an [ActionRequiredCard] with at most one fix button (§5).
 */
@Composable
fun ScoreTransportDiagnostic(
    diagnostic: TransportDiagnosticUi,
    state: TransportUiState,
    onRetryUsb: () -> Unit,
    onSwitchToWifi: () -> Unit,
    onCheckAgain: () -> Unit,
    onOpenUsbSettings: () -> Unit,
    onUseUsb: () -> Unit,
    modifier: Modifier = Modifier,
) {
    if (state == TransportUiState.TransportMismatchBlocked) {
        BlockedDiagnosticCard(diagnostic, onRetryUsb, onSwitchToWifi, modifier)
        return
    }
    val action = when (diagnostic.remediationKind) {
        "RetryUsb" -> "Retry USB" to onRetryUsb
        "SwitchToWifi" -> "Switch to Wi-Fi" to onSwitchToWifi
        "CheckAgain" -> "Check again" to onCheckAgain
        "OpenUsbSettings" -> "Open USB settings" to onOpenUsbSettings
        "UseUsb" -> "Use USB" to onUseUsb
        else -> null
    }
    ActionRequiredCard(
        headline = diagnostic.message,
        buttonLabel = action?.first,
        onButtonClick = action?.second,
        modifier = modifier,
    )
}

/** One sentence of "Surface content" per state (§4.1); never more than one. */
internal fun scoreUsbStateSentence(snapshot: TransportSnapshotUi, deviceLabel: String = "MeloPresto Score"): String = when (snapshot.state) {
    TransportUiState.Disconnected -> "Choose USB or Wi-Fi to connect to $deviceLabel."
    TransportUiState.UsbCableDetectedActionRequired -> snapshot.diagnostic?.message ?: "Checking the USB connection…"
    TransportUiState.UsbConnected -> "Connected to $deviceLabel over USB."
    TransportUiState.WifiConnected -> "Connected to $deviceLabel over Wi-Fi."
    TransportUiState.TransportMismatchBlocked -> "USB disconnected. Notes are not reaching $deviceLabel, and Jammer will not switch to Wi-Fi on its own."
}

/**
 * The USB | Wi-Fi segmented control, state sentence and diagnostic row as
 * one unit for the MeloPresto Score section on Menu › Connect (§2.2): the
 * shared Compose Multiplatform implementation both Android and iOS call
 * from their own surrounding Score UI. `onSelectUsb`/`onSelectWifi` must
 * both apply the matching transport event *and* start or stop the
 * platform's own transport (`ScoreUsbMidiTransport` on Android,
 * `pairScoreUsbJson` on iOS) — this composable only renders the state the
 * port already reports.
 */
@Composable
fun ScoreUsbTransportSection(
    snapshot: TransportSnapshotUi,
    deviceLabel: String = "MeloPresto Score",
    onSelectUsb: () -> Unit,
    onSelectWifi: () -> Unit,
    onRetryUsb: () -> Unit,
    onCheckAgain: () -> Unit,
    onOpenUsbSettings: (() -> Unit)? = null,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier) {
        ScoreTransportSegmentedControl(
            selected = snapshot.selectedTransport,
            onSelectUsb = onSelectUsb,
            onSelectWifi = onSelectWifi,
            modifier = Modifier.fillMaxWidth().padding(top = 8.dp).heightIn(min = 48.dp),
        )
        // A diagnostic already states its own one-sentence cause (§5); the
        // state sentence would otherwise repeat it word for word.
        if (snapshot.diagnostic == null) {
            Text(
                scoreUsbStateSentence(snapshot, deviceLabel),
                color = JammerPalette.Rosewood,
                fontSize = 14.sp,
                modifier = Modifier.padding(top = 8.dp).semantics { liveRegion = LiveRegionMode.Polite },
            )
        }
        snapshot.diagnostic?.let { diagnostic ->
            ScoreTransportDiagnostic(
                diagnostic = diagnostic,
                state = snapshot.state,
                onRetryUsb = onRetryUsb,
                onSwitchToWifi = onSelectWifi,
                onCheckAgain = onCheckAgain,
                onOpenUsbSettings = onOpenUsbSettings ?: {},
                onUseUsb = onSelectUsb,
                modifier = Modifier.padding(top = 8.dp).semantics { liveRegion = LiveRegionMode.Polite },
            )
        }
    }
}
