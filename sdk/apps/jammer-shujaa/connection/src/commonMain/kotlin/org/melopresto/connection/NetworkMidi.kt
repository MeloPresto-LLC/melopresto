// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection

/** M2-124-UM v1.0: standard Network MIDI 2.0 framing, independent of musical policy. */
data class MidiCommand(val code: Int, val data: Int = 0, val payload: ByteArray = byteArrayOf())

object NetworkMidi {
    const val SERVICE_TYPE = "_midi2._udp.local."
    private val signature = byteArrayOf(0x4d,0x49,0x44,0x49)
    private val umpWords = intArrayOf(1,1,1,2,2,4,1,1,2,2,2,3,3,4,4,4)

    fun validateUmp(bytes: ByteArray) {
        require(bytes.size <= 256 && bytes.size % 4 == 0) { "UMP command exceeds 64 words or has partial word" }
        var offset = 0
        while (offset < bytes.size) {
            offset += umpWords[(bytes[offset].toInt() ushr 4) and 15] * 4
            require(offset <= bytes.size) { "A UMP message cannot span commands" }
        }
    }
    fun splitUmpStream(bytes:ByteArray):List<ByteArray> {
        require(bytes.isNotEmpty() && bytes.size<=65536 && bytes.size%4==0)
        val chunks=mutableListOf<ByteArray>()
        var start=0;var offset=0
        while(offset<bytes.size) {
            val length=umpWords[(bytes[offset].toInt() ushr 4) and 15]*4
            require(offset+length<=bytes.size) {"Truncated UMP stream"}
            if(offset+length-start>256) {chunks.add(bytes.copyOfRange(start,offset));start=offset}
            offset+=length
        }
        if(offset>start)chunks.add(bytes.copyOfRange(start,offset))
        return chunks
    }
    fun encode(commands: List<MidiCommand>): ByteArray {
        require(commands.isNotEmpty())
        val size = 4 + commands.sumOf { 4 + it.payload.size }
        require(size <= 1400) { "Network MIDI datagram must avoid fragmentation" }
        val bytes = ByteArray(size)
        signature.copyInto(bytes)
        var offset = 4
        commands.forEach { command ->
            require(command.code in 0..255 && command.data in 0..65535 && command.payload.size % 4 == 0 && command.payload.size <= 1020)
            if (command.code == 0xff) validateUmp(command.payload)
            bytes[offset] = command.code.toByte()
            bytes[offset+1] = (command.payload.size/4).toByte()
            bytes[offset+2] = (command.data ushr 8).toByte()
            bytes[offset+3] = command.data.toByte()
            command.payload.copyInto(bytes,offset+4)
            offset += 4+command.payload.size
        }
        return bytes
    }
    fun decode(bytes: ByteArray): List<MidiCommand> {
        require(bytes.size in 8..1400 && bytes.size % 4 == 0 && bytes.copyOfRange(0,4).contentEquals(signature)) { "Not a complete Network MIDI datagram" }
        val commands=mutableListOf<MidiCommand>()
        var offset=4
        while (offset<bytes.size) {
            require(offset+4<=bytes.size)
            val code=bytes[offset].toInt() and 255
            val length=(bytes[offset+1].toInt() and 255)*4
            val data=((bytes[offset+2].toInt() and 255) shl 8) or (bytes[offset+3].toInt() and 255)
            require(offset+4+length<=bytes.size) { "Truncated Network MIDI command" }
            val payload=bytes.copyOfRange(offset+4,offset+4+length)
            if (code==0xff) validateUmp(payload)
            commands.add(MidiCommand(code,data,payload))
            offset += 4+length
        }
        return commands
    }
    fun invitation(code: Int, name: String, productInstance: String): MidiCommand {
        require(code==0x01 || code==0x10)
        val nameBytes=name.encodeToByteArray()
        val instanceBytes=productInstance.encodeToByteArray()
        require(nameBytes.size in 1..98 && !name.contains('\u0000'))
        require(instanceBytes.size in 1..42 && productInstance.all { it.code in 32..126 })
        val nameWords=(nameBytes.size+3)/4
        val instanceWords=(instanceBytes.size+3)/4
        val payload=ByteArray((nameWords+instanceWords)*4)
        nameBytes.copyInto(payload)
        instanceBytes.copyInto(payload,nameWords*4)
        return MidiCommand(code,nameWords shl 8,payload)
    }
    fun endpoint(command: MidiCommand): Pair<String,String> {
        val nameBytes=(command.data ushr 8)*4
        require(nameBytes in 4..100 && command.payload.size in (nameBytes+4)..144)
        fun string(bytes:ByteArray):String {
            val nul=bytes.indexOf(0).let { if(it<0) bytes.size else it }
            require(bytes.drop(nul).all { it.toInt()==0 })
            return bytes.copyOfRange(0,nul).decodeToString(throwOnInvalidSequence=true)
        }
        val name=string(command.payload.copyOfRange(0,nameBytes))
        val instance=string(command.payload.copyOfRange(nameBytes,command.payload.size))
        require(name.encodeToByteArray().size in 1..98 && instance.length in 1..42 && instance.all{it.code in 32..126})
        return name to instance
    }
}

/** The previous two commands are repeated for forward error correction. */
class UmpSequenceSender {
    private var sequence=0
    private val history=ArrayDeque<MidiCommand>()
    fun reset(){sequence=0;history.clear()}
    fun encode(payload:ByteArray):ByteArray {
        NetworkMidi.validateUmp(payload)
        val command=MidiCommand(0xff,sequence,payload)
        val bytes=NetworkMidi.encode(history.toList()+command)
        sequence=(sequence+1) and 65535
        history.addLast(command)
        while(history.size>2)history.removeFirst()
        return bytes
    }
}

/** Bounded ordered delivery shared by native phone and desktop; 16-bit wrap-safe. */
class UmpSequenceReceiver {
    private var next=0
    private val pending=mutableMapOf<Int,MidiCommand>()
    private val recent=linkedMapOf<Int,ByteArray>()
    private var gapSince:Long?=null
    val hasGap get()=gapSince!=null
    fun reset() { next=0; pending.clear(); recent.clear(); gapSince=null }
    fun gapExpired(nowMs:Long)=gapSince?.let { nowMs-it>=50 } ?: false
    fun accept(command:MidiCommand,nowMs:Long):List<ByteArray> {
        require(command.code==0xff)
        NetworkMidi.validateUmp(command.payload)
        val distance=(command.data-next) and 65535
        if (distance>=32768) {
            recent[command.data]?.let {require(it.contentEquals(command.payload)) {"Conflicting duplicate UMP command"}}
            return emptyList()
        }
        require(distance<=256) { "Network MIDI recovery window exceeded" }
        pending[command.data]?.let {require(it.payload.contentEquals(command.payload))}
        pending[command.data]=command
        val delivered=mutableListOf<ByteArray>()
        while (true) {
            val packet=pending.remove(next) ?: break
            delivered.add(packet.payload)
            recent[next]=packet.payload
            if(recent.size>256) recent.remove(recent.keys.first())
            next=(next+1) and 65535
        }
        gapSince=if(pending.isEmpty()) null else gapSince ?: nowMs
        return delivered
    }
}
