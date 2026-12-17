// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection

/** Immutable historical sample anchors map captured input into the actual audio
 * device timeline. We wait for a following sample rather than extrapolating
 * through a device stall or revising already adjudicated timestamps. */
class AudioClockMap(private val rate:Int,private val countInFrames:Long,private val inputOffsetUs:Long=0) {
    data class Anchor(val hostNs:Long,val frame:Long)
    data class Mapping(val performanceUs:Long,val before:Anchor,val after:Anchor)
    data class SourceTransition(val deviceFrame:Long,val sourceFrame:Long,val running:Boolean)
    private val anchors=ArrayDeque<Anchor>()
    private val sourceTransitions=mutableListOf<SourceTransition>()
    init {require(rate in 8000..384000 && countInFrames>=0 && inputOffsetUs in -500_000..500_000)}
    fun observe(hostNs:Long,frame:Long) {
        require(hostNs>=0 && frame>=0)
        anchors.lastOrNull()?.let {require(hostNs>it.hostNs && frame>=it.frame) {"Audio clock moved backwards"}}
        anchors.addLast(Anchor(hostNs,frame))
        while(anchors.size>1024)anchors.removeFirst()
    }
    fun observeSource(point:SourceTransition) {
        require(point.deviceFrame>=0 && point.sourceFrame>=0)
        val previous=sourceTransitions.lastOrNull()
        if(previous==null)require(point.sourceFrame==0L) {"Source timeline must begin at its original start"}
        else require(point.deviceFrame>previous.deviceFrame && point.running!=previous.running && point.sourceFrame==previous.sourceFrame+if(previous.running)point.deviceFrame-previous.deviceFrame else 0) {"Source timeline skips or repeats samples"}
        sourceTransitions.add(point)
    }
    private fun sourcePoint(frame:Double):SourceTransition? {
        if(sourceTransitions.isEmpty())return null
        var low=0;var high=sourceTransitions.size
        while(low<high){val middle=(low+high)/2;if(sourceTransitions[middle].deviceFrame<=frame)low=middle+1 else high=middle}
        require(low>0){"Device time precedes the prepared source"}
        return sourceTransitions[low-1]
    }
    fun sourceFrame(frame:Double):Double=sourcePoint(frame)?.let{it.sourceFrame+if(it.running)frame-it.deviceFrame else 0.0} ?: frame
    fun isWaiting(frame:Long):Boolean=sourcePoint(frame.toDouble())?.running==false
    fun map(hostNs:Long):Long?=mapWithAnchors(hostNs)?.performanceUs
    fun mapWithAnchors(hostNs:Long):Mapping? {
        val first=anchors.firstOrNull() ?: return null
        require(hostNs>=first.hostNs) {"Input predates retained audio-clock history"}
        if(hostNs>(anchors.lastOrNull()?.hostNs ?: 0))return null
        var previous=first
        for(next in anchors) {
            if(next.hostNs==hostNs)return Mapping(time(next.frame.toDouble()),next,next)
            if(next.hostNs>hostNs) {
                val duration=next.hostNs-previous.hostNs
                val audioNs=(next.frame-previous.frame)*1_000_000_000/rate
                require(duration<=1_000_000_000 && kotlin.math.abs(audioNs-duration)<=5_000_000) {
                    "Audio clock discontinuity: ${(duration/1000)} µs elapsed, ${audioNs/1000} µs of audio"
                }
                val fraction=(hostNs-previous.hostNs).toDouble()/duration
                return Mapping(time(previous.frame+(next.frame-previous.frame)*fraction),previous,next)
            }
            previous=next
        }
        return null
    }
    fun presentationUs(frame:Long):Long=((sourceFrame(frame.toDouble())-countInFrames)*1_000_000/rate).toLong()
    private fun time(frame:Double)=((sourceFrame(frame)-countInFrames)*1_000_000/rate).toLong()-inputOffsetUs
}
