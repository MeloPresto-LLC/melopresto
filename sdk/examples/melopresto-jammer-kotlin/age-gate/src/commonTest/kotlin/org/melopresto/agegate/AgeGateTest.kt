// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class AgeGateTest {
    private class MemoryStore(var record: AgeGateRecord? = null) : AgeGateStore {
        override fun read() = record
        override fun write(record: AgeGateRecord) { this.record = record }
    }

    private val store = MemoryStore()
    private fun gate(readsAgeSignal: Boolean = true, requiresUsState: Boolean = false) =
        AgeGate(store, readsAgeSignal, requiresUsState = requiresUsState) { CalendarDay(2026, 12, 23) }

    @Test
    fun nonUsAdultSignalPasses() {
        val gate = gate(requiresUsState = false)
        assertEquals(AgeGateStep.AwaitingSignal, gate.step)
        gate.receiveSignal(AgeSignal.Adult)
        assertEquals(AgeGateStep.Passed, gate.step)
        assertEquals(AgeGateStep.Passed, gate(requiresUsState = false).step)
    }

    @Test
    fun usAdultSignalStillAsksForStateOfResidence() {
        val gate = gate(requiresUsState = true)
        assertEquals(AgeGateStep.AwaitingSignal, gate.step)
        gate.receiveSignal(AgeSignal.Adult)
        assertEquals(AgeGateStep.StateOfResidence, gate.step)
        assertNull(store.record)
    }

    @Test
    fun usAdultSignalConnecticutBlocksAndStoresNothing() {
        val gate = gate(requiresUsState = true)
        gate.receiveSignal(AgeSignal.Adult)
        assertEquals(AgeGateStep.StateOfResidence, gate.step)
        gate.submitState(UsState.Connecticut)
        assertEquals(AgeGateStep.StateUnavailable, gate.step)
        assertNull(store.record)
        // Terminal within the current session: later signals or actions cannot bypass it.
        gate.receiveSignal(AgeSignal.Adult)
        gate.submitState(UsState.California)
        gate.acceptTerms()
        assertEquals(AgeGateStep.StateUnavailable, gate.step)
        assertNull(store.record)
    }

    @Test
    fun usAdultSignalOtherStatesPassAfterTerms() {
        for (state in UsState.entries.filter { it != UsState.Connecticut }) {
            store.record = null
            val gate = gate(requiresUsState = true)
            gate.receiveSignal(AgeSignal.Adult)
            assertEquals(AgeGateStep.StateOfResidence, gate.step)
            gate.submitState(state)
            assertEquals(AgeGateStep.Terms, gate.step, state.displayName)
            assertNull(store.record, state.displayName)
            gate.acceptTerms()
            assertEquals(AgeGateStep.Passed, gate.step, state.displayName)
            assertEquals(AgeGateRecord.Passed, store.record, state.displayName)
        }
    }

    @Test
    fun under18SignalBlocksForGood() {
        for (isUs in listOf(false, true)) {
            store.record = null
            val gate = gate(requiresUsState = isUs)
            gate.receiveSignal(AgeSignal.Under18)
            assertEquals(AgeGateStep.Blocked, gate.step)
            gate.receiveSignal(AgeSignal.Unavailable)
            gate.submitBirthDate(1980, 1, UsState.California)
            gate.acceptTerms()
            assertEquals(AgeGateStep.Blocked, gate.step)
            assertEquals(AgeGateStep.Blocked, gate(requiresUsState = isUs).step)
        }
    }

    @Test
    fun missingOrDeclinedSignalAsksForTheBirthDate() {
        for (isUs in listOf(false, true)) {
            for (signal in listOf(AgeSignal.Unavailable, AgeSignal.Declined)) {
                store.record = null
                val gate = gate(requiresUsState = isUs)
                gate.receiveSignal(signal)
                assertEquals(AgeGateStep.BirthDate, gate.step)
                assertNull(store.record)
            }
        }
    }

    @Test
    fun aLateSignalStillDecides() {
        val blocked = gate(requiresUsState = false)
        blocked.stopWaiting()
        assertEquals(AgeGateStep.BirthDate, blocked.step)
        blocked.submitBirthDate(1990, 5)
        blocked.receiveSignal(AgeSignal.Unavailable)
        assertEquals(AgeGateStep.Terms, blocked.step)
        blocked.receiveSignal(AgeSignal.Under18)
        assertEquals(AgeGateStep.Blocked, blocked.step)

        store.record = null
        val passedNonUs = gate(requiresUsState = false)
        passedNonUs.stopWaiting()
        passedNonUs.receiveSignal(AgeSignal.Adult)
        assertEquals(AgeGateStep.Passed, passedNonUs.step)

        store.record = null
        val usLateAdult = gate(requiresUsState = true)
        usLateAdult.stopWaiting()
        assertEquals(AgeGateStep.BirthDate, usLateAdult.step)
        usLateAdult.receiveSignal(AgeSignal.Adult)
        assertEquals(AgeGateStep.StateOfResidence, usLateAdult.step)
        usLateAdult.receiveSignal(AgeSignal.Under18)
        assertEquals(AgeGateStep.Blocked, usLateAdult.step)
    }

    @Test
    fun noSignalSourceStartsAtTheBirthDate() =
        assertEquals(AgeGateStep.BirthDate, gate(readsAgeSignal = false, requiresUsState = true).step)

    @Test
    fun nonUsAdultBirthDateSkipsStateAndPassesAfterTerms() {
        val gate = gate(readsAgeSignal = false, requiresUsState = false)
        gate.acceptTerms()
        assertEquals(AgeGateStep.BirthDate, gate.step)
        gate.submitBirthDate(2008, 11)
        assertEquals(AgeGateStep.Terms, gate.step)
        assertNull(store.record)
        gate.acceptTerms()
        assertEquals(AgeGateStep.Passed, gate.step)
        assertEquals(AgeGateRecord.Passed, store.record)
    }

    @Test
    fun usBirthDateRequiresStateAndBlocksConnecticutWithoutStoring() {
        val gate = gate(readsAgeSignal = false, requiresUsState = true)
        gate.submitBirthDate(1990, 5, state = null)
        assertEquals(AgeGateStep.BirthDate, gate.step)
        gate.submitBirthDate(1990, 5, state = UsState.Connecticut)
        assertEquals(AgeGateStep.StateUnavailable, gate.step)
        assertNull(store.record)
    }

    @Test
    fun usBirthDateWithOtherStatePassesAfterTerms() {
        val gate = gate(readsAgeSignal = false, requiresUsState = true)
        gate.submitBirthDate(2008, 11, state = UsState.NewYork)
        assertEquals(AgeGateStep.Terms, gate.step)
        assertNull(store.record)
        gate.acceptTerms()
        assertEquals(AgeGateStep.Passed, gate.step)
        assertEquals(AgeGateRecord.Passed, store.record)
    }

    @Test
    fun under18BirthDateLocksOutTheNextStartToo() {
        val gate = gate(readsAgeSignal = false, requiresUsState = true)
        gate.submitBirthDate(2008, 12, state = UsState.California)
        assertEquals(AgeGateStep.Blocked, gate.step)
        val reopened = gate(requiresUsState = true)
        assertEquals(AgeGateStep.Blocked, reopened.step)
        reopened.receiveSignal(AgeSignal.Adult)
        assertEquals(AgeGateStep.Blocked, reopened.step)
    }

    @Test
    fun under18InConnecticutStillLocksOutAsUnder18() {
        val gate = gate(readsAgeSignal = false, requiresUsState = true)
        gate.submitBirthDate(2012, 5, state = UsState.Connecticut)
        assertEquals(AgeGateStep.Blocked, gate.step)
        assertEquals(AgeGateRecord.LockedOut, store.record)
    }

    @Test
    fun usStateListIsCompleteAlphabeticalAndBlocksOnlyConnecticut() {
        assertEquals(51, UsState.entries.size)
        assertEquals(UsState.entries.map(UsState::displayName).sorted(), UsState.entries.map(UsState::displayName))
        assertFalse(UsState.Connecticut.isAvailable)
        assertTrue(UsState.entries.filter { it != UsState.Connecticut }.all { it.isAvailable })
    }

    @Test
    fun unitedStatesRegionDetectionIsStrict() {
        assertTrue(isUnitedStatesRegion("US"))
        for (region in listOf("CA", "GB", "DE", "PR", "UM", "us", "", null)) {
            assertFalse(isUnitedStatesRegion(region), "$region")
        }
    }

    @Test
    fun recordsKeepTheirKeys() {
        for (record in AgeGateRecord.entries) assertEquals(record, AgeGateRecord.fromKey(record.key))
        assertNull(AgeGateRecord.fromKey(null))
        assertNull(AgeGateRecord.fromKey("other"))
    }
}
