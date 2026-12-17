// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.melopresto.connection.*
import org.melopresto.shujaa.session.desktopNative
import org.melopresto.shujaa.bindings.syntonicSnapshot
import org.melopresto.shujaa.bindings.songStateProgram
import org.melopresto.shujaa.bindings.songManifest
import org.json.JSONObject
import kotlin.test.*

/** Deterministic delivery uses real native MIDI-CI, SysEx8 and voice codecs.
 * Unequal monotonic clocks are intentional; these are not device latency claims. */
class PerformanceSessionTest {
    @Test fun actualRouteReachesHostAndChangingItStopsBothPeers() {
        Harness {_,_,_->fail("Route changes must stop input")}.use {h->
            h.prepare();assertEquals(h.route,h.receivedRoute)
            h.host.start(h.time+500_000_000);h.deliver();h.advance(600_000_000)
            h.route="another actual audio route";h.advance(100_000_000)
            assertEquals(PerformanceSession.State.FAILED,h.phone.state)
            assertEquals(PerformanceSession.State.PAUSED,h.host.state)
            assertTrue(h.states.any{it.contains("audio route changed")})
        }
    }
    @Test fun authoredManualPresetPreservesItsActualSelectionAndSourceClock() {
        val changes=mutableListOf<ReceivedState>()
        Harness(onStateChange={state,_,_->changes.add(state)}) {_,_,_->}.use{h->
            val source=JSONObject(checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()})
            val next=JSONObject(source.getJSONArray("state_map").getJSONObject(0).toString()).put("revision",2).put("at_us",2_000_000).put("require_gesture",true)
            val at=JSONObject().put("numerator",3).put("denominator",4)
        next.put("source_at",at)
        val configuration=JSONObject(source.getJSONArray("configuration_history").getJSONObject(0).getJSONObject("configuration").toString()).put("generator_cents",720.0)
        source.getJSONArray("configuration_history").put(JSONObject().put("at",at).put("configuration",configuration))

            source.getJSONArray("state_map").put(next)
            h.prepare(songOverride=source.toString())
            assertEquals(PerformanceSession.State.READY,h.host.state,h.states.toString())
            h.host.start(h.time+500_000_000);h.deliver();h.advance(600_000_000)
            val captured=h.time+h.offset
            val actual=JSONObject(org.melopresto.shujaa.bindings.songStateSnapshot(source.toString(),1u)).put("revision",8).put("effective_sequence",1)
            h.phone.publishSnapshot(actual.toString(),captured,1,1)
            repeat(2){h.phoneWire.heartbeat()};h.toHost.removeFirst();h.deliver()
            assertEquals(1,changes.size,h.states.toString())
            assertEquals(1,changes.single().presetIndex)
            assertNull(changes.single().referenceInterval)
            assertEquals(captured,changes.single().timing!!.sourceNs)
            assertEquals(8,changes.single().revision)
        }
    }
    @Test fun changedProgramReplyAndPresetAttachedToOrdinaryNoteAreRejected() {
        Harness(programResponse={it+" "}) {_,_,_->fail("Changed preparation cannot score")}.use{h->
            h.prepare();assertEquals(PerformanceSession.State.FAILED,h.host.state,h.states.toString())
            assertTrue(h.states.any{it.contains("different state program")})
        }
        Harness(capturePreset=0) {_,_,_->fail("A note cannot impersonate a preset selection")}.use{h->
            h.prepare();h.host.start(h.time+500_000_000);h.deliver();h.advance(600_000_000)
            h.phone.publish(event(1,true),h.time+h.offset,1);h.deliver()
            assertEquals(PerformanceSession.State.FAILED,h.host.state,h.states.toString())
            assertTrue(h.states.any{it.contains("attached to an ordinary note")})
        }
    }
    @Test fun liveStateRetainsCaptureTimeAndHeldVoiceAcrossNetworkRecovery() {
        val notes=mutableListOf<ReceivedNote>();val changes=mutableListOf<ReceivedState>()
        Harness(onStateChange={state,_,_->changes.add(state)}) {note,_,_->notes.add(note)}.use{h->
            h.prepare();h.host.start(h.time+500_000_000);h.deliver();h.advance(600_000_000)
            h.phone.publish(event(1,true),h.time+h.offset,1);h.deliver()
            val captured=h.time+h.offset
            val next=JSONObject(h.initialSnapshot).put("revision",2).put("effective_sequence",2)
            next.getJSONObject("tuning").put("reference_tone_hz",586.0)
            // A key change made by hand: the phone states the interval the Reference Pitch moved by.
            h.phone.publishSnapshot(next.toString(),captured,2,referenceInterval=ReferenceInterval(1,-2))
            // A captured state must say what produced it, and only one thing.
            assertFailsWith<IllegalStateException> {PerformanceSession.requireOneCause(null,null)}
            assertFailsWith<IllegalStateException> {PerformanceSession.requireOneCause(0,ReferenceInterval(0,1))}
            h.phone.publish(JSONObject(event(3,false)).put("snapshot_revision",2).toString(),captured,3)
            repeat(2){h.phoneWire.heartbeat()}
            h.toHost.removeFirst()
            val packets=h.toHost.toList().reversed();h.toHost.clear();packets.forEach{h.toHost.addLast(it);h.toHost.addLast(it)}
            h.deliver()
            assertEquals(PerformanceSession.State.PLAYING,h.host.state,h.states.toString())
            assertEquals(1,changes.size);assertEquals(next.toString(),JSONObject(changes.single().snapshot).toString())
            assertEquals(captured,changes.single().timing!!.sourceNs)
            assertEquals(ReferenceInterval(1,-2),changes.single().referenceInterval);assertNull(changes.single().presetIndex)
            assertEquals(listOf(true,false),notes.map{it.on});assertEquals(notes.first().voice,notes.last().voice)
        }
    }
    @Test fun preparesSynchronizesAcknowledgesStartAndPreservesCaptureTime() {
        val notes=mutableListOf<Pair<ReceivedNote,Long>>()
        Harness {note,time,_->notes.add(note to time)}.use {h->
            h.prepare()
            assertEquals(PerformanceSession.State.READY,h.host.state,h.states.toString())
            val anchor=h.time+500_000_000
            h.host.start(anchor);h.deliver()
            assertEquals(PerformanceSession.State.PLAYING,h.host.state,h.states.toString())
            h.advance(600_000_000)
            val captured=h.time+h.offset
            h.phone.publish(event(1,true),captured,1)
            h.deliver()
            assertEquals(1,notes.size,h.states.toString())
            assertEquals(0,notes.single().first.nPer);assertEquals(0,notes.single().first.nGen)
            assertEquals(captured-h.offset,notes.single().second)
            h.phone.publish(event(2,false),h.time+h.offset,2);h.deliver()
            assertEquals(false,notes.last().first.on)
            h.phone.drainedThrough(h.time+h.offset);h.deliver()
            assertEquals(PerformanceSession.State.PLAYING,h.host.state,h.states.toString())
        }
    }
    @Test fun missingStartAcknowledgementAndDelayedInputCannotCreatePerformance() {
        Harness {_,_,_->fail("Late input must not score")}.use {h->
            h.prepare();h.host.start(h.time+500_000_000)
            h.toPhone.clear();h.advance(500_000_000)
            assertEquals(PerformanceSession.State.FAILED,h.host.state,h.states.toString())
        }
        Harness {_,_,_->fail("Late input must not score")}.use {h->
            h.prepare();h.host.start(h.time+500_000_000);h.deliver();h.advance(600_000_000)
            h.phone.publish(event(1,true),h.time+h.offset,1)
            h.time+=60_000_000;h.deliver()
            assertEquals(PerformanceSession.State.FAILED,h.host.state,h.states.toString())
        }
    }
    @Test fun networkRecoveryPreservesChordAndReleasesExactlyOnce() {
        for(lost in 0..2)for(reverse in listOf(false,true)) {
            val notes=mutableListOf<ReceivedNote>()
            Harness {note,_,_->notes.add(note)}.use {h->
                h.prepare();h.host.start(h.time+500_000_000);h.deliver();h.advance(600_000_000)
                h.phone.publish(event(1,true,91),h.time+h.offset,1)
                h.phone.publish(event(2,true,92),h.time+h.offset,2)
                h.phone.publish(event(3,false,91),h.time+h.offset,3)
                h.phone.publish(event(4,false,92),h.time+h.offset,4)
                h.phone.drainedThrough(h.time+h.offset)
                // Send the same redundancy frames as the real socket worker.
                repeat(2){h.phoneWire.heartbeat()}
                repeat(lost){h.toHost.removeFirst()}
                val packets=h.toHost.toList().let{if(reverse)it.reversed() else it}
                h.toHost.clear();packets.forEach{h.toHost.addLast(it);h.toHost.addLast(it)}
                h.deliver()
                assertEquals(listOf(true,true,false,false),notes.map{it.on},"lost=$lost reversed=$reverse ${h.states}")
                assertEquals(2,notes.take(2).map{it.voice}.toSet().size)
                assertEquals(notes.take(2).map{it.voice},notes.drop(2).map{it.voice})
                assertEquals(PerformanceSession.State.PLAYING,h.host.state,h.states.toString())
            }
        }
    }
    @Test fun phoneCannotAcknowledgeADifferentTuningOrRevision() {
        for((generator,revision) in listOf(720 to 1,700 to 2)) {
            Harness(preparedResponse={syntonicSnapshot("""{"period_cents":1200,"generator_cents":$generator,"reference_tone_hz":293.6647679174076,"tone_diamond_x":0,"tone_diamond_y":0}""",revision.toULong(),11u)}) {_,_,_->fail("A mismatched preparation must never score")}.use {h->
                h.prepare()
                assertEquals(PerformanceSession.State.FAILED,h.host.state,h.states.toString())
                assertTrue(h.states.any{it.contains("differs from the requested musical state")})
            }
        }
    }
    @Test fun preparedReplyMustEchoTheExactSongManifest() {
        Harness(manifestResponse={bytes->JSONObject(bytes.decodeToString()).put("arrangement","another-arrangement").toString().encodeToByteArray()}) {_,_,_->fail("Mismatched song must not score")}.use {h->
            h.prepare()
            assertEquals(PerformanceSession.State.FAILED,h.host.state,h.states.toString())
            assertTrue(h.states.any{it.contains("different song or arrangement")})
        }
    }
    @Test fun unplayableNotesPolyphonyAndMissingCapabilitiesCannotBecomeReady() {
        val changes=listOf<(JSONObject)->Unit>(
            {it.getJSONArray("required_notes").put(org.json.JSONArray().put(999).put(0))},
            {it.put("required_polyphony",65)},
            {it.getJSONArray("required_capabilities").put("authored-state-changes")},
            {it.getJSONArray("required_notes").getJSONArray(0).put(0,0.5)},
        )
        for(change in changes)Harness {_,_,_->fail("Unsupported requirements must not score")}.use {h->
            h.prepare(transformManifest={json->JSONObject(json).also(change).toString()})
            assertEquals(PerformanceSession.State.FAILED,h.host.state,h.states.toString())
        }
    }
    @Test fun unrecoverableReleasePausesAndCannotPassAFalseWatermark() {
        val notes=mutableListOf<ReceivedNote>()
        Harness {note,_,_->notes.add(note)}.use {h->
            h.prepare();h.host.start(h.time+500_000_000);h.deliver();h.advance(600_000_000)
            h.phone.publish(event(1,true),h.time+h.offset,1);h.deliver()
            h.phone.publish(event(2,false),h.time+h.offset,2)
            repeat(2){h.phoneWire.heartbeat()}
            h.toHost.clear() // Drop the release and both redundant copies.
            h.phone.drainedThrough(h.time+h.offset);h.deliver()
            assertEquals(listOf(true),notes.map{it.on})
            h.advance(51_000_000)
            assertEquals(PerformanceSession.State.FAILED,h.host.state,h.states.toString())
            assertTrue(h.states.any{it.contains("recovery budget")})
        }
    }
    @Test fun disconnectMidChordRejectsLaterNotesAndOldSessionPackets() {
        val notes=mutableListOf<ReceivedNote>()
        var stale=byteArrayOf()
        Harness {note,_,_->notes.add(note)}.use {h->
            h.prepare();h.host.start(h.time+500_000_000);h.deliver();h.advance(600_000_000)
            h.phone.publish(event(1,true,91),h.time+h.offset,1)
            h.phone.publish(event(2,true,92),h.time+h.offset,2);h.deliver()
            h.phone.pause();stale=h.toHost.last().copyOf()
            h.host.fail("Connection lost");h.deliver()
            assertEquals(2,notes.size)
            assertEquals(PerformanceSession.State.FAILED,h.host.state)
            assertEquals(PerformanceSession.State.PAUSED,h.phone.state)
        }
        Harness {_,_,_->fail("Previous generation must never score")}.use {fresh->
            fresh.prepare("b".repeat(32))
            // Bypass sequence recovery here to challenge session epoch isolation.
            NetworkMidi.decode(stale).last().payload.let{fresh.host.receive(it,fresh.time)}
            assertEquals(PerformanceSession.State.FAILED,fresh.host.state,fresh.states.toString())
            assertTrue(fresh.states.any{it.contains("previous song session")})
        }
    }
    private class Wire(val queue:ArrayDeque<ByteArray>) {
        private val sender=UmpSequenceSender()
        private val receiver=UmpSequenceReceiver()
        fun send(bytes:ByteArray):Boolean {NetworkMidi.splitUmpStream(bytes).forEach{queue.addLast(sender.encode(it))};return true}
        fun heartbeat(){queue.addLast(sender.encode(byteArrayOf()))}
        fun deliver(session:PerformanceSession,now:Long) {
            NetworkMidi.decode(queue.removeFirst()).forEach {command->receiver.accept(command,now/1_000_000).forEach{if(it.isNotEmpty())session.receive(it,now)}}
        }
        fun tick(session:PerformanceSession,now:Long){if(receiver.gapExpired(now/1_000_000))session.fail("MIDI packet loss exceeded recovery budget; performance paused")}
    }
    private class Harness(preparedResponse:((String)->String)?=null,manifestResponse:((ByteArray)->ByteArray)?=null,programResponse:((String)->String)?=null,capturePreset:Int?=null,onStateChange:(ReceivedState,Long,Long)->Unit={_,_,_->error("Unexpected live state")},onNote:(ReceivedNote,Long,Long)->Unit):AutoCloseable {
        var time=10_000_000_000L;val offset=4_000_000_000L
        val toPhone=ArrayDeque<ByteArray>();val toHost=ArrayDeque<ByteArray>()
        val hostWire=Wire(toPhone);val phoneWire=Wire(toHost)
        val states=mutableListOf<String>()
        var initialSnapshot=""
        var route="actual phone route";var receivedRoute=""
        val host=PerformanceSession(true,desktopNative(),{time},hostWire::send,{states.add("host: $it")},onNote=onNote,onStateChange=onStateChange,onRoute={receivedRoute=it})
        private val rawPhone=desktopNative(false)
        private val phoneNative=object:PerformanceNative by rawPhone {
            override fun prepare(snapshot:String,phone:Boolean,program:String):String=rawPhone.prepare(snapshot,phone,program).let{preparedResponse?.invoke(it) ?: it}
            override fun verifyPrepared(requested:String,actual:String){if(preparedResponse==null)rawPhone.verifyPrepared(requested,actual)}
            override fun encodeControl(payload:ByteArray):ByteArray {
                val envelope=SessionEnvelope.decode(payload)
                if(envelope.kind==SessionEnvelope.NOTE_TIME && capturePreset!=null) {
                    val altered=envelope.body.copyOf()
                    java.nio.ByteBuffer.wrap(altered).putLong(16,capturePreset.toLong()+1)
                    return rawPhone.encodeControl(envelope.copy(body=altered).encode())
                }
                if(envelope.kind!=SessionEnvelope.PREPARED || (manifestResponse==null && programResponse==null))return rawPhone.encodeControl(payload)
                val preparation=SessionPreparation.decode(envelope.body)
                return rawPhone.encodeControl(envelope.copy(body=SessionPreparation(preparation.snapshot,manifestResponse?.invoke(preparation.manifest) ?: preparation.manifest,programResponse?.invoke(preparation.program) ?: preparation.program).encode()).encode())
            }
        }
        val phone=PerformanceSession(false,phoneNative,{time+offset},phoneWire::send,{states.add("phone: $it")},audioRoute={route})
        fun deliver() {
            var budget=1000
            while(toPhone.isNotEmpty() || toHost.isNotEmpty()) {
                check(--budget>0)
                if(toPhone.isNotEmpty())hostWire.deliver(phone,time+offset)
                if(toHost.isNotEmpty())phoneWire.deliver(host,time)
            }
        }
        fun advance(ns:Long) {time+=ns;phoneWire.tick(host,time);hostWire.tick(phone,time+offset);host.tick();phone.tick();deliver()}
        fun prepare(epoch:String="a".repeat(32),transformManifest:(String)->String={it},songOverride:String?=null) {
            val song=songOverride ?: checkNotNull(PerformanceSessionTest::class.java.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()}
            val snapshot=org.melopresto.shujaa.bindings.songStateSnapshot(song,0u)
            initialSnapshot=snapshot
            val manifest=songManifest(song,"easy","""{"speed_milli":1000,"practice":false}""","00000000-0000-0000-0000-000000000001")
            host.selectSong(snapshot,epoch,transformManifest(manifest).encodeToByteArray(),songStateProgram(song,null));phone.connected();host.connected();deliver()
            repeat(6){advance(100_000_000)}
        }
        override fun close(){host.close();phone.close()}
    }
    companion object {
        fun event(sequence:Int,on:Boolean,voice:Int=91)="""{"sequence":$sequence,"kind":"${if(on)"NoteStart" else "NoteEnd"}","voice_token":$voice,"lattice":{"nPer":0,"nGen":0},"sounding_pitch":{"frequency_hz":293.6647679174076},"strength":0.9,"expression":null,"snapshot_revision":1}"""
    }
}
