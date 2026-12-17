// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection

import kotlin.test.*

class PerformanceClockTest {
    @Test fun mapsOriginalCaptureWithOffsetAndExcludesRemoteProcessingTime() {
        val clock=PeerClock()
        repeat(5) { i ->
            val sent=1_000_000_000L+i*100_000_000L
            clock.observe(sent,sent+51_000_000,sent+54_000_000,sent+5_000_000)
        }
        val estimate=clock.estimate(1_500_000_000)!!
        assertEquals(50_000_000,estimate.peerMinusHostNs)
        assertTrue(estimate.uncertaintyNs in 1_000_000..1_020_000)
        assertEquals(1_450_000_000,clock.toHost(1_500_000_000,1_500_000_000))
    }
    @Test fun doesNotPretendAsymmetricOrStaleClockIsAccurate() {
        val clock=PeerClock()
        repeat(5) { i -> val t=1_000_000_000L+i*100_000_000;clock.observe(t,t+1_000_000,t+1_000_000,t+30_000_000) }
        assertFailsWith<IllegalStateException> {clock.toHost(2_000_000_000,2_000_000_000)}
        assertNull(clock.estimate(20_000_000_000))
        clock.reset()
        assertNull(clock.estimate(2_000_000_000))
    }
    @Test fun rejectsImpossibleExchangesAndRequiresWarmup() {
        val clock=PeerClock()
        assertFailsWith<IllegalArgumentException> {clock.observe(10,40,30,20)}
        assertFailsWith<IllegalArgumentException> {clock.observe(10,20,40,15)}
        clock.observe(1_000,2_000,2_000,3_000)
        assertNull(clock.estimate(3_000))
    }
    @Test fun sampleClockPauseResumeAndSeekInvalidateStaleInputs() {
        val transport=PerformanceTimeline(sampleRate=48_000)
        val first=transport.start(480_000,2_000_000,750)
        assertEquals(3_000_000,transport.songTime(544_000))
        transport.pause(544_000)
        assertEquals(3_000_000,transport.songTime(999_999))
        val resumed=transport.start(1_000_000,3_000_000,750)
        assertTrue(resumed>first)
        assertFailsWith<IllegalStateException> {transport.performanceTime(1_000_001,first)}
        assertEquals(1_000_000,transport.performanceTime(1_048_000,resumed))
        assertEquals(3_750_000,transport.songTime(1_048_000))
    }
}
