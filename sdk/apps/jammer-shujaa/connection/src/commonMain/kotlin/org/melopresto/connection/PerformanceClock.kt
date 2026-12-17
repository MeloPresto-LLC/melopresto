// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection

/** Four monotonic timestamps; peer processing time is excluded from the bound. */
class PeerClock {
    data class Estimate(val peerMinusHostNs:Long,val uncertaintyNs:Long,val measuredAtNs:Long)
    private val samples=ArrayDeque<Estimate>()
    fun reset()=samples.clear()
    fun observe(hostSentNs:Long,peerReceivedNs:Long,peerSentNs:Long,hostReceivedNs:Long) {
        require(hostSentNs>=0 && peerReceivedNs>=0 && peerSentNs>=peerReceivedNs && hostReceivedNs>=hostSentNs)
        val elapsed=hostReceivedNs-hostSentNs
        val processing=peerSentNs-peerReceivedNs
        require(elapsed<=1_000_000_000 && processing<=elapsed) {"Invalid clock exchange"}
        val transit=elapsed-processing
        // Average differences, not large absolute counters, to avoid overflow.
        val a=peerReceivedNs-hostSentNs
        val b=peerSentNs-hostReceivedNs
        val offset=a/2+b/2+(a%2+b%2)/2
        samples.addLast(Estimate(offset,(transit+1)/2,hostReceivedNs))
        while(samples.size>32)samples.removeFirst()
    }
    fun estimate(nowHostNs:Long):Estimate? {
        val recent=samples.filter {nowHostNs>=it.measuredAtNs && nowHostNs-it.measuredAtNs<=5_000_000_000}
        if(recent.size<5)return null
        // Minimum delay limits queuing bias; half RTT remains an explicit bound,
        // because network asymmetry cannot be inferred from an exchange.
        val best=recent.minBy {it.uncertaintyNs+(nowHostNs-it.measuredAtNs)/10_000}
        return best.copy(uncertaintyNs=best.uncertaintyNs+(nowHostNs-best.measuredAtNs)/10_000)
    }
    fun toHost(peerCaptureNs:Long,nowHostNs:Long):Long {
        val estimate=checkNotNull(estimate(nowHostNs)) {"Synchronizing phone clock"}
        check(estimate.uncertaintyNs<=5_000_000) {"Phone clock uncertainty exceeds 5 ms; performance paused"}
        val mapped=peerCaptureNs-estimate.peerMinusHostNs
        check(mapped>=0 && mapped<=nowHostNs+estimate.uncertaintyNs) {"Phone capture timestamp is in the future"}
        return mapped
    }
}

/** Presentation transport follows audio sample position; speed is applied once. */
class PerformanceTimeline(private val sampleRate:Int) {
    init {require(sampleRate in 8_000..384_000)}
    private var anchorSample=0L
    private var anchorSongUs=0L
    private var speedMilli=1000
    private var playing=false
    var generation=0L;private set
    fun start(samplePosition:Long,songUs:Long,speedMilli:Int):Long {
        require(samplePosition>=0 && songUs>=0 && speedMilli in 500..1000)
        anchorSample=samplePosition;anchorSongUs=songUs;this.speedMilli=speedMilli
        playing=true;generation++
        return generation
    }
    fun performanceTime(samplePosition:Long,expectedGeneration:Long):Long {
        check(playing && generation==expectedGeneration) {"Stale or paused performance"}
        require(samplePosition>=anchorSample) {"Audio clock moved backwards"}
        val frames=samplePosition-anchorSample
        return frames/sampleRate*1_000_000 + frames%sampleRate*1_000_000/sampleRate
    }
    fun songTime(samplePosition:Long):Long {
        if(!playing)return anchorSongUs
        performanceTime(samplePosition,generation) // Validate this audio-clock generation.
        val frames=samplePosition-anchorSample
        return anchorSongUs+frames/sampleRate*speedMilli*1000+frames%sampleRate*speedMilli*1000/sampleRate
    }
    fun pause(samplePosition:Long) {
        anchorSongUs=songTime(samplePosition);playing=false;generation++
    }
}
