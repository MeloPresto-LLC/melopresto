// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** The only two facts the gate keeps, on this device alone. */
enum class AgeGateRecord(val key: String) {
    Passed("passed"),
    LockedOut("locked-out");

    companion object {
        fun fromKey(key: String?): AgeGateRecord? = entries.firstOrNull { it.key == key }
    }
}

/** Local storage for the gate's outcome. */
interface AgeGateStore {
    fun read(): AgeGateRecord?
    fun write(record: AgeGateRecord)
}

enum class AgeGateStep {
    AwaitingSignal,
    BirthDate,
    StateOfResidence,
    Terms,
    Blocked,
    StateUnavailable,
    Passed,
}

/**
 * The first-run age gate. An app shows its own screens and starts its services
 * only at [AgeGateStep.Passed].
 *
 * Age signals, the month and year of birth, and the chosen state of residence
 * are used once and dropped; only an [AgeGateRecord] reaches the store. An
 * under-18 lockout stays until the app's local data is removed, so reopening
 * the app gives no second try. Choosing an unavailable state stops signup in
 * the current session without creating an account or writing to the store.
 */
class AgeGate(
    private val store: AgeGateStore,
    readsAgeSignal: Boolean,
    val requiresUsState: Boolean = isUnitedStatesRegion(),
    val today: () -> CalendarDay = ::currentDay,
) {
    var step: AgeGateStep by mutableStateOf(
        when (store.read()) {
            AgeGateRecord.Passed -> AgeGateStep.Passed
            AgeGateRecord.LockedOut -> AgeGateStep.Blocked
            null -> if (readsAgeSignal) AgeGateStep.AwaitingSignal else AgeGateStep.BirthDate
        },
    )
        private set

    /** An answer that arrives after [stopWaiting] still decides, until the gate has an outcome. */
    fun receiveSignal(signal: AgeSignal) {
        if (step == AgeGateStep.Blocked || step == AgeGateStep.StateUnavailable || step == AgeGateStep.Passed) return
        when (signal) {
            AgeSignal.Adult -> {
                if (requiresUsState) {
                    if (step == AgeGateStep.AwaitingSignal || step == AgeGateStep.BirthDate) {
                        step = AgeGateStep.StateOfResidence
                    }
                } else {
                    pass()
                }
            }
            AgeSignal.Under18 -> lockOut()
            AgeSignal.Declined, AgeSignal.Unavailable -> stopWaiting()
        }
    }

    /** Asks for the birth month, because the system said nothing or has not answered yet. */
    fun stopWaiting() {
        if (step == AgeGateStep.AwaitingSignal) step = AgeGateStep.BirthDate
    }

    /**
     * Evaluates the entered birth month and year, plus the state of residence
     * when [requiresUsState] is true.
     */
    fun submitBirthDate(year: Int, month: Int, state: UsState? = null) {
        if (step != AgeGateStep.BirthDate) return
        if (requiresUsState && state == null) return
        if (!isAdult(year, month, today())) {
            lockOut()
        } else if (requiresUsState && state != null && !state.isAvailable) {
            step = AgeGateStep.StateUnavailable
        } else {
            step = AgeGateStep.Terms
        }
    }

    /** Evaluates the state of residence when a United States user already passed an OS or store age signal. */
    fun submitState(state: UsState) {
        if (step != AgeGateStep.StateOfResidence) return
        step = if (state.isAvailable) AgeGateStep.Terms else AgeGateStep.StateUnavailable
    }

    fun acceptTerms() {
        if (step == AgeGateStep.Terms) pass()
    }

    private fun pass() {
        store.write(AgeGateRecord.Passed)
        step = AgeGateStep.Passed
    }

    private fun lockOut() {
        store.write(AgeGateRecord.LockedOut)
        step = AgeGateStep.Blocked
    }
}
