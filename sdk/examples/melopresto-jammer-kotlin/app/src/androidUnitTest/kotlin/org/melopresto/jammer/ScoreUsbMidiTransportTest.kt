// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/**
 * On a physical Samsung Galaxy Z Fold, `MidiManager` reports the Score
 * USB-MIDI peripheral port with `PROPERTY_NAME = "Android USB Peripheral
 * Port"` and `PROPERTY_PRODUCT = "USB Peripheral Port"` — not stock AOSP's
 * bare `"USB Peripheral Port"` name. A strict `PROPERTY_NAME` equality
 * check left Jammer stuck in `usbmidi.cable-not-detected`, sending zero
 * SysEx bytes.
 */
class ScoreUsbMidiTransportTest {
    @Test
    fun matchesStockAndroidsExactPeripheralPortName() {
        assertTrue(matchesUsbPeripheralPort(name = "USB Peripheral Port", product = null))
    }

    @Test
    fun matchesSamsungOneUisAndroidPrefixedPeripheralPortName() {
        assertTrue(matchesUsbPeripheralPort(name = "Android USB Peripheral Port", product = "USB Peripheral Port"))
    }

    @Test
    fun matchesByProductAloneCaseInsensitively() {
        assertTrue(matchesUsbPeripheralPort(name = "Some OEM MIDI Port", product = "usb peripheral port"))
    }

    @Test
    fun matchesByNameAloneWhenProductIsAbsent() {
        assertTrue(matchesUsbPeripheralPort(name = "android usb peripheral port", product = null))
    }

    @Test
    fun doesNotMatchUnrelatedMidiDevices() {
        assertFalse(matchesUsbPeripheralPort(name = "USB Audio", product = "USB Audio"))
        assertFalse(matchesUsbPeripheralPort(name = null, product = null))
        assertFalse(matchesUsbPeripheralPort(name = "Bluetooth MIDI", product = "Some Synth"))
    }
}
