// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import kotlin.test.*
class AudioClockMapTest {
    @Test fun sourceWaitMapsCapturesAcrossBothBoundariesWhileDeviceTimeRemainsContinuous() {
        val clock=AudioClockMap(48000,48000,1500)
        clock.observeSource(AudioClockMap.SourceTransition(0,0,true))
        clock.observeSource(AudioClockMap.SourceTransition(72000,72000,false))
        clock.observeSource(AudioClockMap.SourceTransition(120000,72000,true))
        clock.observe(1_000_000_000,71520);clock.observe(1_040_000_000,73440)
        assertEquals(493500,clock.map(1_005_000_000))
        assertEquals(498500,clock.map(1_015_000_000))
        assertTrue(clock.isWaiting(100000));assertEquals(500000,clock.presentationUs(100000))
        clock.observe(2_000_000_000,119520);clock.observe(2_040_000_000,121440)
        assertEquals(498500,clock.map(2_005_000_000))
        assertEquals(503500,clock.map(2_015_000_000))
        assertFailsWith<IllegalArgumentException>{clock.observeSource(AudioClockMap.SourceTransition(130000,72000,false))}
    }
    @Test fun mappingReceiptRetainsOnlyTheExactHistoricalBracket() {
        val clock=AudioClockMap(48000,48000,1500)
        clock.observe(1_000_000_000,48000);clock.observe(1_010_000_000,48480)
        val proof=checkNotNull(clock.mapWithAnchors(1_005_000_000))
        assertEquals(3500,proof.performanceUs)
        assertEquals(AudioClockMap.Anchor(1_000_000_000,48000),proof.before)
        assertEquals(AudioClockMap.Anchor(1_010_000_000,48480),proof.after)
        repeat(1100){clock.observe(1_020_000_000+it*10_000_000L,48960+it*480L)}
        assertEquals(3500,proof.performanceUs,"Retained receipt must survive eviction of old live-clock samples")
    }
    @Test fun historicalInterpolationDoesNotApplyPracticeSpeedTwiceOrRewriteOldMappings() {
        val clock=AudioClockMap(48000,48000,1500)
        clock.observe(1_000_000_000,48000)
        assertNull(clock.map(1_005_000_000))
        clock.observe(1_010_000_000,48480)
        assertEquals(3500,clock.map(1_005_000_000))
        clock.observe(1_020_000_000,48962)
        assertEquals(3500,clock.map(1_005_000_000))
        assertEquals(10000,clock.presentationUs(48480))
        assertFailsWith<IllegalArgumentException>{clock.observe(1_030_000_000,40000)}
    }
    @Test fun missingClockSamplesCannotBeScoredByExtrapolatingAcrossAStall() {
        val clock=AudioClockMap(48000,48000)
        clock.observe(1_000_000_000,0)
        clock.observe(1_040_000_000,0)
        assertFailsWith<IllegalArgumentException>{clock.map(1_010_000_000)}
        assertEquals(-1000000,clock.map(1_040_000_000))
    }
    @Test fun delayedSoftwareObservationIsSafeWhenHardwareAdvancedContinuously() {
        val clock=AudioClockMap(48000,0)
        clock.observe(1_000_000_000,0);clock.observe(1_040_000_000,1920)
        assertEquals(10000,clock.map(1_010_000_000))
    }
}
