// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.jammer

import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.runtime.ExperimentalComposeApi
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.AccessibilitySyncOptions
import androidx.compose.ui.window.ComposeUIViewController
import org.melopresto.agegate.AgeGate
import org.melopresto.agegate.AgeGateRecord
import org.melopresto.agegate.AgeGateScreen
import org.melopresto.agegate.AgeGateStep
import org.melopresto.agegate.AgeGateStore
import org.melopresto.agegate.AgeSignal
import org.melopresto.agegate.ageSignalFromAppleRange
import platform.Foundation.NSUserDefaults
import platform.UIKit.UIViewController

/** The first-run age gate as Swift sees it: Swift asks Apple's API and reports the answer here. */
class IosAgeGate {
    internal val gate = AgeGate(UserDefaultsAgeGateStore, readsAgeSignal = true)

    val isPassed: Boolean get() = gate.step == AgeGateStep.Passed
    val awaitsSignal: Boolean get() = gate.step == AgeGateStep.AwaitingSignal

    fun ageRangeShared(lower: Int?, upper: Int?) = gate.receiveSignal(ageSignalFromAppleRange(lower, upper))
    fun ageRangeDeclined() = gate.receiveSignal(AgeSignal.Declined)
    fun ageRangeUnavailable() = gate.receiveSignal(AgeSignal.Unavailable)
}

private object UserDefaultsAgeGateStore : AgeGateStore {
    private const val Key = "jammer.ios.ageGate"

    override fun read(): AgeGateRecord? =
        AgeGateRecord.fromKey(NSUserDefaults.standardUserDefaults.stringForKey(Key))

    override fun write(record: AgeGateRecord) =
        NSUserDefaults.standardUserDefaults.setObject(record.key, forKey = Key)
}

@OptIn(ExperimentalComposeApi::class)
fun JammerIosAgeGateViewController(ageGate: IosAgeGate, onPassed: () -> Unit): UIViewController =
    ComposeUIViewController(
        configure = { accessibilitySyncOptions = AccessibilitySyncOptions.Always(debugLogger = null) },
    ) {
        LaunchedEffect(ageGate.gate.step) { if (ageGate.isPassed) onPassed() }
        JammerTheme {
            AgeGateScreen(
                ageGate.gate,
                appName = "Jammer",
                modifier = Modifier.windowInsetsPadding(WindowInsets.safeDrawing),
            )
        }
    }
