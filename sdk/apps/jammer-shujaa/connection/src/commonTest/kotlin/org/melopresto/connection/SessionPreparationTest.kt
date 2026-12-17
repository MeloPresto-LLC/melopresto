// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import kotlin.test.*
class SessionPreparationTest {
    @Test fun routeReceiptIsDistinctFromProgramAndMalformedLengthsAreRejected() {
        val prepared=SessionPreparation("snapshot",byteArrayOf(1),"program","phone route π")
        assertEquals("phone route π",SessionPreparation.decode(prepared.encode()).route)
        for(size in listOf(0,Int.MAX_VALUE,-1)) {
            val invalid=prepared.encode();repeat(4){invalid[8+it]=(size ushr(24-8*it)).toByte()}
            assertFails{SessionPreparation.decode(invalid)}
        }
        assertEquals("",SessionPreparation.decode(SessionPreparation("s",byteArrayOf(1),"p").encode()).route)
    }
    @Test fun preparedProgramIsFramedSeparatelyAndCannotConsumeTheManifest() {
        val preparation=SessionPreparation("actual snapshot",byteArrayOf(1,2,3),"Do0 → Re0")
        val decoded=SessionPreparation.decode(preparation.encode())
        assertEquals(preparation.program,decoded.program)
        assertContentEquals(preparation.manifest,decoded.manifest)
        val invalid=preparation.encode();repeat(4){invalid[4+it]=0x7f}
        assertFails {SessionPreparation.decode(invalid)}
    }
    @Test fun preservesOpaqueManifestAndUtf8SnapshotExactly() {
        val manifest=byteArrayOf(0,127,-128,-1)
        val prepared=SessionPreparation("snapshot π",manifest,"program")
        val result=SessionPreparation.decode(prepared.encode())
        assertEquals(prepared.snapshot,result.snapshot)
        assertContentEquals(manifest,result.manifest)
    }
    @Test fun truncatedOversizedAndImpossibleLengthsFailBeforeNativePreparation() {
        assertFails {SessionPreparation("x",byteArrayOf(),"program").encode()}
        assertFails {SessionPreparation("x".repeat(32768),byteArrayOf(1),"program").encode()}
        for(bytes in listOf(byteArrayOf(),byteArrayOf(-1,-1,-1,-1,1,1),byteArrayOf(0,0,0,3,1,1),byteArrayOf(0,0,0,1,-1,1))) {
            assertFails {SessionPreparation.decode(bytes)}
        }
    }
}
