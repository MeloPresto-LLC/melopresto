// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class MotionAxisControlTest {
    @Test
    fun everyMotionAxisModeHasAJammistFacingLabel() {
        assertEquals("Blue Axis", motionAxisModeLabel(MotionAxisMode.BlueAxis))
        assertEquals("Pitch Bend", motionAxisModeLabel(MotionAxisMode.PitchBend))
        assertEquals("Tuning Bend", motionAxisModeLabel(MotionAxisMode.TuningBend))
        // Exactly the three modes, each with its own label.
        assertEquals(3, MotionAxisMode.entries.size)
    }

    @Test
    fun motionChoicesDescribeTheBendInDisplayOrder() {
        assertEquals("When playing, tilt left or right to bend...:", MotionAxisSubtitle)
        assertEquals(listOf("Pitch Bend", "Blue Axis", "Tuning Bend"), motionAxisDisplayOrder.map(::motionAxisModeLabel))
        assertEquals("Bends the Blue Notes: Me, Te, Fi", motionAxisDescription(MotionAxisMode.BlueAxis))
        assertEquals(MotionAxisMode.BlueAxis, MotionAxisConfig().mode)
    }

    @Test
    fun theDropdownOffersOneOptionPerPresetNamedWithItsSignedInterval() {
        val options = pitchBendRangeMenuOptions(DefaultPitchBendRangePresets)
        assertEquals(DefaultPitchBendRangePresets.map { it.name }, options.map { it.id })
        assertEquals(DefaultPitchBendRangePresets.map { "±${it.name}" }, options.map { it.label })
    }

    @Test
    fun theOwnerConfirmedDefaultSelectsTheM2Preset() {
        assertEquals("M2", selectedPitchBendRangeId(DefaultPitchBendRangePresets, DefaultPitchBendRangeCents))
    }

    @Test
    fun everyBuiltInPresetRoundTripsToItsOwnId() {
        for (preset in DefaultPitchBendRangePresets) {
            assertEquals(preset.name, selectedPitchBendRangeId(DefaultPitchBendRangePresets, preset.cents))
        }
    }

    @Test
    fun aCentsValueNotOnTheListSelectsNoOption() {
        assertNull(selectedPitchBendRangeId(DefaultPitchBendRangePresets, 42f))
    }

    @Test
    fun generatorCentsFormatToOneDecimalPlaceWithTheCentsSign() {
        assertEquals("720.0¢", formatGeneratorCents(720f))
        assertEquals("694.7¢", formatGeneratorCents(694.74f))
        assertEquals("685.7¢", formatGeneratorCents(685.71f))
    }

    private val continuum = 685.71f to 720f
    private val bounded = 720f to 694.74f

    private class RecordingPort(val marks: List<TuningLandmark> = emptyList()) : JammerMotionAxisPort {
        val updates = mutableListOf<MotionAxisConfig>()
        override fun setMotionAxisConfig(config: MotionAxisConfig): Boolean {
            updates += config
            return config.mode == MotionAxisMode.TuningBend
        }
        override fun tuningBendContinuumCents() = 720f to 685.71f
        override fun notableTuningLandmarks() = marks
        override fun edoGeneratorCents(stepsPerOctave: Int) = when (stepsPerOctave) {
            26 -> 692.3077f
            31 -> 696.7742f
            17 -> 705.8824f
            else -> error("Unexpected preset request")
        }
        override fun pitchBendRangePresets() = DefaultPitchBendRangePresets
    }

    @Test
    fun customRangeStartsAtBothEndsAndEachHandleUpdatesTheEngine() {
        val port = RecordingPort()
        val state = MotionAxisState(port)
        assertEquals(685.71f..720f, state.handles)
        state.selectCustomRange()
        state.selectRange(694.74f..720f)
        state.selectRange(694.74f..701.955f)
        assertEquals(694.74f..701.955f, state.handles)
        state.selectRange(null)
        assertNull(state.config.tuningBendBoundsCents)
        assertEquals(state.scale, state.handles)
        state.selectRange(680f..705f)
        state.selectRange(730f..700f)
        assertTrue(port.updates.all { it.mode == MotionAxisMode.TuningBend })
        assertEquals(
            listOf(continuum, 694.74f to 720f, 694.74f to 701.955f, null, 685.71f to 705f, 700f to 720f),
            port.updates.map { it.tuningBendBoundsCents },
        )
    }

    @Test
    fun sliderRestoresBothEndpointsAcrossFullContinuumAndRestart() {
        var saved: TuningRangePreference? = null
        val port = RecordingPort()
        fun launch() = MotionAxisState(port, saved) { saved = it }.apply {
            assertEquals(MotionAxisMode.BlueAxis, config.mode)
            select(config.copy(mode = MotionAxisMode.TuningBend))
        }
        val state = launch()
        assertFalse(state.sliderEnabled)
        assertNull(state.config.tuningBendBoundsCents)
        assertEquals(state.scale, state.handles)
        state.selectCustomRange()
        assertTrue(state.sliderEnabled)
        assertEquals(state.scale, state.handles)
        val range = 694.74f..701.955f
        for (drag in listOf(694.74f..720f, range)) {
            state.selectRange(drag)
            assertEquals(drag.start to drag.endInclusive, port.updates.last().tuningBendBoundsCents)
            assertEquals(TuningRangePreference(drag.start, drag.endInclusive, true), saved)
        }
        val restarted = launch()
        assertTrue(restarted.sliderEnabled)
        assertEquals(range, restarted.handles)
        restarted.selectRange(null)
        assertFalse(restarted.sliderEnabled)
        assertNull(port.updates.last().tuningBendBoundsCents)
        assertEquals(restarted.scale, restarted.handles)
        val full = launch()
        assertFalse(full.sliderEnabled)
        full.selectCustomRange()
        assertEquals(range, full.handles)
        full.selectRange(null)
        full.selectCustomRange()
        assertEquals(range, full.handles)
        assertEquals(range.start to range.endInclusive, port.updates.last().tuningBendBoundsCents)
    }

    @Test
    fun invalidSavedBoundsFallBackToTheContinuum() {
        for (low in listOf(Float.NaN, 600f, 710f)) {
            val state = MotionAxisState(RecordingPort(), TuningRangePreference(low, 700f, true))
            assertFalse(state.sliderEnabled)
            state.selectCustomRange()
            assertEquals(state.scale, state.handles)
        }
    }

    @Test
    fun landmarkLabelsHaveSeparateCellsAtPhoneAndFoldWidths() {
        val json = """
            {"min_cents":685.714286,"max_cents":720,"landmarks":[
                {"name":"7-edo","cents":685.714286},{"name":"19-edo","cents":694.736842},
                {"name":"¼-comma meantone","cents":696.578428},{"name":"12-edo","cents":700},
                {"name":"Pythagorean","cents":701.955001},{"name":"5-edo","cents":720}
            ]}
        """
        val (bounds, named) = parseTuningContinuum(json)
        val scale = bounds.first..bounds.second
        val marks = RecordingPort(named).tuningAxisLandmarks()
        assertEquals(
            listOf("7-edo", "26-edo", "19-edo", "¼-comma meantone", "31-edo", "12-edo", "Pythagorean", "17-edo", "5-edo"),
            marks.map { it.name },
        )
        assertEquals(
            listOf("685.7¢", "692.3¢", "694.7¢", "696.6¢", "696.8¢", "700.0¢", "702.0¢", "705.9¢", "720.0¢"),
            marks.map { formatGeneratorCents(it.cents) },
        )
        val (edos, ratios) = marks.partition { it.name.endsWith("-edo") }
        // The 411 dp cover display has 20 dp of menu padding and 16 dp of slider inset per side.
        for (width in listOf(240, 280, 320, 411 - 2 * (20 + 16), 640, 812)) {
            val top = tuningLabelCells(edos, scale, width, 12, 4)
            val bottom = tuningLabelCells(ratios, scale, width, 12, 16)
            assertEquals(6, top.first().tick)
            assertEquals(width - 6, top.last().tick)
            assertTrue(top.zipWithNext().all { (a, b) -> a.tick < b.tick })
            val (outer, inner) = top.partition { it.outer }
            assertTrue(outer.isNotEmpty() && inner.isNotEmpty())
            for (row in listOf(outer, inner, bottom)) {
                assertTrue(row.all { it.tick in it.span && it.span.first >= 0 && it.span.last < width })
                assertTrue(row.zipWithNext().all { (a, b) -> a.span.last + 4 < b.span.first })
            }
            assertTrue(outer.all { leader -> inner.none { leader.tick in it.span } })
        }
        val cover = tuningLabelCells(edos, scale, 339, 12, 4)
        assertEquals(listOf(6, 69, 92, 111, 142, 198, 333), cover.map { it.tick })
    }

    @Test
    fun theMenuKeepsTheLastAssignmentAcceptedByTheEngine() {
        val state = MotionAxisState(RecordingPort())
        val tuning = MotionAxisConfig(mode = MotionAxisMode.TuningBend, tuningBendBoundsCents = bounded)
        state.select(tuning)
        assertEquals(tuning, state.config)
        state.select(MotionAxisConfig(mode = MotionAxisMode.PitchBend))
        assertEquals(tuning, state.config)
    }

    @Test
    fun missingTiltIdentifiesTheCenterAndDescribesBothEndpointsInCents() {
        val reading = tuningAxisReading(bounded, continuum, null)
        assertEquals(0.5f, reading.fraction)
        assertEquals("Center fifth: 707.4¢", reading.value)
        assertEquals(
            "Tuning Axis. Center fifth: 707.4 cents. Left: 720.0 cents. Right: 694.7 cents.",
            reading.description,
        )
        assertEquals("Center fifth: 702.9¢", tuningAxisReading(null, continuum, Float.NaN).value)
    }

    @Test
    fun boundedTiltMovesRightAsTheFifthDecreases() {
        val readings = listOf(-1f, 0f, 1f).map { tuningAxisReading(bounded, continuum, it) }
        assertEquals(listOf(0f, 0.5f, 1f), readings.map { it.fraction })
        assertEquals(listOf("Fifth: 720.0¢", "Fifth: 707.4¢", "Fifth: 694.7¢"), readings.map { it.value })
    }

    @Test
    fun fullContinuumAlwaysIncreasesLeftToRightAndClampsExcessTilt() {
        val readings = listOf(-2f, 0f, 2f).map { tuningAxisReading(null, 720f to 685.71f, it) }
        assertEquals("685.7¢", readings.first().left)
        assertEquals("720.0¢", readings.first().right)
        assertEquals(listOf(0f, 0.5f, 1f), readings.map { it.fraction })
        assertEquals(listOf("Fifth: 685.7¢", "Fifth: 702.9¢", "Fifth: 720.0¢"), readings.map { it.value })
    }
}
