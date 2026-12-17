// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.jammer
import android.content.Context
import android.os.Handler
import android.os.Looper
import org.json.JSONObject
import org.melopresto.connection.*
import org.melopresto.jammer.uniffi.*
import java.security.SecureRandom

/** The device byte of the native SysEx8 header the phone link sends and accepts (0x7F, all devices). */
private const val LINK_DEVICE:UByte=0x7fu
/** The Universal MIDI Packet group the phone link uses. */
private const val LINK_GROUP:UByte=0u
/** The per-note pitch-bend range of the phone link, in hundreds of cents. */
private const val LINK_PITCH_BEND_RANGE:UByte=96u
/** The SysEx8 stream the phone link sends its session payloads on. */
private const val LINK_SESSION_STREAM:UByte=0u
/** What the shared connection's note-index function returns when the 2032 note table holds no note at a lattice position. */
private const val NO_NOTE=-1

/** The release phone connection reads the real native audio performance queue. */
class PhoneGameController(
    context:Context,
    private val audio:JammerAudioEngine,
    private val onEndpoints:(List<PhoneMidiLink.Endpoint>)->Unit,
    private val onState:(String,Boolean)->Unit,
    private val onCommands:(List<StateCommand>)->Unit,
):AutoCloseable {
    private val main=Handler(Looper.getMainLooper())
    @Volatile private var closed=false
    private var session:PerformanceSession?=null
    private var startAt=Long.MAX_VALUE
    private var wasPlayable=false
    private var stateText="Choose your Mac"
    private var capturedSnapshot:String?=null
    private var preparedProgram:PreparedStateProgram?=null
    private var contextLabel=""
    private fun publish(text:String=stateText) {
        stateText=text
        val playable=session?.state==PerformanceSession.State.PLAYING && System.nanoTime()>=startAt
        wasPlayable=playable
        val displayed=if(contextLabel.isBlank())text else "$text\n$contextLabel"
        main.post {if(!closed)onState(displayed,playable)}
    }
    private val worker=SessionWorker(::tick) {session?.fail(it);publish(it)}
    private val link:PhoneMidiLink=PhoneMidiLink(context,onEndpoints,{state->worker.submit {
        if(state=="Connected") {
            session?.close();startAt=Long.MAX_VALUE;capturedSnapshot=null;preparedProgram=null;contextLabel=""
            main.post {if(!closed)onCommands(emptyList())}
            session=PerformanceSession(false,native(),System::nanoTime,send=link.sessionSender(),onState={publish(it)},onPrepared={capturedSnapshot=it},onStart={startAt=it},audioRoute={
                JSONObject().put("phone_instance",link.instance).put("phone_audio",JSONObject(audio.audioRouteJson()).put("build",android.os.Build.FINGERPRINT)).toString()
            })
            session?.connected()
        } else {session?.fail(state);publish(state)}
    }},{bytes,time->worker.submit {session?.receive(bytes,time)}})
    private fun native():PerformanceNative {
        val ci=MidiCiNegotiation.development(SecureRandom().nextInt(0x0fffff00).toUInt(),false)
        val port=NativeMidiPort(null,true,LINK_DEVICE,LINK_GROUP,LINK_PITCH_BEND_RANGE);val decoder=SessionSysex8Decoder()
        return JsonPerformanceNative(NativeBridgeFunctions(ci::begin,ci::receiveJson,ci::sendDefinitionJson,ci::verifySnapshotJson,port::prepareSnapshot,{payload->sessionSysex8Encode(payload,LINK_GROUP,LINK_SESSION_STREAM)},decoder::receive,port::encodeEvent,port::receiveUmp,{decoder.close();port.close();ci.close()},ci::verifyPreparedJson,{period,generator->dtf0NoteForPeriodGenerator(period,generator)?.toInt() ?: NO_NOTE},{port.voiceCapacity().toInt()},port::updateSnapshot),{snapshot,program->
            val prepared=PreparedStateProgram(program)
            val actual=audio.prepareSnapshotJson(snapshot,prepared.tuningBankJson,prepared.referenceIdentitiesJson)
            preparedProgram=prepared;contextLabel=prepared.initialLabel
            main.post {if(!closed)onCommands(prepared.commands)}
            actual
        },audio::allOff)
    }
    private fun tick() {
        val current=session ?: return
        current.tick()
        if(current.state==PerformanceSession.State.PLAYING) {
            val packet=JSONObject(checkNotNull(audio.takePerformanceJson()))
            check(!packet.getBoolean("reset_required")) {"Instrument reset or lost captured input; reconnect"}
            val events=packet.getJSONArray("events")
            for(i in 0 until events.length()) {
                val captured=events.getJSONObject(i);val event=captured.getJSONObject("event")
                if(event.getString("kind")=="Snapshot") {
                    val next=capturedRealtimeSnapshot(checkNotNull(capturedSnapshot),captured.getJSONObject("tuning").toString(),event.getLong("snapshot_revision").toULong(),event.getLong("sequence").toULong())
                    val index=if(captured.isNull("preset_index"))null else captured.getInt("preset_index")
                    index?.let{contextLabel=checkNotNull(preparedProgram?.commands?.getOrNull(it)){"Captured command is outside the prepared program"}.label}
                    // A state the sound accepted came from a prepared state or from a key change by a lattice interval; the game needs to know which.
                    val interval=if(captured.isNull("reference_interval"))null else captured.getJSONArray("reference_interval").let{ReferenceInterval(it.getInt(0),it.getInt(1))}
                    current.publishSnapshot(next,captured.getLong("captured_ns"),event.getLong("sequence"),index,interval);capturedSnapshot=next
                    publish()
                }else current.publish(event.toString(),captured.getLong("captured_ns"),event.getLong("sequence"))
            }
            current.drainedThrough(packet.optLong("through_ns",0))
        }
        val playable=current.state==PerformanceSession.State.PLAYING && System.nanoTime()>=startAt
        if(playable!=wasPlayable)publish()
    }
    fun connect(address:String,port:Int) {
        require(address.isNotBlank() && port in 1..65535)
        worker.submit {session?.close();session=null;startAt=Long.MAX_VALUE;audio.allOff();publish("Connecting to your Mac");link.connect(address,port)}
    }
    fun pause() {worker.submit {session?.pause();publish()}}
    override fun close() {
        if(closed)return
        closed=true;link.close();worker.close();session?.close();session=null
    }
}
