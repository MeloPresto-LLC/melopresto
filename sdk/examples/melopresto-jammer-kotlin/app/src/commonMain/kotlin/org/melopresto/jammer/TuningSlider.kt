// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.awaitHorizontalTouchSlopOrCancellation
import androidx.compose.foundation.gestures.horizontalDrag
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.changedToUp
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.unit.dp
import kotlin.math.abs
import kotlin.math.roundToInt

internal val TuningThumbSize = 48.dp

/** The track begins and ends at the thumb centers. */
internal fun tuningTickX(fraction: Float, width: Int, thumbWidth: Int): Int =
    (thumbWidth / 2f + fraction.coerceIn(0f, 1f) * (width - thumbWidth)).roundToInt()

internal data class TuningLabelCell(val tick: Int, val row: Int, val x: Int)

/** Pack measured labels from the track outwards. Reserve a lane for each deferred tick. */
internal fun tuningLabelCells(
    ticks: List<Int>,
    widths: List<Int>,
    width: Int,
    gap: Int,
): List<TuningLabelCell> {
    val cells = mutableMapOf<Int, TuningLabelCell>()
    var row = 0
    while (cells.size < ticks.size) {
        val pending = ticks.indices.filterNot { it in cells }
        var left = 0
        pending.forEachIndexed { index, i ->
            val right = pending.getOrNull(index + 1)?.let { ticks[it] - gap } ?: width
            val last = right - widths[i]
            if (left <= last && left <= ticks[i]) {
                val x = (ticks[i] - widths[i] / 2).coerceIn(left, last)
                cells[i] = TuningLabelCell(ticks[i], row, x)
                left = x + widths[i] + gap
            } else {
                left = maxOf(left, ticks[i] + gap)
            }
        }
        // At very large text sizes even the edge labels may span adjacent ticks.
        if (cells.size == ticks.size - pending.size) {
            val i = pending.first()
            cells[i] = TuningLabelCell(ticks[i], row, 0)
        }
        row++
    }
    return ticks.indices.map { cells.getValue(it) }
}

/** Keep the grab offset on a thumb. A press on the open track seeks to the finger. */
internal class TuningDrag(
    private val scale: ClosedFloatingPointRange<Float>,
    private val handles: ClosedFloatingPointRange<Float>,
    width: Int,
    thumbWidth: Int,
    downX: Float,
    direction: Float,
) {
    private val centsPerPixel = (scale.endInclusive - scale.start) / (width - thumbWidth).coerceAtLeast(1)
    private val down = scale.start + (downX - thumbWidth / 2f) * centsPerPixel
    private val radius = thumbWidth / 2f * centsPerPixel
    private val startDistance = abs(down - handles.start)
    private val endDistance = abs(down - handles.endInclusive)
    private val start = when {
        startDistance == endDistance -> direction < 0f
        else -> startDistance < endDistance
    }
    private var position = when {
        minOf(startDistance, endDistance) > radius -> down
        start -> handles.start
        else -> handles.endInclusive
    }

    fun move(pixels: Float): ClosedFloatingPointRange<Float> {
        val next = position + pixels * centsPerPixel
        // Discard overshoot so reversing at an endpoint moves immediately.
        return if (start) {
            position = next.coerceIn(scale.start, handles.endInclusive)
            position..handles.endInclusive
        } else {
            position = next.coerceIn(handles.start, scale.endInclusive)
            handles.start..position
        }
    }
}

/**
 * Material captures at the down coordinate after slop, losing short outward drags
 * that start inside the handle. Own pointer input on a sibling while retaining
 * Material's two adjustable accessibility nodes and keyboard handling.
 */
internal fun Modifier.tuningDrags(state: MotionAxisState): Modifier = pointerInput(state) {
    awaitEachGesture {
        val down = awaitFirstDown()
        val drag = awaitHorizontalTouchSlopOrCancellation(down.id) { change, _ -> change.consume() }
        val tap = drag == null && currentEvent.changes.any { it.id == down.id && it.changedToUp() }
        if (drag == null && !tap) return@awaitEachGesture
        val dx = if (drag == null) 0f else drag.position.x - down.position.x
        val gesture = TuningDrag(state.scale, state.handles, size.width, TuningThumbSize.roundToPx(), down.position.x, dx)
        state.selectRange(gesture.move(dx))
        if (drag != null) horizontalDrag(drag.id) {
            state.selectRange(gesture.move(it.positionChange().x))
            it.consume()
        }
    }
}
