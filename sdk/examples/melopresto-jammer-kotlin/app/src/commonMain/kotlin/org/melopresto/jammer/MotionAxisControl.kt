// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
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
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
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
    description: String? = null,
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = modifier
            .fillMaxWidth()
            .selectable(selected = selected, onClick = onClick, role = Role.RadioButton)
            .heightIn(min = 48.dp)
            .padding(vertical = 4.dp),
    ) {
        RadioButton(selected = selected, onClick = null)
        Column(Modifier.padding(start = 8.dp)) {
            Text(label, color = JammerPalette.Rosewood)
            if (description != null) Text(description, color = JammerPalette.Rosewood, fontSize = 14.sp)
        }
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
                description = when (mode) {
                    MotionAxisMode.BlueAxis -> "Bends the blue notes."
                    MotionAxisMode.PitchBend -> "Bends all sounding notes together."
                    MotionAxisMode.TuningBend -> "Shifts the fifth across the tuning continuum."
                },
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

/** A generator width in cents, rounded to one decimal place. */
fun formatGeneratorCents(cents: Float): String {
    val rounded = (cents * 10.0).roundToInt() / 10.0
    return "$rounded¢"
}

private const val TiltInstruction = "Tilt left or right to change the tuning."

internal data class TuningAxisReading(
    val fraction: Float,
    val value: String,
    val left: String,
    val right: String,
) {
    val description: String
        get() = "Tuning Axis. $value. Left: $left. Right: $right. $TiltInstruction".replace("¢", " cents")
}

/** Only the continuum is sorted. Named bounds follow the physical direction of tilt. */
internal fun tuningAxisReading(
    bounds: Pair<Float, Float>?,
    continuum: Pair<Float, Float>,
    tilt: Float?,
): TuningAxisReading {
    val (a, b) = continuum
    val (left, right) = bounds ?: (minOf(a, b) to maxOf(a, b))
    val live = tilt?.takeIf { it.isFinite() }
    val fraction = ((live ?: 0f).coerceIn(-1f, 1f) + 1f) / 2f
    val fifth = formatGeneratorCents(left + fraction * (right - left))
    return TuningAxisReading(
        fraction = fraction,
        value = if (live == null) "Center fifth: $fifth" else "Fifth: $fifth",
        left = (if (bounds == null) "" else "5-edo ") + formatGeneratorCents(left),
        right = (if (bounds == null) "" else "19-edo ") + formatGeneratorCents(right),
    )
}

@Composable
private fun TuningAxisMeter(
    bounds: Pair<Float, Float>?,
    continuum: Pair<Float, Float>,
    liveTilt: @Composable () -> Float?,
) {
    val reading = tuningAxisReading(bounds, continuum, liveTilt())
    val ink = JammerPalette.Rosewood
    Column(
        Modifier.fillMaxWidth().padding(top = 12.dp).testTag("TuningAxisMeter")
            .semantics(mergeDescendants = true) { contentDescription = reading.description },
    ) {
        Column(Modifier.clearAndSetSemantics {}) {
            Text("Tuning Axis", color = ink, fontSize = 18.sp)
            Text(TiltInstruction, color = ink, fontSize = 14.sp)
            Text(reading.value, color = ink, fontSize = 16.sp, modifier = Modifier.padding(top = 6.dp))
            Canvas(Modifier.fillMaxWidth().height(36.dp).padding(horizontal = 8.dp)) {
                val y = 24.dp.toPx()
                val tick = 6.dp.toPx()
                val stroke = 3.dp.toPx()
                drawLine(ink, Offset(0f, y), Offset(size.width, y), stroke)
                for (x in listOf(0f, size.width)) {
                    drawLine(ink, Offset(x, y - tick), Offset(x, y + tick), stroke)
                }
                val x = size.width * reading.fraction
                val halfWidth = 8.dp.toPx()
                drawPath(Path().apply {
                    moveTo(x - halfWidth, 3.dp.toPx())
                    lineTo(x + halfWidth, 3.dp.toPx())
                    lineTo(x, y - 4.dp.toPx())
                    close()
                }, ink)
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Absolute.SpaceBetween) {
                Text(reading.left, color = ink, fontSize = 14.sp, textAlign = TextAlign.Left, modifier = Modifier.weight(1f))
                Text(reading.right, color = ink, fontSize = 14.sp, textAlign = TextAlign.Right, modifier = Modifier.weight(1f))
            }
        }
    }
}

/** Keep the last accepted assignment for the lifetime of the audio engine. */
internal class MotionAxisState(val port: JammerMotionAxisPort) {
    var config by mutableStateOf(MotionAxisConfig())
        private set

    fun select(next: MotionAxisConfig) {
        if (port.setMotionAxisConfig(next)) config = next
    }
}

/** The silent preview reads tilt only while the Tuning Bend meter is visible. */
@Composable
internal fun MotionAxisControl(
    state: MotionAxisState,
    modifier: Modifier = Modifier,
    liveTilt: @Composable () -> Float? = { null },
) {
    val config = state.config
    val continuum = remember(state) { state.port.tuningBendContinuumCents() }
    val pitchBendPresets = remember(state) { state.port.pitchBendRangePresets() }

    Column(modifier = modifier) {
        Text("Motion Axis", color = JammerPalette.Rosewood, fontSize = 18.sp)
        Text("Left and right tilt", color = JammerPalette.Rosewood, fontSize = 14.sp)
        MotionAxisModePicker(
            selected = config.mode,
            onSelect = { mode -> state.select(config.copy(mode = mode)) },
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
                        ?.let { state.select(config.copy(pitchBendRangeCents = it.cents)) }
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
                        onClick = { state.select(config.copy(tuningBendBoundsCents = null)) },
                        modifier = Modifier.testTag("TuningBendFullContinuumRadio"),
                    )
                    RadioRow(
                        label = "5-edo ↔ 19-edo",
                        selected = config.tuningBendBoundsCents != null,
                        onClick = {
                            if (config.tuningBendBoundsCents == null) {
                                val atLeft = state.port.edoGeneratorCents(5)
                                val atRight = state.port.edoGeneratorCents(19)
                                state.select(config.copy(tuningBendBoundsCents = atLeft to atRight))
                            }
                        },
                        modifier = Modifier.testTag("TuningBendBoundedRadio"),
                    )
                }
                TuningAxisMeter(config.tuningBendBoundsCents, continuum, liveTilt)
            }
        }
    }
}
