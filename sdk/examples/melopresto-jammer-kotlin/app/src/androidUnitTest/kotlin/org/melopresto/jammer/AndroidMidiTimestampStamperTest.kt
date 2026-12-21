// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import java.util.Collections
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertSame
import kotlin.test.assertTrue

class AndroidMidiTimestampStamperTest {
    private class FakeClock(var now: Long = 1_000_000_000L) {
        val sleeps = mutableListOf<Long>()
        fun sleep(nanos: Long) {
            sleeps += nanos
            now += nanos
        }
    }

    private data class EmittedPacket(
        val bytes: ByteArray,
        val offset: Int,
        val count: Int,
        val timestampNanos: Long,
    )

    @Test
    fun afterNoteOnDelayConstantIsThreeMilliseconds() {
        assertEquals(3_000_000L, AndroidMidiTimestampStamper.AfterNoteOnDelayNanos)
    }

    @Test
    fun afterNoteOnPacketIsStampedExactlyThreeMillisecondsAfterPrecedingPacket() {
        val clock = FakeClock(now = 5_000_000_000L)
        val stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now })

        val noteOnStamp = stamper.nextTimestamp(afterNoteOn = false)
        clock.now += 5_000L // 5 us later, still inside the same burst/block
        val bendStamp = stamper.nextTimestamp(afterNoteOn = true)

        assertEquals(5_000_000_000L, noteOnStamp)
        assertEquals(noteOnStamp + 3_000_000L, bendStamp)
    }

    @Test
    fun afterNoteOnPacketUsesCurrentClockWhenDelayAlreadyElapsed() {
        val clock = FakeClock(now = 5_000_000_000L)
        val stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now })

        val noteOnStamp = stamper.nextTimestamp(afterNoteOn = false)
        clock.now += 5_000_000L // 5 ms later (> 3 ms delay)
        val bendStamp = stamper.nextTimestamp(afterNoteOn = true)

        assertEquals(5_000_000_000L, noteOnStamp)
        assertEquals(5_005_000_000L, bendStamp)
    }

    @Test
    fun unmarkedPacketsKeepMonotonicNowBehaviorWithoutDelay() {
        val clock = FakeClock(now = 2_000_000_000L)
        val stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now })

        val first = stamper.nextTimestamp(afterNoteOn = false)
        val sameInstant = stamper.nextTimestamp(afterNoteOn = false)
        clock.now += 250_000L
        val advanced = stamper.nextTimestamp(afterNoteOn = false)
        clock.now -= 100_000L // Defensive check if clock source ever regresses
        val clamped = stamper.nextTimestamp(afterNoteOn = false)

        assertEquals(2_000_000_000L, first)
        assertEquals(2_000_000_000L, sameInstant)
        assertEquals(2_000_250_000L, advanced)
        assertEquals(2_000_250_000L, clamped)
    }

    @Test
    fun noteOffAndSubsequentBendsNeverPrecedeDelayedAfterNoteOnPacket() {
        val clock = FakeClock(now = 10_000_000_000L)
        val stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now })

        val noteOn = stamper.nextTimestamp(afterNoteOn = false)
        clock.now += 10_000L
        val initialBend = stamper.nextTimestamp(afterNoteOn = true)
        clock.now += 500_000L // 0.51 ms after note-on, before the 3 ms bend stamp
        val followUpBend = stamper.nextTimestamp(afterNoteOn = false)
        clock.now += 500_000L // 1.01 ms after note-on, still before the 3 ms bend stamp
        val noteOff = stamper.nextTimestamp(afterNoteOn = false)
        clock.now = 10_004_500_000L // Real time catches up past the 3 ms mark
        val laterPacket = stamper.nextTimestamp(afterNoteOn = false)

        assertEquals(10_000_000_000L, noteOn)
        assertEquals(10_003_000_000L, initialBend)
        assertEquals(10_003_000_000L, followUpBend)
        assertEquals(10_003_000_000L, noteOff)
        assertEquals(10_004_500_000L, laterPacket)
    }

    @Test
    fun rapidRetriggerOnSameChannelPreservesOrderAndThreeMillisecondSpacing() {
        val clock = FakeClock(now = 1_000_000_000L)
        val stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now })

        val noteOn1 = stamper.nextTimestamp(afterNoteOn = false)
        clock.now += 1_000L
        val bend1 = stamper.nextTimestamp(afterNoteOn = true)
        clock.now += 500_000L
        val noteOff1 = stamper.nextTimestamp(afterNoteOn = false)
        clock.now += 100_000L
        val noteOn2 = stamper.nextTimestamp(afterNoteOn = false)
        clock.now += 1_000L
        val bend2 = stamper.nextTimestamp(afterNoteOn = true)
        clock.now += 400_000L
        val noteOff2 = stamper.nextTimestamp(afterNoteOn = false)

        assertEquals(
            listOf(
                1_000_000_000L,
                1_003_000_000L,
                1_003_000_000L,
                1_003_000_000L,
                1_006_000_000L,
                1_006_000_000L,
            ),
            listOf(noteOn1, bend1, noteOff1, noteOn2, bend2, noteOff2),
        )
        assertEquals(3_000_000L, bend1 - noteOn1)
        assertEquals(3_000_000L, bend2 - noteOn2)
    }

    @Test
    fun consecutiveMarkedPacketsStepMonotonicallyByDelay() {
        val clock = FakeClock(now = 4_000_000_000L)
        val stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now })

        val noteOn = stamper.nextTimestamp(afterNoteOn = false)
        val marked1 = stamper.nextTimestamp(afterNoteOn = true)
        val marked2 = stamper.nextTimestamp(afterNoteOn = true)
        val marked3 = stamper.nextTimestamp(afterNoteOn = true)

        assertEquals(
            listOf(4_000_000_000L, 4_003_000_000L, 4_006_000_000L, 4_009_000_000L),
            listOf(noteOn, marked1, marked2, marked3),
        )
    }

    @Test
    fun chordWithAfterNoteOnBendsPreservesPerNoteSpacingAndGlobalOrder() {
        val clock = FakeClock(now = 7_000_000_000L)
        val stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now })

        val stamps = listOf(false, true, false, true, false, true).map { stamper.nextTimestamp(it) }
        assertEquals(
            listOf(
                7_000_000_000L,
                7_003_000_000L,
                7_003_000_000L,
                7_006_000_000L,
                7_006_000_000L,
                7_009_000_000L,
            ),
            stamps,
        )
        assertEquals(3_000_000L, stamps[1] - stamps[0])
        assertEquals(3_000_000L, stamps[3] - stamps[2])
        assertEquals(3_000_000L, stamps[5] - stamps[4])
    }

    @Test
    fun firstPacketEdgeCasesHandleNullLastZeroNegativeClockAndOverflow() {
        // First packet unmarked or marked returns now verbatim (no prior packet to offset from).
        assertEquals(123_456L, AndroidMidiTimestampStamper.steppedTimestamp(123_456L, null, afterNoteOn = false))
        assertEquals(123_456L, AndroidMidiTimestampStamper.steppedTimestamp(123_456L, null, afterNoteOn = true))
        assertEquals(0L, AndroidMidiTimestampStamper.steppedTimestamp(0L, null, afterNoteOn = false))
        assertEquals(0L, AndroidMidiTimestampStamper.steppedTimestamp(0L, null, afterNoteOn = true))
        assertEquals(-5_000_000L, AndroidMidiTimestampStamper.steppedTimestamp(-5_000_000L, null, afterNoteOn = false))
        assertEquals(-5_000_000L, AndroidMidiTimestampStamper.steppedTimestamp(-5_000_000L, null, afterNoteOn = true))

        // Zero and negative timestamps are valid prior stamps, not "unset" sentinels.
        val zeroClock = FakeClock(now = 0L)
        val zeroStamper = AndroidMidiTimestampStamper(nanoTime = { zeroClock.now })
        assertEquals(0L, zeroStamper.nextTimestamp(afterNoteOn = false))
        assertEquals(3_000_000L, zeroStamper.nextTimestamp(afterNoteOn = true))

        val negativeClock = FakeClock(now = -5_000_000L)
        val negativeStamper = AndroidMidiTimestampStamper(nanoTime = { negativeClock.now })
        assertEquals(-5_000_000L, negativeStamper.nextTimestamp(afterNoteOn = false))
        assertEquals(-2_000_000L, negativeStamper.nextTimestamp(afterNoteOn = true))

        // Saturation near Long.MAX_VALUE avoids signed wraparound.
        assertEquals(
            Long.MAX_VALUE,
            AndroidMidiTimestampStamper.steppedTimestamp(
                nowNanos = Long.MAX_VALUE - 1_000L,
                lastNanos = Long.MAX_VALUE - 1_000L,
                afterNoteOn = true,
            ),
        )

        // Negative delay is rejected.
        assertFailsWith<IllegalArgumentException> {
            AndroidMidiTimestampStamper.steppedTimestamp(1_000L, 1_000L, afterNoteOn = true, delayNanos = -1L)
        }
        assertFailsWith<IllegalArgumentException> {
            AndroidMidiTimestampStamper(afterNoteOnDelayNanos = -1L)
        }
    }

    @Test
    fun midi1PacedSinkStampsAfterNoteOnThreeMillisecondsAheadWithoutSleeping() {
        val clock = FakeClock(now = 3_000_000_000L)
        val emitted = mutableListOf<EmittedPacket>()
        val inner = StampedMidiPacketSink(
            transport = AndroidMidiTransport.MIDI1_BYTES,
            emit = { packet, offset, count, timestamp ->
                emitted += EmittedPacket(packet.copyOf(), offset, count, timestamp)
            },
            stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now }),
        )
        val paced = PacedMidiPacketSink(inner, nanoTime = { clock.now }, sleepNanos = clock::sleep)

        val noteOn = byteArrayOf(0x91.toByte(), 63, 102)
        val pitchBend = byteArrayOf(0xE1.toByte(), 0x20, 0x3F)
        val noteOff = byteArrayOf(0x81.toByte(), 63, 0)

        paced.send(noteOn, afterNoteOn = false)
        paced.send(pitchBend, afterNoteOn = true)
        clock.now += 200_000L
        paced.send(noteOff, afterNoteOn = false)

        assertTrue(clock.sleeps.isEmpty(), "normal note/bend/release traffic must not block the sender")
        assertEquals(3, emitted.size)
        assertContentEquals(noteOn, emitted[0].bytes)
        assertContentEquals(pitchBend, emitted[1].bytes)
        assertContentEquals(noteOff, emitted[2].bytes)
        assertEquals(3_000_000_000L, emitted[0].timestampNanos)
        assertEquals(3_003_000_000L, emitted[1].timestampNanos)
        assertEquals(3_003_000_000L, emitted[2].timestampNanos)
        assertEquals(2_800_000L, paced.nanosUntilSent(), "remaining time accounts for the future-stamped bend")
        clock.now += 2_800_000L
        assertEquals(0L, paced.nanosUntilSent())
    }

    @Test
    fun umpSinkAppliesThreeMillisecondAfterNoteOnStepWithoutCablePacingAndValidatesFraming() {
        val clock = FakeClock(now = 9_000_000_000L)
        val emitted = mutableListOf<EmittedPacket>()
        val umpSink = StampedMidiPacketSink(
            transport = AndroidMidiTransport.UMP,
            emit = { packet, offset, count, timestamp ->
                emitted += EmittedPacket(packet.copyOf(), offset, count, timestamp)
            },
            stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now }),
        )
        val destination = paceMidiDestination(umpSink, AndroidMidiTransport.UMP)
        assertSame(umpSink, destination, "UMP destinations bypass MIDI 1.0 cable pacing")

        val noteOn = byteArrayOf(0x40, 0x90.toByte(), 69, 0x00, 0xFF.toByte(), 0xFF.toByte(), 0x00, 0x00)
        val pitchAfterNoteOn = byteArrayOf(0x40, 0x01, 69, 0x03, 0x8B.toByte(), 0x00, 0x00, 0x00)
        val noteOff = byteArrayOf(0x40, 0x80.toByte(), 69, 0x00, 0x00, 0x00, 0x00, 0x00)

        destination.send(noteOn, afterNoteOn = false)
        destination.send(pitchAfterNoteOn, afterNoteOn = true)
        destination.send(noteOff, afterNoteOn = false)

        assertEquals(3, emitted.size)
        assertEquals(listOf(0, 0, 0), emitted.map { it.offset })
        assertEquals(listOf(8, 8, 8), emitted.map { it.count })
        assertContentEquals(noteOn, emitted[0].bytes)
        assertContentEquals(pitchAfterNoteOn, emitted[1].bytes)
        assertContentEquals(noteOff, emitted[2].bytes)
        assertEquals(
            listOf(9_000_000_000L, 9_003_000_000L, 9_003_000_000L),
            emitted.map { it.timestampNanos },
        )

        assertFailsWith<IllegalArgumentException> { destination.send(ByteArray(0)) }
        assertFailsWith<IllegalArgumentException> { destination.send(byteArrayOf(0x40, 0x90.toByte(), 69)) }
    }

    @Test
    fun jammerMidiPortOutputCloseWaitsForScheduledAfterNoteOnDelivery() {
        val clock = FakeClock(now = 6_000_000_000L)
        val events = mutableListOf<String>()
        val engine = object : MidiPortEngine {
            override fun openJson(
                name: String,
                version: String,
                route: String,
                transport: String,
                profilesJson: String,
                receiverJson: String,
            ): String = """{"mode":"Mpe","route":"mpe","profile":"dexed-1-midi-port","reason":"confirmed","setup":[],"receiver_in_effect":null,"receiver_decided_by":"user","receiver_stated":"{}","stored_receiver_not_used":null}"""

            override fun routesJson(
                name: String,
                version: String,
                route: String,
                transport: String,
                profilesJson: String,
            ): String = "[]"

            private var pumped = false
            override fun takeJson(): String {
                if (pumped) return "[]"
                pumped = true
                return """[{"bytes":[145,63,102],"after_note_on":false},{"bytes":[225,32,63],"after_note_on":true}]"""
            }

            override fun closeJson(): String = """[{"bytes":[129,63,0],"after_note_on":false}]"""
        }

        val inner = StampedMidiPacketSink(
            transport = AndroidMidiTransport.MIDI1_BYTES,
            emit = { packet, _, _, stamp ->
                val hex = packet.joinToString(" ") { "%02X".format(it.toInt() and 0xFF) }
                events += "$hex@$stamp"
            },
            onClose = { events += "close" },
            stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now }),
        )
        val paced = PacedMidiPacketSink(inner, nanoTime = { clock.now }, sleepNanos = clock::sleep)
        val waits = mutableListOf<Long>()
        val output = JammerMidiPortOutput(engine, waitNanos = { waits += it; events += "wait:$it" })

        output.connect(MidiPortTarget("Dexed", "1.1.0", "android-midi:1:MIDI1_BYTES", "MIDI1_BYTES"), "[]", "{}", paced)
        assertTrue(output.pump())
        output.close()

        assertEquals(
            listOf(
                "91 3F 66@6000000000",
                "E1 20 3F@6003000000",
                "81 3F 00@6003000000",
                "wait:3000000",
                "close",
            ),
            events,
        )
        assertEquals(listOf(3_000_000L), waits)
    }

    @Test
    fun obXfMidiPortProfileStampsAfterNoteOnBendThreeMillisecondsAheadOfNoteOn() {
        val clock = FakeClock(now = 8_000_000_000L)
        val events = mutableListOf<String>()
        val engine = object : MidiPortEngine {
            override fun openJson(
                name: String,
                version: String,
                route: String,
                transport: String,
                profilesJson: String,
                receiverJson: String,
            ): String = """{"mode":"Mpe","route":"mpe","profile":"ob-xf-nightly-midi-port","reason":"confirmed","setup":[],"receiver_in_effect":null,"receiver_decided_by":"user","receiver_stated":"{}","stored_receiver_not_used":null}"""

            override fun routesJson(
                name: String,
                version: String,
                route: String,
                transport: String,
                profilesJson: String,
            ): String = "[]"

            private var pumped = false
            override fun takeJson(): String {
                if (pumped) return "[]"
                pumped = true
                // OB-Xf ±12 ST Ri0 (-23.95c) on key 63 channel 2: Note On then Pitch Bend 0x5C 0x3E.
                return """[{"bytes":[145,63,102],"after_note_on":false},{"bytes":[225,92,62],"after_note_on":true}]"""
            }

            override fun closeJson(): String = """[{"bytes":[129,63,0],"after_note_on":false}]"""
        }

        val inner = StampedMidiPacketSink(
            transport = AndroidMidiTransport.MIDI1_BYTES,
            emit = { packet, _, _, stamp ->
                val hex = packet.joinToString(" ") { "%02X".format(it.toInt() and 0xFF) }
                events += "$hex@$stamp"
            },
            onClose = { events += "close" },
            stamper = AndroidMidiTimestampStamper(nanoTime = { clock.now }),
        )
        val paced = PacedMidiPacketSink(inner, nanoTime = { clock.now }, sleepNanos = clock::sleep)
        val output = JammerMidiPortOutput(engine, waitNanos = { })

        output.connect(MidiPortTarget("OB-Xf", "1.1.0", "android-midi:2:MIDI1_BYTES", "MIDI1_BYTES"), "[]", "{}", paced)
        assertTrue(output.pump())
        output.close()

        assertEquals(
            listOf(
                "91 3F 66@8000000000",
                "E1 5C 3E@8003000000",
                "81 3F 00@8003000000",
                "close",
            ),
            events,
        )
    }

    @Test
    fun concurrentSendsEmitStrictlyMonotonicTimestamps() {
        val emittedTimestamps = Collections.synchronizedList(mutableListOf<Long>())
        val sink = StampedMidiPacketSink(
            transport = AndroidMidiTransport.MIDI1_BYTES,
            emit = { _, _, _, timestamp -> emittedTimestamps += timestamp },
            stamper = AndroidMidiTimestampStamper(nanoTime = System::nanoTime),
        )
        val threadCount = 4
        val packetsPerThread = 250
        val startGate = CountDownLatch(1)
        val doneGate = CountDownLatch(threadCount)
        val threads = (0 until threadCount).map { threadIndex ->
            Thread {
                startGate.await(5, TimeUnit.SECONDS)
                val packet = byteArrayOf(0xE1.toByte(), threadIndex.toByte(), 64)
                for (i in 0 until packetsPerThread) {
                    sink.send(packet, afterNoteOn = (i % 5 == 0))
                }
                doneGate.countDown()
            }
        }
        threads.forEach(Thread::start)
        startGate.countDown()
        assertTrue(doneGate.await(10, TimeUnit.SECONDS), "concurrent sends must complete promptly")

        val snapshot = emittedTimestamps.toList()
        assertEquals(threadCount * packetsPerThread, snapshot.size)
        for (i in 1 until snapshot.size) {
            assertTrue(
                snapshot[i] >= snapshot[i - 1],
                "timestamp at index $i (${snapshot[i]}) preceded index ${i - 1} (${snapshot[i - 1]})",
            )
        }
    }
}
