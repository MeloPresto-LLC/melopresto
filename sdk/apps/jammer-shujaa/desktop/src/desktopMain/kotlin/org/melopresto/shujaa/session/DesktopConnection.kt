// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.session
import org.melopresto.connection.*
import org.melopresto.shujaa.platform.MidiDiscovery
import java.util.UUID
import java.util.concurrent.atomic.AtomicBoolean

/** A paired socket outlives individual playback generations. Every binding
 * negotiates a new native session; callbacks and commands carry its token. */
class DesktopConnection(private val onAddresses:(List<String>)->Unit):AutoCloseable {
    private val closed=AtomicBoolean(false)
    private data class Preparation(val token:Any,val snapshot:String,val manifest:ByteArray,val program:String,
        val state:(PerformanceSession.State,String)->Unit,val prepared:(String)->Unit,
        val start:(Long)->Unit,val note:(ReceivedNote,Long,Long)->Unit,val watermark:(Long)->Unit,val stateChange:(ReceivedState,Long,Long)->Unit,val route:(String)->Unit)
    private var preparation:Preparation?=null
    private var session:PerformanceSession?=null
    private var discovery:MidiDiscovery?=null
    private val instance=UUID.randomUUID().toString()
    private val worker=SessionWorker({session?.tick()}){session?.fail(it)}
    private val midi=NetworkMidiEndpoint("Jammer Shujaa",instance,true,onUmp={bytes,time->worker.submit{session?.receive(bytes,time)}},onState={text->worker.submit {
        when(text) {
            "Connected" -> freshSession()
            "Resetting session" -> {session?.close();session=null;preparation?.state?.invoke(PerformanceSession.State.CONNECTING,"Preparing another attempt on the paired phone")}
            else -> {session?.fail(text);preparation?.state?.invoke(session?.state ?: PerformanceSession.State.CONNECTING,text)}
        }
    }})
    private fun freshSession() {
        session?.close();session=null
        val current=preparation ?: return
        val fresh=PerformanceSession(true,desktopNative(),System::nanoTime,midi.sessionSender(),
            {if(preparation?.token===current.token)current.state(session?.state ?: PerformanceSession.State.NEGOTIATING,it)},
            current.prepared,current.start,current.note,current.watermark,current.stateChange,onRoute=current.route)
        session=fresh
        fresh.selectSong(current.snapshot,UUID.randomUUID().toString().replace("-",""),current.manifest,current.program);fresh.connected()
    }
    val port get()=midi.localPort
    init {
        Thread({
            val result=runCatching {MidiDiscovery("Jammer Shujaa",port,instance)}
            synchronized(this) {
                result.onSuccess {if(closed.get())it.close() else {discovery=it;onAddresses(it.addresses)}}
                    .onFailure {if(!closed.get())onAddresses(listOf("Manual connection port $port; discovery unavailable"))}
            }
        },"Jammer Shujaa discovery").apply {isDaemon=true;start()}
    }
    fun bind(snapshot:String,manifest:ByteArray,program:String,onState:(PerformanceSession.State,String)->Unit,
        onPrepared:(String)->Unit,onStart:(Long)->Unit,onNote:(ReceivedNote,Long,Long)->Unit,onWatermark:(Long)->Unit,onStateChange:(ReceivedState,Long,Long)->Unit={_,_,_->error("Live state is not enabled")},onRoute:(String)->Unit={}):Binding {
        check(!closed.get())
        val token=Any()
        worker.submit {
            session?.close();session=null
            preparation=Preparation(token,snapshot,manifest.copyOf(),program,onState,onPrepared,onStart,onNote,onWatermark,onStateChange,onRoute)
            if(midi.isConnected)midi.resetSession()
        }
        return Binding(token)
    }
    inner class Binding internal constructor(private val token:Any):AutoCloseable {
        val port get()=this@DesktopConnection.port
        fun start(atNs:Long) {worker.submit {if(preparation?.token===token)session?.start(atNs)}}
        fun pause() {worker.submit {if(preparation?.token===token)session?.pause()}}
        override fun close() {worker.submit {
            if(preparation?.token===token) {session?.pause();session?.close();session=null;preparation=null}
        }}
    }
    override fun close() {
        if(!closed.compareAndSet(false,true))return
        midi.close();worker.close();session?.close();session=null;preparation=null
        synchronized(this) {discovery?.close();discovery=null}
    }
}
