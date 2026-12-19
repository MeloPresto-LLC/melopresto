// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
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

    private class RecordingPort : JammerMotionAxisPort {
        val updates = mutableListOf<MotionAxisConfig>()
        override fun setMotionAxisConfig(config: MotionAxisConfig): Boolean {
            updates += config
            return config.mode == MotionAxisMode.TuningBend
        }
        override fun tuningBendContinuumCents() = 720f to 685.71f
        override fun notableTuningLandmarks() = emptyList<TuningLandmark>()
        override fun edoGeneratorCents(stepsPerOctave: Int) = error("Unexpected preset request")
        override fun pitchBendRangePresets() = DefaultPitchBendRangePresets
    }

    @Test
    fun customRangeStartsAtBothEndsAndEachHandleUpdatesTheEngine() {
        val port = RecordingPort()
        val state = MotionAxisState(port)
        assertEquals(685.71f..720f, state.handles)
        state.selectRange(state.handles)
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
    fun landmarkLabelsHaveSeparateCellsAtPhoneAndFoldWidths() {
        val json = """
            {"min_cents":685.714286,"max_cents":720,"landmarks":[
                {"name":"7-edo","cents":685.714286},{"name":"19-edo","cents":694.736842},
                {"name":"¼-comma meantone","cents":696.578428},{"name":"12-edo","cents":700},
                {"name":"Pythagorean","cents":701.955001},{"name":"5-edo","cents":720}
            ]}
        """
        val (bounds, marks) = parseTuningContinuum(json)
        assertEquals(listOf("685.7¢", "694.7¢", "696.6¢", "700.0¢", "702.0¢", "720.0¢"),
            marks.map { formatGeneratorCents(it.cents) })
        for (width in listOf(240, 280, 320, 640, 812)) {
            val ticks = marks.map { tuningTickX((it.cents - bounds.first) / (bounds.second - bounds.first), width, 12) }
            assertEquals(6, ticks.first())
            assertEquals(width - 6, ticks.last())
            assertTrue(ticks.zipWithNext().all { (left, right) -> left < right })
            for (row in listOf(listOf(0, 1, 3, 5), listOf(2, 4))) {
                val positions = row.map { ticks[it] }
                val cells = tuningLabelCells(positions, width, 4)
                assertTrue(cells.zip(positions).all { (cell, x) -> x in cell && cell.first >= 0 && cell.last < width })
                assertTrue(cells.zipWithNext().all { (left, right) -> left.last + 4 < right.first })
            }
        }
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
            "Tuning Axis. Center fifth: 707.4 cents. Left: 720.0 cents. Right: 694.7 cents. " +
                "Tilt left or right to change the tuning.",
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
