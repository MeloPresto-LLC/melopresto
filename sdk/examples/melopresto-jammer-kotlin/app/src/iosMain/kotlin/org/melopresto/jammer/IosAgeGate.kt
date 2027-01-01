// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.jammer

import org.melopresto.agegate.AgeGate
import org.melopresto.agegate.AgeGateRecord
import org.melopresto.agegate.AgeGateStep
import org.melopresto.agegate.AgeGateStore
import org.melopresto.agegate.AgeSignal
import org.melopresto.agegate.UsState
import org.melopresto.agegate.ageSignalFromAppleRange
import platform.Foundation.NSUserDefaults

/**
 * The first-run age gate as Swift sees it: Swift asks Apple's API, reports the answer here
 * and draws the gate's pages with native controls. The rules stay in [AgeGate].
 *
 * The pages are native because closing a Compose drop-down could abort the app on iOS.
 */
class IosAgeGate {
    private val gate = AgeGate(UserDefaultsAgeGateStore, readsAgeSignal = true)

    /** Called with [stepName] after anything that can move the gate on. */
    var onStepChange: ((String) -> Unit)? = null

    val stepName: String get() = gate.step.name
    val isPassed: Boolean get() = gate.step == AgeGateStep.Passed
    val awaitsSignal: Boolean get() = gate.step == AgeGateStep.AwaitingSignal
    val requiresUsState: Boolean get() = gate.requiresUsState
    val currentYear: Int get() = gate.today().year
    val stateNames: List<String> get() = UsState.entries.map { it.displayName }

    fun ageRangeShared(lower: Int?, upper: Int?) = act { receiveSignal(ageSignalFromAppleRange(lower, upper)) }
    fun ageRangeDeclined() = act { receiveSignal(AgeSignal.Declined) }
    fun ageRangeUnavailable() = act { receiveSignal(AgeSignal.Unavailable) }
    fun stopWaiting() = act { stopWaiting() }
    fun submitBirthDate(year: Int, month: Int, stateName: String?) = act { submitBirthDate(year, month, state(stateName)) }
    fun submitState(stateName: String) = act { submitState(checkNotNull(state(stateName))) }
    fun acceptTerms() = act { acceptTerms() }

    private fun state(name: String?): UsState? = UsState.entries.firstOrNull { it.displayName == name }

    private fun act(change: AgeGate.() -> Unit) {
        gate.change()
        onStepChange?.invoke(stepName)
    }
}

private object UserDefaultsAgeGateStore : AgeGateStore {
    private const val Key = "jammer.ios.ageGate"

    override fun read(): AgeGateRecord? =
        AgeGateRecord.fromKey(NSUserDefaults.standardUserDefaults.stringForKey(Key))

    override fun write(record: AgeGateRecord) =
        NSUserDefaults.standardUserDefaults.setObject(record.key, forKey = Key)
}
