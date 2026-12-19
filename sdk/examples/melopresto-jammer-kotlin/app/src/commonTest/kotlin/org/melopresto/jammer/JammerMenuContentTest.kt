// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/**
 * The pure mappings behind the Play tab's button-field layout controls
 * (issue #19: moved here from Motion) and the MIDI tab's destination
 * context copy. Each control draws these, deciding nothing itself, so the
 * mapping is tested directly, with no Compose rendering needed.
 */
class JammerMenuContentTest {
    @Test
    fun theHandFitLabelRoundsTheFingerWidthToOneDecimalPlace() {
        assertEquals("Fit to your hand (finger 12.0 mm)", fitHandLabel(12.0))
        assertEquals("Fit to your hand (finger 12.3 mm)", fitHandLabel(12.34))
    }

    @Test
    fun theMidiDestinationExplanationNamesTheSynthesizerPickerOnPlay() {
        val explanation = MidiTabStrings.destinationExplanation
        assertTrue("Synthesizer" in explanation)
        assertTrue("Play tab" in explanation)
        assertTrue("AAP" in explanation)
        assertTrue("AUv3" in explanation)
    }
}
