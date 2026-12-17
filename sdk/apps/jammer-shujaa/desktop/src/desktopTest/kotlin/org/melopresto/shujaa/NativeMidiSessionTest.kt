// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.json.JSONObject
import org.json.JSONArray
import org.melopresto.connection.NetworkMidiEndpoint
import org.melopresto.shujaa.bindings.*
import java.util.concurrent.CountDownLatch
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.TimeUnit
import kotlin.test.*
class NativeMidiSessionTest {
    @Test fun realUdpCarriesCiNegotiationDefinitionAndStructuralMidiNote() {
        val snapshot=syntonicSnapshot("""{"period_cents":1200,"generator_cents":700,"reference_tone_hz":293.6647679174076,"tone_diamond_x":0,"tone_diamond_y":0}""",1uL,11u)
        val definition=JSONObject(snapshot).getJSONObject("definition").toString()
        val hostCi=MidiCiNegotiation.development(123u,true)
        val phoneCi=MidiCiNegotiation.development(456u,false)
        val hostPort=NativeMidiPort(null,true)
        val phonePort=NativeMidiPort(null,true)
        val connected=CountDownLatch(2);val negotiated=CountDownLatch(1);val prepared=CountDownLatch(1);val noteReceived=CountDownLatch(1)
        val failures=CopyOnWriteArrayList<String>();val notes=CopyOnWriteArrayList<JSONObject>()
        lateinit var host:NetworkMidiEndpoint
        lateinit var phone:NetworkMidiEndpoint
        fun outgoing(result:JSONObject,endpoint:NetworkMidiEndpoint) {
            val packets=result.getJSONArray("outgoing")
            for(i in 0 until packets.length()) {val bytes=packets.getJSONArray(i);check(endpoint.sendUmpStream(ByteArray(bytes.length()){bytes.getInt(it).toByte()}))}
        }
        fun guarded(action:()->Unit) {try {action()}catch(error:Exception){failures.add(error.toString());negotiated.countDown();prepared.countDown();noteReceived.countDown()}}
        val state:(String)->Unit={if(it=="Connected")connected.countDown() else if(it.contains("stopped") || it.contains("lost"))failures.add(it)}
        host=NetworkMidiEndpoint("Jammer Shujaa native test","native-host-test",true,onUmp={bytes,_->guarded {
            if(bytes[0].toInt() ushr 4==3) {
                val result=JSONObject(hostCi.receiveJson(bytes));outgoing(result,host)
                if(result.getBoolean("profile_enabled"))negotiated.countDown()
                if(result.getBoolean("definition_acknowledged")){hostCi.verifySnapshotJson(snapshot);hostPort.prepareSnapshot(snapshot);prepared.countDown()}
            } else {
                val events=JSONArray(hostPort.receiveUmp(bytes));for(i in 0 until events.length()){val event=events.getJSONObject(i);notes.add(event);if(event.getString("kind")=="note_on")noteReceived.countDown()}
            }
        }},onState=state)
        phone=NetworkMidiEndpoint("MeloPresto Jammer native test","native-phone-test",false,onUmp={bytes,_->guarded {
            val result=JSONObject(phoneCi.receiveJson(bytes))
            if(!result.isNull("definition")){phoneCi.verifySnapshotJson(snapshot);phonePort.prepareSnapshot(snapshot)}
            outgoing(result,phone)
        }},onState=state)
        try {
            phone.connect("127.0.0.1",host.localPort)
            assertTrue(connected.await(3,TimeUnit.SECONDS),failures.toString())
            assertTrue(host.sendUmpStream(hostCi.begin()))
            assertTrue(negotiated.await(3,TimeUnit.SECONDS),failures.toString());assertTrue(failures.isEmpty(),failures.toString())
            assertTrue(host.sendUmpStream(hostCi.sendDefinitionJson(definition)))
            assertTrue(prepared.await(3,TimeUnit.SECONDS),failures.toString());assertTrue(failures.isEmpty(),failures.toString())
            val event="""{"sequence":1,"kind":"NoteStart","voice_token":91,"lattice":{"nPer":0,"nGen":0},"sounding_pitch":{"frequency_hz":293.6647679174076},"strength":0.9,"expression":null,"snapshot_revision":1}"""
            assertTrue(phone.sendUmpStream(phonePort.encodeEvent(event)))
            assertTrue(noteReceived.await(3,TimeUnit.SECONDS),failures.toString());assertTrue(failures.isEmpty(),failures.toString())
            val note=notes.single {it.getString("kind")=="note_on"}
            assertEquals(0,note.getInt("n_per"));assertEquals(0,note.getInt("n_gen"));assertEquals(1,note.getInt("state_revision"))
            assertEquals(293.6647679174076,note.getDouble("frequency_hz"),0.0001)
        } finally {phone.close();host.close();phoneCi.close();hostCi.close();phonePort.close();hostPort.close()}
    }
}
