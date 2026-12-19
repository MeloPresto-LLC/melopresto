// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RangeSlider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.roundToInt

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
            .semantics(mergeDescendants = true) { contentDescription = label }
            .selectable(selected = selected, onClick = onClick, role = Role.RadioButton)
            .heightIn(min = 48.dp)
            .padding(vertical = 4.dp),
    ) {
        RadioButton(selected = selected, onClick = null)
        Column(Modifier.padding(start = 8.dp)) {
            Text(label, color = JammerPalette.Rosewood, modifier = Modifier.clearAndSetSemantics {})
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

/** Tilt interpolates within the selected bounds, independently of the slider scale. */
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
        left = formatGeneratorCents(left),
        right = formatGeneratorCents(right),
    )
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TuningAxisReadingText(state: MotionAxisState, liveTilt: @Composable () -> Float?) {
    val reading = tuningAxisReading(state.config.tuningBendBoundsCents, state.continuum, liveTilt())
    val ink = JammerPalette.Rosewood
    FlowRow(
        modifier = Modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = reading.description },
        horizontalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Text("Left: ${reading.left}  ·  Right: ${reading.right}", color = ink, fontSize = 16.sp)
        Text(reading.value, color = ink, fontSize = 16.sp)
        Text(TiltInstruction, color = ink, fontSize = 14.sp)
    }
}

private val ThumbWidth = 12.dp

/** The track begins and ends at the thumb centers. */
internal fun tuningTickX(fraction: Float, width: Int, thumbWidth: Int): Int =
    (thumbWidth / 2f + fraction.coerceIn(0f, 1f) * (width - thumbWidth)).roundToInt()

/** Keep each label in its own cell, wrapping at large font scales. */
internal fun tuningLabelCells(ticks: List<Int>, width: Int, gap: Int): List<IntRange> =
    ticks.mapIndexed { index, x ->
        val left = if (index == 0) 0 else (ticks[index - 1] + x + gap) / 2
        val right = if (index == ticks.lastIndex) width else (x + ticks[index + 1] - gap) / 2
        left until right
    }

@Composable
private fun TuningLabels(marks: List<TuningLandmark>, scale: ClosedFloatingPointRange<Float>, above: Boolean) {
    if (marks.isEmpty()) return
    val fractions = marks.map { (it.cents - scale.start) / (scale.endInclusive - scale.start) }
    Layout(
        content = {
            marks.forEach { mark ->
                Text(
                    mark.name, color = JammerPalette.Rosewood, fontSize = 13.sp, lineHeight = 16.sp,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.clearAndSetSemantics {
                        contentDescription = "${mark.name}, ${formatGeneratorCents(mark.cents).removeSuffix("¢")} cents"
                    },
                )
            }
        },
        modifier = Modifier.fillMaxWidth().drawBehind {
            val edge = if (above) size.height else 0f
            val length = 18.dp.toPx() * if (above) 1 else -1
            fractions.forEach {
                val x = tuningTickX(it, size.width.roundToInt(), ThumbWidth.roundToPx()).toFloat()
                drawLine(JammerPalette.Rosewood, Offset(x, edge), Offset(x, edge + length), 2.dp.toPx())
            }
        },
    ) { measurables, constraints ->
        val width = constraints.maxWidth
        val ticks = fractions.map { tuningTickX(it, width, ThumbWidth.roundToPx()) }
        val cells = tuningLabelCells(ticks, width, 4.dp.roundToPx())
        val labels = measurables.mapIndexed { index, measurable ->
            measurable.measure(Constraints(maxWidth = cells[index].count().coerceAtLeast(1)))
        }
        val inset = 3.dp.roundToPx()
        val height = labels.maxOf { it.height } + inset
        layout(width, height) {
            labels.forEachIndexed { index, label ->
                val cell = cells[index]
                val x = (ticks[index] - label.width / 2).coerceIn(cell.first, maxOf(cell.first, cell.last + 1 - label.width))
                label.place(x, if (above) height - label.height - inset else inset)
            }
        }
    }
}

@Composable
private fun TuningThumb() {
    Box(Modifier.size(ThumbWidth, 36.dp).background(JammerPalette.Rosewood, RoundedCornerShape(6.dp)))
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TuningAxisSlider(state: MotionAxisState) {
    val (edos, ratios) = remember(state) { state.port.notableTuningLandmarks().partition { it.name.endsWith("-edo") } }
    val ink = JammerPalette.Rosewood
    // The handles correspond to physical left and right tilt in every locale.
    CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
        // Inset the endpoints so a drag can start outside the system back gesture area.
        Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) {
            TuningLabels(edos, state.scale, above = true)
            RangeSlider(
                value = state.handles,
                onValueChange = state::selectRange,
                valueRange = state.scale,
                startThumb = { TuningThumb() },
                endThumb = { TuningThumb() },
                colors = SliderDefaults.colors(
                    thumbColor = ink, activeTrackColor = ink, inactiveTrackColor = ink.copy(alpha = 0.28f),
                ),
                modifier = Modifier.fillMaxWidth().height(60.dp).testTag("TuningAxisSlider"),
            )
            TuningLabels(ratios, state.scale, above = false)
        }
    }
}

/** Keep the last accepted assignment for the lifetime of the audio engine. */
internal class MotionAxisState(val port: JammerMotionAxisPort) {
    val continuum = port.tuningBendContinuumCents()
    val scale = minOf(continuum.first, continuum.second)..maxOf(continuum.first, continuum.second)
    val handles get() = config.tuningBendBoundsCents?.let { it.first..it.second } ?: scale

    fun selectRange(range: ClosedFloatingPointRange<Float>?) {
        select(config.withTuningRange(range, scale))
    }

    var config by mutableStateOf(MotionAxisConfig())
        private set

    fun select(next: MotionAxisConfig) {
        if (port.setMotionAxisConfig(next)) config = next
    }
}

@Composable
private fun TuningBendRangeChoices(state: MotionAxisState) {
    BoxWithConstraints(
        Modifier.padding(start = 20.dp, top = 4.dp, bottom = 4.dp)
            .fillMaxWidth()
            .border(1.dp, JammerPalette.Rosewood.copy(alpha = 0.7f), RoundedCornerShape(8.dp))
            .padding(horizontal = 12.dp, vertical = 4.dp),
    ) {
        if (maxWidth >= 360.dp) {
            Row(Modifier.selectableGroup()) { TuningBendOptions(state, Modifier.weight(1f)) }
        } else {
            Column(Modifier.selectableGroup()) { TuningBendOptions(state, Modifier.fillMaxWidth()) }
        }
    }
}

@Composable
private fun TuningBendOptions(state: MotionAxisState, modifier: Modifier) {
    val full = state.config.tuningBendBoundsCents == null
    RadioRow(
        label = "Full continuum",
        selected = full,
        onClick = { state.selectRange(null) },
        modifier = modifier.testTag("TuningBendFullContinuumRadio"),
    )
    RadioRow(
        label = "Custom range",
        selected = !full,
        onClick = { state.selectRange(state.handles) },
        modifier = modifier.testTag("TuningBendCustomRangeRadio"),
    )
}

/** The silent preview reads tilt only while the Tuning Bend meter is visible. */
@Composable
internal fun MotionAxisControl(
    state: MotionAxisState,
    modifier: Modifier = Modifier,
    liveTilt: @Composable () -> Float? = { null },
) {
    val config = state.config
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
                Text(
                    "Tuning Bend range",
                    color = JammerPalette.Rosewood,
                    fontSize = 14.sp,
                    modifier = Modifier.padding(top = 4.dp),
                )
                TuningBendRangeChoices(state)
                Text("Tuning Axis", color = JammerPalette.Rosewood, fontSize = 18.sp)
                TuningAxisSlider(state)
                TuningAxisReadingText(state, liveTilt)
            }
        }
    }
}
