// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import kotlin.test.*
class NetworkMidiTest {
    @Test fun standardSignatureBigEndianAndNoteOnEnvelope() {
        val bytes = NetworkMidi.encode(listOf(MidiCommand(0xff,0x0023,byteArrayOf(0x40,0x90.toByte(),0x3c,0,0x80.toByte(),0,0,0))))
        assertContentEquals(byteArrayOf(0x4d,0x49,0x44,0x49,0xff.toByte(),2,0,0x23,0x40,0x90.toByte(),0x3c,0,0x80.toByte(),0,0,0),bytes)
        assertEquals(0x23,NetworkMidi.decode(bytes).single().data)
    }
    @Test fun malformedLengthCannotBecomePartialNote() {
        assertFails { NetworkMidi.decode(byteArrayOf(0x4d,0x49,0x44,0x49,0xff.toByte(),2,0,0,0x40)) }
        assertFails { NetworkMidi.encode(listOf(MidiCommand(0xff,0,byteArrayOf(0x40,0x90.toByte(),60,0)))) }
    }
    @Test fun lossDuplicateAndReorderRecoverExactlyOnce() {
        val receiver = UmpSequenceReceiver()
        val zero = MidiCommand(0xff,0,byteArrayOf(0x00,0,0,0))
        val one = zero.copy(data=1)
        val two = zero.copy(data=2)
        assertEquals(1,receiver.accept(zero,0).size)
        assertEquals(0,receiver.accept(two,1).size)
        assertEquals(2,receiver.accept(one,2).size)
        assertEquals(0,receiver.accept(two,3).size)
        assertFalse(receiver.hasGap)
    }
    @Test fun sequenceWrapsAndUnrecoverableGapIsVisible() {
        val receiver = UmpSequenceReceiver()
        for (i in 0..65536) assertEquals(1,receiver.accept(MidiCommand(0xff,i and 65535,byteArrayOf()),i.toLong()).size)
        receiver.accept(MidiCommand(0xff,3,byteArrayOf()),65537)
        assertTrue(receiver.gapExpired(65600))
    }
}

class UmpStreamTest {
    @kotlin.test.Test fun chunksOnlyBetweenCompletePackets() {
        val message=byteArrayOf(0x50,0x0e,0,0,0,0,0,0,0,0,0,0,0,0,0,0)
        val stream=ByteArray(16*37) {message[it%16]}
        val chunks=NetworkMidi.splitUmpStream(stream)
        kotlin.test.assertEquals(listOf(256,256,80),chunks.map {it.size})
        kotlin.test.assertContentEquals(stream,chunks.fold(byteArrayOf()) {a,b->a+b})
        kotlin.test.assertFailsWith<IllegalArgumentException> {NetworkMidi.splitUmpStream(stream.copyOf(stream.size-4))}
    }
}
