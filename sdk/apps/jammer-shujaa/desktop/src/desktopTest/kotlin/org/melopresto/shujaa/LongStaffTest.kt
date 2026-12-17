// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import org.jetbrains.skia.Surface
import org.json.JSONArray
import org.json.JSONObject
import org.melopresto.shujaa.bindings.songScene
import kotlin.test.*
import kotlin.system.measureNanoTime

class LongStaffTest {
    @Test fun hourOfDenseNotesKeepsTheVisibleFrameWithinItsBudget() {
        val source=checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()}
        val scene=JSONObject(songScene(source,"easy",0u))
        val originals=scene.getJSONArray("notes")
        val notes=JSONArray()
        repeat(60_000) {i->
            val onset=i*60_000L
            notes.put(JSONObject(originals.getJSONObject(i%originals.length()).toString()).put("id","long-$i").put("onset_us",onset).put("duration_us",45_000).put("cue_at_us",onset-500_000))
        }
        // An old, still sounding bar must survive pruning by onset.
        notes.put(JSONObject(originals.getJSONObject(0).toString()).put("id","long-sustain").put("onset_us",0).put("duration_us",3_600_000_000L).put("cue_at_us",0))
        scene.put("notes",notes)
        scene.put("beats",JSONArray().also {beats->repeat(7200){beats.put(JSONObject().put("at_us",it*500_000L).put("measure",it%4==0))}})
        val now=3_590_000_000L
        StaffRenderer(scene.toString()).use {renderer->Surface.makeRasterN32Premul(1440,800).use {surface->
            repeat(5){renderer.render(surface.canvas,1440f,800f,now)}
            val millis=(0 until 20).map {frame->measureNanoTime {
                val receipt=renderer.render(surface.canvas,1440f,800f,now+frame*16_667)
                assertTrue(receipt.placements.any{it.id=="long-sustain"})
                assertTrue(receipt.placements.size in 70..130)
            }/1_000_000.0}.sorted()
            println("LONG_STAFF notes=60001 beats=7200 median_ms=${millis[10]} p95_ms=${millis[18]} max_ms=${millis.last()}")
            assertTrue(millis[18]<16.667,"Dense one-hour chart must render at 60 fps; measured p95=${millis[18]} ms")
        }}
    }
}
