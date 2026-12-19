// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/**
 * The pure mappings behind [MotionAxisModePicker] and the Pitch Bend range
 * drop-down (issue #17): each control draws these, deciding nothing itself,
 * so the mapping is tested directly, with no Compose rendering needed.
 */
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

    @Test
    fun theTuningAxisEndpointsNameTheBoundedEdoPresetsWhenTuningBendIsBounded() {
        val (left, right) = tuningAxisEndpointLabels(720f to 694.74f, 685.71f to 720f)
        assertEquals("5-edo", left)
        assertEquals("19-edo", right)
    }

    @Test
    fun theTuningAxisEndpointsAreTheContinuumsOwnCentsWhenTuningBendIsUnbounded() {
        val (low, high) = tuningAxisEndpointLabels(null, 685.71f to 720f)
        assertEquals("685.7¢", low)
        assertEquals("720.0¢", high)
    }

    @Test
    fun theTuningAxisEndpointsSortTheContinuumRegardlessOfInputOrder() {
        val (low, high) = tuningAxisEndpointLabels(null, 720f to 685.71f)
        assertEquals("685.7¢", low)
        assertEquals("720.0¢", high)
    }
}
