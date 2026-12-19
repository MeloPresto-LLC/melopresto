// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.unit.IntSize
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assume.assumeTrue
import org.melopresto.jammer.uniffi.whobawiPaneLayoutJson
import org.melopresto.jammer.uniffi.whobawiTouchHitsJson
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class FieldFitTest {
    @Test
    fun fittingNeverEnlargesOrDistortsAndSlidesCanLeaveThePane() {
        val size = IntSize(100, 200)
        val center = Offset(50f, 100f)
        assertEquals(1f, FieldFit(size, listOf(listOf(Offset(5f, 5f)))).scale)
        val fit = FieldFit(size, listOf(listOf(Offset(-10f, 100f))))
        assertEquals(center, fit.display(center))
        assertEquals(3f, fit.display(Offset(-10f, 100f)).x, 0.001f)
        assertEquals(47f, fit.display(Offset(50f, 160f)).y - center.y, 0.001f)
        assertTrue(fit.kernelX(-1.0) < 0.0)
        assertTrue(fit.kernelY(201.0) > 200.0)
    }

    @Test
    fun portraitContoursFitAndEveryDisplayedCenterHitsItsOriginalNote() {
        assumeTrue(System.getProperty("uniffi.component.melo_uniffi.libraryOverride") != null)
        val size = IntSize(1206, 2334)
        for (mirrored in listOf(false, true)) {
            val pane = whobawiPaneLayoutJson(1206.0, 2334.0, 480.0 / 25.4, 18.0, mirrored, 0, 0)
            val cells = JSONObject(pane).getJSONArray("cells")
            assertEquals(6 * 4 + 5 * 3, cells.length())
            val contours = List(cells.length()) { index ->
                val vertices = cells.getJSONObject(index).getJSONArray("button_vertices")
                List(vertices.length()) { vertices.getJSONObject(it).offset() }
            }
            val fit = FieldFit(size, contours)
            assertTrue(fit.scale in 0.95f..0.9999f)
            for (contour in contours) for (vertex in contour) {
                val point = fit.display(vertex)
                assertTrue(point.x in 2.99f..(size.width - 2.99f))
                assertTrue(point.y in 2.99f..(size.height - 2.99f))
            }
            for (index in contours.indices) {
                val cell = cells.getJSONObject(index)
                val point = fit.display(cell.getJSONObject("center").offset())
                val hits = JSONArray(whobawiTouchHitsJson(
                    pane, fit.kernelX(point.x.toDouble()), fit.kernelY(point.y.toDouble()),
                ))
                assertEquals(1, hits.length())
                val actual = hits.getJSONObject(0).getJSONObject("lattice_point")
                val expected = cell.getJSONObject("lattice_point")
                for (key in listOf("nPer", "nGen")) assertEquals(expected.getInt(key), actual.getInt(key))
            }
        }
    }

    @Test
    fun androidPaneKeepsEveryContourInsideAndTouchesFollowTheFit() {
        assumeTrue(System.getProperty("uniffi.component.melo_uniffi.libraryOverride") != null)
        // A 1080 x 2400 px window at 420 dpi, edge to edge, as the Android field fills it.
        val size = IntSize(1080, 2400)
        val pxPerMm = 420.0 / 25.4
        for (mirrored in listOf(false, true)) {
            val pane = whobawiPaneLayoutJson(1080.0, 2400.0, pxPerMm, 18.0, mirrored, 0, 0)
            val cells = JSONObject(pane).getJSONArray("cells")
            val contours = List(cells.length()) { index ->
                val vertices = cells.getJSONObject(index).getJSONArray("button_vertices")
                List(vertices.length()) { vertices.getJSONObject(it).offset() }
            }
            // The Kernel's own contours overhang the pane, which is what the fit removes.
            assertTrue(contours.flatten().minOf { it.y } < 0f || contours.flatten().maxOf { it.y } > size.height)
            val fit = FieldFit(size, contours)
            assertTrue(fit.scale < 1f)
            for (contour in contours) for (vertex in contour) {
                val point = fit.display(vertex)
                assertTrue(point.x in 2.99f..(size.width - 2.99f))
                assertTrue(point.y in 2.99f..(size.height - 2.99f))
            }
            // The touch mapping the Android field uses reaches the note drawn under the finger.
            val layout = JammerLayout(layoutJson = pane, fit = fit)
            for (index in contours.indices) {
                val cell = cells.getJSONObject(index)
                val shown = fit.display(cell.getJSONObject("center").offset())
                val hit = layout.hitButton(shown)
                val expected = cell.getJSONObject("lattice_point")
                assertEquals(JammerButton(expected.getInt("nPer"), expected.getInt("nGen")), hit)
            }
        }
    }

    private fun JSONObject.offset() = Offset(getDouble("x").toFloat(), getDouble("y").toFloat())
}
