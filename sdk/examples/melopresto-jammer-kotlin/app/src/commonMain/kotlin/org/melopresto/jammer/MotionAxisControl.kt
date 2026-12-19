// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.roundToInt

/**
 * The Tuning Axis slider, always parallel to the pane's WIDER side:
 * horizontal in landscape, vertical in portrait, on both Android and iOS
 * (issue #10). Orientation follows [tuningAxisOrientationFor] from the
 * pane's own measured size, so no platform orientation API is needed.
 */
@Composable
fun TuningAxisSlider(
    value: Float,
    onValueChange: (Float) -> Unit,
    valueRange: ClosedFloatingPointRange<Float>,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    BoxWithConstraints(modifier = modifier) {
        val orientation = tuningAxisOrientationFor(maxWidth.value, maxHeight.value)
        when (orientation) {
            TuningAxisOrientation.Horizontal -> Slider(
                value = value,
                onValueChange = onValueChange,
                valueRange = valueRange,
                enabled = enabled,
                modifier = Modifier.fillMaxWidth().testTag("TuningAxisSlider"),
            )
            TuningAxisOrientation.Vertical -> Slider(
                value = value,
                onValueChange = onValueChange,
                valueRange = valueRange,
                enabled = enabled,
                modifier = Modifier
                    .testTag("TuningAxisSlider")
                    .graphicsLayer { rotationZ = -90f }
                    .layout { measurable, constraints ->
                        // A vertical slider is a horizontal one rotated a
                        // quarter turn: measure it with width/height
                        // swapped, then report the swapped-back size to the
                        // parent so it lays out in the tall, narrow space
                        // portrait actually offers.
                        val rotatedConstraints = Constraints(
                            minWidth = constraints.minHeight,
                            maxWidth = constraints.maxHeight,
                            minHeight = constraints.minWidth,
                            maxHeight = constraints.maxWidth,
                        )
                        val placeable = measurable.measure(rotatedConstraints)
                        layout(placeable.height, placeable.width) {
                            placeable.place(
                                x = -(placeable.width - placeable.height) / 2,
                                y = -(placeable.height - placeable.width) / 2,
                            )
                        }
                    },
            )
        }
    }
}

/**
 * One row of a radio-button group: a [RadioButton] plus its label, both
 * driven by the row's own `selectable` semantics (`Role.RadioButton`) so a
 * screen reader announces the row, not just the dot (issue #17).
 */
@Composable
private fun RadioRow(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = modifier
            .fillMaxWidth()
            .selectable(selected = selected, onClick = onClick, role = Role.RadioButton)
            .padding(vertical = 4.dp),
    ) {
        RadioButton(selected = selected, onClick = null)
        Text(label, modifier = Modifier.padding(start = 8.dp))
    }
}

/**
 * A radio-button group, one row per [MotionAxisMode]: a small, mutually
 * exclusive set of choices, so each row carries `Role.RadioButton`
 * semantics rather than a tappable chip's (issue #17).
 */
@Composable
fun MotionAxisModePicker(
    selected: MotionAxisMode,
    onSelect: (MotionAxisMode) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier.selectableGroup()) {
        for (mode in MotionAxisMode.entries) {
            RadioRow(
                label = motionAxisModeLabel(mode),
                selected = mode == selected,
                onClick = { onSelect(mode) },
                modifier = Modifier.testTag("MotionAxisModeRadio_${mode.wireName}"),
            )
        }
    }
}

/** The jammist-facing label for each mode; never a banned 12-edo-ism (`Nomenclature.md`). */
fun motionAxisModeLabel(mode: MotionAxisMode): String = when (mode) {
    MotionAxisMode.BlueAxis -> "Blue Axis"
    MotionAxisMode.PitchBend -> "Pitch Bend"
    MotionAxisMode.TuningBend -> "Tuning Bend"
}

/**
 * The Pitch Bend range drop-down's options, one per preset, in MeloPresto
 * interval names (issue #17: a longer single-choice list gets a drop-down,
 * not a row of chips).
 */
fun pitchBendRangeMenuOptions(presets: List<PitchBendRangePreset>): List<JammerMenuOption> =
    presets.map { JammerMenuOption(it.name, "±${it.name}") }

/** Which Pitch Bend range preset is currently selected, by its cents value. */
fun selectedPitchBendRangeId(presets: List<PitchBendRangePreset>, cents: Float): String? =
    presets.firstOrNull { it.cents == cents }?.name

/**
 * A generator width in cents, rounded to one decimal place for the Tuning
 * Axis slider's labels and current-value readout (issue #19). The UI only
 * formats the number Rust already computed; it names no tuning fact of its
 * own ([JammerMotionAxisPort]'s doc comment).
 */
fun formatGeneratorCents(cents: Float): String {
    val rounded = (cents * 10.0).roundToInt() / 10.0
    return "$rounded¢"
}

/**
 * The Tuning Axis slider's left/right endpoint labels (issue #19): the two
 * edo (equal division of the octave) presets Tuning Bend is bounded to, or
 * the diatonic Valid Tuning Range's own generator-cents extremes when
 * Tuning Bend is unbounded.
 */
fun tuningAxisEndpointLabels(
    tuningBendBoundsCents: Pair<Float, Float>?,
    continuumCents: Pair<Float, Float>,
): Pair<String, String> {
    if (tuningBendBoundsCents != null) return "5-edo" to "19-edo"
    val (low, high) = continuumCents
    return formatGeneratorCents(minOf(low, high)) to formatGeneratorCents(maxOf(low, high))
}

/**
 * The whole motion-axis assignment control (issue #10): the three-way mode
 * picker, and each mode's own numbers — the Pitch Bend range presets, or
 * the Tuning Bend full-continuum/bounded choice with its Tuning Axis
 * slider. Self-contained: it keeps its own state and pushes every change to
 * [port] immediately. With no [port] (a preview, or a platform that has not
 * wired one yet) it is still fully interactive, just silent.
 */
@Composable
fun MotionAxisControl(
    port: JammerMotionAxisPort?,
    modifier: Modifier = Modifier,
) {
    var config by remember { mutableStateOf(MotionAxisConfig()) }
    val continuum = remember(port) { port?.tuningBendContinuumCents() ?: (685.71f to 720f) }
    val pitchBendPresets = remember(port) { port?.pitchBendRangePresets() ?: DefaultPitchBendRangePresets }

    fun apply(next: MotionAxisConfig) {
        config = next
        port?.setMotionAxisConfig(next)
    }

    Column(modifier = modifier.padding(12.dp)) {
        Text("Motion Axis")
        MotionAxisModePicker(
            selected = config.mode,
            onSelect = { mode -> apply(config.copy(mode = mode)) },
            modifier = Modifier.padding(top = 4.dp, bottom = 8.dp),
        )
        when (config.mode) {
            MotionAxisMode.BlueAxis -> Unit
            MotionAxisMode.PitchBend -> MenuChoice(
                label = "Pitch Bend range",
                options = pitchBendRangeMenuOptions(pitchBendPresets),
                selectedId = selectedPitchBendRangeId(pitchBendPresets, config.pitchBendRangeCents),
                emptyLabel = "Choose a Pitch Bend range",
                onChoose = { id ->
                    pitchBendPresets.firstOrNull { it.name == id }
                        ?.let { apply(config.copy(pitchBendRangeCents = it.cents)) }
                },
            )
            MotionAxisMode.TuningBend -> Column {
                // `Full continuum` and `5-edo ↔ 19-edo` are sub-options of
                // Tuning Bend, not siblings of the three modes above, so
                // they get their own heading, indent, and bordered group
                // (issue #19) rather than reading as one five-way choice.
                Text(
                    "Tuning Bend range",
                    color = JammerPalette.Rosewood,
                    fontSize = 14.sp,
                    modifier = Modifier.padding(top = 4.dp),
                )
                Column(
                    modifier = Modifier
                        .padding(start = 20.dp, top = 4.dp, bottom = 4.dp)
                        .fillMaxWidth()
                        .border(1.dp, JammerPalette.Rosewood.copy(alpha = 0.4f), RoundedCornerShape(8.dp))
                        .padding(horizontal = 12.dp, vertical = 4.dp)
                        .selectableGroup(),
                ) {
                    RadioRow(
                        label = "Full continuum",
                        selected = config.tuningBendBoundsCents == null,
                        onClick = { apply(config.copy(tuningBendBoundsCents = null)) },
                        modifier = Modifier.testTag("TuningBendFullContinuumRadio"),
                    )
                    RadioRow(
                        label = "5-edo ↔ 19-edo",
                        selected = config.tuningBendBoundsCents != null,
                        onClick = {
                            if (config.tuningBendBoundsCents == null) {
                                val atLeft = port?.edoGeneratorCents(5) ?: 720f
                                val atRight = port?.edoGeneratorCents(19) ?: 694.74f
                                apply(config.copy(tuningBendBoundsCents = atLeft to atRight))
                            }
                        },
                        modifier = Modifier.testTag("TuningBendBoundedRadio"),
                    )
                }
                // The Tuning Axis slider shows the travel the Roll motion
                // axis currently sweeps; the jammist's tilt drives it, not a
                // finger drag, so it is disabled for touch. Its orientation
                // still always follows the pane's wider side (issue #10).
                val bounds = config.tuningBendBoundsCents
                val (rangeLow, rangeHigh) = bounds ?: continuum
                val sliderRange = minOf(rangeLow, rangeHigh)..maxOf(rangeLow, rangeHigh)
                val sliderValue = sliderRange.start + (sliderRange.endInclusive - sliderRange.start) / 2f
                val (leftLabel, rightLabel) = tuningAxisEndpointLabels(bounds, continuum)
                Text("Tuning Axis", modifier = Modifier.padding(top = 12.dp))
                Text(
                    "Fifth: ${formatGeneratorCents(sliderValue)}",
                    color = JammerPalette.Rosewood,
                    fontSize = 14.sp,
                    modifier = Modifier.testTag("TuningAxisCurrentValue"),
                )
                Row(
                    modifier = Modifier.fillMaxWidth().testTag("TuningAxisEndpointLabels"),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(leftLabel, color = JammerPalette.Rosewood, fontSize = 12.sp)
                    Text(rightLabel, color = JammerPalette.Rosewood, fontSize = 12.sp)
                }
                TuningAxisSlider(
                    value = sliderValue,
                    onValueChange = {},
                    valueRange = sliderRange,
                    enabled = false,
                    modifier = Modifier.fillMaxWidth().height(48.dp).padding(top = 4.dp),
                )
            }
        }
    }
}
