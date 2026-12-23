// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import com.sun.jna.Pointer
import kotlin.concurrent.thread
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.melopresto.agegate.AgeSignal
import org.melopresto.shujaa.platform.macos.AgeRangeHelper
import org.melopresto.shujaa.platform.macos.MacAgeSignal

class MacAgeSignalTest {
    private fun read(signal:MacAgeSignal):AgeSignal = runBlocking {withTimeout(20_000) {signal.read(0L)}}

    /** Answers from another thread, as macOS does. */
    private fun answering(outcome:Int,lower:Int=-1,upper:Int=-1)=MacAgeSignal {object:AgeRangeHelper {
        override fun melo_request_age_range(window:Pointer?,answer:AgeRangeHelper.Answer) {thread {answer.invoke(outcome,lower,upper)}}
    }}

    @Test fun sharedRangesAreRead() {
        assertEquals(AgeSignal.Adult,read(answering(0,lower=18)))
        assertEquals(AgeSignal.Under18,read(answering(0,upper=17)))
        assertEquals(AgeSignal.Under18,read(answering(0,lower=13,upper=17)))
    }

    @Test fun refusalsAndErrorsAreToldApart() {
        assertEquals(AgeSignal.Declined,read(answering(1)))
        assertEquals(AgeSignal.Unavailable,read(answering(2)))
        assertEquals(AgeSignal.Unavailable,read(answering(99)))
    }

    @Test fun aHelperThatDoesNotLoadOrRunGivesNoSignal() {
        assertEquals(AgeSignal.Unavailable,read(MacAgeSignal {throw UnsatisfiedLinkError("missing")}))
        assertEquals(AgeSignal.Unavailable,read(MacAgeSignal {error("missing")}))
        assertEquals(AgeSignal.Unavailable,read(MacAgeSignal {object:AgeRangeHelper {
            override fun melo_request_age_range(window:Pointer?,answer:AgeRangeHelper.Answer):Unit=throw UnsatisfiedLinkError("no such function")
        }}))
    }

    /** The real library loads and answers through its C interface; there is no window to ask over. */
    @Test fun theBundledHelperAnswersWithoutAWindow() = assertEquals(AgeSignal.Unavailable,read(MacAgeSignal()))
}
