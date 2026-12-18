// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp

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

/** A row of three chips, one per [MotionAxisMode], at most one selected at a time. */
@Composable
fun MotionAxisModePicker(
    selected: MotionAxisMode,
    onSelect: (MotionAxisMode) -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(modifier = modifier, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        for (mode in MotionAxisMode.entries) {
            FilterChip(
                selected = mode == selected,
                onClick = { onSelect(mode) },
                label = { Text(motionAxisModeLabel(mode)) },
                modifier = Modifier.testTag("MotionAxisModeChip_${mode.wireName}"),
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
            MotionAxisMode.PitchBend -> Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                for (preset in pitchBendPresets) {
                    FilterChip(
                        selected = config.pitchBendRangeCents == preset.cents,
                        onClick = { apply(config.copy(pitchBendRangeCents = preset.cents)) },
                        label = { Text("±${preset.name}") },
                        modifier = Modifier.testTag("PitchBendRangeChip_${preset.name}"),
                    )
                }
            }
            MotionAxisMode.TuningBend -> Column {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    FilterChip(
                        selected = config.tuningBendBoundsCents == null,
                        onClick = { apply(config.copy(tuningBendBoundsCents = null)) },
                        label = { Text("Full continuum") },
                        modifier = Modifier.testTag("TuningBendFullContinuumChip"),
                    )
                    FilterChip(
                        selected = config.tuningBendBoundsCents != null,
                        onClick = {
                            if (config.tuningBendBoundsCents == null) {
                                val atLeft = port?.edoGeneratorCents(5) ?: 720f
                                val atRight = port?.edoGeneratorCents(19) ?: 694.74f
                                apply(config.copy(tuningBendBoundsCents = atLeft to atRight))
                            }
                        },
                        label = { Text("5-edo ↔ 19-edo") },
                        modifier = Modifier.testTag("TuningBendBoundedChip"),
                    )
                }
                // The Tuning Axis slider shows the travel the Roll motion
                // axis currently sweeps; the jammist's tilt drives it, not a
                // finger drag, so it is disabled for touch. Its orientation
                // still always follows the pane's wider side (issue #10).
                val (rangeLow, rangeHigh) = config.tuningBendBoundsCents ?: continuum
                val sliderRange = minOf(rangeLow, rangeHigh)..maxOf(rangeLow, rangeHigh)
                TuningAxisSlider(
                    value = sliderRange.start + (sliderRange.endInclusive - sliderRange.start) / 2f,
                    onValueChange = {},
                    valueRange = sliderRange,
                    enabled = false,
                    modifier = Modifier.fillMaxWidth().height(48.dp).padding(top = 8.dp),
                )
            }
        }
    }
}
