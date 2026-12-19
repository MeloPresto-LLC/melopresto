// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathOperation
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.sp

/** All visual facts of a Kernel note-button, shared by the Android and iOS renderers. */
data class JammerFieldDrawCell(
    val nPer: Int,
    val nGen: Int,
    val center: Offset,
    val diameterPx: Float,
    val path: Path,
    val shadowPath: Path,
    val label: String,
    val diatonic: Boolean,
    val note2032: Int?,
)

private data class FieldTextLayouts(
    val noteDark: TextLayoutResult,
    val noteLight: TextLayoutResult,
    val pitchDark: TextLayoutResult?,
    val pitchLight: TextLayoutResult?,
)

private data class ShiftBadge(val bounds: Rect, val text: TextLayoutResult, val textOffset: Offset, val radius: Float, val widthScale: Float)
private class BadgeDrawState(var visible: Boolean = false)

/** Choose an interstice from actual Kernel button outlines, never cover a button. */
internal fun shiftBadgeBounds(cells: List<JammerFieldDrawCell>, viewport: IntSize, width: Float, height: Float): Rect? {
    if (cells.size < 2 || width <= 0 || height <= 0) return null
    val offsets = cells.map { it.center }
    val buttonBounds = cells.map { it.path.getBounds() }
    val minDiameter = cells.minOf { it.diameterPx }
    val neighbors = minDiameter * 1.8f
    val candidates = mutableSetOf<Offset>()
    for ((i, a) in offsets.withIndex()) {
        val near = offsets.indices.filter { it > i && (offsets[it] - a).getDistance() <= neighbors }
        for ((j, bIndex) in near.withIndex()) {
            val b = offsets[bIndex]
            candidates += (a + b) / 2f
            for (k in j + 1 until near.size) {
                val c = offsets[near[k]]
                if ((c - b).getDistance() > neighbors) continue
                candidates += (a + b + c) / 3f
                candidates += (a * 2f + b + c) / 4f
                candidates += (a + b * 2f + c) / 4f
                candidates += (a + b + c * 2f) / 4f
                // Sample the medians: a horizontal badge often fits just
                // toward one edge of a triangular gap, not at its centroid.
                for (weight in listOf(0.30f, 0.50f, 0.70f, 0.85f, 1.20f, 1.50f)) {
                    candidates += (a * weight + b + c) / (2f + weight)
                    candidates += (a + b * weight + c) / (2f + weight)
                    candidates += (a + b + c * weight) / (2f + weight)
                }
            }
        }
    }
    // The upper-left clear gap is easiest to find by eye. Leave a little
    // clearance around the badge for the button stroke and drop shadow.
    val clearance = maxOf(3f, minDiameter * 0.015f)
    return candidates.sortedBy { it.y + 0.55f * it.x }.firstNotNullOfOrNull { center ->
        val box = Rect(center.x - width / 2, center.y - height / 2, center.x + width / 2, center.y + height / 2)
        val safe = Rect(box.left - clearance, box.top - clearance, box.right + clearance, box.bottom + clearance)
        if (safe.left < 0 || safe.top < 0 || safe.right > viewport.width || safe.bottom > viewport.height) return@firstNotNullOfOrNull null
        val nearby = cells.indices.filter { buttonBounds[it].overlaps(safe) }
        if (nearby.isEmpty()) return@firstNotNullOfOrNull box
        val rect = Path().apply { addRect(safe) }
        if (nearby.any { !Path.combine(PathOperation.Intersect, cells[it].path, rect).isEmpty }) null else box
    }
}

/** The same button shapes, colours, and label sizing on both phone platforms. */
@Composable
fun JammerFieldCanvas(
    cells: List<JammerFieldDrawCell>,
    activeNotes: Set<Int>,
    modifier: Modifier = Modifier,
    pitchNameForCell: ((Int, Int) -> String?)? = null,
    shiftActive: Boolean = false,
    onShiftBadgeDrawn: ((Boolean) -> Unit)? = null,
) {
    val density = LocalDensity.current.density
    val textMeasurer = rememberTextMeasurer()
    val textSizePx = remember(cells, textMeasurer, density) {
        if (cells.isEmpty()) 0f else {
            val measuringSize = (NoteButtonLabels.MeasuringTextSizePx / density).sp
            val widestNote = cells.maxOf {
                textMeasurer.measure(it.label, style = TextStyle(fontSize = measuringSize, fontWeight = FontWeight.Normal)).size.width.toFloat()
            }
            val widestPitch = NoteButtonLabels.WidestPitchNameSamples.maxOf {
                textMeasurer.measure(it, style = TextStyle(fontSize = measuringSize, fontWeight = FontWeight.Bold)).size.width.toFloat()
            }
            val widestLine = maxOf(widestNote, widestPitch)
            NoteButtonLabels.textSizePx(cells.minOf { it.diameterPx }, widestLine)
        }
    }
    val labels = remember(cells, textSizePx, density, pitchNameForCell) {
        cells.map { cell ->
            val baseStyle = TextStyle(
                fontSize = (textSizePx / density).sp,
                fontWeight = FontWeight.Normal,
                textAlign = TextAlign.Center,
            )
            val darkStyle = baseStyle.copy(color = JammerPalette.Rosewood)
            val lightStyle = baseStyle.copy(color = JammerPalette.Bone)
            val pitchName = pitchNameForCell?.invoke(cell.nPer, cell.nGen)
            val pitchDarkStyle = darkStyle.copy(fontWeight = FontWeight.Bold)
            val pitchLightStyle = lightStyle.copy(fontWeight = FontWeight.Bold)
            FieldTextLayouts(
                noteDark = textMeasurer.measure(cell.label, style = darkStyle),
                noteLight = textMeasurer.measure(cell.label, style = lightStyle),
                pitchDark = pitchName?.let { textMeasurer.measure(it, style = pitchDarkStyle) },
                pitchLight = pitchName?.let { textMeasurer.measure(it, style = pitchLightStyle) },
            )
        }
    }
    var viewport by remember { mutableStateOf(IntSize.Zero) }
    val badge = remember(cells, viewport, textSizePx, density, textMeasurer) {
        if (textSizePx <= 0f) null else {
            // The font height always matches the note names. Condense the
            // uppercase word horizontally on tight fields instead of scaling it down.
            val horizontalPadding = textSizePx * 0.14f
            val height = textSizePx * 0.96f
            val baseline = height * 0.5f + textSizePx * 0.35f
            val text = textMeasurer.measure(
                "SHIFT",
                style = TextStyle(color = JammerPalette.Bone, fontSize = (textSizePx / density).sp, fontWeight = FontWeight.Bold),
            )
            listOf(1f, 0.90f, 0.82f, 0.74f, 0.66f, 0.58f).firstNotNullOfOrNull { widthScale ->
                val width = text.size.width * widthScale + 2f * horizontalPadding
                shiftBadgeBounds(cells, viewport, width, height)?.let {
                    ShiftBadge(it, text, Offset(horizontalPadding, baseline - text.firstBaseline), textSizePx * 0.23f, widthScale)
                }
            }
        }
    }
    val badgeDrawState = remember { BadgeDrawState() }
    Canvas(modifier.fillMaxSize().onSizeChanged { viewport = it }) {
        var clippedTop = false
        var clippedBottom = false
        var clippedLeft = false
        var clippedRight = false
        for ((index, cell) in cells.withIndex()) {
            val bounds = cell.path.getBounds()
            if (bounds.top < 0f) clippedTop = true
            if (bounds.bottom > size.height) clippedBottom = true
            if (bounds.left < 0f) clippedLeft = true
            if (bounds.right > size.width) clippedRight = true
            val active = cell.note2032 in activeNotes
            val fill = when {
                active -> JammerPalette.BrassActive
                cell.note2032 == null -> JammerPalette.Rosewood.copy(alpha = 0.6f)
                cell.diatonic -> JammerPalette.Bone
                else -> JammerPalette.Rosewood
            }
            val stroke = when {
                active || cell.note2032 == null || cell.diatonic -> JammerPalette.Rosewood
                else -> JammerPalette.Bone
            }
            drawPath(cell.shadowPath, Color(0x66000000))
            drawPath(cell.path, fill)
            drawPath(cell.path, stroke, style = Stroke(width = if (active) 2.5f else 1.5f))
            val useDarkInk = active || cell.diatonic
            val prepared = labels[index]
            val noteLabel = if (useDarkInk) prepared.noteDark else prepared.noteLight
            val pitchLabel = if (useDarkInk) prepared.pitchDark else prepared.pitchLight
            val upperBaseline = if (pitchLabel == null) {
                NoteButtonLabels.singleLineBaselineY(cell.center.y, textSizePx)
            } else {
                NoteButtonLabels.noteNameBaselineY(cell.center.y, textSizePx)
            }
            drawText(noteLabel, topLeft = Offset(cell.center.x - noteLabel.size.width / 2f, upperBaseline - noteLabel.firstBaseline))
            if (pitchLabel != null) {
                val lowerBaseline = NoteButtonLabels.pitchNameBaselineY(cell.center.y, textSizePx)
                drawText(pitchLabel, topLeft = Offset(cell.center.x - pitchLabel.size.width / 2f, lowerBaseline - pitchLabel.firstBaseline))
            }
        }
        // Close the contour of any edge button sliced at the field aperture seam.
        val edgeStroke = 1.5f
        val halfEdge = edgeStroke / 2f
        if (clippedTop) drawLine(JammerPalette.Rosewood, Offset(0f, halfEdge), Offset(size.width, halfEdge), strokeWidth = edgeStroke)
        if (clippedBottom) drawLine(JammerPalette.Rosewood, Offset(0f, size.height - halfEdge), Offset(size.width, size.height - halfEdge), strokeWidth = edgeStroke)
        if (clippedLeft) drawLine(JammerPalette.Rosewood, Offset(halfEdge, 0f), Offset(halfEdge, size.height), strokeWidth = edgeStroke)
        if (clippedRight) drawLine(JammerPalette.Rosewood, Offset(size.width - halfEdge, 0f), Offset(size.width - halfEdge, size.height), strokeWidth = edgeStroke)
        val visible = shiftActive && badge != null
        if (shiftActive && badge != null) {
            drawRoundRect(JammerPalette.Rosewood, badge.bounds.topLeft, badge.bounds.size, CornerRadius(badge.radius))
            val textTopLeft = badge.bounds.topLeft + badge.textOffset
            scale(scaleX = badge.widthScale, scaleY = 1f, pivot = textTopLeft) {
                drawText(badge.text, topLeft = textTopLeft)
            }
        }
        if (badgeDrawState.visible != visible) {
            badgeDrawState.visible = visible
            onShiftBadgeDrawn?.invoke(visible)
        }
    }
}
