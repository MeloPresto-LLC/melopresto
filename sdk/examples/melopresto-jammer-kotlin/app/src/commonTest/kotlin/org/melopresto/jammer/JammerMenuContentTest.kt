// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class JammerMenuContentTest {
    @Test
    fun fingerWidthIsSeparateFromTheCalibrationAction() {
        assertEquals("Finger width: 18.0 mm", fingerWidthLabel(18.0))
        assertEquals("Finger width: 12.3 mm", fingerWidthLabel(12.34))
        assertEquals("Finger width: 12.4 mm", fingerWidthLabel(12.36))
    }

    @Test
    fun noPortsLeavesOnlyTheScanActionAndSynthesizerNote() {
        val none = JammerMenuOption("", "None")
        val score = JammerMenuOption("score", "Score")
        for (options in listOf(emptyList(), listOf(none), listOf(none, score))) {
            val menu = JammerMenuState(18.0, false, midiDestinations = options, scoreDestinationId = score.id)
            val discovery = MidiDiscovery(menu)
            assertTrue(discovery.options.isEmpty())
            assertNull(discovery.selected)
            assertEquals("No external MIDI devices found.", discovery.status)
            assertEquals("Scan complete. No external MIDI devices found.", MidiDiscovery(menu, manualScan = true).status)
        }
        assertEquals("External MIDI", MidiTabStrings.heading)
        assertEquals("Scan for MIDI devices", MidiTabStrings.scan)
        assertEquals("Built-in and installed synthesizers are in Play → Synthesizer.", MidiTabStrings.synthNote)
        assertTrue(MidiTabStrings.iosEmptyHint.contains("Bluetooth MIDI"))
    }

    @Test
    fun iosOpenSourceNoticesOmitAndroidOnlyLibraries() {
        val ios = JammerAboutNotices.Ios
        for (androidOnly in listOf("AndroidX", "Jetpack Compose", "Android Open Source Project", "Java Native Access", "AAP", "cmidi2")) {
            assertFalse(ios.contains(androidOnly), "iOS notice should not mention $androidOnly")
        }
        assertTrue(ios.contains("Compose Multiplatform"))
        assertTrue(ios.contains("Skiko"))
        assertTrue(ios.contains("Skia"))
        assertTrue(JammerAboutNotices.SoundAttribution.contains("MeloPresto Singer"))
        assertTrue(JammerAboutNotices.SoundAttribution.contains("MeloSinger"))
    }

    @Test
    fun aDiscoveredPortEnablesChoiceAndOnlyASelectedPortShowsRouting() {
        val keys = JammerMenuOption("keys", "Keys")
        val menu = JammerMenuState(18.0, false, midiDestinations = listOf(keys))
        val discovery = MidiDiscovery(menu)
        assertEquals(listOf(JammerMenuOption("", "None"), keys), discovery.options)
        assertEquals("1 MIDI destination found.", discovery.status)
        assertEquals(discovery.status, MidiDiscovery(menu, manualScan = true).status)
        assertNull(discovery.selected)
        assertEquals(keys.id, MidiDiscovery(menu.copy(selectedMidiDestination = keys.id)).selected)
        assertNull(MidiDiscovery(menu.copy(selectedMidiDestination = "removed")).selected)
    }

    @Test
    fun noneHidesOnlyTheRedundantStatus() {
        val idle = JammerMenuState(18.0, false).midiStatus
        assertNull(MidiTabStrings.visibleStatus(false, idle))
        assertEquals(idle, MidiTabStrings.visibleStatus(true, idle))
        assertEquals("Connected", MidiTabStrings.visibleStatus(true, "Connected"))
        assertEquals("Connection failed", MidiTabStrings.visibleStatus(false, "Connection failed"))
    }

    @Test
    fun externalMidiHidesStatusWhileScoreWifiOrUsbIsActive() {
        assertTrue(MidiTabStrings.shouldShowExternalMidiStatus(scoreAddress = null, scoreUsbSelected = false))
        assertFalse(MidiTabStrings.shouldShowExternalMidiStatus(scoreAddress = "", scoreUsbSelected = false))
        assertFalse(MidiTabStrings.shouldShowExternalMidiStatus(scoreAddress = null, scoreUsbSelected = true))
        assertFalse(MidiTabStrings.shouldShowExternalMidiStatus(scoreAddress = "127.0.0.1:5504", scoreUsbSelected = true))
    }
}
