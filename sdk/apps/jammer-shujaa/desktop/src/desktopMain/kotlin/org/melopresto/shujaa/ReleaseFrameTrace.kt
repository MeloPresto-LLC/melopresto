// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import java.nio.file.Files
import java.nio.file.Path
import java.util.UUID
import org.json.JSONObject

/** Opt-in acceptance probe: bounded in-memory draw timestamps; no I/O in drawing/audio. */
class ReleaseFrameTrace private constructor(private val folder:Path,private val title:String,private val arrangement:String):AutoCloseable {
    private val intervals=LongArray(36000)
    private var count=0
    private var previous=0L
    private var width=0f
    private var height=0f
    private var scale=0f
    private var closed=false
    fun frame(active:Boolean,w:Float,h:Float,density:Float) {
        if(closed)return
        if(!active){previous=0;return}
        val now=System.nanoTime()
        if(previous!=0L && count<intervals.size)intervals[count++]=now-previous
        previous=now;width=w;height=h;scale=density
    }
    override fun close() {
        if(closed)return
        closed=true
        if(count<2)return
        val values=intervals.copyOf(count).sorted()
        val record=JSONObject().put("song",title).put("arrangement",arrangement).put("intervals",count).put("duration_seconds",values.sum()/1e9).put("draws_per_second",1e9*count/values.sum()).put("median_ms",values[count/2]/1e6).put("p95_ms",values[(count*95/100).coerceAtMost(count-1)]/1e6).put("max_ms",values.last()/1e6).put("width_dp",width).put("height_dp",height).put("density",scale).put("scope","Actual Compose staff draw cadence during active song time; excludes count-in and explicit pauses. This does not measure physical display latency.")
        Files.createDirectories(folder);Files.writeString(folder.resolve("frames-${UUID.randomUUID()}.json"),record.toString(2))
    }
    companion object {
        fun create(title:String,arrangement:String):ReleaseFrameTrace?=System.getenv("SHUJAA_FRAME_EVIDENCE")?.let{ReleaseFrameTrace(Path.of(it),title,arrangement)}
    }
}
