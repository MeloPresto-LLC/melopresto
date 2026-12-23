// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class AgeRuleTest {
    @Test
    fun under18IsNotAnAdult() {
        assertFalse(isAdult(2010, 1, CalendarDay(2026, 12, 23)))
        assertFalse(isAdult(2009, 1, CalendarDay(2026, 12, 31)))
    }

    @Test
    fun turns18OnTheLastDayOfTheBirthMonth() {
        assertFalse(isAdult(2008, 12, CalendarDay(2026, 11, 30)))
        assertFalse(isAdult(2008, 12, CalendarDay(2026, 12, 1)))
        assertFalse(isAdult(2008, 12, CalendarDay(2026, 12, 30)))
        assertTrue(isAdult(2008, 12, CalendarDay(2026, 12, 31)))
        assertTrue(isAdult(2008, 11, CalendarDay(2026, 12, 1)))
        assertFalse(isAdult(2008, 6, CalendarDay(2026, 6, 29)))
        assertTrue(isAdult(2008, 6, CalendarDay(2026, 6, 30)))
        assertTrue(isAdult(2008, 12, CalendarDay(2027, 1, 1)))
    }

    @Test
    fun leapYearFebruaryWaitsUntilMarch() {
        assertFalse(isAdult(2008, 2, CalendarDay(2026, 2, 28)))
        assertTrue(isAdult(2008, 2, CalendarDay(2026, 3, 1)))
        assertFalse(isAdult(2007, 2, CalendarDay(2025, 2, 27)))
        assertTrue(isAdult(2007, 2, CalendarDay(2025, 2, 28)))
        assertFalse(isAdult(2010, 2, CalendarDay(2028, 2, 27)))
        assertTrue(isAdult(2010, 2, CalendarDay(2028, 2, 28)))
    }

    @Test
    fun aMonthStillToComeIsNotAnAdult() = assertFalse(isAdult(2026, 12, CalendarDay(2026, 3, 1)))

    @Test
    fun readsAppleRanges() {
        assertEquals(AgeSignal.Adult, ageSignalFromAppleRange(18, null))
        assertEquals(AgeSignal.Adult, ageSignalFromAppleRange(18, 20))
        assertEquals(AgeSignal.Under18, ageSignalFromAppleRange(null, 17))
        // Bounds are inclusive, so an upper bound of 18 or neither bound settles nothing.
        assertEquals(AgeSignal.Unavailable, ageSignalFromAppleRange(null, 18))
        assertEquals(AgeSignal.Unavailable, ageSignalFromAppleRange(16, 18))
        assertEquals(AgeSignal.Unavailable, ageSignalFromAppleRange(null, null))
        // Regional ranges replace the requested gate.
        assertEquals(AgeSignal.Under18, ageSignalFromAppleRange(16, 17))
        assertEquals(AgeSignal.Unavailable, ageSignalFromAppleRange(16, null))
        assertEquals(AgeSignal.Unavailable, ageSignalFromAppleRange(null, 20))
    }

    @Test
    fun readsPlayRanges() {
        assertEquals(AgeSignal.Adult, ageSignalFromPlayRange(18, null))
        assertEquals(AgeSignal.Under18, ageSignalFromPlayRange(0, 12))
        assertEquals(AgeSignal.Under18, ageSignalFromPlayRange(16, 17))
        assertEquals(AgeSignal.Unavailable, ageSignalFromPlayRange(null, null))
        assertEquals(AgeSignal.Unavailable, ageSignalFromPlayRange(17, null))
        assertEquals(AgeSignal.Unavailable, ageSignalFromPlayRange(16, 18))
    }
}
