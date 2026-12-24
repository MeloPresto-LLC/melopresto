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
    fun verifiedReselectionQueuesOneGoodbyeBeforeDiscoveryOnTheSamePort() {
        val retry = ScoreUsbReselection()
        val sent = mutableListOf<String>()
        fun start() {
            retry.beforeDiscovery(9) { kind, bytes -> sent += "$kind:${bytes.decodeToString()}" }
            sent += "discovery"
        }
        start()
        retry.remember(9)
        retry.forget(8)
        start()
        start()
        assertEquals(listOf("discovery", "Control:bye", "discovery", "discovery"), sent)
    }

    @Test
    fun removalReplacementAndStopDiscardPendingGoodbye() {
        val retry = ScoreUsbReselection()
        fun start(id: Int) = retry.beforeDiscovery(id) { _, _ -> error("unexpected goodbye") }
        retry.remember(9)
        retry.forget(9)
        start(9)
        retry.remember(9)
        start(10)
        start(9)
        retry.remember(9)
        retry.forget()
        start(9)
    }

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

        assertEquals(1 + ScoreUsbPortAcquisition.MaxPortBusyRetries, openAttempts)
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
    fun goodbyeRequiresExactDecodedControlMessage() {
        val bye = """{"kind":"Control","message_id":3,"payload_base64":"Ynll"}"""
        assertTrue(isScoreUsbGoodbye(bye))
        assertNull(parseDecodedUmpPayload(bye))
        assertFalse(isScoreUsbGoodbye(bye.replace("Control", "UmpStream")))
        assertFalse(isScoreUsbGoodbye(bye.replace("Ynll", "YWJj")))
        assertFalse(isScoreUsbGoodbye(bye.replace("message_id", "error")))
        assertFalse(isScoreUsbGoodbye("bad json"))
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

    @Test
    fun statusTrackerPollDistinguishesPreVerifiedAndPostVerifiedSessionErrors() {
        val tracker = ScoreUsbStatusTracker()
        assertNull(tracker.poll(null))
        assertNull(tracker.poll("""{"state":"connecting","ready":false}"""))
        assertNull(tracker.poll("""{"state":"waiting_for_staff","ready":false}"""))
        assertEquals(
            ScoreUsbStatusChange.SessionError(wasVerified = false),
            tracker.poll("""{"state":"error","ready":false}"""),
        )
        assertFalse(tracker.verified)

        assertEquals(
            ScoreUsbStatusChange.LinkVerified,
            tracker.poll("""{"state":"ready","ready":true}"""),
        )
        assertTrue(tracker.verified)
        assertNull(tracker.poll("""{"state":"ready","ready":true}"""))

        assertEquals(
            ScoreUsbStatusChange.SessionError(wasVerified = true),
            tracker.poll("""{"state":"error","ready":false}"""),
        )
        assertFalse(tracker.verified)
    }

    @Test
    fun peripheralPresentWhileScoreHandshakePendingNeverReportsCableNotDetected() {
        val harness = CoordinatorHarness(peripheralPresent = true, currentDeviceId = 10)
        harness.selectUsbAndStart()

        assertEquals(1, harness.openAttempts)
        assertEquals(1, harness.helloSessionsOpened)
        assertEquals("USB_CableDetected_ActionRequired", harness.machineState)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())
        assertTrue(harness.noWifiFallbackEvents())

        // Several reprobe intervals with Score still not replying must keep waiting cleanly.
        harness.advanceBy(5_000L)
        assertEquals(1, harness.openAttempts, "Healthy pending session must not thrash re-opens")
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun usbReEnumerationRemovedThenReAddedReopensPortAndResendsHelloWithoutNoCableBanner() {
        val harness = CoordinatorHarness(peripheralPresent = true, currentDeviceId = 10)
        harness.selectUsbAndStart()
        assertEquals(1, harness.helloSessionsOpened)

        // Peripheral port briefly disappears during USB re-enumeration.
        harness.peripheralPresent = false
        harness.coordinator.onPeripheralPortRemoved(removedDeviceId = 10)
        assertNull(harness.activeDeviceId)
        assertEquals(1, harness.scorePairCloseCount)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)

        // 200 ms later (within grace window), Android re-enumerates the peripheral port.
        harness.advanceBy(200L)
        harness.peripheralPresent = true
        harness.currentDeviceId = 11
        harness.coordinator.onPeripheralPortAdded(addedDeviceId = 11)

        assertEquals(11, harness.activeDeviceId)
        assertEquals(2, harness.openAttempts)
        assertEquals(2, harness.helloSessionsOpened, "Re-enumeration must re-open session and re-send HELLO")
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun usbReEnumerationWithReplacementAlreadyPresentOnRemoveReopensImmediatelyWithoutNoCableBanner() {
        val harness = CoordinatorHarness(peripheralPresent = true, currentDeviceId = 10)
        harness.selectUsbAndStart()
        assertEquals(1, harness.helloSessionsOpened)

        // MidiManager already lists the replacement device id when onDeviceRemoved runs.
        harness.currentDeviceId = 11
        harness.peripheralPresent = true
        harness.coordinator.onPeripheralPortRemoved(removedDeviceId = 10)

        assertEquals(11, harness.activeDeviceId)
        assertEquals(2, harness.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun outOfOrderDeviceRemovedForPreviousIdDoesNotTearDownReplacementSession() {
        val harness = CoordinatorHarness(peripheralPresent = true, currentDeviceId = 10)
        harness.selectUsbAndStart()
        assertEquals(10, harness.activeDeviceId)

        // Replacement device id 11 arrives before old device id 10's removal callback runs.
        harness.currentDeviceId = 11
        harness.coordinator.onPeripheralPortAdded(addedDeviceId = 11)
        assertEquals(11, harness.activeDeviceId)
        assertEquals(2, harness.helloSessionsOpened)

        // Late removal of old id 10 must leave live session 11 untouched.
        harness.coordinator.onPeripheralPortRemoved(removedDeviceId = 10)
        assertEquals(11, harness.activeDeviceId)
        assertEquals(2, harness.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())
    }

    @Test
    fun missedOnDeviceAddedRecoversAutomaticallyViaGraceCheckAndPeriodicReprobe() {
        // Case A: port returns before grace timer fires, with no onDeviceAdded callback.
        val shortGap = CoordinatorHarness(peripheralPresent = true, currentDeviceId = 20)
        shortGap.selectUsbAndStart()
        shortGap.peripheralPresent = false
        shortGap.coordinator.onPeripheralPortRemoved(removedDeviceId = 20)

        shortGap.advanceBy(300L)
        shortGap.peripheralPresent = true
        shortGap.currentDeviceId = 21
        // No onPeripheralPortAdded callback delivered!
        shortGap.advanceBy(ScoreUsbConnectionCoordinator.DefaultCableAbsenceGraceMs)

        assertEquals(21, shortGap.activeDeviceId)
        assertEquals(2, shortGap.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", shortGap.diagnosticCode)
        assertFalse(shortGap.everSawCableNotDetected())
        assertTrue(shortGap.noWifiFallbackEvents())

        // Case B: port stays absent past grace (so cable-not-detected is honestly shown),
        // then returns with NO onDeviceAdded callback; periodic reprobe must recover and
        // clear cable-not-detected back to waiting.
        val longGap = CoordinatorHarness(peripheralPresent = true, currentDeviceId = 30)
        longGap.selectUsbAndStart()
        longGap.peripheralPresent = false
        longGap.coordinator.onPeripheralPortRemoved(removedDeviceId = 30)

        longGap.advanceBy(ScoreUsbConnectionCoordinator.DefaultCableAbsenceGraceMs + 50L)
        assertEquals("usbmidi.cable-not-detected", longGap.diagnosticCode)

        longGap.peripheralPresent = true
        longGap.currentDeviceId = 31
        // No onPeripheralPortAdded callback delivered; reprobe watchdog must catch it.
        longGap.advanceBy(ScoreUsbConnectionCoordinator.DefaultReprobeIntervalMs + 50L)

        assertEquals(31, longGap.activeDeviceId)
        assertEquals(2, longGap.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", longGap.diagnosticCode)
        assertTrue(longGap.noWifiFallbackEvents())
    }

    @Test
    fun stalePortFailureWithinCooldownSchedulesRetryInsteadOfShowingCableNotDetected() {
        val harness = CoordinatorHarness(peripheralPresent = true, currentDeviceId = 40)
        harness.selectUsbAndStart()
        assertEquals(1, harness.helloSessionsOpened)

        // First stale-port send failure recovers immediately while peripheral port is present.
        harness.coordinator.onStalePortFailure()
        assertEquals(2, harness.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())

        // Second stale-port failure 100 ms later (inside the 1000 ms cooldown) must NOT
        // emit CableDetached / cable-not-detected; it must schedule a bounded retry.
        harness.advanceBy(100L)
        harness.coordinator.onStalePortFailure()
        assertNull(harness.activeDeviceId)
        assertEquals(2, harness.helloSessionsOpened, "Retry must respect cooldown backoff")
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())

        // Once the cooldown elapses, Jammer automatically re-opens the port and re-sends HELLO.
        harness.advanceBy(ScoreUsbConnectionCoordinator.DefaultAutoReattachCooldownMs)
        assertEquals(40, harness.activeDeviceId)
        assertEquals(3, harness.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun handshakeSessionErrorWhilePeripheralPresentRetriesAndResendsHelloWithoutNoCableBanner() {
        val harness = CoordinatorHarness(peripheralPresent = true, currentDeviceId = 50)
        harness.selectUsbAndStart()
        assertEquals(1, harness.helloSessionsOpened)

        // Pre-verified ScoreSender error (e.g. mid-handshake timeout) while peripheral port is present.
        harness.coordinator.onSessionError(wasVerified = false)
        assertNull(harness.activeDeviceId)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())

        harness.advanceBy(ScoreUsbConnectionCoordinator.DefaultAutoReattachCooldownMs)
        assertEquals(50, harness.activeDeviceId)
        assertEquals(2, harness.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)

        // Link reaches verified, then later fails while peripheral port remains present:
        // must move to TransportMismatchBlocked (never cable-not-detected, never Wi-Fi)
        // and automatically recover once re-handshake succeeds.
        harness.markVerified()
        assertEquals("USB_Connected", harness.machineState)

        harness.coordinator.onSessionError(wasVerified = true)
        assertEquals("Transport_Mismatch_Blocked", harness.machineState)
        assertEquals("transport.usb-disconnected", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())

        harness.advanceBy(ScoreUsbConnectionCoordinator.DefaultAutoReattachCooldownMs)
        assertEquals(3, harness.helloSessionsOpened)
        harness.markVerified()
        assertEquals("USB_Connected", harness.machineState)
        assertNull(harness.diagnosticCode)
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun bannerConsistencyShowsCableNotDetectedOnlyWhenPeripheralPortIsTrulyAbsent() {
        // Start watching with peripheral port genuinely absent.
        val harness = CoordinatorHarness(peripheralPresent = false, currentDeviceId = 60)
        harness.selectUsbAndStart()

        // During the short grace window, still shows waiting (not prematurely no-cable).
        harness.advanceBy(ScoreUsbConnectionCoordinator.DefaultCableAbsenceGraceMs - 100L)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)

        // Once grace window finishes and port is still absent, cable-not-detected is shown.
        harness.advanceBy(150L)
        assertEquals("usbmidi.cable-not-detected", harness.diagnosticCode)
        assertEquals(0, harness.helloSessionsOpened)

        // Plugging in the cable immediately transitions back to waiting and starts HELLO.
        harness.peripheralPresent = true
        harness.coordinator.onPeripheralPortAdded(addedDeviceId = 60)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertEquals(1, harness.helloSessionsOpened)
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun transientPortAbsentDuringOpenRecoversWithoutLatchingCableNotDetected() {
        val harness = CoordinatorHarness(peripheralPresent = true, currentDeviceId = 70)
        var failFirstOpenAsAbsent = true
        harness.customOpen = { deliver ->
            if (failFirstOpenAsAbsent) {
                failFirstOpenAsAbsent = false
                deliver(ScoreUsbPortOutcome.PortAbsent)
            } else {
                deliver(ScoreUsbPortOutcome.Opened(harness.currentDeviceId))
            }
        }

        harness.selectUsbAndStart()
        assertEquals(0, harness.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())

        harness.advanceBy(ScoreUsbConnectionCoordinator.DefaultAutoReattachCooldownMs)
        assertEquals(70, harness.activeDeviceId)
        assertEquals(1, harness.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawCableNotDetected())
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun stopWatchingCancelsPendingRetriesAndNeverEmitsLateEvents() {
        val harness = CoordinatorHarness(peripheralPresent = false, currentDeviceId = 80)
        harness.selectUsbAndStart()
        val eventsBeforeStop = harness.events.size

        harness.coordinator.stopWatching()
        harness.advanceBy(10_000L)

        assertEquals(eventsBeforeStop, harness.events.size)
        assertEquals(0, harness.helloSessionsOpened)
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun retryUsbReopenReleasesPreviousScorePortAndWaitsForAsyncCloseBeforeReopening() {
        val harness = CoordinatorHarness(
            peripheralPresent = true,
            currentDeviceId = 90,
            useHandleRegistry = true,
        )
        harness.selectUsbAndStart()
        assertEquals(90, harness.activeDeviceId)
        assertEquals(1, harness.helloSessionsOpened)
        assertTrue(harness.handleRegistry.hasOpenHandles(UsbPeripheralPortOwner.ScoreUsb))

        // Simulate Android's MidiService taking 600 ms to finish closing port 0 asynchronously.
        harness.asyncCloseDurationMs = 600L
        harness.retryUsb()

        // Previous handle and ScorePair must be closed immediately before any new open runs.
        assertNull(harness.activeDeviceId)
        assertFalse(harness.handleRegistry.hasOpenHandles(UsbPeripheralPortOwner.ScoreUsb))
        assertEquals(1, harness.scorePairCloseCount)
        assertEquals(1, harness.openAttempts, "Re-open must wait for the self-close settle window first")

        // Advance past the 600 ms asynchronous close window; bounded retries must succeed cleanly.
        harness.advanceBy(1_000L)
        assertEquals(90, harness.activeDeviceId)
        assertEquals(2, harness.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawPortBusy(), "Retry USB must never show another-app port-busy during Jammer's own async close")
        assertFalse(harness.everSawCableNotDetected())
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun reEnumerationReopenReleasesPreviousScorePortAndSurvivesSlowAsyncClose() {
        val harness = CoordinatorHarness(
            peripheralPresent = true,
            currentDeviceId = 100,
            useHandleRegistry = true,
        )
        harness.selectUsbAndStart()
        assertEquals(100, harness.activeDeviceId)
        assertEquals(1, harness.helloSessionsOpened)

        // Replacement device 101 is already listed when old device 100 is removed,
        // while Android's async close of device 100 keeps port 0 busy for 900 ms.
        harness.asyncCloseDurationMs = 900L
        harness.currentDeviceId = 101
        harness.peripheralPresent = true
        harness.coordinator.onPeripheralPortRemoved(removedDeviceId = 100)

        assertNull(harness.activeDeviceId)
        assertFalse(harness.handleRegistry.hasOpenHandles(UsbPeripheralPortOwner.ScoreUsb))
        assertEquals(1, harness.scorePairCloseCount)

        harness.advanceBy(1_500L)
        assertEquals(101, harness.activeDeviceId)
        assertEquals(2, harness.helloSessionsOpened)
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)
        assertFalse(harness.everSawPortBusy(), "Re-enumeration re-open must wait out Jammer's own async close")
        assertFalse(harness.everSawCableNotDetected())
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun externalMidiPeripheralPortIsReleasedAndCoordinatedAcrossResumeAndLateOpen() {
        val peripheral = MidiPortDestination(
            identity = "midi:2|Android|USB Peripheral Port|Android USB Peripheral Port||MIDI1_BYTES|0",
            deviceName = "Android USB Peripheral Port",
            portNumber = 0,
            portName = "",
            target = MidiPortTarget("Android USB Peripheral Port", "", "android-midi:12:MIDI1_BYTES", "MIDI1_BYTES"),
            productName = "USB Peripheral Port",
        )
        val keyValue = SimpleKeyValue()
        val store = OutputChoiceStore(keyValue)
        var scoreWatching = false
        val closedSinks = mutableListOf<String>()
        val openRequests = mutableListOf<Pair<() -> Boolean, (Result<RealtimePacketSink>) -> Unit>>()
        var portClaimedByCancelledOpen = false

        val connector = object : MidiDestinationConnector {
            override fun destinations() = listOf(peripheral)
            override fun open(destination: MidiPortDestination, result: (Result<RealtimePacketSink>) -> Unit) =
                open(destination, isCancelled = { false }, result = result)

            override fun open(
                destination: MidiPortDestination,
                isCancelled: () -> Boolean,
                result: (Result<RealtimePacketSink>) -> Unit,
            ) {
                openRequests += isCancelled to result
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
            isUsbPeripheralReservedByScore = { scoreWatching },
        ).apply { refresh() }

        // 1) External MIDI starts opening the peripheral port, then Score USB claims it.
        chooser.choose(peripheral.identity)
        assertEquals(1, openRequests.size)
        scoreWatching = true
        assertTrue(chooser.releaseUsbPeripheralPort())

        // The late External MIDI open callback must observe isCancelled == true BEFORE claiming port 0.
        val (isCancelled, deliver) = openRequests.single()
        assertTrue(isCancelled(), "Cancelled External MIDI open must know before calling openInputPort(0)")
        if (!isCancelled()) {
            portClaimedByCancelledOpen = true
        } else {
            deliver(Result.failure(IllegalStateException("cancelled")))
        }
        assertFalse(portClaimedByCancelledOpen)
        assertNull(chooser.state.chosen)

        // 2) Even if a peripheral destination was persisted, lifecycle resume while Score USB is
        // watching must yield it instead of re-opening the peripheral port behind Score USB's back.
        store.saveMidiDestination(StoredMidiDestination(peripheral.identity, peripheral.label))
        val restoredChooser = JammerMidiDestinationChooser(
            engine = engine,
            connector = connector,
            store = store,
            profilesJson = { "[]" },
            startOutput = { _, _ -> },
            isUsbPeripheralReservedByScore = { scoreWatching },
        )
        restoredChooser.resume()
        assertEquals(1, openRequests.size, "External MIDI resume must not open the peripheral port while Score USB is watching")
        assertNull(restoredChooser.state.chosen)
        assertNull(store.midiDestination())

        // 3) Once External MIDI holds an open sink on the peripheral port and Score USB retries,
        // CoordinatorHarness releases External MIDI, waits for async close, and opens Score USB cleanly.
        scoreWatching = false
        val immediateConnector = object : MidiDestinationConnector {
            override fun destinations() = listOf(peripheral)
            override fun open(destination: MidiPortDestination, result: (Result<RealtimePacketSink>) -> Unit) {
                result(
                    Result.success(
                        object : RealtimePacketSink {
                            override fun send(packet: ByteArray) {}
                            override fun close() { closedSinks += destination.deviceName }
                        },
                    ),
                )
            }
        }
        val activeExternal = JammerMidiDestinationChooser(
            engine = engine,
            connector = immediateConnector,
            store = OutputChoiceStore(SimpleKeyValue()),
            profilesJson = { "[]" },
            startOutput = { _, _ -> },
        ).apply {
            refresh()
            choose(peripheral.identity)
        }
        val harness = CoordinatorHarness(
            peripheralPresent = true,
            currentDeviceId = 110,
            useHandleRegistry = true,
            externalMidiRelease = { activeExternal.releaseUsbPeripheralPort() },
        )
        harness.asyncCloseDurationMs = 300L
        harness.selectUsbAndStart()
        harness.advanceBy(600L)

        assertEquals(listOf("Android USB Peripheral Port"), closedSinks)
        assertNull(activeExternal.state.chosen)
        assertEquals(110, harness.activeDeviceId)
        assertEquals(1, harness.helloSessionsOpened)
        assertFalse(harness.everSawPortBusy())
        assertFalse(harness.everSawCableNotDetected())
        assertTrue(harness.noWifiFallbackEvents())
    }

    @Test
    fun selfHeldPortNeverYieldsAnotherAppPortBusyDiagnostic() {
        // Part A: Direct acquisition check when Jammer itself still has a pending open/hold.
        val diagnostics = mutableListOf<String>()
        var selfClosePendingCount = 0
        var openAttempts = 0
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
            hasOwnPeripheralPortHold = { true },
            onSelfPortClosePending = { selfClosePendingCount += 1 },
        )

        acquisition.acquire()

        assertTrue(
            diagnostics.isEmpty(),
            "A port still held by Jammer itself must NEVER emit usbmidi.android-port-busy ('another app')",
        )
        assertEquals(1, selfClosePendingCount)
        assertEquals(
            1 + ScoreUsbPortAcquisition.MaxPortBusyRetries + ScoreUsbPortAcquisition.MaxSelfHoldExtraRetries,
            openAttempts,
        )

        // Part B: End-to-end coordinator check: while a stray Jammer open is still in flight,
        // PortsBusy stays in waiting state and automatically connects once that open clears.
        val harness = CoordinatorHarness(
            peripheralPresent = true,
            currentDeviceId = 120,
            useHandleRegistry = true,
        )
        val stuckOpen = harness.handleRegistry.beginOpen(UsbPeripheralPortOwner.ScoreUsb)
        var portBlockedByStuckSelfOpen = true
        harness.customOpen = { deliver ->
            if (portBlockedByStuckSelfOpen) {
                deliver(ScoreUsbPortOutcome.PortsBusy)
            } else {
                deliver(ScoreUsbPortOutcome.Opened(harness.currentDeviceId))
            }
        }

        harness.selectUsbAndStart()
        // Advance past all initial + self-hold retries (5,400 ms) so onSelfPortClosePending runs too.
        harness.advanceBy(6_000L)

        assertFalse(harness.everSawPortBusy(), "Self-held port must never blame another app")
        assertFalse(harness.everSawCableNotDetected())
        assertEquals("transport.usb-selected-waiting", harness.diagnosticCode)

        // Once the late self open completes and clears, coordinator recovers automatically.
        harness.handleRegistry.endOpen(stuckOpen)
        portBlockedByStuckSelfOpen = false
        harness.advanceBy(2_000L)

        assertEquals(120, harness.activeDeviceId)
        assertEquals(1, harness.helloSessionsOpened)
        assertFalse(harness.everSawPortBusy())
        assertTrue(harness.noWifiFallbackEvents())

        // Part C: Contrast with another app genuinely holding port 0 after Jammer released all own handles.
        val externalAppHarness = CoordinatorHarness(
            peripheralPresent = true,
            currentDeviceId = 121,
            useHandleRegistry = true,
        )
        externalAppHarness.customOpen = { deliver -> deliver(ScoreUsbPortOutcome.PortsBusy) }
        externalAppHarness.selectUsbAndStart()
        externalAppHarness.advanceBy(3_000L)
        assertEquals(ScoreUsbPortAcquisition.DiagnosticPortBusy, externalAppHarness.diagnosticCode)
        assertFalse(externalAppHarness.everSawCableNotDetected())
        assertTrue(externalAppHarness.noWifiFallbackEvents())
    }

    @Test
    fun peripheralHandleRegistryTracksOwnersLateOpenCancellationAndSettleWindow() {
        val registry = UsbPeripheralPortHandleRegistry()
        val closed = mutableListOf<String>()

        assertEquals(0L, registry.remainingSettleDelayMs(nowElapsedMs = 1_000L, settleWindowMs = 150L))
        assertFalse(registry.hasAnyActivity())

        val scoreToken = registry.register(UsbPeripheralPortOwner.ScoreUsb) { closed += "score" }
        val externalToken = registry.register(UsbPeripheralPortOwner.ExternalMidi) { closed += "external" }
        val scoreOpen = registry.beginOpen(UsbPeripheralPortOwner.ScoreUsb)
        val externalOpen = registry.beginOpen(UsbPeripheralPortOwner.ExternalMidi)

        assertTrue(registry.hasOpenHandles(UsbPeripheralPortOwner.ScoreUsb))
        assertTrue(registry.hasOpenHandles(UsbPeripheralPortOwner.ExternalMidi))
        assertTrue(registry.hasPendingOpens(UsbPeripheralPortOwner.ScoreUsb))
        assertTrue(registry.hasPendingOpens(UsbPeripheralPortOwner.ExternalMidi))

        // Closing Score USB alone leaves External MIDI untouched.
        assertTrue(registry.closeAll(UsbPeripheralPortOwner.ScoreUsb, nowElapsedMs = 2_000L))
        assertEquals(listOf("score"), closed)
        assertFalse(registry.hasOpenHandles(UsbPeripheralPortOwner.ScoreUsb))
        assertTrue(registry.hasOpenHandles(UsbPeripheralPortOwner.ExternalMidi))
        assertEquals(150L, registry.remainingSettleDelayMs(nowElapsedMs = 2_000L, settleWindowMs = 150L))
        assertEquals(50L, registry.remainingSettleDelayMs(nowElapsedMs = 2_100L, settleWindowMs = 150L))
        assertEquals(0L, registry.remainingSettleDelayMs(nowElapsedMs = 2_200L, settleWindowMs = 150L))

        // Cancelling all in-flight opens marks both owners cancelled without touching external open's completion tracking.
        assertTrue(registry.cancelInFlightOpens(owner = null))
        assertTrue(scoreOpen.isCancelled)
        assertTrue(externalOpen.isCancelled)
        registry.endOpen(scoreOpen)
        registry.endOpen(externalOpen)
        assertFalse(registry.hasPendingOpens())

        // Closing all owners cleans up External MIDI too.
        assertTrue(registry.closeAll(owner = null, nowElapsedMs = 2_500L))
        assertEquals(listOf("score", "external"), closed)
        assertFalse(registry.hasAnyActivity())

        // Transferring ownership detaches without invoking close or resetting settle delay.
        val tempToken = registry.register(UsbPeripheralPortOwner.ScoreUsb) { closed += "temp-should-not-close" }
        registry.detachWithoutClosing(tempToken)
        assertFalse(registry.hasOpenHandles())
        assertEquals(listOf("score", "external"), closed)
        // Unused token reference check
        assertEquals(UsbPeripheralPortOwner.ScoreUsb, scoreToken.owner)
        assertEquals(UsbPeripheralPortOwner.ExternalMidi, externalToken.owner)
    }

    @Test
    fun pacingSessionCloseGuaranteesSenderClosedExactlyOnceEvenOnSendFailure() {
        val closeCount = AtomicInteger(0)
        val session = ScoreUsbPacingSession(
            sender = object : ScoreUsbByteSender {
                override fun send(message: ByteArray) {
                    throw IOException("port reset")
                }

                override fun close() {
                    closeCount.incrementAndGet()
                }
            },
            interMessageGapNanos = 0L,
        )

        assertFalse(session.sendOne(byteArrayOf(0xF0.toByte(), 0xF7.toByte())))
        session.close()
        session.close()
        assertEquals(1, closeCount.get(), "sender.close() must run exactly once and complete before close() returns")
    }

    /**
     * Deterministic JVM harness pairing [ScoreUsbConnectionCoordinator] with a
     * virtual-clock scheduler and a mirror of `TransportMachine` (matching
     * `score_usb_transport.rs`) so coordinator tests assert both exact wire
     * events and resulting UI state/diagnostic consistency.
     */
    private class CoordinatorHarness(
        var peripheralPresent: Boolean,
        var currentDeviceId: Int,
        private val useHandleRegistry: Boolean = false,
        private val externalMidiRelease: () -> Boolean = { false },
    ) {
        private data class ScheduledTask(
            val id: Long,
            val runAtMs: Long,
            val action: () -> Unit,
            var cancelled: Boolean = false,
        )

        private var nowMs: Long = 10_000L
        private var nextTaskId: Long = 1L
        private val tasks = mutableListOf<ScheduledTask>()

        val handleRegistry = UsbPeripheralPortHandleRegistry()
        var asyncCloseDurationMs: Long = 0L
        private var portBusyUntilMs: Long = Long.MIN_VALUE
        private var activeToken: UsbPeripheralPortHandleToken? = null

        var activeDeviceId: Int? = null
        var activeVerified: Boolean = false
        var openAttempts: Int = 0
        var helloSessionsOpened: Int = 0
        var scorePairCloseCount: Int = 0
        var customOpen: (((ScoreUsbPortOutcome<Int>) -> Unit) -> Unit)? = null

        val events = mutableListOf<String>()
        var machineState: String = "Disconnected"
        var selectedTransport: String = "None"
        var cablePresentInMachine: Boolean = false
        var diagnosticCode: String? = null
        private val seenDiagnostics = mutableListOf<String?>()

        private fun markPortClosed() {
            if (asyncCloseDurationMs > 0L) {
                portBusyUntilMs = maxOf(portBusyUntilMs, nowMs + asyncCloseDurationMs)
            }
            if (useHandleRegistry) {
                handleRegistry.noteHandleClosed(nowMs)
            }
        }

        private fun closeActiveSession(): Boolean {
            val hadActive = activeDeviceId != null
            activeDeviceId = null
            activeVerified = false
            activeToken?.let { token ->
                activeToken = null
                handleRegistry.unregister(token, nowMs)
            }
            val closedExtra = if (useHandleRegistry) {
                handleRegistry.closeAll(UsbPeripheralPortOwner.ScoreUsb, nowMs)
            } else {
                false
            }
            if (hadActive || closedExtra) {
                markPortClosed()
            }
            return hadActive || closedExtra
        }

        val coordinator = ScoreUsbConnectionCoordinator<Int>(
            isPeripheralPortPresent = { peripheralPresent },
            hasActiveSession = { activeDeviceId != null },
            isActiveSessionVerified = { activeDeviceId != null && activeVerified },
            activeSessionDeviceId = { activeDeviceId },
            releaseExternalMidiPeripheralPort = {
                val released = externalMidiRelease()
                if (released) markPortClosed()
                released
            },
            closePortsOnly = { closeActiveSession() },
            closeScorePair = { scorePairCloseCount += 1 },
            openDeviceAndPorts = { deliver ->
                openAttempts += 1
                val override = customOpen
                if (override != null) {
                    override(deliver)
                } else if (!peripheralPresent) {
                    deliver(ScoreUsbPortOutcome.PortAbsent)
                } else if (nowMs < portBusyUntilMs) {
                    deliver(ScoreUsbPortOutcome.PortsBusy)
                } else {
                    deliver(ScoreUsbPortOutcome.Opened(currentDeviceId))
                }
            },
            activateOpenedPorts = { deviceId ->
                activeDeviceId = deviceId
                activeVerified = false
                if (useHandleRegistry) {
                    activeToken = handleRegistry.register(UsbPeripheralPortOwner.ScoreUsb) {
                        activeDeviceId = null
                        activeVerified = false
                        activeToken = null
                    }
                }
                helloSessionsOpened += 1
            },
            discardLateHandle = { markPortClosed() },
            applyEvent = { json -> applyToMirror(json) },
            schedule = { delayMs, action ->
                val task = ScheduledTask(nextTaskId++, nowMs + delayMs, action)
                tasks += task
                val cancel: () -> Unit = { task.cancelled = true }
                cancel
            },
            nowElapsedMs = { nowMs },
            closeAllOwnHandlesForAcquire = { closeActiveSession() },
            sweepRemainingOwnHandles = {
                if (useHandleRegistry) {
                    val cancelled = handleRegistry.cancelInFlightOpens(owner = null)
                    val closed = handleRegistry.closeAll(owner = null, nowElapsedMs = nowMs)
                    if (closed) markPortClosed()
                    cancelled || closed
                } else {
                    false
                }
            },
            cancelInFlightOpens = {
                if (useHandleRegistry) handleRegistry.cancelInFlightOpens(UsbPeripheralPortOwner.ScoreUsb)
            },
            hasOwnPeripheralPortHold = {
                activeDeviceId != null || (useHandleRegistry && handleRegistry.hasAnyActivity())
            },
            remainingSettleDelayMs = {
                if (useHandleRegistry) {
                    handleRegistry.remainingSettleDelayMs(
                        nowElapsedMs = nowMs,
                        settleWindowMs = ScoreUsbPortAcquisition.DefaultSelfCloseSettleDelayMs,
                    )
                } else {
                    0L
                }
            },
        )

        fun selectUsbAndStart() {
            applyToMirror("""{"event":"SelectUsb"}""")
            coordinator.startWatching()
        }

        fun retryUsb() {
            applyToMirror("""{"event":"RetryUsb"}""")
            coordinator.startWatching()
        }

        fun markVerified() {
            activeVerified = true
            coordinator.onLinkVerified()
        }

        fun advanceBy(deltaMs: Long) {
            val targetMs = nowMs + deltaMs
            while (true) {
                val next = tasks
                    .filter { !it.cancelled && it.runAtMs <= targetMs }
                    .minWithOrNull(compareBy<ScheduledTask> { it.runAtMs }.thenBy { it.id })
                    ?: break
                tasks.remove(next)
                nowMs = next.runAtMs
                if (!next.cancelled) {
                    next.action()
                }
            }
            nowMs = targetMs
        }

        fun everSawCableNotDetected(): Boolean =
            seenDiagnostics.any { it == "usbmidi.cable-not-detected" }

        fun everSawPortBusy(): Boolean =
            seenDiagnostics.any { it == ScoreUsbPortAcquisition.DiagnosticPortBusy }

        fun noWifiFallbackEvents(): Boolean =
            events.none {
                it.contains("SelectWifi") || it.contains("SwitchToWifi") || it.contains("WifiPaired")
            } && selectedTransport == "USB" && machineState != "WiFi_Connected"

        private fun applyToMirror(eventJson: String) {
            events += eventJson
            val event = Regex(""""event":"([^"]+)"""").find(eventJson)?.groupValues?.get(1)
            val code = Regex(""""diagnostic_code":"([^"]+)"""").find(eventJson)?.groupValues?.get(1)
            when (event) {
                "SelectUsb", "RetryUsb" -> {
                    selectedTransport = "USB"
                    machineState = "USB_CableDetected_ActionRequired"
                    diagnosticCode = "transport.usb-selected-waiting"
                }
                "CableAttached" -> {
                    cablePresentInMachine = true
                    if (selectedTransport == "USB" && machineState == "USB_CableDetected_ActionRequired") {
                        diagnosticCode = "transport.usb-selected-waiting"
                    }
                }
                "CableDetached" -> {
                    cablePresentInMachine = false
                    if (selectedTransport == "USB" && machineState == "USB_Connected") {
                        machineState = "Transport_Mismatch_Blocked"
                        diagnosticCode = "transport.usb-disconnected"
                    } else if (selectedTransport == "USB" && machineState == "USB_CableDetected_ActionRequired") {
                        diagnosticCode = "usbmidi.cable-not-detected"
                    }
                }
                "UsbNoCableAfterWait" -> {
                    if (selectedTransport == "USB") {
                        cablePresentInMachine = false
                        machineState = "USB_CableDetected_ActionRequired"
                        diagnosticCode = code
                    }
                }
                "UsbCableUnusable" -> {
                    if (selectedTransport == "USB") {
                        cablePresentInMachine = true
                        machineState = "USB_CableDetected_ActionRequired"
                        diagnosticCode = code
                    }
                }
                "UsbTransportError" -> {
                    if (selectedTransport == "USB") {
                        if (machineState == "USB_Connected") {
                            machineState = "Transport_Mismatch_Blocked"
                            diagnosticCode = "transport.usb-disconnected"
                        } else {
                            machineState = "USB_CableDetected_ActionRequired"
                            diagnosticCode = code
                        }
                    }
                }
                "UsbLinkVerified" -> {
                    if (selectedTransport == "USB") {
                        machineState = "USB_Connected"
                        diagnosticCode = null
                        cablePresentInMachine = true
                    }
                }
            }
            seenDiagnostics += diagnosticCode
        }
    }

    private class SimpleKeyValue : OutputChoiceKeyValue {
        private var map: Map<String, String> = emptyMap()
        override fun read(): Map<String, String> = map
        override fun replace(values: Map<String, String>) { map = values }
    }
}
