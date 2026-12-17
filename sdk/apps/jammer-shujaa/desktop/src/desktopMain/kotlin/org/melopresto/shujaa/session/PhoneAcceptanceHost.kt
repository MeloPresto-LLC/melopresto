// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.session
import org.json.JSONObject
import org.json.JSONArray
import org.melopresto.connection.PerformanceSession
import java.nio.file.Files
import java.nio.file.Path
import java.util.UUID
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.CopyOnWriteArrayList

/** Explicit developer verifier, using the same host/session class as the app. */
fun main() {
    val folder=Path.of(checkNotNull(System.getenv("SHUJAA_PHONE_EVIDENCE")))
    Files.createDirectories(folder)
    // The bundled song to prepare the phone with; another song (set SHUJAA_PHONE_SONG to its file name without the extension) checks a Reference Pitch other than the default.
    val songName=System.getenv("SHUJAA_PHONE_SONG") ?: "CMajor_Scale_Drill"
    val song=JSONObject(checkNotNull(object {}.javaClass.getResourceAsStream("/songs/$songName.melosong")) {"No bundled song named $songName"}.bufferedReader().use {it.readText()})
    val snapshot=org.melopresto.shujaa.bindings.songStateSnapshot(song.toString(),0u)
    val notes=CopyOnWriteArrayList<JSONObject>();val changes=CopyOnWriteArrayList<JSONObject>();val states=CopyOnWriteArrayList<String>();val finished=CountDownLatch(1)
    val performed=java.util.concurrent.atomic.AtomicReference<String?>(null)
    val host=DesktopConnection {println("Addresses: $it")}
    lateinit var binding:DesktopConnection.Binding
    val generation=UUID.randomUUID().toString()
    val manifest=org.melopresto.shujaa.bindings.songManifest(song.toString(),"easy","""{"speed_milli":1000,"practice":false}""",generation)
    val program=org.melopresto.shujaa.bindings.songStateProgram(song.toString(),null)
    Files.writeString(folder.resolve("phone-state-program.json"),program)
    binding=host.bind(snapshot,manifest.encodeToByteArray(),program,{state,text->
        states.add(text);println("$state: $text")
        Files.writeString(folder.resolve("phone-session-state.json"),JSONObject().put("state",state.name).put("message",text).toString())
        if(state==PerformanceSession.State.READY)binding.start(System.nanoTime()+500_000_000)
        if(state==PerformanceSession.State.FAILED)finished.countDown()
    },{Files.writeString(folder.resolve("phone-prepared-snapshot.json"),it);performed.set(org.melopresto.shujaa.bindings.initialPerformedState(song.toString(),it))},{println("Phone acknowledged start at $it")},{note,time,sequence->
        notes.add(JSONObject().put("on",note.on).put("voice",note.voice).put("n_per",note.nPer).put("n_gen",note.nGen).put("frequency_hz",note.frequencyHz).put("revision",note.revision).put("host_capture_ns",time).put("source_sequence",sequence))
        println("Accepted phone ${if(note.on)"note-on" else "note-off"}, sequence $sequence")
        if(!note.on && notes.any {it.getBoolean("on")})finished.countDown()
    },{},{state,time,sequence->
        // A key change or prepared state the jammist commits on the phone is recorded, not refused.
        // The game's own rule names the state: a prepared state carries its Reference Pitch, a key change moves it by the reported interval.
        val actual=state.presetIndex?.let{org.melopresto.shujaa.bindings.performedPresetState(song.toString(),it.toUShort(),state.snapshot)}
            ?: checkNotNull(state.referenceInterval).let{org.melopresto.shujaa.bindings.performedKeyChangeState(checkNotNull(performed.get()),state.snapshot,it.nPer,it.nGen)}
        performed.set(actual)
        changes.add(JSONObject().put("performed_state",JSONObject(actual)).put("snapshot",JSONObject(state.snapshot)).put("revision",state.revision).put("preset_index",state.presetIndex ?: JSONObject.NULL).put("reference_interval",state.referenceInterval?.let{JSONArray().put(it.nPer).put(it.nGen)} ?: JSONObject.NULL).put("host_capture_ns",time).put("source_sequence",sequence))
        println("Accepted phone state change, sequence $sequence")
    })
    Files.writeString(folder.resolve("phone-host-port.txt"),host.port.toString())
    println("Network MIDI port ${host.port}; waiting for the MeloPresto Jammer interface")
    try {
        val ended=finished.await(180,TimeUnit.SECONDS)
        val success=ended && notes.any{it.getBoolean("on")} && notes.any{!it.getBoolean("on")}
        Files.writeString(folder.resolve("phone-session-result.json"),JSONObject().put("passed",success).put("notes",JSONArray(notes)).put("state_changes",JSONArray(changes)).put("states",JSONArray(states)).toString(2))
        check(success) {"Phone performance acceptance did not finish: $states"}
    }finally {host.close()}
    val leftovers=Thread.getAllStackTraces().keys.filter {it.isAlive && !it.isDaemon && it!=Thread.currentThread()}
    leftovers.forEach {it.join(2000)}
    check(leftovers.none {it.isAlive}) {"Host retained non-daemon threads: ${leftovers.filter{it.isAlive}.map{it.name}}"}
    println("Phone session and host shutdown passed")
}
