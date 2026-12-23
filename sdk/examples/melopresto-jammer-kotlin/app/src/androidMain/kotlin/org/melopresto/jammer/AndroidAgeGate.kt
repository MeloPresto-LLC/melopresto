// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.jammer

import android.app.Activity
import android.content.Context
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import com.google.android.play.agesignals.AgeSignalsAccessRequest
import com.google.android.play.agesignals.AgeSignalsManager
import com.google.android.play.agesignals.AgeSignalsManagerFactory
import com.google.android.play.agesignals.AgeSignalsRequest
import com.google.android.play.agesignals.model.AgeSignalsStatus
import java.util.concurrent.Executor
import org.melopresto.agegate.AgeGate
import org.melopresto.agegate.AgeGateRecord
import org.melopresto.agegate.AgeGateScreen
import org.melopresto.agegate.AgeGateStep
import org.melopresto.agegate.AgeGateStore
import org.melopresto.agegate.AgeSignal
import org.melopresto.agegate.ageSignalFromPlayRange

/** Composes [content] only once the first-run age gate has been passed. */
@Composable
internal fun AndroidAgeGate(activity: Activity, content: @Composable () -> Unit) {
    val gate = remember(activity) { AgeGate(PreferencesAgeGateStore(activity), readsAgeSignal = true) }
    if (gate.step == AgeGateStep.Passed || debugAgeGatePassed(activity.intent)) {
        content()
        return
    }
    LaunchedEffect(gate) {
        if (gate.step == AgeGateStep.AwaitingSignal) requestPlayAgeSignal(activity, gate::receiveSignal)
    }
    AgeGateScreen(
        gate,
        appName = GameFeature.title.ifEmpty { "Jammer" },
        modifier = Modifier.windowInsetsPadding(WindowInsets.safeDrawing),
    )
}

private class PreferencesAgeGateStore(context: Context) : AgeGateStore {
    private val preferences = context.getSharedPreferences("age-gate", Context.MODE_PRIVATE)

    override fun read(): AgeGateRecord? = AgeGateRecord.fromKey(preferences.getString("outcome", null))

    // Written before the next screen appears, so closing the app cannot lose a lockout.
    override fun write(record: AgeGateRecord) {
        preferences.edit().putString("outcome", record.key).commit()
    }
}

/** Asks Google Play for an age range; Play can show its own sharing prompt over [activity]. */
private fun requestPlayAgeSignal(activity: Activity, onSignal: (AgeSignal) -> Unit) {
    runCatching {
        readPlayAgeSignal(
            AgeSignalsManagerFactory.create(activity.applicationContext),
            AgeSignalsAccessRequest.builder().setActivity(activity).build(),
            activity.mainExecutor,
            onSignal,
        )
    }.onFailure { onSignal(AgeSignal.Unavailable) }
}

/**
 * Reduces Google Play's answer to one [AgeSignal]. Every failure, such as a
 * device without Google Play or an app installed from elsewhere, counts as no
 * signal. The range and the error are neither kept nor logged.
 */
internal fun readPlayAgeSignal(
    manager: AgeSignalsManager,
    accessRequest: AgeSignalsAccessRequest,
    executor: Executor,
    onSignal: (AgeSignal) -> Unit,
) {
    manager.requestAgeSignalsAccess(accessRequest).addOnCompleteListener(executor) { access ->
        when (if (access.isSuccessful) access.result.ageSignalsStatus() else null) {
            AgeSignalsStatus.SHARED ->
                manager.checkAgeSignals(AgeSignalsRequest.builder().build()).addOnCompleteListener(executor) { signals ->
                    onSignal(
                        if (signals.isSuccessful) ageSignalFromPlayRange(signals.result.ageLower(), signals.result.ageUpper())
                        else AgeSignal.Unavailable,
                    )
                }
            AgeSignalsStatus.NOT_SHARED -> onSignal(AgeSignal.Declined)
            else -> onSignal(AgeSignal.Unavailable)
        }
    }
}
