// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import kotlin.test.*
class UmpRouterTest {
    private fun packet(status:Int,family:Int=0x53)=ByteArray(16).also {it[0]=0x50;it[1]=((status shl 4) or 14).toByte();it[3]=0;it[4]=0x7d;it[5]=0x7f;it[6]=family.toByte()}
    @Test fun sameStreamRoutesCompleteFamiliesAndVoiceWithoutMixing() {
        val router=UmpRouter()
        assertTrue(router.receive(packet(1)).isEmpty())
        val session=router.receive(packet(3)).single()
        assertEquals(UmpRoute.SESSION,session.route);assertEquals(32,session.bytes.size)
        assertEquals(UmpRoute.NATIVE,router.receive(packet(0,0x4a)).single().route)
        val mixed=byteArrayOf(0x30,0,0,0,0,0,0,0)+byteArrayOf(0x40,0,0,0,0,0,0,0)
        assertEquals(listOf(UmpRoute.CI,UmpRoute.NATIVE),router.receive(mixed).map{it.route})
    }
    @Test fun fragmentedLostInterleavedUnsupportedAndOversizedMessagesFailClosed() {
        val router=UmpRouter()
        assertFailsWith<IllegalArgumentException>{router.receive(packet(3))}
        router.receive(packet(1))
        assertFailsWith<IllegalArgumentException>{router.receive(packet(1))}
        assertFailsWith<IllegalArgumentException>{router.receive(packet(0).also{it[2]=1})}
        assertFailsWith<IllegalArgumentException>{router.receive(packet(0,0x33))}
        router.receive(packet(1))
        assertFailsWith<IllegalArgumentException>{repeat(4096){router.receive(packet(2))}}
        assertEquals(UmpRoute.SESSION,router.receive(packet(0)).single().route)
    }
}
