// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.focusable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.awaitHorizontalTouchSlopOrCancellation
import androidx.compose.foundation.gestures.horizontalDrag
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.progressSemantics
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.input.pointer.changedToUp
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.disabled
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.setProgress
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt

internal val TuningThumbSize = 48.dp

/** The track begins and ends at the thumb centers. */
internal fun tuningTickX(fraction: Float, width: Int, thumbWidth: Int): Int =
    (thumbWidth / 2f + fraction.coerceIn(0f, 1f) * (width - thumbWidth)).roundToInt()

internal data class TuningHandleTarget(val center: Int, val left: Float, val right: Float)

/** Keep a shared half-pixel boundary until Compose needs integer layout coordinates. */
internal fun tuningHandleTargets(
    startCenter: Int,
    endCenter: Int,
    totalWidth: Int,
    targetWidth: Int,
): Pair<TuningHandleTarget, TuningHandleTarget> {
    if (endCenter - startCenter > targetWidth) {
        fun centered(center: Int): TuningHandleTarget {
            val left = (center - targetWidth / 2f).coerceIn(0f, (totalWidth - targetWidth).toFloat())
            return TuningHandleTarget(center, left, left + targetWidth)
        }
        return centered(startCenter) to centered(endCenter)
    }

    // Equal values are legal. Leave one pixel of paint on either side of the
    // divider even when both values map to the same pixel. Never change cents.
    val start = if (startCenter == endCenter) startCenter - 1 else startCenter
    val end = maxOf(endCenter, start + 2)
    val mid = (start + end) / 2f
    return TuningHandleTarget(start, maxOf(0f, mid - targetWidth), mid) to
        TuningHandleTarget(end, mid, minOf(totalWidth.toFloat(), mid + targetWidth))
}

private fun tuningHandleTargets(
    scale: ClosedFloatingPointRange<Float>,
    handles: ClosedFloatingPointRange<Float>,
    width: Int,
    thumbWidth: Int,
): Pair<TuningHandleTarget, TuningHandleTarget> {
    val span = scale.endInclusive - scale.start
    fun center(value: Float) = tuningTickX((value - scale.start) / span, width, thumbWidth)
    return tuningHandleTargets(center(handles.start), center(handles.endInclusive), width, thumbWidth)
}

@Composable
private fun TuningTarget(state: MotionAxisState, start: Boolean) {
    val handles = state.handles
    val value = if (start) handles.start else handles.endInclusive
    val bounds = if (start) state.scale.start..handles.endInclusive else handles.start..state.scale.endInclusive
    fun adjust(requested: Float): Boolean {
        val next = requested.coerceIn(bounds)
        if (!state.sliderEnabled || next == value || !next.isFinite()) return false
        state.selectRange(if (start) next..handles.endInclusive else handles.start..next)
        return true
    }

    Spacer(
        Modifier.semantics {
            contentDescription = if (start) "Range start" else "Range end"
            if (!state.sliderEnabled) {
                disabled()
                stateDescription = "Locked to full continuum; choose Custom range to adjust"
            }
            setProgress { adjust(it) }
        }.progressSemantics(value, bounds).onKeyEvent {
            if (it.type != KeyEventType.KeyDown) return@onKeyEvent false
            val step = (state.scale.endInclusive - state.scale.start) / 100f
            when (it.key) {
                Key.DirectionLeft, Key.DirectionDown -> adjust(value - step)
                Key.DirectionRight, Key.DirectionUp -> adjust(value + step)
                else -> false
            }
        }.focusable(state.sliderEnabled),
    )
}

/** Place the paint and both adjustable nodes from the same pair of centers. */
@Composable
internal fun TuningHandles(state: MotionAxisState, modifier: Modifier, thumb: @Composable () -> Unit) {
    Layout(
        modifier = modifier.fillMaxWidth().height(TuningThumbSize),
        content = {
            TuningTarget(state, start = true)
            TuningTarget(state, start = false)
            thumb()
            thumb()
        },
    ) { measurables, constraints ->
        val width = constraints.maxWidth
        val height = constraints.maxHeight
        val targets = tuningHandleTargets(state.scale, state.handles, width, TuningThumbSize.roundToPx()).toList()
        val nodes = targets.mapIndexed { i, target ->
            measurables[i].measure(Constraints.fixed(target.right.roundToInt() - target.left.roundToInt(), height))
        }
        val thumbs = measurables.drop(2).map { it.measure(Constraints()) }
        layout(width, height) {
            targets.forEachIndexed { i, target ->
                nodes[i].place(target.left.roundToInt(), 0)
                val paint = thumbs[i]
                paint.place(target.center - paint.width / 2, (height - paint.height) / 2)
            }
        }
    }
}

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
        fun pack(requireInset: Boolean) {
            var left = 0
            pending.forEachIndexed { index, i ->
                val right = pending.getOrNull(index + 1)?.let { ticks[it] - gap } ?: width
                val inset = if (requireInset) {
                    minOf(widths[i] / 5, ticks[i], (width - ticks[i]).coerceAtLeast(0))
                } else {
                    0
                }
                val minX = maxOf(left, ticks[i] + inset - widths[i])
                val maxX = minOf(right - widths[i], ticks[i] - inset)
                if (minX <= maxX) {
                    val x = (ticks[i] - widths[i] / 2).coerceIn(minX, maxX)
                    cells[i] = TuningLabelCell(ticks[i], row, x)
                    left = x + widths[i] + gap
                } else {
                    left = maxOf(left, ticks[i] + gap)
                }
            }
        }
        val before = cells.size
        pack(requireInset = true)
        if (cells.size == before) pack(requireInset = false)
        // At very large text sizes even the edge labels may span adjacent ticks.
        if (cells.size == before) {
            val i = pending.first()
            val x = (ticks[i] - widths[i] / 2).coerceIn(0, (width - widths[i]).coerceAtLeast(0))
            cells[i] = TuningLabelCell(ticks[i], row, x)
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
    private val targets = tuningHandleTargets(scale, handles, width, thumbWidth)
    private val midpoint = (targets.first.center + targets.second.center) / 2f
    private val start = if (downX == midpoint) direction < 0f else downX < midpoint
    private val target = if (start) targets.first else targets.second
    private var position = when {
        downX !in target.left..target.right -> down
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
 * that start inside the handle. Handle pointer input separately from the two
 * adjustable accessibility nodes.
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
