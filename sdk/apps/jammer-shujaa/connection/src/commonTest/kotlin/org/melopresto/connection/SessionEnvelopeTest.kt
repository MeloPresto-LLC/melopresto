// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import kotlin.test.*
class SessionEnvelopeTest {
    @Test fun exactEpochAndLongIdentifiersRoundTrip() {
        val message=SessionEnvelope(8,"0123456789abcdef0123456789abcdef",9_007_199_254_740_999L,"capture".encodeToByteArray())
        val decoded=SessionEnvelope.decode(message.encode())
        assertEquals(message.kind,decoded.kind);assertEquals(message.epoch,decoded.epoch)
        assertEquals(message.id,decoded.id);assertContentEquals(message.body,decoded.body)
        val damaged=message.encode().apply {this[4]=99}
        assertFailsWith<IllegalArgumentException> {SessionEnvelope.decode(damaged)}
        assertFailsWith<IllegalArgumentException> {SessionEnvelope.decode(message.encode().apply {this[4]=1})}
    }
    @Test fun routeAwareSessionRejectsPeersWithoutRouteReceipts() {
        val message=SessionEnvelope(1,"a".repeat(32),1,byteArrayOf())
        assertEquals(6,message.encode()[4].toInt())
        for(version in 1..5)assertFailsWith<IllegalArgumentException> {SessionEnvelope.decode(message.encode().apply {this[4]=version.toByte()})}
    }
    @Test fun aKeyChangeIntervalTravelsAsOneNonNegativeNumber() {
        assertEquals(0L,ReferenceInterval.code(null));assertNull(ReferenceInterval.fromCode(0))
        for(interval in listOf(ReferenceInterval(0,0),ReferenceInterval(0,1),ReferenceInterval(-1,2),ReferenceInterval(1,-2),ReferenceInterval(-32768,32767),ReferenceInterval(32767,-32768))) {
            val code=ReferenceInterval.code(interval)
            assertTrue(code>0);assertEquals(interval,ReferenceInterval.fromCode(code))
        }
        assertFailsWith<IllegalArgumentException> {ReferenceInterval(32768,0)}
        assertFailsWith<IllegalArgumentException> {ReferenceInterval(0,-32769)}
        assertFailsWith<IllegalArgumentException> {ReferenceInterval.fromCode(-1)}
        assertFailsWith<IllegalArgumentException> {ReferenceInterval.fromCode(1L+(1L shl 32))}
    }
    @Test fun staleEpochAndConflictingRetryCannotApplyControlTwice() {
        val epoch="a".repeat(32);val inbox=SessionInbox(epoch)
        val command=SessionEnvelope(4,epoch,1,byteArrayOf(1,2))
        assertTrue(inbox.accept(command));assertFalse(inbox.accept(command))
        assertFailsWith<IllegalArgumentException> {inbox.accept(command.copy(body=byteArrayOf(9)))}
        assertFailsWith<IllegalArgumentException> {inbox.accept(command.copy(epoch="b".repeat(32),id=2))}
        assertTrue(inbox.accept(command.copy(id=2)))
    }
}
