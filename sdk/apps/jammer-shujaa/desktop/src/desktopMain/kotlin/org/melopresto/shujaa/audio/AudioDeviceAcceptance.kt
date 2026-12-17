// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.audio
import java.nio.file.Files
import java.nio.file.Path
import java.util.concurrent.CopyOnWriteArrayList

/** Explicit hardware-route verifier, separate from the digital render test. */
fun main() {
    val folder=Path.of(checkNotNull(System.getenv("SHUJAA_PHONE_EVIDENCE")))
    val source=folder.resolve("scale-vst3.f32")
    val failures=CopyOnWriteArrayList<String>()
    val prepared=RenderedAudio(source,48000,Files.size(source)/8,0,1f,0)
    val opened=System.nanoTime()
    AudioPlayback(prepared).use {device->
        val at=System.nanoTime()+200_000_000
        device.start(at)
        val samples=mutableListOf<Pair<Long,Long>>()
        repeat(350){device.clockSample()?.let(samples::add);Thread.sleep(10)}
        Files.writeString(folder.resolve("rust-audio-device-clock.csv"),"host_ns,frame\n"+samples.joinToString("\n"){"${it.first},${it.second}"}+"\n")
        println("Audio device open time ${(at-opened-200_000_000)/1_000_000} ms; start $at; final ${samples.last()}; errors $failures")
        check(failures.isEmpty())
        val maximumAlignment=samples.maxOf { kotlin.math.abs((it.first-at)-it.second*1_000_000_000/48000) }
        val maximumContinuity=samples.zipWithNext().maxOf {(a,b)->kotlin.math.abs((b.first-a.first)-(b.second-a.second)*1_000_000_000/48000)}
        println("Rust device maximum alignment error ${maximumAlignment/1000} µs; continuity error ${maximumContinuity/1000} µs")
        check(maximumAlignment<=5_000_000 && maximumContinuity<=5_000_000){"Device sample clock exceeds the 5 ms budget"}
        check(samples.last().second>48000*2) {"Audio device sample clock did not advance"}
    }
}
