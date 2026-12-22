// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Which USB function Android reports active while the cable carries data but not MIDI. */
enum class AndroidUsbFunctionMode { Charging, FileTransfer }

/** Android's four live External MIDI USB states (Connect tab §2). */
sealed class AndroidExternalUsbState {
    /** State A: no USB cable carrying data is attached. */
    data object Unplugged : AndroidExternalUsbState()

    /** State B: cable attached, but the USB function is not MIDI yet. */
    data class ActionRequired(val mode: AndroidUsbFunctionMode) : AndroidExternalUsbState()

    /** State C: the cable only charges the phone; it carries no USB data at all. */
    data object PowerOnlyCable : AndroidExternalUsbState()

    /** State D: the USB-MIDI function is active, with any other discovered MIDI ports. */
    data class MidiActive(val otherPorts: List<JammerMenuOption> = emptyList()) : AndroidExternalUsbState()

    companion object {
        val initial: AndroidExternalUsbState = Unplugged
    }
}

internal object ExternalMidiStrings {
    const val unpluggedHint = "Plug in a USB cable to send MIDI to your computer."
    const val chargingHeadline = "USB is set to Charging only"
    const val fileTransferHeadline = "USB is set to File transfer"
    const val step1 = "Swipe down from the top of the screen and tap the Android System · USB notification."
    const val step2 = "Choose MIDI."
    const val autoUpdateCaption = "Updates automatically as soon as you choose MIDI."
    const val powerOnlyCableNote = "This cable only charges your phone. Use a USB cable that carries data."
    const val midiReady = "USB MIDI ready"
    const val openUsbSettings = "Open USB settings"
    const val iosMacAudioMidiSetupHint =
        "To send USB MIDI to a Mac DAW (other than MeloPresto Score), enable this iPhone in macOS Audio MIDI Setup."
}

/**
 * Android's External MIDI section body (Connect tab §2): a quiet hint while
 * unplugged (state A), the shared [ActionRequiredCard] while the USB
 * function is Charging or File transfer (state B), a calm note for a
 * power-only cable (state C), or a compact connected row once USB MIDI is
 * active (state D), listing any other discovered MIDI ports below it.
 */
@Composable
fun AndroidExternalMidiSection(
    state: AndroidExternalUsbState,
    onOpenUsbSettings: (() -> Unit)?,
    modifier: Modifier = Modifier,
) {
    when (state) {
        is AndroidExternalUsbState.Unplugged -> Text14(ExternalMidiStrings.unpluggedHint, modifier)
        is AndroidExternalUsbState.ActionRequired -> ActionRequiredCard(
            headline = if (state.mode == AndroidUsbFunctionMode.Charging) {
                ExternalMidiStrings.chargingHeadline
            } else {
                ExternalMidiStrings.fileTransferHeadline
            },
            steps = listOf(ExternalMidiStrings.step1, ExternalMidiStrings.step2),
            caption = ExternalMidiStrings.autoUpdateCaption,
            buttonLabel = onOpenUsbSettings?.let { ExternalMidiStrings.openUsbSettings },
            onButtonClick = onOpenUsbSettings,
            modifier = modifier,
        )
        is AndroidExternalUsbState.PowerOnlyCable -> Text14(ExternalMidiStrings.powerOnlyCableNote, modifier)
        is AndroidExternalUsbState.MidiActive -> Column(modifier) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(JammerPalette.Bone, RoundedCornerShape(12.dp))
                    .border(1.5.dp, JammerPalette.Rosewood, RoundedCornerShape(12.dp))
                    .padding(horizontal = 14.dp, vertical = 10.dp),
            ) {
                Text14("✓ ${ExternalMidiStrings.midiReady}")
            }
            state.otherPorts.forEach { port ->
                Text14(port.label, Modifier.padding(top = 6.dp, start = 4.dp))
            }
        }
    }
}

/** iOS's one-line helper for reaching a Mac DAW over USB outside MeloPresto Score. */
@Composable
fun IosExternalMidiMacHelperNote(modifier: Modifier = Modifier) {
    Text14(ExternalMidiStrings.iosMacAudioMidiSetupHint, modifier)
}

@Composable
private fun Text14(text: String, modifier: Modifier = Modifier) {
    androidx.compose.material3.Text(text, color = JammerPalette.Rosewood, fontSize = 14.sp, modifier = modifier)
}
