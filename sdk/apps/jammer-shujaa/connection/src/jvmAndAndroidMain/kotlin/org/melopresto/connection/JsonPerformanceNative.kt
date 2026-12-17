// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import org.json.JSONArray
import org.json.JSONObject

/** Binding function references keep the shared adapter independent of generated
 * package names and platform audio ownership. JSON here is a Rust DTO boundary. */
class NativeBridgeFunctions(
    val begin:()->ByteArray,
    val ci:(ByteArray)->String,
    val definition:(String)->ByteArray,
    val verify:(String)->Unit,
    val prepare:(String)->ByteArray,
    val encodeControl:(ByteArray)->ByteArray,
    val decodeControl:(ByteArray)->List<ByteArray>,
    val encodeEvent:(String)->ByteArray,
    val notes:(ByteArray)->String,
    val close:()->Unit,
    val verifyPrepared:(String,String)->Unit,
    val noteIndex:(Int,Int)->Int,
    val voiceCapacity:()->Int,
    val updateSnapshot:(String)->ByteArray,
)
class JsonPerformanceNative(
    private val bridge:NativeBridgeFunctions,
    private val prepareAudio:(String,String)->String={snapshot,_->snapshot},
    private val stopAudio:()->Unit={},
):PerformanceNative {
    override fun begin()=bridge.begin()
    override fun receiveCi(bytes:ByteArray):CiReceipt {
        val value=JSONObject(bridge.ci(bytes))
        val outgoing=value.getJSONArray("outgoing")
        return CiReceipt((0 until outgoing.length()).map {i->val packet=outgoing.getJSONArray(i);ByteArray(packet.length()){packet.getInt(it).toByte()}},value.getBoolean("profile_enabled"),value.getBoolean("definition_acknowledged"),value.getBoolean("restart_required"),if(value.isNull("diagnostic"))null else value.getString("diagnostic"))
    }
    override fun definition(snapshot:String)=bridge.definition(JSONObject(snapshot).getJSONObject("definition").toString())
    override fun verifyPrepared(requested:String,actual:String)=bridge.verifyPrepared(requested,actual)
    override fun verifyManifest(manifest:ByteArray)=PreparationRequirements.verify(manifest,bridge.noteIndex,bridge.voiceCapacity())
    override fun verifyProgram(program:String,manifest:ByteArray,snapshot:String):Int {
        val prepared=PreparedStateProgram(program)
        prepared.verify(manifest,snapshot,bridge.noteIndex,{candidate->bridge.verifyPrepared(candidate,candidate)},bridge.verifyPrepared)
        return prepared.commands.size
    }
    override fun prepare(snapshot:String,phone:Boolean,program:String):String {
        bridge.verify(snapshot)
        val actual=if(phone)prepareAudio(snapshot,program) else snapshot
        bridge.verify(actual);bridge.prepare(actual)
        return actual
    }
    override fun encodeControl(payload:ByteArray)=bridge.encodeControl(payload)
    override fun decodeControl(bytes:ByteArray)=bridge.decodeControl(bytes)
    override fun encodeEvent(event:String)=bridge.encodeEvent(event)
    override fun encodeSnapshot(snapshot:String):ByteArray {bridge.verify(snapshot);return bridge.updateSnapshot(snapshot)}
    override fun receiveEvents(bytes:ByteArray):List<ReceivedEvent> {
        val values=JSONArray(bridge.notes(bytes))
        return (0 until values.length()).mapNotNull {i->val note=values.getJSONObject(i)
            when(note.getString("kind")) {
                "note_on"->ReceivedNote(true,note.getInt("voice"),note.getInt("n_per"),note.getInt("n_gen"),note.getDouble("frequency_hz"),note.getLong("state_revision"))
                "note_off"->ReceivedNote(false,note.getInt("voice"))
                "tuning"->{val snapshot=note.getJSONObject("snapshot");ReceivedState(snapshot.toString(),note.getLong("state_revision"),snapshot.getLong("effective_sequence"))}
                else->throw IllegalArgumentException("Unknown native performance event")
            }
        }
    }
    override fun silence()=stopAudio()
    override fun close()=bridge.close()
}
