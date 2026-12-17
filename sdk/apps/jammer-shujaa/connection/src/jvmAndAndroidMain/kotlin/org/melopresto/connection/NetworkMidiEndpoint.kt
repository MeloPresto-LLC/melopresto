// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection

import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetSocketAddress
import java.net.SocketTimeoutException
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicLong

/** Portable JVM/Android socket adapter. Audio callbacks never touch this socket. */
class NetworkMidiEndpoint(
    private val name:String,
    private val instance:String,
    private val isHost:Boolean,
    port:Int=0,
    private val onUmp:(ByteArray,Long)->Unit,
    private val onState:(String)->Unit,
):AutoCloseable {
    private val socket=DatagramSocket(port).apply {soTimeout=5}
    val localPort get()=socket.localPort
    private val running=AtomicBoolean(true)
    private val tasks=ArrayBlockingQueue<()->Unit>(512)
    private data class Batch(val generation:Long,val chunks:List<ByteArray>)
    private val outgoing=ArrayBlockingQueue<Batch>(16)
    private val connectedFlag=AtomicBoolean(false)
    private val generation=AtomicLong(0)
    private val receiver=UmpSequenceReceiver()
    private val sender=UmpSequenceSender()
    private var peer:InetSocketAddress?=null
    private var connected=false
    private var lastReceived=0L
    private var lastSent=0L
    private var invitedAt=0L
    private var invitationStarted=0L
    private var gapReported=false
    private var resetStarted=0L
    private var resetSent=0L
    private var resetCompleted=0L
    private var waitingForZero=false
    private val worker=Thread(::loop,"MeloPresto Network MIDI 2").apply {isDaemon=true;start()}

    fun connect(address:String,port:Int) {
        require(!isHost && port in 1..65535)
        check(tasks.offer {
            leave("Reconnecting")
            peer=InetSocketAddress(address,port)
            invitationStarted=millis()
            invite()
        }) {"Connection command queue full"}
    }
    fun sendUmp(payload:ByteArray):Boolean {
        NetworkMidi.validateUmp(payload)
        return sendUmpStream(payload)
    }
    fun sendUmpStream(payload:ByteArray):Boolean {
        return sendForGeneration(payload,generation.get())
    }
    /** An application session keeps this lease for its entire lifetime. A
     * worker delayed across reset cannot inject old controls into the new UMP
     * sequence space, even before it receives the Connected notification. */
    fun sessionSender():(ByteArray)->Boolean {
        val lease=generation.get()
        return {payload->sendForGeneration(payload,lease)}
    }
    private fun sendForGeneration(payload:ByteArray,lease:Long):Boolean {
        if(lease!=generation.get())return false
        val chunks=NetworkMidi.splitUmpStream(payload)
        return running.get() && connectedFlag.get() && outgoing.offer(Batch(lease,chunks))
    }
    fun disconnect() { check(tasks.offer {leave("Disconnected")}) }
    val isConnected get()=connectedFlag.get()
    /** Standard Network MIDI 2.0 sections 6.11/6.12. Keep the paired socket,
     * flush old data, and establish a fresh application session after reply. */
    fun resetSession() {check(tasks.offer {
        check(connected && peer!=null) {"Connect the phone before preparing another attempt"}
        if(resetStarted==0L)beginReset()
    }) {"Connection command queue full"}}
    private fun millis()=System.nanoTime()/1_000_000
    private fun send(command:MidiCommand,to:InetSocketAddress?=peer) {
        if(to==null)return
        val bytes=NetworkMidi.encode(listOf(command))
        socket.send(DatagramPacket(bytes,bytes.size,to))
    }
    private fun invite() {
        send(NetworkMidi.invitation(0x01,name,instance))
        invitedAt=millis()
    }
    private fun establish() {
        generation.incrementAndGet()
        connected=true
        connectedFlag.set(true)
        receiver.reset();sender.reset();gapReported=false
        resetStarted=0;waitingForZero=false
        lastReceived=millis();lastSent=0
        onState("Connected")
    }
    private fun clear() {
        connectedFlag.set(false);generation.incrementAndGet()
        connected=false;peer=null;receiver.reset();sender.reset();outgoing.clear();gapReported=false
        resetStarted=0;resetCompleted=0;waitingForZero=false
    }
    private fun leave(reason:String,code:Int=0x0100) {
        if(peer!=null)send(MidiCommand(0xf0,code))
        clear()
        onState(reason)
    }
    private fun beginReset() {
        connectedFlag.set(false);generation.incrementAndGet();outgoing.clear()
        receiver.reset();sender.reset();gapReported=false;waitingForZero=true
        resetStarted=millis();resetSent=resetStarted
        send(MidiCommand(0x82));onState("Resetting session")
    }
    private fun finishReset(now:Long) {
        generation.incrementAndGet();outgoing.clear();receiver.reset();sender.reset()
        gapReported=false;waitingForZero=true;resetStarted=0;resetCompleted=now
        lastReceived=now;connectedFlag.set(true)
        // Sequence zero establishes the new receive frontier even if the
        // following application handshake is delayed on its own worker.
        data(byteArrayOf(),now);onState("Connected")
    }
    private fun data(payload:ByteArray,now:Long) {
        val bytes=sender.encode(payload)
        val destination=peer ?: return
        socket.send(DatagramPacket(bytes,bytes.size,destination))
        lastSent=now
    }
    private fun receive(command:MidiCommand,source:InetSocketAddress,now:Long) {
        if(command.code==0x20) {require(command.payload.size>=4);send(MidiCommand(0x21,payload=command.payload.copyOfRange(0,4)),source);return}
        if(command.code==0xf0) {
            send(MidiCommand(0xf1),source)
            if(source==peer){clear();onState("Disconnected")}
            return
        }
        if(command.code==0x01) {
            NetworkMidi.endpoint(command)
            if(!isHost) {send(MidiCommand(0x8f,0x0200,byteArrayOf(1,0,0,0)),source);return}
            if(peer!=null && peer!=source){send(MidiCommand(0xf0,0x4000),source);return}
            peer=source
            send(NetworkMidi.invitation(0x10,name,instance))
            if(!connected)establish()
            return
        }
        if(source!=peer)return
        lastReceived=now
        when(command.code) {
            0x10 -> {if(!isHost && !connected){NetworkMidi.endpoint(command);establish()}}
            0x11 -> if(!connected)onState("Waiting for the game to accept")
            0x12,0x13 -> leave("This endpoint requires authentication; select the Jammer Shujaa endpoint")
            0x82 -> {
                if(!connected){send(MidiCommand(0xf0,0x0500));return}
                require(command.payload.isEmpty() && command.data==0)
                send(MidiCommand(0x83))
                // Simultaneous reset requests each complete on their own reply.
                if(resetStarted==0L)finishReset(now)
            }
            0x83 -> {
                if(!connected){send(MidiCommand(0xf0,0x0500));return}
                require(command.payload.isEmpty() && command.data==0)
                if(resetStarted!=0L)finishReset(now)
                else if(resetCompleted==0L || now-resetCompleted>5000)beginReset()
            }
            0xff -> {
                if(!connected){send(MidiCommand(0xf0,0x0500));return}
                if(resetStarted!=0L)return
                if(waitingForZero) {if(command.data!=0)return;waitingForZero=false}
                receiver.accept(command,now).forEach {if(it.isNotEmpty())onUmp(it,System.nanoTime())}
                if(!receiver.hasGap)gapReported=false
            }
            0x80 -> {
                // Retransmit is optional; FEC is implemented. Report unsupported
                // retransmit rather than inventing missing packets.
                send(MidiCommand(0x81,0x0100,byteArrayOf(0,0,0,0)))
            }
            0x21,0xf1,0x8f -> Unit
            else -> send(MidiCommand(0x8f,0x0100,byteArrayOf(command.code.toByte(),(command.payload.size/4).toByte(),(command.data ushr 8).toByte(),command.data.toByte())))
        }
    }
    private fun loop() {
        val buffer=ByteArray(2048)
        while(running.get()) {
            try {
                while(true) (tasks.poll() ?: break).invoke()
                val packet=DatagramPacket(buffer,buffer.size)
                try {
                    socket.receive(packet)
                    val source=packet.socketAddress as InetSocketAddress
                    val commands=try{NetworkMidi.decode(packet.data.copyOfRange(packet.offset,packet.offset+packet.length))}catch(_:IllegalArgumentException){emptyList()}
                    commands.forEach {receive(it,source,millis())}
                } catch(_:SocketTimeoutException) { }
                val now=millis()
                if(connected) {
                    if(resetStarted!=0L) {
                        if(now-resetStarted>=5000)leave("Session reset timed out; reconnect the phone",0x0400)
                        else if(now-resetSent>=500){send(MidiCommand(0x82));resetSent=now}
                        continue
                    }
                    if(now-lastReceived>1000){leave("Connection lost; performance paused");continue}
                    if(receiver.gapExpired(now) && !gapReported){gapReported=true;leave("MIDI packet loss exceeded recovery budget; performance paused");continue}
                    var sent=0
                    while(sent<32){val batch=outgoing.poll() ?: break;if(batch.generation!=generation.get())continue;batch.chunks.forEach {data(it,now);sent++}}
                    if(now-lastSent>=10)data(byteArrayOf(),now)
                } else if(peer!=null && !isHost) {
                    if(now-invitationStarted>10000)leave("Connection timed out")
                    else if(now-invitedAt>=1000)invite()
                }
            } catch(error:Exception) {
                if(running.get()) {clear();onState("Connection stopped: ${error.message}")}
            }
        }
    }
    override fun close() {
        if(!running.getAndSet(false))return
        connectedFlag.set(false)
        socket.close()
        worker.join(1000)
        outgoing.clear();tasks.clear()
    }
}
