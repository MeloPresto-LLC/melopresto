// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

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

    @Test
    fun theMenuKeepsTheLastAssignmentAcceptedByTheEngine() {
        val port = object : JammerMotionAxisPort {
            override fun setMotionAxisConfig(config: MotionAxisConfig) = config.mode == MotionAxisMode.TuningBend
            override fun tuningBendContinuumCents() = continuum
            override fun edoGeneratorCents(stepsPerOctave: Int) = error("Unexpected preset request")
            override fun pitchBendRangePresets() = DefaultPitchBendRangePresets
        }
        val state = MotionAxisState(port)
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
            "Tuning Axis. Center fifth: 707.4 cents. Left: 5-edo 720.0 cents. Right: 19-edo 694.7 cents. " +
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
