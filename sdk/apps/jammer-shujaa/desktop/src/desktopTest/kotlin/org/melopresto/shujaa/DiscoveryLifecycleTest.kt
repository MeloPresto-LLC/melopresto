// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.melopresto.shujaa.platform.MidiDiscovery
import java.util.UUID
import java.util.concurrent.CyclicBarrier
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import javax.jmdns.JmDNS
import javax.jmdns.impl.JmDNSImpl
import org.melopresto.shujaa.platform.DiscoveryTimers
import kotlin.test.*
class DiscoveryLifecycleTest {
    @Test fun concurrentStarterRequestsShareTimersAndLateRequestsStayClosed() {
        DiscoveryTimers.install()
        val dns=JmDNS.create(java.net.InetAddress.getLoopbackAddress(),UUID.randomUUID().toString()) as JmDNSImpl
        val workers=Executors.newFixedThreadPool(16)
        try {
            val barrier=CyclicBarrier(16)
            val results=(1..16).map {workers.submit<Any> {barrier.await();DiscoveryTimers.starter(dns)}}.map {it.get(5,TimeUnit.SECONDS)}
            assertTrue(results.all {it===results[0]})
        } finally {workers.shutdownNow();dns.close()}
        DiscoveryTimers.starter(dns).startReaper()
        Thread.getAllStackTraces().keys.filter {it.isAlive && it.name.contains(dns.name)}.forEach {it.join(2000)}
        assertTrue(Thread.getAllStackTraces().keys.none {it.isAlive && it.name.contains(dns.name)})
    }
    @Test fun closingDiscoveryLeavesNoTimersOrSocketThreads() {
        val id=UUID.randomUUID().toString()
        val discovery=MidiDiscovery("Jammer Shujaa lifecycle test",53219,id)
        discovery.close()
        Thread.getAllStackTraces().keys.filter {it.isAlive && it.name.contains(id)}.forEach {it.join(2000)}
        val leaked=Thread.getAllStackTraces().keys.filter {it.isAlive && it.name.contains(id)}
        assertTrue(leaked.isEmpty(),"Discovery retained threads: ${leaked.map{it.name}}")
    }
}
