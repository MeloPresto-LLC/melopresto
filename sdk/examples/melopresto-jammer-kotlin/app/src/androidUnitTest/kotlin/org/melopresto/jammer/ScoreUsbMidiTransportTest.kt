// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import java.io.IOException
import java.util.Base64
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/**
 * Covers Android USB-MIDI peripheral-port matching (stock AOSP and Samsung
 * One UI), automatic release of External MIDI's hold on port 0 before Score
 * USB opens it, automatic bounded recovery from transient port-0 contention,
 * and ensuring a port-open failure while the peripheral port is present never
 * misreports "USB mode is set to Charging".
 */
class ScoreUsbMidiTransportTest {
    @Test
    fun matchesStockAndroidsExactPeripheralPortName() {
        assertTrue(matchesUsbPeripheralPort(name = "USB Peripheral Port", product = null))
    }

    @Test
    fun matchesSamsungOneUisAndroidPrefixedPeripheralPortName() {
        assertTrue(matchesUsbPeripheralPort(name = "Android USB Peripheral Port", product = "USB Peripheral Port"))
    }

    @Test
    fun matchesByProductAloneCaseInsensitively() {
        assertTrue(matchesUsbPeripheralPort(name = "Some OEM MIDI Port", product = "usb peripheral port"))
    }

    @Test
    fun matchesByNameAloneWhenProductIsAbsent() {
        assertTrue(matchesUsbPeripheralPort(name = "android usb peripheral port", product = null))
    }

    @Test
    fun doesNotMatchUnrelatedMidiDevices() {
        assertFalse(matchesUsbPeripheralPort(name = "USB Audio", product = "USB Audio"))
        assertFalse(matchesUsbPeripheralPort(name = null, product = null))
        assertFalse(matchesUsbPeripheralPort(name = "Bluetooth MIDI", product = "Some Synth"))
    }

    @Test
    fun identityMatchesUsbPeripheralPortRecognisesStoredAndroidIdentities() {
        assertTrue(identityMatchesUsbPeripheralPort("midi:2|Android|USB Peripheral Port|Android USB Peripheral Port||MIDI1_BYTES|0"))
        assertTrue(identityMatchesUsbPeripheralPort("midi:2||USB Peripheral Port|OEM MIDI||MIDI1_BYTES|0"))
        assertFalse(identityMatchesUsbPeripheralPort("midi:1|Acme|Synth|Surge XT||MIDI1_BYTES|0"))
        assertFalse(identityMatchesUsbPeripheralPort("not-a-midi-identity"))
    }

    @Test
    fun acquisitionYieldsExternalMidiBeforeOpeningPort0SoOneTapSucceeds() {
        val log = mutableListOf<String>()
        var externalMidiHoldsPort0 = true
        val diagnostics = mutableListOf<String>()
        val opened = mutableListOf<String>()

        val acquisition = ScoreUsbPortAcquisition<String>(
            releaseExternalMidiPeripheralPort = {
                log += "yield"
                val wasHeld = externalMidiHoldsPort0
                externalMidiHoldsPort0 = false
                wasHeld
            },
            closeCurrentHandle = { log += "close-self" },
            openDeviceAndPorts = { deliver ->
                log += "open-port-0"
                if (externalMidiHoldsPort0) {
                    deliver(ScoreUsbPortOutcome.PortsBusy)
                } else {
                    deliver(ScoreUsbPortOutcome.Opened("port-0-handle"))
                }
            },
            scheduleRetry = { _, action -> action() },
            onOpened = { opened += it },
            onDiscardLateHandle = {},
            onDiagnostic = { diagnostics += it },
        )

        acquisition.acquire()

        assertEquals(listOf("close-self", "yield", "open-port-0"), log)
        assertEquals(listOf("port-0-handle"), opened)
        assertTrue(diagnostics.isEmpty(), "Automatic yield must resolve contention with zero error diagnostic")
    }

    @Test
    fun acquisitionRecoversAutomaticallyFromTransientPort0ContentionWithoutError() {
        var openAttempts = 0
        var yieldCalls = 0
        var scheduledDelayMs: Long? = null
        val diagnostics = mutableListOf<String>()
        val opened = mutableListOf<String>()

        val acquisition = ScoreUsbPortAcquisition<String>(
            releaseExternalMidiPeripheralPort = { yieldCalls += 1; true },
            closeCurrentHandle = {},
            openDeviceAndPorts = { deliver ->
                openAttempts += 1
                if (openAttempts == 1) {
                    deliver(ScoreUsbPortOutcome.PortsBusy)
                } else {
                    deliver(ScoreUsbPortOutcome.Opened("recovered-handle"))
                }
            },
            scheduleRetry = { delayMs, action ->
                scheduledDelayMs = delayMs
                action()
            },
            onOpened = { opened += it },
            onDiscardLateHandle = {},
            onDiagnostic = { diagnostics += it },
        )

        acquisition.acquire()

        assertEquals(2, openAttempts)
        assertEquals(2, yieldCalls)
        assertEquals(ScoreUsbPortAcquisition.PortBusyRetryDelayMs, scheduledDelayMs)
        assertEquals(listOf("recovered-handle"), opened)
        assertTrue(diagnostics.isEmpty(), "Transient port-0 contention must recover silently with no error")
    }

    @Test
    fun unrecoverablePort0ContentionNeverReportsUsbModeCharging() {
        var openAttempts = 0
        val diagnostics = mutableListOf<String>()

        val acquisition = ScoreUsbPortAcquisition<String>(
            releaseExternalMidiPeripheralPort = { false },
            closeCurrentHandle = {},
            openDeviceAndPorts = { deliver ->
                openAttempts += 1
                deliver(ScoreUsbPortOutcome.PortsBusy)
            },
            scheduleRetry = { _, action -> action() },
            onOpened = {},
            onDiscardLateHandle = {},
            onDiagnostic = { diagnostics += it },
        )

        acquisition.acquire()

        assertEquals(2, openAttempts)
        assertEquals(listOf(ScoreUsbPortAcquisition.DiagnosticPortBusy), diagnostics)
        assertFalse(
            diagnostics.any { it == "usbmidi.android-usb-mode-charging" },
            "Peripheral port present proves USB mode is MIDI, never Charging",
        )
    }

    @Test
    fun cancellingMidOpenDiscardsLateOpenedHandleWithoutActivating() {
        val pending = mutableListOf<(ScoreUsbPortOutcome<String>) -> Unit>()
        val opened = mutableListOf<String>()
        val discarded = mutableListOf<String>()

        val acquisition = ScoreUsbPortAcquisition<String>(
            releaseExternalMidiPeripheralPort = { false },
            closeCurrentHandle = {},
            openDeviceAndPorts = { deliver -> pending += deliver },
            scheduleRetry = { _, action -> action() },
            onOpened = { opened += it },
            onDiscardLateHandle = { discarded += it },
            onDiagnostic = {},
        )

        acquisition.acquire()
        acquisition.cancel()
        pending.single().invoke(ScoreUsbPortOutcome.Opened("stale-handle"))

        assertTrue(opened.isEmpty())
        assertEquals(listOf("stale-handle"), discarded)
    }

    @Test
    fun externalMidiChooserReleasesUsbPeripheralPortSynchronouslyWithoutErrorNotice() {
        val samsungPeripheral = MidiPortDestination(
            identity = "midi:2|Android|USB Peripheral Port|Android USB Peripheral Port||MIDI1_BYTES|0",
            deviceName = "Android USB Peripheral Port",
            portNumber = 0,
            portName = "",
            target = MidiPortTarget("Android USB Peripheral Port", "", "android-midi:7:MIDI1_BYTES", "MIDI1_BYTES"),
            productName = "USB Peripheral Port",
        )
        val nonPeripheral = MidiPortDestination(
            identity = "midi:1|Acme|Synth|Surge XT||MIDI1_BYTES|0",
            deviceName = "Surge XT",
            portNumber = 0,
            portName = "input",
            target = MidiPortTarget("Surge XT", "", "android-midi:8:MIDI1_BYTES", "MIDI1_BYTES"),
            productName = "Synth",
        )
        val keyValue = SimpleKeyValue()
        val store = OutputChoiceStore(keyValue)
        val closedSinks = mutableListOf<String>()
        var openSink: (() -> Unit)? = null

        val connector = object : MidiDestinationConnector {
            override fun destinations() = listOf(samsungPeripheral, nonPeripheral)
            override fun open(destination: MidiPortDestination, result: (Result<RealtimePacketSink>) -> Unit) {
                val sink = object : RealtimePacketSink {
                    override fun send(packet: ByteArray) {}
                    override fun close() { closedSinks += destination.deviceName }
                }
                openSink = { result(Result.success(sink)) }
                openSink?.invoke()
            }
        }
        val engine = object : MidiPortEngine {
            override fun openJson(name: String, version: String, route: String, transport: String, profilesJson: String, receiverJson: String): String =
                """{"mode":"LegacyMidi1Mpe","route":"mpe","profile":null,"reason":"test","receiver_in_effect":null,"receiver_decided_by":"default","receiver_stated":"","stored_receiver_not_used":null,"setup":[]}"""
            override fun routesJson(name: String, version: String, route: String, transport: String, profilesJson: String): String = "[]"
            override fun takeJson(): String = "[]"
            override fun closeJson(): String = "[]"
        }
        val chooser = JammerMidiDestinationChooser(
            engine = engine,
            connector = connector,
            store = store,
            profilesJson = { "[]" },
            startOutput = { _, _ -> },
        ).apply { refresh() }

        // Select Samsung's USB Peripheral Port as External MIDI destination.
        chooser.choose(samsungPeripheral.identity)
        assertEquals(samsungPeripheral.identity, chooser.state.chosen)
        assertTrue(closedSinks.isEmpty())

        // Score USB activates and asks External MIDI to yield the peripheral port.
        assertTrue(chooser.releaseUsbPeripheralPort())
        assertEquals(listOf("Android USB Peripheral Port"), closedSinks)
        assertNull(chooser.state.chosen)
        assertNull(store.midiDestination())
        assertNull(chooser.state.notice, "Automatic yield must not emit an error notice or toast")

        // Resuming after yield must not re-open the peripheral port behind Score USB's back.
        chooser.suspend()
        chooser.resume()
        assertNull(chooser.state.chosen)

        // Non-peripheral destinations are never disturbed when Score USB activates.
        chooser.choose(nonPeripheral.identity)
        assertFalse(chooser.releaseUsbPeripheralPort())
        assertEquals(nonPeripheral.identity, chooser.state.chosen)
    }

    @Test
    fun externalMidiChooserCancelsInFlightPeripheralPortOpenWhenYielding() {
        val stockPeripheral = MidiPortDestination(
            identity = "midi:2||USB Peripheral Port|USB Peripheral Port||MIDI1_BYTES|0",
            deviceName = "USB Peripheral Port",
            portNumber = 0,
            portName = "",
            target = MidiPortTarget("USB Peripheral Port", "", "android-midi:9:MIDI1_BYTES", "MIDI1_BYTES"),
            productName = "USB Peripheral Port",
        )
        val pendingCallbacks = mutableListOf<(Result<RealtimePacketSink>) -> Unit>()
        var lateSinkClosed = false
        val connector = object : MidiDestinationConnector {
            override fun destinations() = listOf(stockPeripheral)
            override fun open(destination: MidiPortDestination, result: (Result<RealtimePacketSink>) -> Unit) {
                pendingCallbacks += result
            }
        }
        val engine = object : MidiPortEngine {
            override fun openJson(name: String, version: String, route: String, transport: String, profilesJson: String, receiverJson: String): String =
                """{"mode":"LegacyMidi1Mpe","route":"mpe","profile":null,"reason":"test","receiver_in_effect":null,"receiver_decided_by":"default","receiver_stated":"","stored_receiver_not_used":null,"setup":[]}"""
            override fun routesJson(name: String, version: String, route: String, transport: String, profilesJson: String): String = "[]"
            override fun takeJson(): String = "[]"
            override fun closeJson(): String = "[]"
        }
        val chooser = JammerMidiDestinationChooser(
            engine = engine,
            connector = connector,
            store = OutputChoiceStore(SimpleKeyValue()),
            profilesJson = { "[]" },
            startOutput = { _, _ -> },
        ).apply { refresh() }

        chooser.choose(stockPeripheral.identity)
        assertEquals(1, pendingCallbacks.size)

        // Yield while External MIDI's openDevice callback is still in flight.
        assertTrue(chooser.releaseUsbPeripheralPort())
        assertNull(chooser.state.chosen)

        // When the late open callback arrives, the chooser must immediately close the sink.
        pendingCallbacks.single().invoke(
            Result.success(
                object : RealtimePacketSink {
                    override fun send(packet: ByteArray) {}
                    override fun close() { lateSinkClosed = true }
                },
            ),
        )
        assertTrue(lateSinkClosed)
        assertNull(chooser.state.chosen)
    }

    @Test
    fun pacingSessionStopsCleanlyOnIOExceptionFromClosedMidiInputPort() {
        val failureCount = AtomicInteger(0)
        val failureRef = AtomicReference<Throwable?>(null)
        val closeCount = AtomicInteger(0)
        val failureLatch = CountDownLatch(1)
        val uncaught = AtomicReference<Throwable?>(null)

        val session = ScoreUsbPacingSession(
            sender = object : ScoreUsbByteSender {
                override fun send(message: ByteArray) {
                    throw IOException("MidiInputPort is closed")
                }

                override fun close() {
                    closeCount.incrementAndGet()
                }
            },
            interMessageGapNanos = 0L,
            pollTimeoutMs = 20L,
            onSendFailure = { error ->
                failureRef.set(error)
                failureCount.incrementAndGet()
                failureLatch.countDown()
            },
        )
        assertTrue(session.enqueue(byteArrayOf(0xF0.toByte(), 0x7D, 0x4D, 0x50, 0xF7.toByte())))

        val worker = Thread({ session.runLoop() }, "ScoreUsbMidiPace-Test").apply {
            uncaughtExceptionHandler = Thread.UncaughtExceptionHandler { _, error -> uncaught.set(error) }
            start()
        }
        worker.join(2_000)

        assertFalse(worker.isAlive, "Pacing thread must exit cleanly after IOException")
        assertNull(uncaught.get(), "IOException on a closed MidiInputPort must never crash the pacing thread")
        assertTrue(failureLatch.await(1, TimeUnit.SECONDS))
        assertEquals(1, failureCount.get())
        assertTrue(failureRef.get() is IOException)
        assertTrue(session.isClosed)
        assertEquals(1, closeCount.get())
        assertFalse(session.enqueue(byteArrayOf(0xF0.toByte(), 0xF7.toByte())))
    }

    @Test
    fun pacingSessionStopsCleanlyOnIllegalStateException() {
        val failures = mutableListOf<Throwable>()
        val session = ScoreUsbPacingSession(
            sender = object : ScoreUsbByteSender {
                override fun send(message: ByteArray) {
                    throw IllegalStateException("port detached")
                }

                override fun close() {}
            },
            interMessageGapNanos = 0L,
            onSendFailure = { failures += it },
        )

        assertFalse(session.sendOne(byteArrayOf(0xF0.toByte(), 0xF7.toByte())))
        assertTrue(session.isClosed)
        assertEquals(1, failures.size)
        assertTrue(failures.single() is IllegalStateException)
    }

    @Test
    fun pacingSessionClosePreventsSendOnStalePortAcrossCheckAgainReopen() {
        val staleSends = AtomicInteger(0)
        val staleFailures = AtomicInteger(0)
        val staleSession = ScoreUsbPacingSession(
            sender = object : ScoreUsbByteSender {
                override fun send(message: ByteArray) {
                    staleSends.incrementAndGet()
                    throw IOException("MidiInputPort is closed")
                }

                override fun close() {}
            },
            interMessageGapNanos = 0L,
            pollTimeoutMs = 20L,
            onSendFailure = { staleFailures.incrementAndGet() },
        )

        val freshSent = mutableListOf<ByteArray>()
        val freshSession = ScoreUsbPacingSession(
            sender = object : ScoreUsbByteSender {
                override fun send(message: ByteArray) {
                    freshSent += message
                }

                override fun close() {}
            },
            interMessageGapNanos = 0L,
            pollTimeoutMs = 20L,
        )

        // Simulate "Check again" closing the stale session before opening the fresh session.
        staleSession.close()
        assertFalse(staleSession.sendOne(byteArrayOf(0xF0.toByte(), 0xF7.toByte())))
        assertEquals(0, staleSends.get(), "Closed session must not call send on the stale port")
        assertEquals(0, staleFailures.get(), "Deliberate close must not report a spontaneous port failure")

        val frame = byteArrayOf(0xF0.toByte(), 0x7D, 0x4D, 0x50, 0xF7.toByte())
        assertTrue(freshSession.sendOne(frame))
        assertEquals(1, freshSent.size)
        assertContentEquals(frame, freshSent.single())
        freshSession.close()
    }

    @Test
    fun pacingSessionSynchronizesCloseWithInFlightSend() {
        val enteredSend = CountDownLatch(1)
        val allowSendExit = CountDownLatch(1)
        val closedDuringSend = AtomicReference<Boolean?>(null)
        val sendCount = AtomicInteger(0)
        val closedPort = AtomicInteger(0)

        val session = ScoreUsbPacingSession(
            sender = object : ScoreUsbByteSender {
                override fun send(message: ByteArray) {
                    sendCount.incrementAndGet()
                    enteredSend.countDown()
                    assertTrue(allowSendExit.await(2, TimeUnit.SECONDS))
                    closedDuringSend.set(closedPort.get() > 0)
                }

                override fun close() {
                    closedPort.incrementAndGet()
                }
            },
            interMessageGapNanos = 0L,
            pollTimeoutMs = 20L,
        )

        session.enqueue(byteArrayOf(0xF0.toByte(), 0x01, 0xF7.toByte()))
        session.enqueue(byteArrayOf(0xF0.toByte(), 0x02, 0xF7.toByte()))
        val worker = Thread({ session.runLoop() }, "ScoreUsbMidiPace-SyncTest").apply { start() }
        assertTrue(enteredSend.await(2, TimeUnit.SECONDS))

        val closer = Thread({ session.close() }, "ScoreUsbMidiPace-Closer").apply { start() }
        Thread.sleep(30)
        assertEquals(0, closedPort.get(), "close() must wait until the in-flight send leaves sendLock")
        allowSendExit.countDown()

        closer.join(2_000)
        worker.join(2_000)
        assertEquals(false, closedDuringSend.get(), "Port must not close while send() is still executing")
        assertEquals(1, sendCount.get(), "Second queued message must not be sent after close()")
        assertEquals(1, closedPort.get())
    }

    @Test
    fun sysExAccumulatorReassembles64ByteUsbBulkSplitScoreWireFrame() {
        val accumulator = ScoreUsbMidiSysExAccumulator()
        val expected = ByteArray(67) { index ->
            when (index) {
                0 -> 0xF0.toByte()
                1 -> 0x7D
                2 -> 0x4D
                3 -> 0x50
                66 -> 0xF7.toByte()
                else -> (index and 0x7F).toByte()
            }
        }

        // Full-Speed USB bulk packets are 64 bytes: a 67-byte ScoreWire SysEx arrives as 64 + 3 bytes.
        assertTrue(accumulator.push(expected, offset = 0, count = 64).isEmpty())
        val completed = accumulator.push(expected, offset = 64, count = 3)
        assertEquals(1, completed.size)
        assertContentEquals(expected, completed.single())
    }

    @Test
    fun sysExAccumulatorHandlesCoalescedMessagesRealtimeInterleavingAndAborts() {
        val accumulator = ScoreUsbMidiSysExAccumulator()
        val stream = byteArrayOf(
            // External MIDI RPN/MPE CC noise before SysEx
            0xB0.toByte(), 0x65, 0x00, 0xB0.toByte(), 0x64, 0x06,
            // Aborted SysEx (interrupted by Note On 0x90)
            0xF0.toByte(), 0x7D, 0x4D, 0x90.toByte(), 0x3C, 0x40,
            // First valid SysEx with interleaved Timing Clock (0xF8)
            0xF0.toByte(), 0x7D, 0x4D, 0xF8.toByte(), 0x50, 0x01, 0xF7.toByte(),
            // Second valid SysEx in the same callback buffer
            0xF0.toByte(), 0x7D, 0x4D, 0x50, 0x02, 0xF7.toByte(),
        )

        val frames = accumulator.push(stream)
        assertEquals(2, frames.size)
        assertContentEquals(byteArrayOf(0xF0.toByte(), 0x7D, 0x4D, 0x50, 0x01, 0xF7.toByte()), frames[0])
        assertContentEquals(byteArrayOf(0xF0.toByte(), 0x7D, 0x4D, 0x50, 0x02, 0xF7.toByte()), frames[1])
    }

    @Test
    fun parseDecodedUmpPayloadExtractsUmpStreamAndIgnoresErrorsAndOtherKinds() {
        val raw = byteArrayOf(0x30, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07)
        val encoded = Base64.getEncoder().encodeToString(raw)
        val umpJson = """{"kind":"UmpStream","message_id":7,"payload_base64":"$encoded"}"""
        val controlJson = """{"kind":"Control","message_id":8,"payload_base64":"$encoded"}"""
        val errorJson = """{"error":"not a MeloPresto System Exclusive message"}"""

        assertContentEquals(raw, parseDecodedUmpPayload(umpJson))
        assertNull(parseDecodedUmpPayload(controlJson))
        assertNull(parseDecodedUmpPayload(errorJson))
    }

    @Test
    fun statusTrackerVerifiesOnlyOnReadyAndEmitsCableDetachedOnPostVerifiedError() {
        val tracker = ScoreUsbStatusTracker()
        assertNull(tracker.onStatusJson(null))
        assertNull(tracker.onStatusJson("""{"state":"connecting","ready":false}"""))
        assertNull(tracker.onStatusJson("""{"state":"waiting_for_staff","ready":false}"""))
        assertNull(tracker.onStatusJson("""{"state":"error","ready":false}"""))
        assertFalse(tracker.verified)

        assertEquals(
            """{"event":"UsbLinkVerified"}""",
            tracker.onStatusJson("""{"state":"ready","ready":true}"""),
        )
        assertTrue(tracker.verified)
        assertNull(tracker.onStatusJson("""{"state":"ready","ready":true}"""))

        assertEquals(
            """{"event":"CableDetached"}""",
            tracker.onStatusJson("""{"state":"error","ready":false}"""),
        )
        assertFalse(tracker.verified)
    }

    private class SimpleKeyValue : OutputChoiceKeyValue {
        private var map: Map<String, String> = emptyMap()
        override fun read(): Map<String, String> = map
        override fun replace(values: Map<String, String>) { map = values }
    }
}
