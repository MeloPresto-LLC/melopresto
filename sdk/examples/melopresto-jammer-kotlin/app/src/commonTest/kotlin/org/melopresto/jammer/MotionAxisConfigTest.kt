// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class MotionAxisConfigTest {
    @Test
    fun theDefaultConfigIsBlueAxisWithTheOwnerConfirmedPitchBendRange() {
        val config = MotionAxisConfig()
        assertEquals(MotionAxisMode.BlueAxis, config.mode)
        assertEquals(200f, config.pitchBendRangeCents) // owner-confirmed default, `±M2`
        assertEquals(null, config.tuningBendBoundsCents)
    }

    @Test
    fun blueAxisJsonNamesNoOptionalFields() {
        val json = MotionAxisConfig(mode = MotionAxisMode.BlueAxis).toJson()
        assertEquals("""{"mode":"blue_axis","pitch_bend_range_cents":200.0}""", json)
    }

    @Test
    fun pitchBendJsonCarriesItsRange() {
        val json = MotionAxisConfig(mode = MotionAxisMode.PitchBend, pitchBendRangeCents = 300f).toJson()
        assertEquals("""{"mode":"pitch_bend","pitch_bend_range_cents":300.0}""", json)
    }

    @Test
    fun tuningBendJsonOmitsBoundsForTheFullContinuumAndCarriesThemWhenBounded() {
        val full = MotionAxisConfig(mode = MotionAxisMode.TuningBend).toJson()
        assertEquals("""{"mode":"tuning_bend","pitch_bend_range_cents":200.0,"center_fifth_cents":700.0}""", full)
        assertTrue("tuning_bend_bounds_cents" !in full)

        val bounded = MotionAxisConfig(mode = MotionAxisMode.TuningBend, centerFifthCents = 704f, tuningBendBoundsCents = 720f to 694.74f).toJson()
        assertEquals("""{"mode":"tuning_bend","pitch_bend_range_cents":200.0,"center_fifth_cents":704.0,"tuning_bend_bounds_cents":[720.0,694.74]}""", bounded)
    }

    @Test
    fun theBuiltInPresetsNameEveryIntervalByItsMeloPrestoName() {
        // `Nomenclature.md`'s 12-edo-isms table: MeloPresto notation names
        // this interval M2; the default Pitch Bend preset must use that
        // name, and every preset must be drawn from the allowed set below.
        val m2 = DefaultPitchBendRangePresets.single { it.cents == DefaultPitchBendRangeCents }
        assertEquals("M2", m2.name)
        val allowedNames = setOf("m2", "M2", "m3", "P4", "P5", "P8")
        for (preset in DefaultPitchBendRangePresets) {
            assertTrue(preset.name in allowedNames, "unexpected interval name ${preset.name}")
        }
    }

}
