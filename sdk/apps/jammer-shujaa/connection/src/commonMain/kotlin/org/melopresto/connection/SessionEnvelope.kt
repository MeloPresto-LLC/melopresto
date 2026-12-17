// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection

/** SDK session control, carried inside genuine SysEx8 alongside native MIDI
 * performance messages. Musical note identity never travels in this envelope.
 * Version 6 adds, to the capture message that precedes a tuning state, the
 * lattice interval of a key change the jammist made by hand. */
data class SessionEnvelope(val kind:Int,val epoch:String,val id:Long,val body:ByteArray) {
    init {
        require(kind in 1..11 && epoch.matches(Regex("[a-f0-9]{32}")) && id>0 && body.size<=32768)
    }
    fun encode():ByteArray {
        val bytes=ByteArray(32+body.size)
        byteArrayOf(0,0x7d,0x7f,0x53,6,kind.toByte(),0,0).copyInto(bytes)
        for(i in 0 until 16)bytes[8+i]=epoch.substring(i*2,i*2+2).toInt(16).toByte()
        for(i in 0 until 8)bytes[24+i]=(id ushr (56-8*i)).toByte()
        body.copyInto(bytes,32)
        return bytes
    }
    companion object {
        const val HELLO=1
        const val CLOCK_REQUEST=2
        const val CLOCK_REPLY=3
        const val PREPARE=4
        const val PREPARED=5
        const val START=6
        const val PAUSE=7
        const val NOTE_TIME=8
        const val HELD=9
        const val ACK=10
        const val GESTURE=11
        fun decode(bytes:ByteArray):SessionEnvelope {
            require(bytes.size in 32..32800 && bytes.copyOfRange(0,5).contentEquals(byteArrayOf(0,0x7d,0x7f,0x53,6)) && bytes[6].toInt()==0 && bytes[7].toInt()==0) {"Phone and game session versions differ; update both applications"}
            val epoch=bytes.copyOfRange(8,24).joinToString("") {(it.toInt() and 255).toString(16).padStart(2,'0')}
            var id=0L
            for(i in 24..31)id=(id shl 8) or (bytes[i].toLong() and 255)
            return SessionEnvelope(bytes[5].toInt() and 255,epoch,id,bytes.copyOfRange(32,bytes.size))
        }
    }
}

/** Request replay protection is independent of the Network MIDI sequence. */
class SessionInbox(private val epoch:String) {
    private val recent=linkedMapOf<Long,ByteArray>()
    private var latest=0L
    fun accept(message:SessionEnvelope):Boolean {
        require(message.epoch==epoch) {"Message belongs to a previous song session"}
        val bytes=message.encode()
        recent[message.id]?.let {require(it.contentEquals(bytes)) {"Conflicting session retry"};return false}
        require(message.id>latest) {"Session request history expired; reconnect"}
        latest=message.id;recent[message.id]=bytes
        if(recent.size>128)recent.remove(recent.keys.first())
        return true
    }
}
