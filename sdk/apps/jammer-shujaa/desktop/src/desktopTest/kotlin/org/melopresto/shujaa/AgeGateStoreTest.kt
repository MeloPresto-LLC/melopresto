// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import java.nio.file.Files
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import org.melopresto.agegate.AgeGate
import org.melopresto.agegate.AgeGateRecord
import org.melopresto.agegate.AgeGateStep
import org.melopresto.agegate.CalendarDay
import org.melopresto.agegate.UsState

class AgeGateStoreTest {
    @Test fun outcomeSurvivesReopeningWithoutTheBirthDate() {
        val folder=Files.createTempDirectory("shujaa-age-gate-").resolve("data")
        val file=folder.resolve("age-gate")
        assertNull(FileAgeGateStore(file).read())
        val gate=AgeGate(FileAgeGateStore(file),readsAgeSignal=false,requiresUsState=true) {CalendarDay(2026,12,23)}
        gate.submitBirthDate(2012,5,UsState.California)
        assertEquals(AgeGateRecord.LockedOut,FileAgeGateStore(file).read())
        assertEquals("locked-out",Files.readString(file))
        assertEquals(listOf(file),Files.list(folder).use{it.toList()})
        assertEquals(AgeGateStep.Blocked,AgeGate(FileAgeGateStore(file),readsAgeSignal=false,requiresUsState=true).step)
    }

    @Test fun connecticutWritesNothingToDisk() {
        val folder=Files.createTempDirectory("shujaa-age-gate-ct-").resolve("data")
        val file=folder.resolve("age-gate")
        val gate=AgeGate(FileAgeGateStore(file),readsAgeSignal=false,requiresUsState=true) {CalendarDay(2026,12,23)}
        gate.submitBirthDate(1990,5,UsState.Connecticut)
        assertEquals(AgeGateStep.StateUnavailable,gate.step)
        assertNull(FileAgeGateStore(file).read())
        assertFalse(Files.exists(file))
    }
}
