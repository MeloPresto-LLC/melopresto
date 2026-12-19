// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class JammerMenuContentTest {
    @Test
    fun fingerWidthIsSeparateFromTheCalibrationAction() {
        assertEquals("Finger width: 18.0 mm", fingerWidthLabel(18.0))
        assertEquals("Finger width: 12.3 mm", fingerWidthLabel(12.34))
        assertEquals("Finger width: 12.4 mm", fingerWidthLabel(12.36))
    }

    @Test
    fun midiExplanationDirectsPlayersToBothOutputChoices() {
        assertEquals(
            "Choose a device or app to receive Jammer’s live MIDI and UMP output. " +
                "For installed synthesizers, go to Play → Synthesizer.",
            MidiTabStrings.destinationExplanation,
        )
    }

    @Test
    fun noneHidesOnlyTheRedundantStatus() {
        val idle = JammerMenuState(18.0, false).midiStatus
        assertNull(MidiTabStrings.visibleStatus(false, idle))
        assertEquals(idle, MidiTabStrings.visibleStatus(true, idle))
        assertEquals("Connected", MidiTabStrings.visibleStatus(true, "Connected"))
        assertEquals("Connection failed", MidiTabStrings.visibleStatus(false, "Connection failed"))
    }
}
