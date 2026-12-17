// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.melopresto.shujaa.audio.Vst3Renderer
import org.melopresto.shujaa.bindings.songAudioPlan
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.file.Files
import java.nio.file.Path
import kotlin.test.*

class Vst3RendererTest {
    @Test fun wholeSoundSnapshotIncludesUnopenedInstrumentStateAndRestoresThroughRust() {
        val renderer=Vst3Renderer(Path.of(checkNotNull(System.getProperty("shujaa.hostLibrary"))))
        val plugin=Path.of(checkNotNull(System.getProperty("shujaa.testPlugin")))
        val snapshot=renderer.snapshotSound(Vst3Renderer.defaultSound(plugin))
        val document=org.json.JSONObject(snapshot)
        assertTrue(document.getJSONObject("instrument").getJSONArray("state").length()>0)
        assertEquals(plugin.toRealPath().toString(),document.getJSONObject("instrument").getString("path"))
        val described=renderer.inspect(document.getJSONObject("instrument"),false)
        assertTrue(described.has("parameters"));assertTrue(described.getInt("latency_frames")>=0)
        val root=Files.createTempDirectory("shujaa-sound-snapshot")
        val plan="""{"sample_rate":48000,"count_in_frames":0,"duration_frames":16000,"events":[{"frame":117,"kind":1,"note_id":1,"pitch_or_type":60,"value":0.8,"tuning_cents":0}]}"""
        renderer.render(plugin,plan,root.resolve("default.f32"))
        renderer.render(plugin,plan,root.resolve("restored.f32"),sound=snapshot)
        assertContentEquals(Files.readAllBytes(root.resolve("default.f32")),Files.readAllBytes(root.resolve("restored.f32")))
    }
    @Test fun recordedOggPreparesThroughNativeBoundaryAtPracticeSpeedAndRejectsDamagedAssets() {
        val library=Path.of(checkNotNull(System.getProperty("shujaa.hostLibrary")))
        val plugin=Path.of(checkNotNull(System.getProperty("shujaa.testPlugin")))
        val fixture=Path.of(checkNotNull(System.getProperty("shujaa.backingFixture")))
        val root=Files.createTempDirectory("shujaa-recorded-backing")
        Files.copy(fixture,root.resolve("stem.ogg"))
        val hash=java.security.MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(fixture)).joinToString(""){"%02x".format(it)}
        val asset=org.json.JSONObject().put("relative_path","stem.ogg").put("sha256",hash).put("start_frame",4800).put("speed_milli",500)
        val plan=org.json.JSONObject().put("sample_rate",48000).put("count_in_frames",9600).put("duration_frames",441600).put("events",org.json.JSONArray()).put("backing",org.json.JSONArray().put(asset))
        val target=root.resolve("prepared.f32")
        val renderer=Vst3Renderer(library)
        val result=renderer.render(plugin,plan.toString(),target,root)
        assertEquals(441600,result.frames)
        assertTrue(result.peak>0.1f)
        val original=Files.readAllBytes(target)
        val data=ByteBuffer.wrap(original).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        assertTrue((0 until 9600*2).all {data[it]==0f},"An excerpt must keep recorded audio out of the count-in")
        assertTrue((9600*2 until 380000*2).any {kotlin.math.abs(data[it])>0.1f})
        assertTrue((400000*2 until data.limit()).all {data[it]==0f},"Backing must stop at its decoded end")
        assertTrue((0 until data.limit()).all {data[it].isFinite()})
        asset.put("sha256","0".repeat(64))
        assertTrue(assertFailsWith<IllegalStateException>{renderer.render(plugin,plan.toString(),target,root)}.message.orEmpty().contains("checksum"))
        assertContentEquals(original,Files.readAllBytes(target))
        Files.list(root).use {assertEquals(2,it.count(),"Scratch files must be removed on both success and failure")}
        System.getProperty("shujaa.audioEvidence")?.let {folder->Files.copy(target,Path.of(folder,"recorded-ogg-half-speed.f32"),java.nio.file.StandardCopyOption.REPLACE_EXISTING)}
    }
    @Test fun authoredTuningChangesRenderOneHeldVoiceWithoutRestriking() {
        val library=Path.of(checkNotNull(System.getProperty("shujaa.hostLibrary")))
        val plugin=Path.of(checkNotNull(System.getProperty("shujaa.testPlugin")))
        val song=org.json.JSONObject(checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()})
        val note=song.getJSONArray("notes").getJSONObject(0).put("duration_us",3_000_000)
        song.put("notes",org.json.JSONArray().put(note))
        song.getJSONArray("arrangements").getJSONObject(0).put("event_ids",org.json.JSONArray().put(note.getString("id")))
        val initial=song.getJSONArray("state_map").getJSONObject(0)
        for((index,generator) in listOf(720,700).withIndex()) {
            val state=org.json.JSONObject(initial.toString()).put("at_us",(index+1)*1_000_000).put("revision",index+2)
            val at=org.json.JSONObject().put("numerator",3*(index+1)).put("denominator",8)
            state.put("source_at",at)
            val configuration=org.json.JSONObject(song.getJSONArray("configuration_history").getJSONObject(0).getJSONObject("configuration").toString()).put("generator_cents",generator)
            song.getJSONArray("configuration_history").put(org.json.JSONObject().put("at",at).put("configuration",configuration))
            song.getJSONArray("state_map").put(state)
        }
        val plan=songAudioPlan(song.toString(),"easy",1000u,true,48000)
        val destination=Files.createTempDirectory("shujaa-held-tuning").resolve("held.f32")
        val rendered=Vst3Renderer(library).render(plugin,plan,destination)
        assertTrue(rendered.peak>0.00001f)
        val expectedProfiles=System.getProperty("shujaa.expectFullProfile")=="1"
        if(expectedProfiles){assertEquals(4,rendered.profileTransactions);assertEquals(2,rendered.pitchUpdates)}
        else {assertEquals(0,rendered.profileTransactions);assertEquals(2,rendered.pitchUpdates)}
        System.getProperty("shujaa.audioEvidence")?.let {folder->
            Files.copy(destination,Path.of(folder,"held-retuning-vst3.f32"),java.nio.file.StandardCopyOption.REPLACE_EXISTING)
            Files.writeString(Path.of(folder,"held-retuning-plan.json"),plan)
            rendered.pluginState?.let{Files.write(Path.of(folder,"held-retuning-final.state"),it)}
            Files.writeString(Path.of(folder,"held-retuning-capabilities.json"),org.json.JSONObject().put("plugin",plugin.toString()).put("profile_transactions",rendered.profileTransactions).put("pitch_update_count",rendered.pitchUpdates).toString())
        }
    }
    @Test fun cancelledRustRenderPreservesExistingDestinationAndClosesPlugin() {
        val library=Path.of(checkNotNull(System.getProperty("shujaa.hostLibrary")))
        val plugin=Path.of(checkNotNull(System.getProperty("shujaa.testPlugin")))
        val target=Files.createTempDirectory("shujaa-cancel-test").resolve("existing.f32")
        val original=byteArrayOf(1,2,3,4);Files.write(target,original)
        val plan="""{"sample_rate":48000,"count_in_frames":0,"duration_frames":48000,"events":[]}"""
        val error=assertFailsWith<IllegalStateException>{Vst3Renderer(library).render(plugin,plan,target){true}}
        assertTrue(error.message.orEmpty().contains("cancelled"))
        assertContentEquals(original,Files.readAllBytes(target))
        Files.list(target.parent).use{assertEquals(1,it.count())}
        // Reopening the same instrument after cancellation must still work.
        assertEquals(48000,Vst3Renderer(library).render(plugin,plan,target).frames)
    }
    @Test fun canonicalScaleRendersThroughActualPluginAndSampleOffsetsArePreserved() {
        val library=System.getProperty("shujaa.hostLibrary") ?: error("Host library must be built for this verifier")
        val plugin=Path.of(System.getProperty("shujaa.testPlugin") ?: error("A real test plug-in is required"))
        val song=checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use {it.readText()}
        val plan=songAudioPlan(song,"easy",1000u,true,48000)
        val target=Files.createTempDirectory("shujaa-render-test").resolve("scale.f32")
        val rendered=Vst3Renderer(Path.of(library)).render(plugin,plan,target)
        assertTrue(rendered.peak>0.00001f)
        assertEquals(rendered.frames*8,Files.size(target))
        val floats=ByteBuffer.wrap(Files.readAllBytes(target)).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        assertTrue((0 until floats.limit()).all {floats[it].isFinite()})
        // An intentionally delayed NoteOn must retain a silent pre-onset region.
        val delayed="""{"sample_rate":48000,"count_in_frames":0,"duration_frames":48000,"events":[{"frame":1000,"kind":1,"note_id":1,"pitch_or_type":60,"value":0.8,"tuning_cents":0},{"frame":24000,"kind":2,"note_id":1,"pitch_or_type":60,"value":0,"tuning_cents":0}]}"""
        val second=target.resolveSibling("delayed.f32")
        Vst3Renderer(Path.of(library)).render(plugin,delayed,second)
        val data=ByteBuffer.wrap(Files.readAllBytes(second)).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        assertTrue((0 until 2000).all {data[it]==0f},"Audio must not precede sample 1000")
        assertTrue((2000 until data.limit()).any {kotlin.math.abs(data[it])>0.00001f})
        System.getProperty("shujaa.audioEvidence")?.let {folder->val destination=Path.of(folder);Files.createDirectories(destination);Files.copy(target,destination.resolve("scale-vst3.f32"),java.nio.file.StandardCopyOption.REPLACE_EXISTING);Files.copy(second,destination.resolve("delayed-vst3.f32"),java.nio.file.StandardCopyOption.REPLACE_EXISTING)}
    }
}
