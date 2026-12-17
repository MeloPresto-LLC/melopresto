// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.json.JSONObject
import org.melopresto.connection.*
import org.melopresto.shujaa.bindings.songStateProgram
import org.melopresto.shujaa.bindings.songManifest
import org.melopresto.shujaa.session.*
import java.util.UUID
import java.util.concurrent.CountDownLatch
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import kotlin.test.*

class PairedRetryTest {
    @Test fun pairedRetryDiscardsHeldVoicesAndOldBindingCannotPauseTheNewAttempt() {
        val song=checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()}
        val snapshot=org.melopresto.shujaa.bindings.songStateSnapshot(song,0u)
        val states=LinkedBlockingQueue<String>();val received=LinkedBlockingQueue<ReceivedNote>()
        var phoneSession:PerformanceSession?=null
        val silenced=AtomicInteger()
        val worker=SessionWorker({phoneSession?.tick()}){states.add("phone error: $it")}
        lateinit var phone:NetworkMidiEndpoint
        phone=NetworkMidiEndpoint("Phone","paired-test",false,onUmp={bytes,time->worker.submit{phoneSession?.receive(bytes,time)}},onState={text->worker.submit {
            if(text=="Connected") {
                phoneSession?.close()
                val native=desktopNative(false)
                val adapter=object:PerformanceNative by native {override fun silence(){silenced.incrementAndGet();native.silence()}}
                phoneSession=PerformanceSession(false,adapter,System::nanoTime,phone.sessionSender(),{states.add("phone: $it")})
                phoneSession?.connected()
            }
        }})
        val host=DesktopConnection{}
        try {
            val port=host.port
            fun prepare():Pair<DesktopConnection.Binding,CountDownLatch> {
                val ready=CountDownLatch(1)
                val manifest=songManifest(song,"easy","""{"speed_milli":1000,"practice":true}""",UUID.randomUUID().toString())
                val binding=host.bind(snapshot,manifest.encodeToByteArray(),songStateProgram(song,null),{state,text->states.add("host: $text");if(state==PerformanceSession.State.READY)ready.countDown()},{},{},{note,_,_->received.add(note)},{})
                return binding to ready
            }
            fun press(binding:DesktopConnection.Binding) {
                val start=System.nanoTime()+600_000_000
                binding.start(start)
                Thread.sleep(700)
                worker.submit {
                    val capture=System.nanoTime()
                    phoneSession?.publish(PerformanceSessionTest.event(1,true),capture,1)
                    phoneSession?.drainedThrough(capture)
                }
                assertEquals(true,received.poll(3,TimeUnit.SECONDS)?.on,states.toString())
            }
            val(first,ready)=prepare();phone.connect("127.0.0.1",port)
            assertTrue(ready.await(5,TimeUnit.SECONDS),states.toString());press(first)
            val(second,again)=prepare()
            assertTrue(again.await(5,TimeUnit.SECONDS),states.toString())
            assertEquals(port,host.port);assertTrue(silenced.get()>0)
            first.close() // A delayed disposal must not close the new binding.
            press(second)
            assertNull(received.poll(50,TimeUnit.MILLISECONDS))
            second.close()
        } finally {host.close();phone.close();worker.close();phoneSession?.close()}
    }
}
