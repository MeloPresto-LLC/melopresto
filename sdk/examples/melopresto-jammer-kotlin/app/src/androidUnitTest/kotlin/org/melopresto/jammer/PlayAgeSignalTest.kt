// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.jammer

import com.google.android.play.agesignals.AgeSignalsAccessRequest
import com.google.android.play.agesignals.AgeSignalsAccessResult
import com.google.android.play.agesignals.AgeSignalsException
import com.google.android.play.agesignals.AgeSignalsResult
import com.google.android.play.agesignals.model.AgeSignalsErrorCode
import com.google.android.play.agesignals.model.AgeSignalsStatus
import com.google.android.play.agesignals.testing.FakeAgeSignalsManager
import kotlin.test.Test
import kotlin.test.assertEquals
import org.melopresto.agegate.AgeSignal

class PlayAgeSignalTest {
    private val accessRequest = object : AgeSignalsAccessRequest() {
        override fun activity() = error("The fake manager needs no activity")
    }

    private fun signal(prepare: FakeAgeSignalsManager.() -> Unit): AgeSignal {
        val received = mutableListOf<AgeSignal>()
        readPlayAgeSignal(FakeAgeSignalsManager().apply(prepare), accessRequest, Runnable::run) { received += it }
        return received.single()
    }

    private fun FakeAgeSignalsManager.answer(status: Int) =
        setNextAgeSignalsAccessResult(AgeSignalsAccessResult.builder().setAgeSignalsStatus(status).build())

    private fun FakeAgeSignalsManager.share(lower: Int?, upper: Int?) {
        answer(AgeSignalsStatus.SHARED)
        setNextAgeSignalsResult(AgeSignalsResult.builder().setAgeLower(lower).setAgeUpper(upper).build())
    }

    @Test
    fun sharedRangesAreRead() {
        assertEquals(AgeSignal.Adult, signal { share(18, null) })
        assertEquals(AgeSignal.Under18, signal { share(16, 17) })
        assertEquals(AgeSignal.Under18, signal { share(0, 12) })
        assertEquals(AgeSignal.Unavailable, signal { share(null, null) })
    }

    @Test
    fun aRefusalIsDeclined() = assertEquals(AgeSignal.Declined, signal { answer(AgeSignalsStatus.NOT_SHARED) })

    @Test
    fun anUnverifiedAccountGivesNoSignal() =
        assertEquals(AgeSignal.Unavailable, signal { answer(AgeSignalsStatus.VERIFICATION_REQUIRED) })

    @Test
    fun aFailedReadGivesNoSignal() = assertEquals(
        AgeSignal.Unavailable,
        signal {
            answer(AgeSignalsStatus.SHARED)
            setNextAgeSignalsException(AgeSignalsException(AgeSignalsErrorCode.APP_NOT_OWNED))
        },
    )
}
