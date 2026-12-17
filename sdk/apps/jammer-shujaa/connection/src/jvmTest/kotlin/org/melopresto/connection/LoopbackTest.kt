// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.CopyOnWriteArrayList
import kotlin.test.*
class LoopbackTest {
    @Test fun oldApplicationSenderCannotCrossAStandardSessionReset() {
        val initial=CountDownLatch(2);val reset=CountDownLatch(2)
        val connections=java.util.concurrent.atomic.AtomicInteger()
        val received=CountDownLatch(1);val packets=CopyOnWriteArrayList<ByteArray>()
        val report:(String)->Unit={if(it=="Connected"){if(connections.incrementAndGet()<=2)initial.countDown() else reset.countDown()}}
        val host=NetworkMidiEndpoint("Host lease test","host-lease",true,onUmp={bytes,_->packets.add(bytes);received.countDown()},onState=report)
        val phone=NetworkMidiEndpoint("Phone lease test","phone-lease",false,onUmp={_,_->},onState=report)
        try {
            phone.connect("127.0.0.1",host.localPort);assertTrue(initial.await(3,TimeUnit.SECONDS))
            val stale=phone.sessionSender()
            host.resetSession();assertTrue(reset.await(3,TimeUnit.SECONDS))
            val ump=byteArrayOf(0x40,0x90.toByte(),62,1,0x80.toByte(),0,0,1)
            assertFalse(stale(ump),"A delayed old session must lose its send lease")
            assertTrue(phone.sessionSender()(ump));assertTrue(received.await(3,TimeUnit.SECONDS))
            assertEquals(1,packets.size);assertContentEquals(ump,packets.single())
        } finally {phone.close();host.close()}
    }
    @Test fun realUdpSessionCarriesUmpAndSuppressesRecoveryDuplicates() {
        val paired=CountDownLatch(2)
        val received=CountDownLatch(1)
        val packets=CopyOnWriteArrayList<ByteArray>()
        val states=CopyOnWriteArrayList<String>()
        val report:(String)->Unit={states.add(it);if(it=="Connected")paired.countDown()}
        val host=NetworkMidiEndpoint("Jammer Shujaa test","host-test",true,onUmp={p,_->packets.add(p);received.countDown()},onState=report)
        val client=NetworkMidiEndpoint("MeloPresto Jammer test","phone-test",false,onUmp={_,_->},onState=report)
        try {
            client.connect("127.0.0.1",host.localPort)
            assertTrue(paired.await(3,TimeUnit.SECONDS),states.toString())
            val ump=byteArrayOf(0x40,0x90.toByte(),62,1,0x80.toByte(),0,0,1)
            assertTrue(client.sendUmp(ump))
            assertTrue(received.await(3,TimeUnit.SECONDS),states.toString())
            Thread.sleep(60)
            assertEquals(1,packets.size)
            assertContentEquals(ump,packets.single())
        } finally {client.close();host.close()}
    }
}
