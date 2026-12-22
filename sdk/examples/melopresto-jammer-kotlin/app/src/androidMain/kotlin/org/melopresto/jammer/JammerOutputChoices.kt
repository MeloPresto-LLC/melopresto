// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.background
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.TextButton
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected as semanticsSelected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val ChoiceText = JammerPalette.Rosewood
private val ChoiceNotice = JammerPalette.Rosewood

/**
 * The Play tab's synthesizer choice: which synthesizer plays what the
 * jammist plays on the button-field. This draws what [JammerOutputs] states
 * and passes each tap on; it decides nothing.
 */
@Composable
internal fun JammerSynthesizerChoices(outputs: JammerOutputs, onSynthScreen: () -> Unit) {
    val synth = outputs.synthState
    synth.setup?.let { plugin ->
        val samsungSleeping = outputs.samsungBatterySettings && plugin.availability == SynthAvailability.Sleeping
        AlertDialog(
            onDismissRequest = outputs::dismissSynthSetup,
            title = { Text("Enable ${plugin.displayName}") },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    if (samsungSleeping) {
                        Text("Samsung lists this app as “${plugin.settingsAppName}”.")
                        Text(
                            buildAnnotatedString {
                                append("1. Tap Open Deep sleeping apps below.\n2. On that screen, tap ")
                                withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append("⋮") }
                                append(" (More options), then Remove.\n")
                                append("3. Select only “${plugin.settingsAppName}”, then tap Remove again.\n")
                                append("4. Press Back to return to Jammer.")
                            },
                            modifier = Modifier.padding(top = 12.dp),
                        )
                        Text("Remove takes the app off the sleeping list. It does not uninstall it.", modifier = Modifier.padding(top = 12.dp))
                    } else {
                        Text("In phone settings, enable “${plugin.settingsAppName}”, then return here. If the phone has put it to sleep, remove it from the sleeping-app list.")
                    }
                    Text("Jammer will select ${plugin.displayName} when you return and it is enabled. Other synths may stay asleep. Jammer releases the active synth when you leave.", modifier = Modifier.padding(top = 12.dp))
                    outputs.synthSettingsError?.let { Text(it, modifier = Modifier.padding(top = 8.dp)) }
                }
            },
            confirmButton = {
                TextButton(onClick = { outputs.openSynthSettings(battery = samsungSleeping) }) {
                    Text(if (samsungSleeping) "Open Deep sleeping apps" else "App settings")
                }
            },
            dismissButton = { TextButton(onClick = outputs::dismissSynthSetup) { Text("Cancel") } },
        )
    }
    Column(Modifier.fillMaxWidth().padding(top = 14.dp)) {
        OutputDropdown(
            label = "Synthesizer",
            options = synth.options,
            selected = synth.options.firstOrNull { it.identity == synth.chosen },
            optionLabel = { it.label },
            emptyLabel = synth.chosenName,
            onChoose = { outputs.chooseSynth(it.identity) },
        )
        // Offered only when the chosen synthesizer states a screen of its own.
        if (outputs.chosenSynthHasScreen) {
            Button(onClick = onSynthScreen, modifier = Modifier.padding(top = 4.dp)) {
                Text("Synthesizer screen")
            }
        }
        if (synth.presetsLoading) {
            Text("Loading presets…", color = ChoiceText, fontSize = 14.sp, modifier = Modifier.padding(top = 8.dp))
        } else if (synth.presetNames.isNotEmpty()) {
            OutputDropdown(
                label = "Presets",
                options = synth.presetNames.indices.toList(),
                selected = synth.presetIndex.takeIf { it in synth.presetNames.indices },
                optionLabel = { synth.presetNames[it] },
                emptyLabel = "Synthesizer default",
                onChoose = { outputs.chooseSynth(synth.chosen, it) },
                modifier = Modifier.padding(top = 8.dp),
            )
        }
        Text(synth.status, color = ChoiceText, fontSize = 14.sp, modifier = Modifier.padding(top = 4.dp))
        synth.notice?.let { Text(it, color = ChoiceNotice, fontSize = 14.sp, modifier = Modifier.padding(top = 4.dp)) }
        // Shown only while no synthesizer can sound: the one control that starts the chosen one again.
        if (synth.canRetry) {
            Button(onClick = outputs::retrySynth, modifier = Modifier.padding(top = 4.dp)) {
                Text("Retry")
            }
        }
    }
}

/** Map the Android chooser to the same menu controls as Core MIDI. */
internal fun JammerMenuState.withMidiChoices(midi: MidiDestinationChooserState): JammerMenuState = copy(
    midiDestinations = midi.options.mapNotNull { option ->
        option.identity?.let { JammerMenuOption(it, option.label) }
    },
    selectedMidiDestination = midi.chosen,
    receivingSynths = midi.receivingSynths.map { JammerMenuOption(it.profileId.orEmpty(), it.label) },
    selectedReceivingSynth = midi.receivingSynthSelected.orEmpty(),
    midiRoutes = midi.routes.map { JammerMenuOption(it.receiver, it.label) },
    selectedMidiRoute = midi.routeSelected,
    midiStatus = midi.status,
    midiNotice = midi.notice,
)

/** One current choice, with a scrollable menu of the discovered destinations. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun <T> OutputDropdown(
    label: String,
    options: List<T>,
    selected: T?,
    optionLabel: (T) -> String,
    emptyLabel: String,
    onChoose: (T) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    var requested by remember(options, enabled) { mutableStateOf(false) }
    val expanded = requested && enabled && options.isNotEmpty()
    val displayValue = selected?.let(optionLabel) ?: emptyLabel
    val interactionSource = remember { MutableInteractionSource() }
    val fieldColors = OutlinedTextFieldDefaults.colors(
        focusedBorderColor = JammerPalette.Rosewood,
        unfocusedBorderColor = JammerPalette.Rosewood,
        disabledBorderColor = JammerPalette.Rosewood.copy(alpha = 0.45f),
        disabledTextColor = JammerPalette.Rosewood,
        disabledLabelColor = JammerPalette.Rosewood,
    )
    ExposedDropdownMenuBox(
        expanded = expanded,
        onExpandedChange = { requested = it && enabled && options.isNotEmpty() },
        modifier = modifier.fillMaxWidth(),
    ) {
        Box(
            propagateMinConstraints = true,
            modifier = Modifier
                .menuAnchor()
                .fillMaxWidth()
                .semantics {
                    role = Role.DropdownList
                    stateDescription = when {
                        !enabled -> "Unavailable"
                        expanded -> "Expanded"
                        else -> "Collapsed"
                    }
                },
        ) {
            OutlinedTextFieldDefaults.DecorationBox(
                value = displayValue,
                innerTextField = {
                    // Single-line with ellipsis avoids orphan-line wraps such as "(3)"
                    // on narrow displays (Z Fold cover width) and avoids mid-glyph clipping.
                    Text(
                        text = displayValue,
                        color = JammerPalette.Rosewood,
                        style = LocalTextStyle.current.copy(fontSize = 16.sp),
                        maxLines = 1,
                        softWrap = false,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.fillMaxWidth(),
                    )
                },
                enabled = enabled,
                singleLine = true,
                visualTransformation = VisualTransformation.None,
                interactionSource = interactionSource,
                label = { Text(label) },
                trailingIcon = if (enabled) {
                    { ExposedDropdownMenuDefaults.TrailingIcon(expanded) }
                } else null,
                colors = fieldColors,
                container = {
                    OutlinedTextFieldDefaults.Container(
                        enabled = enabled,
                        isError = false,
                        interactionSource = interactionSource,
                        colors = fieldColors,
                    )
                },
            )
        }
        ExposedDropdownMenu(
            expanded = expanded,
            onDismissRequest = { requested = false },
            modifier = Modifier.heightIn(max = 320.dp),
        ) {
            options.forEach { option ->
                val isSelected = option == selected
                DropdownMenuItem(
                    text = {
                        Text(
                            optionLabel(option),
                            fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                        )
                    },
                    trailingIcon = if (isSelected) {
                        { Text("✓", Modifier.clearAndSetSemantics {}, color = JammerPalette.Rosewood, fontWeight = FontWeight.Bold) }
                    } else null,
                    onClick = {
                        requested = false
                        onChoose(option)
                    },
                    modifier = Modifier
                        .background(if (isSelected) JammerPalette.BrassBright.copy(alpha = 0.35f) else Color.Transparent)
                        .semantics { semanticsSelected = isSelected },
                )
            }
        }
    }
}
