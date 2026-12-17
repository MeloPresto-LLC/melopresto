// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import kotlin.random.Random
import kotlin.test.*

class TimeIntervalsTest {
    @Test fun queriesMatchAnIndependentScanIncludingTiesLongHoldsAndBoundaryTouches() {
        data class Span(val start:Long,val end:Long)
        val random=Random(713)
        val spans=List(5000){val start=random.nextLong(-10000,10000);Span(start,start+random.nextLong(0,20000))}
        val index=TimeIntervals(spans,{it.start},{it.end})
        repeat(500) {
            val start=random.nextLong(-11000,31000);val end=start+random.nextLong(0,2000)
            assertEquals(spans.filter{it.start<=end && it.end>=start},index.overlapping(start,end))
        }
        val tied=listOf(Span(1,5),Span(5,5),Span(0,100),Span(5,10))
        assertEquals(tied,TimeIntervals(tied,{it.start},{it.end}).overlapping(5,5))
        assertEquals(emptyList(),TimeIntervals(emptyList<Span>(),{it.start},{it.end}).overlapping(0,0))
    }
}
