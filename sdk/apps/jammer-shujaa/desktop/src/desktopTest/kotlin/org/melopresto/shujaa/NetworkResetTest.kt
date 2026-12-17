// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.melopresto.connection.*
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetSocketAddress
import java.net.SocketTimeoutException
import kotlin.test.*

class NetworkResetTest {
    @Test fun lostResetReplyRepeatsWithoutSendingNotesAndRequiresSequenceZero() {
        val states=LinkedBlockingQueue<String>();val notes=LinkedBlockingQueue<ByteArray>()
        NetworkMidiEndpoint("Game","game",true,onUmp={bytes,_->notes.add(bytes)},onState={states.add(it)}).use {host->
            DatagramSocket().use {phone->
                phone.soTimeout=100
                val destination=InetSocketAddress("127.0.0.1",host.localPort)
                fun send(command:MidiCommand) {val bytes=NetworkMidi.encode(listOf(command));phone.send(DatagramPacket(bytes,bytes.size,destination))}
                fun until(code:Int,forbidNotes:Boolean=false):MidiCommand {
                    val deadline=System.nanoTime()+3_000_000_000
                    val buffer=ByteArray(2048)
                    while(System.nanoTime()<deadline) {
                        val packet=DatagramPacket(buffer,buffer.size)
                        try {phone.receive(packet)}catch(_:SocketTimeoutException){continue}
                        for(command in NetworkMidi.decode(packet.data.copyOf(packet.length))) {
                            if(forbidNotes)assertNotEquals(0xff,command.code,"No UMP data while awaiting reset reply")
                            if(command.code==code)return command
                        }
                    }
                    fail("Expected network command $code")
                }
                send(NetworkMidi.invitation(0x01,"Phone","phone"));until(0x10)
                assertEquals("Connected",states.poll(2,TimeUnit.SECONDS))
                host.resetSession();until(0x82)
                val first=System.nanoTime();until(0x82,true)
                assertTrue(System.nanoTime()-first>=300_000_000,"Reset retry must not busy-loop")
                val note=byteArrayOf(0x40,0x90.toByte(),60,0,1,0,0,0)
                send(MidiCommand(0xff,0,note))
                assertNull(notes.poll(50,TimeUnit.MILLISECONDS),"Ignore UMP until reset reply")
                send(MidiCommand(0x83));until(0xff)
                send(MidiCommand(0xff,1,note));assertNull(notes.poll(50,TimeUnit.MILLISECONDS),"Wait for the new sequence-zero frontier")
                send(MidiCommand(0xff,0,note));assertContentEquals(note,notes.poll(2,TimeUnit.SECONDS))
            }
        }
    }
    @Test fun standardResetRetainsPortsAndRestartsBothPeersBeforeNewNotes() {
        val hostStates=LinkedBlockingQueue<String>();val phoneStates=LinkedBlockingQueue<String>()
        val notes=LinkedBlockingQueue<ByteArray>()
        NetworkMidiEndpoint("Game","game",true,onUmp={bytes,_->notes.add(bytes)},onState={hostStates.add(it)}).use {host->
            NetworkMidiEndpoint("Phone","phone",false,onUmp={_,_->},onState={phoneStates.add(it)}).use {phone->
                fun connected(states:LinkedBlockingQueue<String>) {
                    val deadline=System.nanoTime()+5_000_000_000
                    while(System.nanoTime()<deadline)if(states.poll(100,TimeUnit.MILLISECONDS)=="Connected")return
                    fail("Expected a fresh established session")
                }
                phone.connect("127.0.0.1",host.localPort);connected(hostStates);connected(phoneStates)
                val ports=host.localPort to phone.localPort
                val first=byteArrayOf(0x40,0x90.toByte(),60,0,1,0,0,0)
                assertTrue(phone.sendUmp(first));assertContentEquals(first,notes.poll(2,TimeUnit.SECONDS))
                host.resetSession();connected(hostStates);connected(phoneStates)
                assertEquals(ports,host.localPort to phone.localPort)
                val second=first.copyOf().also{it[2]=62}
                assertTrue(phone.sendUmp(second));assertContentEquals(second,notes.poll(2,TimeUnit.SECONDS))
                assertNull(notes.poll(50,TimeUnit.MILLISECONDS),"Old redundant packets must not become new notes")
            }
        }
    }
}
