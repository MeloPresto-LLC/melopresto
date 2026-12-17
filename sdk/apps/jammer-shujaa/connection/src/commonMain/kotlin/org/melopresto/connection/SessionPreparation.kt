// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection

/** Transport framing only: musical state, manifest and program are opaque. */
class SessionPreparation(val snapshot:String,val manifest:ByteArray,val program:String,val route:String="") {
    fun encode():ByteArray {
        val text=snapshot.encodeToByteArray()
        val commands=program.encodeToByteArray()
        val device=route.encodeToByteArray()
        require(text.isNotEmpty() && manifest.isNotEmpty() && commands.isNotEmpty() && device.size<=8192 && text.size+manifest.size+commands.size+device.size+12<=32768)
        return ByteArray(12+text.size+manifest.size+commands.size+device.size).also {bytes->
            for(i in 0..3){bytes[i]=(text.size ushr(24-8*i)).toByte();bytes[4+i]=(manifest.size ushr(24-8*i)).toByte();bytes[8+i]=(commands.size ushr(24-8*i)).toByte()}
            text.copyInto(bytes,12);manifest.copyInto(bytes,12+text.size);commands.copyInto(bytes,12+text.size+manifest.size);device.copyInto(bytes,12+text.size+manifest.size+commands.size)
        }
    }
    companion object {
        fun decode(bytes:ByteArray):SessionPreparation {
            require(bytes.size in 15..32768)
            var size=0;var manifestSize=0;var programSize=0
            for(i in 0..3){size=(size shl 8) or (bytes[i].toInt() and 255);manifestSize=(manifestSize shl 8) or (bytes[4+i].toInt() and 255);programSize=(programSize shl 8) or (bytes[8+i].toInt() and 255)}
            val end=12L+size+manifestSize+programSize
            require(size>0 && manifestSize>0 && programSize>0 && end<=bytes.size && bytes.size-end<=8192)
            return SessionPreparation(bytes.copyOfRange(12,12+size).decodeToString(throwOnInvalidSequence=true),bytes.copyOfRange(12+size,12+size+manifestSize),bytes.copyOfRange(12+size+manifestSize,end.toInt()).decodeToString(throwOnInvalidSequence=true),bytes.copyOfRange(end.toInt(),bytes.size).decodeToString(throwOnInvalidSequence=true))
        }
    }
}
