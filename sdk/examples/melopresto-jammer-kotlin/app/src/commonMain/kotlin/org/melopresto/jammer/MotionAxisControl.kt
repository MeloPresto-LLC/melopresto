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
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.platform.LocalDensity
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

internal const val MotionAxisSubtitle = "When playing, tilt left or right to bend...:"
internal val motionAxisDisplayOrder = listOf(MotionAxisMode.PitchBend, MotionAxisMode.BlueAxis, MotionAxisMode.TuningBend)

internal fun motionAxisDescription(mode: MotionAxisMode): String = when (mode) {
    MotionAxisMode.BlueAxis -> "Bends the Blue Notes: Me, Te, Fi"
    MotionAxisMode.PitchBend -> "Bends all sounding notes together."
    MotionAxisMode.TuningBend -> "Shifts the fifth across the tuning continuum."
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
        for (mode in motionAxisDisplayOrder) {
            RadioRow(
                label = motionAxisModeLabel(mode),
                description = motionAxisDescription(mode),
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

internal data class TuningAxisReading(
    val fraction: Float,
    val value: String,
    val left: String,
    val right: String,
) {
    val description: String
        get() = "Tuning Axis. $value. Left: $left. Right: $right.".replace("¢", " cents")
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
    }
}

private val ThumbWidth = 12.dp

/** The track begins and ends at the thumb centers. */
internal fun tuningTickX(fraction: Float, width: Int, thumbWidth: Int): Int =
    (thumbWidth / 2f + fraction.coerceIn(0f, 1f) * (width - thumbWidth)).roundToInt()

internal data class TuningLabelCell(val tick: Int, val outer: Boolean, val span: IntRange)

/** Split adjacent labels at their midpoint and leave a clear lane for each longer tick. */
internal fun tuningLabelCells(
    marks: List<TuningLandmark>,
    scale: ClosedFloatingPointRange<Float>,
    width: Int,
    thumbWidth: Int,
    gap: Int,
): List<TuningLabelCell> {
    val ticks = marks.map { tuningTickX((it.cents - scale.start) / (scale.endInclusive - scale.start), width, thumbWidth) }
    val indices = marks.indices.toList()
    val outer = indices.filter { marks[it].name == "19-edo" || marks[it].name == "12-edo" }
    return ticks.mapIndexed { index, x ->
        val row = if (index in outer) outer else indices
        val previous = row.lastOrNull { it < index }
        val next = row.firstOrNull { it > index }
        val left = when {
            previous == null -> 0
            index !in outer && previous in outer -> ticks[previous] + gap
            else -> (ticks[previous] + x + gap) / 2
        }
        val right = when {
            next == null -> width
            index !in outer && next in outer -> ticks[next] - gap
            else -> (ticks[next] + x - gap) / 2
        }
        TuningLabelCell(x, index in outer, left until right)
    }
}

@Composable
private fun TuningLabels(marks: List<TuningLandmark>, scale: ClosedFloatingPointRange<Float>, above: Boolean) {
    if (marks.isEmpty()) return
    Layout(
        content = {
            marks.forEach { mark ->
                Text(
                    mark.name, color = JammerPalette.Rosewood, fontSize = 12.sp, lineHeight = 16.sp,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.clearAndSetSemantics {
                        contentDescription = "${mark.name}, ${formatGeneratorCents(mark.cents).removeSuffix("¢")} cents"
                    },
                )
            }
            repeat(marks.size) { Box(Modifier.background(JammerPalette.Rosewood)) }
        },
        modifier = Modifier.fillMaxWidth(),
    ) { measurables, constraints ->
        val width = constraints.maxWidth
        val gap = 4.dp.roundToPx()
        val clearance = if (above) gap else 16.dp.roundToPx()
        val cells = tuningLabelCells(marks, scale, width, ThumbWidth.roundToPx(), clearance)
        val labels = cells.mapIndexed { i, cell ->
            measurables[i].measure(Constraints(maxWidth = cell.span.count().coerceAtLeast(1)))
        }
        fun rowHeight(outer: Boolean) = cells.indices.filter { cells[it].outer == outer }
            .maxOfOrNull { labels[it].height + gap } ?: 0
        val innerHeight = rowHeight(false)
        val height = innerHeight + rowHeight(true)
        val reach = 20.dp.roundToPx()
        val leaders = cells.mapIndexed { i, cell ->
            val length = reach + if (cell.outer) innerHeight else 0
            measurables[marks.size + i].measure(Constraints.fixed(1.dp.roundToPx(), length))
        }
        layout(width, height) {
            labels.forEachIndexed { i, label ->
                val cell = cells[i]
                val rightmost = maxOf(cell.span.first, cell.span.last + 1 - label.width)
                val x = (cell.tick - label.width / 2).coerceIn(cell.span.first, rightmost)
                val leader = leaders[i]
                val y = if (above) height + reach - leader.height else -reach
                leader.place(cell.tick - leader.width / 2, y)
                label.place(x, if (above) y - gap - label.height else gap)
            }
        }
    }
}

@Composable
private fun TuningThumb(enabled: Boolean) {
    val color = if (enabled) {
        JammerPalette.Rosewood
    } else {
        JammerPalette.Rosewood.copy(alpha = 0.6f).compositeOver(JammerPalette.BrassBright)
    }
    Box(Modifier.size(ThumbWidth, 36.dp).background(color, RoundedCornerShape(6.dp)))
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TuningAxisSlider(state: MotionAxisState) {
    val (edos, ratios) = remember(state) { state.port.tuningAxisLandmarks().partition { it.name.endsWith("-edo") } }
    val ink = JammerPalette.Rosewood
    val enabled = state.sliderEnabled
    // The handles correspond to physical left and right tilt in every locale.
    CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
        // Inset the endpoints so a drag can start outside the system back gesture area.
        Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) {
            BoxWithConstraints(Modifier.fillMaxWidth()) {
                val hasRoom = maxWidth >= 330.dp * LocalDensity.current.fontScale
                val visible = if (hasRoom) edos else edos.filterNot { it.name == "26-edo" }
                TuningLabels(visible, state.scale, above = true)
            }
            RangeSlider(
                value = state.handles,
                enabled = enabled,
                onValueChange = { if (enabled) state.selectRange(it) },
                valueRange = state.scale,
                startThumb = { TuningThumb(enabled) },
                endThumb = { TuningThumb(enabled) },
                colors = SliderDefaults.colors(
                    activeTrackColor = ink,
                    inactiveTrackColor = ink.copy(alpha = 0.28f),
                    disabledActiveTrackColor = ink.copy(alpha = 0.42f),
                    disabledInactiveTrackColor = ink.copy(alpha = 0.18f),
                ),
                modifier = Modifier.fillMaxWidth().height(60.dp).testTag("TuningAxisSlider"),
            )
            TuningLabels(ratios, state.scale, above = false)
        }
    }
}

/** Keep the last accepted assignment for the lifetime of the audio engine. */
internal class MotionAxisState(
    val port: JammerMotionAxisPort,
    saved: TuningRangePreference? = null,
    private val saveRange: (TuningRangePreference) -> Unit = {},
) {
    val continuum = port.tuningBendContinuumCents()
    val scale = minOf(continuum.first, continuum.second)..maxOf(continuum.first, continuum.second)
    private var custom = saved?.takeIf { it.low in scale && it.high in scale && it.low <= it.high }
    val sliderEnabled get() = config.tuningBendBoundsCents != null
    val handles get() = config.tuningBendBoundsCents?.let { it.first..it.second } ?: scale

    fun selectCustomRange() {
        selectRange(custom?.let { it.low..it.high } ?: scale)
    }

    fun selectRange(range: ClosedFloatingPointRange<Float>?) {
        select(config.withTuningRange(range, scale))
    }

    var config by mutableStateOf(
        MotionAxisConfig(tuningBendBoundsCents = custom?.takeIf { it.selected }?.let { it.low to it.high }),
    )
        private set

    fun select(next: MotionAxisConfig) {
        if (!port.setMotionAxisConfig(next)) return
        val previous = config.tuningBendBoundsCents
        config = next
        val bounds = next.tuningBendBoundsCents
        if (previous == bounds) return
        custom = if (bounds == null) {
            custom?.copy(selected = false)
        } else {
            TuningRangePreference(bounds.first, bounds.second, selected = true)
        }
        custom?.let(saveRange)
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
    val full = !state.sliderEnabled
    RadioRow(
        label = "Full continuum",
        selected = full,
        onClick = { state.selectRange(null) },
        modifier = modifier.testTag("TuningBendFullContinuumRadio"),
    )
    RadioRow(
        label = "Custom range",
        selected = !full,
        onClick = state::selectCustomRange,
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
        Text(MotionAxisSubtitle, color = JammerPalette.Rosewood, fontSize = 14.sp)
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
