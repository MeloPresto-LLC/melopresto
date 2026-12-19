// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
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
import androidx.compose.ui.focus.focusProperties
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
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
    val multiLine = description != null
    Row(
        verticalAlignment = if (multiLine) Alignment.Top else Alignment.CenterVertically,
        modifier = modifier
            .fillMaxWidth()
            .semantics(mergeDescendants = true) { contentDescription = label }
            .selectable(selected = selected, onClick = onClick, role = Role.RadioButton)
            .heightIn(min = 48.dp)
            .padding(vertical = 4.dp),
    ) {
        RadioButton(
            selected = selected,
            onClick = null,
            modifier = if (multiLine) Modifier.padding(top = 2.dp) else Modifier,
        )
        Column(Modifier.padding(start = 8.dp)) {
            Text(label, color = JammerPalette.Rosewood, modifier = Modifier.clearAndSetSemantics {})
            if (description != null) Text(description, color = JammerPalette.Rosewood, fontSize = 14.sp, lineHeight = 20.sp)
        }
    }
}

internal const val MotionAxisSubtitle = "When playing, tilt left or right to bend:"
internal val motionAxisDisplayOrder = listOf(MotionAxisMode.PitchBend, MotionAxisMode.BlueAxis, MotionAxisMode.TuningBend)

internal fun motionAxisDescription(mode: MotionAxisMode): String = when (mode) {
    MotionAxisMode.BlueAxis -> "Bends the Blue Notes: Me, Te, Fi."
    MotionAxisMode.PitchBend -> "Bends all sounding notes together."
    MotionAxisMode.TuningBend -> "Tempers the M5, changing the pitches of all other notes."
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
    val m5Cents: Float = DefaultM5Cents,
) {
    val description: String
        get() = "Tuning Axis. $value. Left: $left. Right: $right.".replace("¢", " cents")
}

/** Tilt interpolates within the selected bounds, independently of the slider scale. */
internal fun tuningAxisReading(
    bounds: Pair<Float, Float>?,
    continuum: Pair<Float, Float>,
    tilt: Float?,
    centerFifthCents: Float,
): TuningAxisReading {
    val (a, b) = continuum
    val (left, right) = bounds ?: (minOf(a, b) to maxOf(a, b))
    val t = tilt?.takeIf { it.isFinite() }?.coerceIn(-1f, 1f) ?: 0f
    val center = centerFifthCents.coerceIn(minOf(left, right), maxOf(left, right))
    val target = if (t < 0f) left else right
    val m5 = center + kotlin.math.abs(t) * (target - center)
    return TuningAxisReading(
        fraction = (t + 1f) / 2f,
        value = "M5: ${formatGeneratorCents(m5)}",
        left = formatGeneratorCents(left),
        right = formatGeneratorCents(right),
        m5Cents = m5,
    )
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TuningAxisReadingText(reading: TuningAxisReading) {
    val ink = JammerPalette.Rosewood
    FlowRow(
        modifier = Modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = reading.description },
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Left: ${reading.left}  ·  Right: ${reading.right}", color = ink, fontSize = 15.sp)
        Text(reading.value, color = ink, fontSize = 15.sp)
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
                    textAlign = TextAlign.Center, maxLines = 1, softWrap = false,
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
        val gap = if (above) 8.dp.roundToPx() else 12.dp.roundToPx()
        val rowGap = 2.dp.roundToPx()
        val ticks = marks.map {
            val fraction = (it.cents - scale.start) / (scale.endInclusive - scale.start)
            tuningTickX(fraction, width, TuningThumbSize.roundToPx())
        }
        val labels = marks.indices.map { measurables[it].measure(Constraints()) }
        val cells = tuningLabelCells(ticks, labels.map { it.width }, width, gap)
        val rowHeight = labels.maxOf { it.height } + rowGap
        val height = (cells.maxOf { it.row } + 1) * rowHeight
        val reach = TuningThumbSize.roundToPx() / 2 - 10.dp.roundToPx()
        val leaders = cells.mapIndexed { i, cell ->
            measurables[marks.size + i].measure(Constraints.fixed(1.dp.roundToPx(), reach + cell.row * rowHeight))
        }
        layout(width, height) {
            labels.forEachIndexed { i, label ->
                val cell = cells[i]
                val leader = leaders[i]
                val y = if (above) height + reach - leader.height else -reach
                leader.place(cell.tick - leader.width / 2, y)
                val top = if (above) y - rowGap - label.height else cell.row * rowHeight + rowGap
                if (label.width <= width) {
                    label.place(cell.x, top)
                } else {
                    label.placeWithLayer((width - label.width) / 2, top) {
                        scaleX = width.toFloat() / label.width
                        scaleY = scaleX
                    }
                }
            }
        }
    }
}

@Composable
private fun TuningThumb(enabled: Boolean) {
    if (enabled) {
        Box(Modifier.size(12.dp, 36.dp).background(JammerPalette.Rosewood, RoundedCornerShape(6.dp)))
    } else {
        // Keep the locked accessibility targets without painting drag handles.
        Spacer(Modifier.size(0.dp))
    }
}

@Composable
private fun TuningLiveMarker(m5Cents: Float, scale: ClosedFloatingPointRange<Float>, modifier: Modifier = Modifier) {
    val span = (scale.endInclusive - scale.start).takeIf { it > 0f } ?: return
    val fraction = ((m5Cents - scale.start) / span).coerceIn(0f, 1f)
    Canvas(modifier.fillMaxWidth().height(TuningThumbSize)) {
        val x = tuningTickX(fraction, size.width.roundToInt(), TuningThumbSize.roundToPx()).toFloat()
        val top = size.height / 2f - 8.dp.toPx()
        val bottom = size.height / 2f + 8.dp.toPx()
        // A light keyline keeps the needle visible over the custom range and its handles.
        drawLine(JammerPalette.Bone, Offset(x, top), Offset(x, bottom), strokeWidth = 4.dp.toPx())
        drawLine(JammerPalette.Rosewood, Offset(x, top), Offset(x, bottom), strokeWidth = 2.dp.toPx())
        val pointer = Path().apply {
            moveTo(x - 6.dp.toPx(), top - 8.dp.toPx())
            lineTo(x + 6.dp.toPx(), top - 8.dp.toPx())
            lineTo(x, top)
            close()
        }
        drawPath(pointer, JammerPalette.Rosewood)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TuningAxisSlider(state: MotionAxisState, sliderModifier: Modifier, m5Cents: Float) {
    val (edos, ratios) = remember(state) { state.port.tuningAxisLandmarks().partition { it.name.endsWith("-edo") } }
    val ink = JammerPalette.Rosewood
    val enabled = state.sliderEnabled
    // The handles correspond to physical left and right tilt in every locale.
    CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
        // Inset the endpoints so a drag can start outside the system back gesture area.
        Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp)) {
            TuningLabels(edos, state.scale, above = true)
            val colors = SliderDefaults.colors(
                activeTrackColor = ink,
                inactiveTrackColor = ink.copy(alpha = 0.28f),
                disabledActiveTrackColor = ink.copy(alpha = 0.42f),
                disabledInactiveTrackColor = ink.copy(alpha = 0.18f),
            )
            Box(Modifier.fillMaxWidth().height(TuningThumbSize).then(if (enabled) sliderModifier else Modifier)) {
                // Material expands both thumb semantics by 10 dp on each side.
                // Keep its track and insets, and expose only our two disjoint targets.
                RangeSlider(
                    value = state.handles,
                    enabled = enabled,
                    onValueChange = { if (enabled) state.selectRange(it) },
                    valueRange = state.scale,
                    startThumb = { Spacer(Modifier.size(TuningThumbSize)) },
                    endThumb = { Spacer(Modifier.size(TuningThumbSize)) },
                    track = { SliderDefaults.Track(it, enabled = enabled, colors = colors, thumbTrackGapSize = 0.dp) },
                    modifier = Modifier.fillMaxWidth().align(Alignment.Center).testTag("TuningAxisSlider")
                        .focusProperties { canFocus = false }.clearAndSetSemantics {},
                )
                TuningHandles(state, Modifier.align(Alignment.Center)) { TuningThumb(enabled) }
                TuningLiveMarker(m5Cents, state.scale, Modifier.align(Alignment.Center))
                if (enabled) Spacer(Modifier.matchParentSize().tuningDrags(state))
            }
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
        MotionAxisConfig(
            centerFifthCents = saved?.centerFifthCents?.takeIf { it in scale } ?: DefaultM5Cents,
        ).withTuningRange(custom?.takeIf { it.selected }?.let { it.low..it.high }, scale)
            .copy(mode = MotionAxisMode.BlueAxis),
    )
        private set

    fun select(next: MotionAxisConfig) {
        if (!port.setMotionAxisConfig(next)) return
        val previous = config
        config = next
        val bounds = next.tuningBendBoundsCents
        if (previous.tuningBendBoundsCents == bounds && previous.centerFifthCents == next.centerFifthCents) return
        custom = if (bounds == null) {
            custom?.copy(selected = false, centerFifthCents = next.centerFifthCents)
        } else {
            TuningRangePreference(bounds.first, bounds.second, selected = true, centerFifthCents = next.centerFifthCents)
        }
        custom?.let(saveRange)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TuningBendRangeChoices(state: MotionAxisState) {
    FlowRow(
        Modifier.padding(vertical = 4.dp)
            .fillMaxWidth()
            .border(1.dp, JammerPalette.Rosewood.copy(alpha = 0.7f), RoundedCornerShape(8.dp))
            .padding(horizontal = 8.dp)
            .selectableGroup(),
        horizontalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        TuningBendOptions(state, Modifier.width(IntrinsicSize.Max))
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
    sliderModifier: Modifier = Modifier,
    liveTilt: @Composable () -> Float? = { null },
) {
    val config = state.config
    val pitchBendPresets = remember(state) { state.port.pitchBendRangePresets() }

    Column(modifier = modifier) {
        Text(
            "Motion Axis",
            color = JammerPalette.Rosewood,
            fontSize = 18.sp,
            modifier = Modifier.semantics { heading() },
        )
        Text(MotionAxisSubtitle, color = JammerPalette.Rosewood, fontSize = 14.sp)
        MotionAxisModePicker(
            selected = config.mode,
            onSelect = { mode -> state.select(config.copy(mode = mode)) },
            modifier = Modifier.padding(vertical = 4.dp),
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
                val reading = tuningAxisReading(
                    config.tuningBendBoundsCents,
                    state.continuum,
                    liveTilt(),
                    config.centerFifthCents,
                )
                Text(
                    "Tuning Bend range",
                    color = JammerPalette.Rosewood,
                    fontSize = 14.sp,
                    modifier = Modifier.padding(top = 4.dp),
                )
                TuningBendRangeChoices(state)
                Text(
                    "Tuning Axis",
                    color = JammerPalette.Rosewood,
                    fontSize = 18.sp,
                    modifier = Modifier.padding(top = 4.dp).semantics { heading() },
                )
                TuningAxisReadingText(reading)
                if (!state.sliderEnabled) {
                    Text(
                        "Choose Custom range to adjust endpoints.",
                        color = JammerPalette.Rosewood,
                        fontSize = 13.sp,
                    )
                }
                TuningAxisSlider(state, sliderModifier, m5Cents = reading.m5Cents)
            }
        }
    }
}
