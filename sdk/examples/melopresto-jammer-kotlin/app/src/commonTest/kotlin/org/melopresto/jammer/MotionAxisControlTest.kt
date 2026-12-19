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
        assertEquals("When playing, tilt left or right to bend:", MotionAxisSubtitle)
        assertEquals(listOf("Pitch Bend", "Blue Axis", "Tuning Bend"), motionAxisDisplayOrder.map(::motionAxisModeLabel))
        assertEquals("Bends the Blue Notes: Me, Te, Fi.", motionAxisDescription(MotionAxisMode.BlueAxis))
        assertEquals("Tempers the M5, changing the pitches of all other notes.", motionAxisDescription(MotionAxisMode.TuningBend))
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
    fun handlesOnlyPushTheM5WhenTheyCrossItAndWideningDoesNotUndoThePush() {
        var saved: TuningRangePreference? = null
        val port = RecordingPort()
        fun launch() = MotionAxisState(port, saved) { saved = it }
        val state = launch()
        assertEquals(700f, state.config.centerFifthCents)
        fun drag(low: Float, high: Float, expected: Float) {
            state.selectRange(low..high)
            assertEquals(expected, state.config.centerFifthCents)
            assertEquals(expected, port.updates.last().centerFifthCents)
            assertEquals(expected, launch().config.centerFifthCents)
        }
        drag(690f, 720f, 700f)
        drag(690f, 710f, 700f)
        drag(700f, 710f, 700f)
        drag(702.25f, 710f, 702.25f)
        drag(690f, 710f, 702.25f)
        drag(690f, 698.5f, 698.5f)
        drag(690f, 710f, 698.5f)
        state.selectRange(null)
        val full = launch()
        assertFalse(full.sliderEnabled)
        assertEquals(698.5f, full.config.centerFifthCents)
        full.selectCustomRange()
        assertEquals(698.5f, full.config.centerFifthCents)
    }

    @Test
    fun oldAndInvalidSavedCentersStartAt12EdoClampedToTheSelectedRange() {
        val old = TuningRangePreference(703f, 710f, true)
        assertEquals(703f, MotionAxisState(RecordingPort(), old).config.centerFifthCents)
        for (invalid in listOf(Float.NaN, Float.POSITIVE_INFINITY, 0f)) {
            val saved = TuningRangePreference(690f, 710f, true, invalid)
            assertEquals(700f, MotionAxisState(RecordingPort(), saved).config.centerFifthCents)
        }
    }

    @Test
    fun offCenterGrabsMoveBothWaysAndReverseImmediatelyAtTheLimits() {
        // Each 10 px of the 300 px track represents one cent.
        val scale = 690f..720f
        val range = 692f..718f
        val right = TuningDrag(scale, range, 348, 48, downX = 284f, direction = 10f)
        assertEquals(692f..719f, right.move(10f))
        assertEquals(692f..720f, right.move(50f))
        assertEquals(692f..719f, right.move(-10f))
        assertEquals(692f..717f, right.move(-20f))
        val left = TuningDrag(scale, range, 348, 48, downX = 64f, direction = -10f)
        assertEquals(691f..718f, left.move(-10f))
        assertEquals(690f..718f, left.move(-50f))
        assertEquals(691f..718f, left.move(10f))
        assertEquals(693f..718f, left.move(20f))
    }

    @Test
    fun narrowTargetsShareTheMidpointAndKeepBothPaintedCentersInside() {
        // The review captured x=244 and 319 on a track container starting at x=95.
        val width = 890
        val target = 126 // 48 dp at 2.625 px/dp
        val left = 244 - 95
        for (gap in 0..target) {
            val (start, end) = tuningHandleTargets(left, left + gap, width, target)
            val mid = (start.center + end.center) / 2f
            if (gap >= 2) {
                assertEquals(left, start.center)
                assertEquals(left + gap, end.center)
            }
            assertEquals(mid, start.right)
            assertEquals(mid, end.left)
            for (box in listOf(start, end)) {
                assertTrue(box.left < box.center && box.center < box.right)
                assertTrue(box.right - box.left >= target)
            }
        }
    }

    @Test
    fun tuningTargetsAreNormallyCenteredAndClampOnlyAtTheContainerEdges() {
        val (start, end) = tuningHandleTargets(24, 276, 300, 48)
        assertEquals(TuningHandleTarget(24, 0f, 48f), start)
        assertEquals(TuningHandleTarget(276, 252f, 300f), end)
        val (low, lowNeighbor) = tuningHandleTargets(24, 26, 300, 48)
        assertEquals(TuningHandleTarget(24, 0f, 25f), low)
        assertEquals(TuningHandleTarget(26, 25f, 73f), lowNeighbor)
        val (highNeighbor, high) = tuningHandleTargets(274, 276, 300, 48)
        assertEquals(TuningHandleTarget(274, 227f, 275f), highNeighbor)
        assertEquals(TuningHandleTarget(276, 275f, 300f), high)
    }

    @Test
    fun dragsInTheShiftedTargetsKeepTheirGrabOffsets() {
        // Centers at 164 and 184 px give targets of 126..174 and 174..222.
        fun drag(x: Float, dx: Float) = TuningDrag(690f..720f, 704f..706f, 348, 48, x, dx).move(dx)
        assertEquals(703f..706f, drag(130f, -10f))
        assertEquals(704f..707f, drag(218f, 10f))
    }

    @Test
    fun coincidentHandlesSeparateInEitherDirectionAndNeverCross() {
        fun drag(dx: Float) = TuningDrag(690f..720f, 705f..705f, 348, 48, 174f, dx)
        val right = drag(10f)
        assertEquals(705f..706f, right.move(10f))
        assertEquals(705f..705f, right.move(-50f))
        assertEquals(704f..705f, drag(-10f).move(-10f))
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
        // Include the 1080 px cover display at 2.625 px/dp after both insets.
        for (width in listOf(240, 280, 320, 339, 640, 812, 891)) {
            val density = if (width == 891) 2.625f else 1f
            val thumb = (48 * density).toInt()
            val gap = (4 * density).toInt()
            for (row in listOf(edos, ratios)) {
                val ticks = row.map { tuningTickX((it.cents - scale.start) / (scale.endInclusive - scale.start), width, thumb) }
                val widths = row.map { ((if (it.name.endsWith("-edo")) 44 else it.name.length * 7) * density).toInt() }
                val cells = tuningLabelCells(ticks, widths, width, gap)
                if (row == edos) {
                    assertEquals(thumb / 2, cells.first().tick)
                    assertEquals(width - thumb / 2, cells.last().tick)
                }
                cells.forEachIndexed { i, cell ->
                    val end = cell.x + widths[i]
                    assertTrue(cell.x >= 0 && end <= width)
                    assertTrue(cell.tick in cell.x..end)
                    cells.forEachIndexed { j, other ->
                        if (other.row == cell.row && j > i) assertTrue(end + gap <= other.x)
                        if (other.row > cell.row) assertTrue(other.tick !in cell.x..end)
                    }
                }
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
        val reading = tuningAxisReading(bounded, continuum, null, 704f)
        assertEquals(0.5f, reading.fraction)
        assertEquals("M5: 704.0¢", reading.value)
        assertEquals(
            "Tuning Axis. M5: 704.0 cents. Left: 720.0 cents. Right: 694.7 cents.",
            reading.description,
        )
        assertEquals("M5: 700.0¢", tuningAxisReading(null, continuum, Float.NaN, 700f).value)
    }

    @Test
    fun asymmetricTiltInterpolatesFromTheSavedM5ToEachEndpoint() {
        val readings = listOf(-1f, -0.5f, 0f, 0.5f, 1f).map { tuningAxisReading(690f to 710f, continuum, it, 702f) }
        assertEquals(listOf("M5: 690.0¢", "M5: 696.0¢", "M5: 702.0¢", "M5: 706.0¢", "M5: 710.0¢"), readings.map { it.value })
    }

    @Test
    fun boundedTiltMovesRightAsTheM5Decreases() {
        val readings = listOf(-1f, 0f, 1f).map { tuningAxisReading(bounded, continuum, it, 700f) }
        assertEquals(listOf(0f, 0.5f, 1f), readings.map { it.fraction })
        assertEquals(listOf("M5: 720.0¢", "M5: 700.0¢", "M5: 694.7¢"), readings.map { it.value })
    }

    @Test
    fun fullContinuumAlwaysIncreasesLeftToRightAndClampsExcessTilt() {
        val readings = listOf(-2f, 0f, 2f).map { tuningAxisReading(null, 720f to 685.71f, it, 700f) }
        assertEquals("685.7¢", readings.first().left)
        assertEquals("720.0¢", readings.first().right)
        assertEquals(listOf(0f, 0.5f, 1f), readings.map { it.fraction })
        assertEquals(listOf("M5: 685.7¢", "M5: 700.0¢", "M5: 720.0¢"), readings.map { it.value })
        assertEquals(listOf(685.71f, 700f, 720f), readings.map { it.m5Cents })
    }

    @Test
    fun phoneTuningLabelsKeepLeaderLinesInsideGlyphsAndSeparateRatioNames() {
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
        val (edos, ratios) = marks.partition { it.name.endsWith("-edo") }

        // iPhone portrait 3x (330 dp = 990 px track container).
        val width = 990
        val thumb = 144
        val edoTicks = edos.map { tuningTickX((it.cents - scale.start) / (scale.endInclusive - scale.start), width, thumb) }
        val edoWidths = listOf(104, 128, 124, 122, 123, 121, 104)
        val edoCells = tuningLabelCells(edoTicks, edoWidths, width, gap = 24)
        edoCells.forEachIndexed { i, cell ->
            val inset = edoWidths[i] / 5
            assertTrue(cell.tick >= cell.x + inset, "${edos[i].name} tick ${cell.tick} too close to left ${cell.x}")
            assertTrue(cell.tick <= cell.x + edoWidths[i] - inset, "${edos[i].name} tick ${cell.tick} too close to right ${cell.x + edoWidths[i]}")
        }

        val ratioTicks = ratios.map { tuningTickX((it.cents - scale.start) / (scale.endInclusive - scale.start), width, thumb) }
        val ratioWidths = listOf(367, 224)
        val ratioCells = tuningLabelCells(ratioTicks, ratioWidths, width, gap = 36)
        assertTrue(ratioCells[0].row != ratioCells[1].row, "Multi-word ratio labels should stack onto separate rows")
        ratioCells.forEachIndexed { i, cell ->
            val inset = ratioWidths[i] / 5
            assertTrue(cell.tick >= cell.x + inset && cell.tick <= cell.x + ratioWidths[i] - inset)
        }
    }

    @Test
    fun sharedTiltCalculatorFollowsDeadZoneAndLimits() {
        val calc = TuningTiltCalculator()
        fun sample(degrees: Double, turns: Int = 0): Float? {
            val half = degrees * kotlin.math.PI / 360.0
            return calc.read(
                valid = true,
                timestampNs = 10L,
                qw = kotlin.math.cos(half).toFloat(),
                qx = 0f,
                qy = 0f,
                qz = kotlin.math.sin(half).toFloat(),
                screenQuarterTurns = turns,
                nowNs = 10L,
            )
        }
        assertEquals(0f, sample(10.0))
        assertEquals(0f, sample(11.5))
        assertEquals(0.5f, sample(40.0)!!, 0.001f)
        assertEquals(-1f, sample(-70.0))
    }
}
