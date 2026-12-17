// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.melopresto.shujaa.platform.LocalLibrary
import org.melopresto.shujaa.bindings.validateSong
import org.melopresto.shujaa.bindings.songScene
import java.nio.file.Files
import java.nio.file.Path
import org.json.JSONObject
import org.jetbrains.skia.Surface
import kotlin.test.*
class StarterSongsTest {
    @Test fun upgradeAddsAllExercisesAndKeepsUserContent() {
        val root=Files.createTempDirectory("shujaa-starters-")
        val library=LocalLibrary(root,::validateSong)
        val custom=JSONObject(checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()}).put("title","My corrected song")
        val source=Files.createTempFile("shujaa-custom-",".melosong");Files.writeString(source,custom.toString())
        try {
            val original=library.importSong(source);val bytes=library.readSong(original)
            val ids=StarterSongs.install(library);assertEquals(6,ids.size);assertEquals(7,library.songs().size)
            assertEquals(ids,StarterSongs.install(library));assertEquals(7,library.songs().size);assertEquals(bytes,library.readSong(original))
        }finally {Files.deleteIfExists(source);Files.walk(root).use{paths->paths.sorted(Comparator.reverseOrder()).forEach(Files::deleteIfExists)}}
    }
    @Test fun originalExercisesRenderAudibleBackingThroughTheRustPluginHost() {
        val host=Path.of(checkNotNull(System.getProperty("shujaa.hostLibrary")))
        val plugin=Path.of(checkNotNull(System.getProperty("shujaa.testPlugin")))
        val folder=Files.createTempDirectory("shujaa-demo-audio-")
        try {
            for(name in StarterSongs.names().drop(3)) {
                val source=checkNotNull(javaClass.getResourceAsStream("/songs/$name.melosong")).bufferedReader().use{it.readText()}
                val plan=org.melopresto.shujaa.bindings.songAudioPlan(source,"easy",750u,false,48000)
                val path=folder.resolve("$name.f32")
                val result=org.melopresto.shujaa.audio.Vst3Renderer(host).render(plugin,plan,path)
                assertTrue(result.peak>0.00001f);assertEquals(result.frames*8,Files.size(path))
                val data=java.nio.ByteBuffer.wrap(Files.readAllBytes(path)).order(java.nio.ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
                assertTrue((0 until data.limit()).all{data[it].isFinite()})
                val afterCountIn=(result.countInFrames*2).toInt()
                assertTrue((afterCountIn until data.limit()).any{kotlin.math.abs(data[it])>0.00001f},"The count-in alone cannot prove audible accompaniment")
                System.getProperty("shujaa.audioEvidence")?.let {destination->Files.copy(path,Path.of(destination,"demo-$name.f32"),java.nio.file.StandardCopyOption.REPLACE_EXISTING)}
            }
        }finally {Files.walk(folder).use{paths->paths.sorted(Comparator.reverseOrder()).forEach(Files::deleteIfExists)}}
    }
    @Test fun bundledChordsAndChangedTuningRenderWithKernelGuideAlignment() {
        for(name in StarterSongs.names().drop(3)) {
            val source=checkNotNull(javaClass.getResourceAsStream("/songs/$name.melosong")).bufferedReader().use{it.readText()}
            val song=JSONObject(source)
            for(index in 0 until song.getJSONArray("state_map").length()) {
                StaffRenderer(songScene(source,"hard",index.toUInt())).use{renderer->Surface.makeRasterN32Premul(1440,900).use {surface->
                    val receipt=renderer.render(surface.canvas,1440f,900f,if(index==0)0 else 10_000_000)
                    assertTrue(receipt.closedContours);assertTrue(receipt.placements.isNotEmpty())
                    assertTrue(receipt.labelPlacements.all{it.y>=14f && it.y<=900f},"Notes at the top staff boundary must keep readable bar labels")
                    for(placement in receipt.placements) {
                        val notes=song.getJSONArray("notes");val note=(0 until notes.length()).map{notes.getJSONObject(it)}.single{it.getString("id")==placement.id}.getJSONObject("note")
                        val guide=receipt.guidePlacements.single{it.id=="${note.getInt("n_per")}:${note.getInt("n_gen")}"}
                        assertEquals(placement.y,guide.y,.001f)
                    }
                    System.getenv("SHUJAA_AUDIO_EVIDENCE")?.let {folder->surface.makeImageSnapshot().use{image->image.encodeToData()!!.use{data->Files.write(Path.of(folder,"demo-$name-$index.png"),data.bytes)}}}
                }}
            }
        }
    }
}
