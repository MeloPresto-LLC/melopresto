// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import android.media.midi.MidiDevice
import android.media.midi.MidiDeviceInfo
import android.media.midi.MidiInputPort
import android.media.midi.MidiManager
import android.media.midi.MidiOutputPort
import android.media.midi.MidiReceiver
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.util.Base64
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.locks.LockSupport
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * Android's class-compliant USB-MIDI peripheral-mode transport to
 * MeloPresto Score. Stock Android surfaces one MIDI device named
 * "USB Peripheral Port" once Settings → USB Preferences is set to MIDI —
 * the same mechanism already measured working end-to-end against macOS
 * CoreMIDI in `android-usb-midi-mac-synths.json`.
 *
 * ScoreWire byte framing (encode/decode/CRC) is never reimplemented here:
 * every message goes through [JammerAudioEngine.encodeUsbMidi] and
 * [JammerAudioEngine.feedUsbMidiSysex], the same Rust `score_usb_midi`
 * functions MeloPresto Score's receiver verifies against, which is what
 * gives byte-for-byte parity by construction rather than by two
 * independent implementations happening to agree.
 *
 * Once a cable attaches, this class opens the engine's `Destination::UsbMidi`
 * session ([JammerAudioEngine.openUsbMidiSession]): the one MIDI-CI/UMP
 * `ScoreLink` state machine that already drives Wi-Fi now drives USB too,
 * reading and writing through [JammerAudioEngine.takeUsbMidiOutgoing] and
 * [JammerAudioEngine.pushUsbMidiIncoming] in place of a socket. No pairing
 * invitation or TLS handshake runs over this transport: the physical cable
 * is the trust boundary, matching the diagnostics catalogue, which has no
 * "not trusted" row for this path.
 */
internal class ScoreUsbMidiTransport(
    private val midiManager: MidiManager,
    private val engine: JammerAudioEngine,
    private val releaseExternalMidiPeripheralPort: () -> Boolean = { false },
    private val handleRegistry: UsbPeripheralPortHandleRegistry = ProcessUsbPeripheralPortHandles,
) {
    private class OpenedPeripheralPorts(
        val deviceId: Int,
        val device: MidiDevice,
        val input: MidiInputPort,
        val output: MidiOutputPort,
        private val onClosed: () -> Unit,
    ) {
        private val closed = AtomicBoolean(false)
        @Volatile var registryToken: UsbPeripheralPortHandleToken? = null

        fun closeQuietly() {
            if (!closed.compareAndSet(false, true)) return
            runCatching { input.close() }
            runCatching { output.close() }
            runCatching { device.close() }
            onClosed()
        }
    }

    private class MidiInputPortByteSender(private val port: MidiInputPort) : ScoreUsbByteSender {
        override fun send(message: ByteArray) {
            port.send(message, 0, message.size)
        }

        override fun close() {
            port.close()
        }
    }

    /**
     * One self-contained port attachment. Owns its own [closed] flag, its own
     * [ScoreUsbPacingSession] (with a private outbox and synchronized send/close),
     * direct references to [device], [input], and [output], its own
     * [ScoreUsbMidiSysExAccumulator], and its own worker threads so a reopen
     * ("Check again", "Retry USB", or USB re-enumeration) can never leave an
     * earlier session's threads sending on a closed [MidiInputPort] or leave a
     * stale port handle open in Android's MidiManager.
     */
    private class ActiveSession(
        val deviceId: Int,
        val device: MidiDevice,
        val input: MidiInputPort,
        val output: MidiOutputPort,
        val pacing: ScoreUsbPacingSession,
        val sysExAccumulator: ScoreUsbMidiSysExAccumulator,
        val receiver: MidiReceiver,
        private val onClosed: () -> Unit,
    ) {
        val closed = AtomicBoolean(false)
        val verified = AtomicBoolean(false)
        @Volatile var outgoingPump: Thread? = null
        @Volatile var statusWatch: Thread? = null

        fun close() {
            if (!closed.compareAndSet(false, true)) return
            verified.set(false)
            pacing.close()
            outgoingPump?.interrupt()
            statusWatch?.interrupt()
            outgoingPump = null
            statusWatch = null
            sysExAccumulator.reset()
            runCatching { input.close() }
            runCatching { output.disconnect(receiver) }
            runCatching { output.close() }
            runCatching { device.close() }
            onClosed()
        }
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    @Volatile private var activeSession: ActiveSession? = null
    @Volatile private var watching = false
    private var nextMessageId = 0
    private val reselection = ScoreUsbReselection()

    val isWatching: Boolean get() = watching

    private val coordinator = ScoreUsbConnectionCoordinator<OpenedPeripheralPorts>(
        isPeripheralPortPresent = { peripheralPortInfo() != null },
        hasActiveSession = { activeSession?.closed?.get() == false },
        isActiveSessionVerified = { activeSession?.verified?.get() == true },
        activeSessionDeviceId = { activeSession?.takeUnless { it.closed.get() }?.deviceId },
        releaseExternalMidiPeripheralPort = releaseExternalMidiPeripheralPort,
        closePortsOnly = ::closePortsOnly,
        closeScorePair = { engine.closeScorePair() },
        openDeviceAndPorts = ::openPeripheralPorts,
        activateOpenedPorts = ::activateOpenedPorts,
        discardLateHandle = { it.closeQuietly() },
        applyEvent = ::applyEvent,
        schedule = ::scheduleOnMain,
        nowElapsedMs = { SystemClock.elapsedRealtime() },
        closeAllOwnHandlesForAcquire = ::closeScoreOwnHandlesForAcquire,
        sweepRemainingOwnHandles = ::sweepAllOwnPeripheralPortHandles,
        cancelInFlightOpens = { handleRegistry.cancelInFlightOpens(UsbPeripheralPortOwner.ScoreUsb) },
        hasOwnPeripheralPortHold = {
            activeSession?.closed?.get() == false || handleRegistry.hasAnyActivity()
        },
        remainingSettleDelayMs = {
            handleRegistry.remainingSettleDelayMs(
                nowElapsedMs = SystemClock.elapsedRealtime(),
                settleWindowMs = ScoreUsbPortAcquisition.DefaultSelfCloseSettleDelayMs,
            )
        },
    )

    private val deviceCallback = object : MidiManager.DeviceCallback() {
        override fun onDeviceAdded(info: MidiDeviceInfo) {
            if (info.isUsbPeripheralPort()) coordinator.onPeripheralPortAdded(info.id)
        }
        override fun onDeviceRemoved(info: MidiDeviceInfo) {
            if (info.isUsbPeripheralPort()) {
                reselection.forget(info.id)
                coordinator.onPeripheralPortRemoved(info.id)
            }
        }
    }

    private val mainThreadExecutor = java.util.concurrent.Executor { command -> mainHandler.post(command) }

    /**
     * Registers for USB peripheral-port enumeration (idempotently) and
     * immediately probes/attaches the peripheral port, yielding Jammer's own
     * External MIDI hold on port 0 first.
     */
    fun startWatching() {
        if (!watching) {
            midiManager.registerDeviceCallback(MidiManager.TRANSPORT_MIDI_BYTE_STREAM, mainThreadExecutor, deviceCallback)
            watching = true
        }
        activeSession?.let { session ->
            if (!session.closed.get() && session.verified.get()) {
                reselection.remember(session.deviceId)
            }
        }
        coordinator.startWatching()
    }

    /** Re-runs the automatic External MIDI yield and peripheral-port attach flow (Retry USB / Check again). */
    fun retryAttach() = startWatching()

    /** Re-probes Android's MidiManager when returning to the foreground if USB is actively watched. */
    fun reprobeIfWatching() {
        if (watching) {
            coordinator.reprobe()
        }
    }

    fun stopWatching() {
        if (watching) {
            runCatching { midiManager.unregisterDeviceCallback(deviceCallback) }
            watching = false
        }
        reselection.forget()
        coordinator.stopWatching()
    }

    /** The "USB Peripheral Port" device, present only while the phone's USB function is set to MIDI. */
    private fun peripheralPortInfo(): MidiDeviceInfo? = midiManager.findUsbPeripheralPort()

    private fun scheduleOnMain(delayMs: Long, action: () -> Unit): () -> Unit {
        val runnable = Runnable(action)
        mainHandler.postDelayed(runnable, delayMs)
        return { mainHandler.removeCallbacks(runnable) }
    }

    private fun openPeripheralPorts(onResult: (ScoreUsbPortOutcome<OpenedPeripheralPorts>) -> Unit) {
        val info = peripheralPortInfo()
        if (info == null) {
            onResult(ScoreUsbPortOutcome.PortAbsent)
            return
        }
        val deviceId = info.id
        val openToken = handleRegistry.beginOpen(UsbPeripheralPortOwner.ScoreUsb)
        midiManager.openDevice(info, { opened ->
            handleRegistry.endOpen(openToken)
            if (openToken.isCancelled || !watching) {
                if (opened != null) {
                    runCatching { opened.close() }
                    handleRegistry.noteHandleClosed(SystemClock.elapsedRealtime())
                }
                return@openDevice
            }
            if (opened == null) {
                val current = peripheralPortInfo()
                when {
                    current == null -> onResult(ScoreUsbPortOutcome.PortAbsent)
                    current.id != deviceId -> onResult(ScoreUsbPortOutcome.PortsBusy)
                    else -> onResult(ScoreUsbPortOutcome.DeviceOpenRefused)
                }
                return@openDevice
            }
            val input = runCatching { opened.openInputPort(0) }.getOrNull()
            val output = if (input != null) runCatching { opened.openOutputPort(0) }.getOrNull() else null
            if (input == null || output == null) {
                runCatching { input?.close() }
                runCatching { output?.close() }
                runCatching { opened.close() }
                handleRegistry.noteHandleClosed(SystemClock.elapsedRealtime())
                if (peripheralPortInfo() == null) {
                    onResult(ScoreUsbPortOutcome.PortAbsent)
                } else {
                    onResult(ScoreUsbPortOutcome.PortsBusy)
                }
                return@openDevice
            }
            val tokenRef = java.util.concurrent.atomic.AtomicReference<UsbPeripheralPortHandleToken?>(null)
            val handle = OpenedPeripheralPorts(
                deviceId = deviceId,
                device = opened,
                input = input,
                output = output,
                onClosed = {
                    tokenRef.get()?.let { token ->
                        handleRegistry.unregister(token, SystemClock.elapsedRealtime())
                    }
                },
            )
            val registryToken = handleRegistry.register(UsbPeripheralPortOwner.ScoreUsb) {
                handle.closeQuietly()
            }
            tokenRef.set(registryToken)
            handle.registryToken = registryToken
            if (openToken.isCancelled || !watching) {
                handle.closeQuietly()
                return@openDevice
            }
            onResult(ScoreUsbPortOutcome.Opened(handle))
        }, mainHandler)
    }

    private fun activateOpenedPorts(opened: OpenedPeripheralPorts) {
        val previous = activeSession
        activeSession = null
        previous?.close()
        val openedToken = opened.registryToken
        if (openedToken != null) {
            handleRegistry.closeAllExcept(
                keepToken = openedToken,
                nowElapsedMs = SystemClock.elapsedRealtime(),
            )
        }
        val sysExAccumulator = ScoreUsbMidiSysExAccumulator()
        val sessionTokenRef = java.util.concurrent.atomic.AtomicReference<UsbPeripheralPortHandleToken?>(null)
        lateinit var session: ActiveSession
        val pacing = ScoreUsbPacingSession(
            sender = MidiInputPortByteSender(opened.input),
            interMessageGapNanos = MinInterMessageGapNanos,
            onSendFailure = { handleStalePortFailure(session) },
        )
        val receiver = object : MidiReceiver() {
            override fun onSend(msg: ByteArray, offset: Int, count: Int, timestamp: Long) {
                if (session.closed.get()) return
                for (frame in sysExAccumulator.push(msg, offset, count)) {
                    if (session.closed.get()) return
                    engine.feedUsbMidiSysex(frame)?.let { decoded -> onMessageDecoded(session, decoded) }
                }
            }
        }
        session = ActiveSession(
            deviceId = opened.deviceId,
            device = opened.device,
            input = opened.input,
            output = opened.output,
            pacing = pacing,
            sysExAccumulator = sysExAccumulator,
            receiver = receiver,
            onClosed = {
                sessionTokenRef.get()?.let { token ->
                    handleRegistry.unregister(token, SystemClock.elapsedRealtime())
                }
            },
        )
        val sessionToken = handleRegistry.register(UsbPeripheralPortOwner.ScoreUsb) {
            session.close()
        }
        sessionTokenRef.set(sessionToken)
        // Ownership transferred to `session`; detach the temporary pre-activation token without closing.
        if (openedToken != null) {
            handleRegistry.detachWithoutClosing(openedToken)
        }
        activeSession = session
        opened.output.connect(receiver)
        val openedStatus = engine.openUsbMidiSession().let { initialStatus ->
            if (parseScorePairState(initialStatus) == "error" && engine.start()) {
                engine.openUsbMidiSession()
            } else {
                initialStatus
            }
        }
        if (parseScorePairState(openedStatus) == "error") {
            mainHandler.post {
                if (activeSession !== session || session.closed.get()) return@post
                coordinator.onSessionError(wasVerified = false)
            }
            return
        }
        // End the old fixed-state capture before the new MIDI-CI discovery.
        // Queue on the replacement port so closing the old sender cannot drop it.
        reselection.beforeDiscovery(opened.deviceId) { kind, payload ->
            send(session, kind, nextMessageId(), payload)
        }
        pacing.start("ScoreUsbMidiPace")
        startOutgoingPump(session)
        startStatusWatch(session)
    }

    private fun handleStalePortFailure(failedSession: ActiveSession) {
        mainHandler.post {
            if (activeSession !== failedSession) return@post
            coordinator.onStalePortFailure()
        }
    }

    /**
     * Called once a complete, checksum-verified ScoreWire message has
     * reassembled; see the class doc. `decodedJson` is
     * `{"kind":...,"message_id":...,"payload_base64":...}`; only the
     * `UmpStream` kind carries session bytes, which this hands to the live
     * `Destination::UsbMidi` session as incoming bytes.
     */
    private fun onMessageDecoded(session: ActiveSession, decodedJson: String) {
        parseDecodedUmpPayload(decodedJson)?.let { payload ->
            engine.pushUsbMidiIncoming(payload)
            return
        }
        if (!isScoreUsbGoodbye(decodedJson)) return
        // The USB peripheral survives a desktop app exit. Retire only the
        // session that received the frame, then rediscover over USB.
        mainHandler.post {
            if (activeSession !== session || session.closed.get()) return@post
            coordinator.onSessionError(wasVerified = session.verified.getAndSet(false))
        }
    }

    /** Moves every outgoing byte the live session writes into [session]'s pacing outbox, ScoreWire-encoded. */
    private fun startOutgoingPump(session: ActiveSession) {
        val thread = Thread({
            while (!session.closed.get() && !session.pacing.isClosed) {
                val payload = engine.takeUsbMidiOutgoing()
                if (payload != null) {
                    send(session, "UmpStream", nextMessageId(), payload)
                } else {
                    try {
                        Thread.sleep(2)
                    } catch (_: InterruptedException) {
                        break
                    }
                }
            }
        }, "ScoreUsbMidiOutgoingPump")
        thread.isDaemon = true
        session.outgoingPump = thread
        thread.start()
    }

    @Synchronized
    private fun nextMessageId(): Int {
        val id = nextMessageId
        nextMessageId = (nextMessageId + 1) and 0x3FFF // 14-bit, matching the ScoreWire frame header.
        return id
    }

    /**
     * Polls the session [engine.openUsbMidiSession] started and drives
     * `UsbLinkVerified` once MIDI-CI negotiation and staff confirmation reach
     * `ready` — cable presence alone never reaches that state, by design. A
     * verified session that later reports an error is treated as a lost link:
     * notes stop reaching Score exactly as a cable drop would, and Jammer must
     * not silently fall back to Wi-Fi.
     */
    private fun startStatusWatch(session: ActiveSession) {
        val thread = Thread({
            val tracker = ScoreUsbStatusTracker()
            while (!session.closed.get() && !session.pacing.isClosed) {
                when (val change = tracker.poll(engine.scorePairStatus())) {
                    ScoreUsbStatusChange.LinkVerified -> {
                        if (!session.closed.get()) {
                            mainHandler.post {
                                if (activeSession !== session || session.closed.get()) return@post
                                session.verified.set(true)
                                coordinator.onLinkVerified()
                            }
                        }
                    }
                    is ScoreUsbStatusChange.SessionError -> {
                        if (!session.closed.get()) {
                            mainHandler.post {
                                if (activeSession !== session || session.closed.get()) return@post
                                session.verified.set(false)
                                coordinator.onSessionError(wasVerified = change.wasVerified)
                            }
                        }
                        break
                    }
                    null -> Unit
                }
                try {
                    Thread.sleep(200)
                } catch (_: InterruptedException) {
                    break
                }
            }
        }, "ScoreUsbMidiStatus")
        thread.isDaemon = true
        session.statusWatch = thread
        thread.start()
    }

    /** Queues one ScoreWire-framed payload into [session]'s pacing loop. */
    private fun send(session: ActiveSession, kind: String, messageId: Int, payload: ByteArray) {
        val messagesJson = engine.encodeUsbMidi(kind, messageId, payload)
        for (message in decodeBase64MessageArray(messagesJson)) {
            if (!session.pacing.enqueue(message)) break
        }
    }

    private fun applyEvent(eventJson: String) {
        engine.applyUsbTransportEvent(eventJson)
    }

    private fun closePortsOnly() {
        val current = activeSession
        activeSession = null
        current?.close()
        handleRegistry.closeAll(
            owner = UsbPeripheralPortOwner.ScoreUsb,
            nowElapsedMs = SystemClock.elapsedRealtime(),
        )
    }

    private fun closeScoreOwnHandlesForAcquire(): Boolean {
        val nowMs = SystemClock.elapsedRealtime()
        val current = activeSession
        activeSession = null
        val closedActive = current != null
        current?.close()
        val cancelledOpens = handleRegistry.cancelInFlightOpens(UsbPeripheralPortOwner.ScoreUsb)
        val closedTracked = handleRegistry.closeAll(
            owner = UsbPeripheralPortOwner.ScoreUsb,
            nowElapsedMs = nowMs,
        )
        return closedActive || cancelledOpens || closedTracked
    }

    private fun sweepAllOwnPeripheralPortHandles(): Boolean {
        val nowMs = SystemClock.elapsedRealtime()
        val cancelledAny = handleRegistry.cancelInFlightOpens(owner = null)
        val closedAny = handleRegistry.closeAll(owner = null, nowElapsedMs = nowMs)
        return cancelledAny || closedAny
    }

    companion object {
        /** Mirrors `melo_realtime_session::score_usb_midi::MIN_INTER_MESSAGE_GAP` (3 ms). */
        private const val MinInterMessageGapNanos = 3_000_000L
    }
}

/** Main-thread state for explicit retries of an already verified USB connection. */
internal class ScoreUsbReselection {
    private var previousDevice: Int? = null

    fun remember(deviceId: Int) {
        previousDevice = deviceId
    }

    fun forget(deviceId: Int? = null) {
        if (deviceId == null || previousDevice == deviceId) previousDevice = null
    }

    fun beforeDiscovery(deviceId: Int, enqueue: (String, ByteArray) -> Unit) {
        val sameDevice = previousDevice == deviceId
        previousDevice = null
        if (sameDevice) enqueue("Control", "bye".encodeToByteArray())
    }
}

/** Minimal send/close seam over Android's [MidiInputPort] so pacing lifecycle races are JVM-testable. */
internal interface ScoreUsbByteSender {
    fun send(message: ByteArray)
    fun close()
}

/**
 * Per-session, synchronized pacing sender for one opened USB-MIDI peripheral
 * output handle. Coordinates [sendOne] and [close] with a lock and atomic
 * closed flag, and treats [IOException] / [IllegalStateException] (closed or
 * re-enumerated Android `MidiInputPort`) as a clean loop stop rather than an
 * uncaught fatal exception.
 */
internal class ScoreUsbPacingSession(
    private val sender: ScoreUsbByteSender,
    private val interMessageGapNanos: Long = 3_000_000L,
    private val pollTimeoutMs: Long = 200L,
    private val onSendFailure: (Throwable) -> Unit = {},
) {
    private val sendLock = Any()
    private val closed = AtomicBoolean(false)
    private val senderClosed = AtomicBoolean(false)
    private val outbox = LinkedBlockingQueue<ByteArray>()
    @Volatile private var worker: Thread? = null

    val isClosed: Boolean get() = closed.get()

    private fun closeSenderOnce() {
        synchronized(sendLock) {
            if (senderClosed.compareAndSet(false, true)) {
                runCatching { sender.close() }
            }
        }
    }

    fun enqueue(message: ByteArray): Boolean {
        if (closed.get()) return false
        return outbox.offer(message)
    }

    fun start(threadName: String = "ScoreUsbMidiPace") {
        if (closed.get()) return
        val thread = Thread({ runLoop() }, threadName)
        thread.isDaemon = true
        worker = thread
        thread.start()
    }

    internal fun runLoop() {
        while (!closed.get()) {
            val message = try {
                outbox.poll(pollTimeoutMs, TimeUnit.MILLISECONDS)
            } catch (_: InterruptedException) {
                break
            } ?: continue
            if (!sendOne(message)) break
            if (!closed.get() && interMessageGapNanos > 0L) {
                LockSupport.parkNanos(interMessageGapNanos)
            }
        }
    }

    /**
     * Sends [message] under [sendLock] if this session is still open. Returns
     * false when the session is already closed or when [sender] throws
     * [IOException] / [IllegalStateException], stopping the pacing loop cleanly.
     */
    internal fun sendOne(message: ByteArray): Boolean {
        val failure: Throwable? = synchronized(sendLock) {
            if (closed.get()) return false
            try {
                sender.send(message)
                null
            } catch (error: IOException) {
                error
            } catch (error: IllegalStateException) {
                error
            }
        }
        if (failure != null) {
            val wasOpen = closed.compareAndSet(false, true)
            outbox.clear()
            closeSenderOnce()
            if (wasOpen) {
                onSendFailure(failure)
            }
            return false
        }
        return true
    }

    fun close() {
        closed.set(true)
        outbox.clear()
        val currentWorker = worker
        worker = null
        currentWorker?.interrupt()
        closeSenderOnce()
    }
}

/**
 * Accumulates raw MIDI 1.0 byte-stream slices from Android's
 * [MidiReceiver.onSend] into complete `F0 ... F7` System Exclusive frames.
 *
 * USB-MIDI Full-Speed bulk transfers slice SysEx messages on 64-byte packet
 * boundaries, and ALSA rawmidi reads may either split one SysEx across
 * multiple callbacks or coalesce several MIDI messages into one buffer.
 * Matches Score's `SysExAccumulator::pushMidi10Bytes`: ignores interleaved
 * System Real-Time bytes (`0xF8..0xFF`), aborts an unfinished SysEx on any
 * other status byte (`>= 0x80`), and bounds memory at [MaxSysExBytes].
 */
internal class ScoreUsbMidiSysExAccumulator {
    private var active = false
    private val buffer = ByteArrayOutputStream()

    @Synchronized
    fun reset() {
        active = false
        buffer.reset()
    }

    @Synchronized
    fun push(bytes: ByteArray, offset: Int = 0, count: Int = bytes.size - offset): List<ByteArray> {
        if (count <= 0) return emptyList()
        val start = offset.coerceAtLeast(0)
        val end = (start + count).coerceAtMost(bytes.size)
        if (start >= end) return emptyList()
        val completed = ArrayList<ByteArray>(1)
        for (index in start until end) {
            val value = bytes[index].toInt() and 0xFF
            if (value >= 0xF8) {
                // System Real-Time bytes may interleave inside SysEx without ending it.
                continue
            }
            if (value == 0xF0) {
                buffer.reset()
                buffer.write(0xF0)
                active = true
                continue
            }
            if (!active) continue
            if (value == 0xF7) {
                buffer.write(0xF7)
                completed += buffer.toByteArray()
                buffer.reset()
                active = false
                continue
            }
            if (value >= 0x80) {
                // Any non-realtime status byte aborts an unfinished SysEx frame.
                buffer.reset()
                active = false
                continue
            }
            if (buffer.size() + 1 >= MaxSysExBytes) {
                buffer.reset()
                active = false
                continue
            }
            buffer.write(value)
        }
        return completed
    }

    companion object {
        const val MaxSysExBytes = 4096
    }
}

/** One lifecycle transition observed from `JammerAudioEngine.scorePairStatus()`. */
internal sealed interface ScoreUsbStatusChange {
    data object LinkVerified : ScoreUsbStatusChange
    data class SessionError(val wasVerified: Boolean) : ScoreUsbStatusChange
}

/**
 * Translates `JammerAudioEngine.scorePairStatus()` snapshots into transport
 * lifecycle transitions. Only `"ready"` verifies the USB link (never cable
 * presence alone, and never `"waiting_for_staff"` before Score confirms the
 * staff); `"error"` reports whether the link had already been verified so the
 * coordinator can block a lost verified link or retry an unverified handshake
 * without misreporting a missing cable while Android's USB-MIDI peripheral
 * port is present.
 */
internal class ScoreUsbStatusTracker {
    var verified: Boolean = false
        private set

    fun poll(statusJson: String?): ScoreUsbStatusChange? = pollState(parseScorePairState(statusJson))

    fun pollState(state: String?): ScoreUsbStatusChange? = when (state) {
        "ready" -> if (!verified) {
            verified = true
            ScoreUsbStatusChange.LinkVerified
        } else null
        "error" -> {
            val wasVerified = verified
            verified = false
            ScoreUsbStatusChange.SessionError(wasVerified = wasVerified)
        }
        else -> null
    }

    fun onStatusJson(statusJson: String?): String? = onStatusState(parseScorePairState(statusJson))

    fun onStatusState(state: String?): String? = when (state) {
        "ready" -> if (!verified) {
            verified = true
            """{"event":"UsbLinkVerified"}"""
        } else null
        "error" -> if (verified) {
            verified = false
            """{"event":"CableDetached"}"""
        } else null
        else -> null
    }
}

internal fun parseScorePairState(statusJson: String?): String? {
    if (statusJson.isNullOrBlank()) return null
    return runCatching {
        Json.parseToJsonElement(statusJson).jsonObject["state"]?.jsonPrimitive?.contentOrNull
    }.getOrNull()
}

/**
 * Extracts the raw UMP payload bytes from one `nativeUsbMidiFeedSysexJson`
 * decoded message (`{"kind":"UmpStream","message_id":N,"payload_base64":"..."}`).
 * Returns null for error envelopes or non-`UmpStream` payloads.
 */
internal fun parseDecodedUmpPayload(decodedJson: String): ByteArray? = runCatching {
    val root = Json.parseToJsonElement(decodedJson).jsonObject
    if (root["error"] != null) return null
    if (root["kind"]?.jsonPrimitive?.contentOrNull != "UmpStream") return null
    val base64 = root["payload_base64"]?.jsonPrimitive?.contentOrNull ?: return null
    Base64.getDecoder().decode(base64)
}.getOrNull()

/** Only a complete Control message from the native ScoreWire reassembler can end a session. */
internal fun isScoreUsbGoodbye(decodedJson: String): Boolean = runCatching {
    val root = Json.parseToJsonElement(decodedJson).jsonObject
    root["error"] == null && root["kind"]?.jsonPrimitive?.contentOrNull == "Control" &&
        root["payload_base64"]?.jsonPrimitive?.contentOrNull == Base64.getEncoder().encodeToString("bye".encodeToByteArray())
}.getOrDefault(false)

/** Subsystem inside Jammer that currently owns an Android USB-MIDI peripheral-port handle or open request. */
internal enum class UsbPeripheralPortOwner {
    ScoreUsb,
    ExternalMidi,
}

/** Opaque handle token registered in [UsbPeripheralPortHandleRegistry]. */
internal class UsbPeripheralPortHandleToken internal constructor(
    val owner: UsbPeripheralPortOwner,
)

/** Cancellation token for one asynchronous `MidiManager.openDevice` call on the USB-MIDI peripheral port. */
internal class UsbPeripheralPortOpenToken internal constructor(
    val owner: UsbPeripheralPortOwner,
) {
    @Volatile internal var cancelled: Boolean = false
    val isCancelled: Boolean get() = cancelled
}

/**
 * Tracks every open `MidiDevice` / `MidiInputPort` / `MidiOutputPort` handle
 * and in-flight `MidiManager.openDevice` request that Jammer itself owns on
 * Android's USB-MIDI peripheral port (across both Score USB and External MIDI).
 *
 * Keeps Jammer from ever locking itself out across retries, re-enumeration,
 * late `openDevice` callbacks, or Activity recreation, and records when Jammer
 * last closed a handle so re-open can settle past Android's asynchronous
 * Binder/MidiService teardown. Pure JVM and thread-safe for unit testing.
 */
internal class UsbPeripheralPortHandleRegistry {
    private class Entry(
        val token: UsbPeripheralPortHandleToken,
        val close: () -> Unit,
    )

    private val lock = Any()
    private val openHandles = LinkedHashMap<UsbPeripheralPortHandleToken, Entry>()
    private val inFlightOpens = LinkedHashSet<UsbPeripheralPortOpenToken>()
    private var lastClosedElapsedMs: Long = Long.MIN_VALUE

    fun register(owner: UsbPeripheralPortOwner, close: () -> Unit): UsbPeripheralPortHandleToken {
        val token = UsbPeripheralPortHandleToken(owner)
        synchronized(lock) {
            openHandles[token] = Entry(token, close)
        }
        return token
    }

    fun unregister(token: UsbPeripheralPortHandleToken, nowElapsedMs: Long) {
        synchronized(lock) {
            if (openHandles.remove(token) != null) {
                recordClosedLocked(nowElapsedMs)
            }
        }
    }

    /** Detaches [token] during ownership transfer (e.g., opened ports -> ActiveSession) without marking a close. */
    fun detachWithoutClosing(token: UsbPeripheralPortHandleToken) {
        synchronized(lock) {
            openHandles.remove(token)
        }
    }

    fun beginOpen(owner: UsbPeripheralPortOwner): UsbPeripheralPortOpenToken {
        val token = UsbPeripheralPortOpenToken(owner)
        synchronized(lock) {
            inFlightOpens += token
        }
        return token
    }

    fun endOpen(token: UsbPeripheralPortOpenToken) {
        synchronized(lock) {
            inFlightOpens.remove(token)
        }
    }

    fun cancelInFlightOpens(owner: UsbPeripheralPortOwner? = null): Boolean {
        synchronized(lock) {
            var any = false
            for (token in inFlightOpens) {
                if (owner == null || token.owner == owner) {
                    token.cancelled = true
                    any = true
                }
            }
            return any
        }
    }

    fun closeAll(owner: UsbPeripheralPortOwner? = null, nowElapsedMs: Long): Boolean {
        val toClose = synchronized(lock) {
            val matching = openHandles.values.filter { owner == null || it.token.owner == owner }
            for (entry in matching) {
                openHandles.remove(entry.token)
            }
            if (matching.isNotEmpty()) {
                recordClosedLocked(nowElapsedMs)
            }
            matching
        }
        for (entry in toClose) {
            runCatching { entry.close() }
        }
        return toClose.isNotEmpty()
    }

    fun closeAllExcept(keepToken: UsbPeripheralPortHandleToken, nowElapsedMs: Long): Boolean {
        val toClose = synchronized(lock) {
            val matching = openHandles.values.filter { it.token !== keepToken }
            for (entry in matching) {
                openHandles.remove(entry.token)
            }
            if (matching.isNotEmpty()) {
                recordClosedLocked(nowElapsedMs)
            }
            matching
        }
        for (entry in toClose) {
            runCatching { entry.close() }
        }
        return toClose.isNotEmpty()
    }

    fun noteHandleClosed(nowElapsedMs: Long) {
        synchronized(lock) {
            recordClosedLocked(nowElapsedMs)
        }
    }

    fun hasOpenHandles(owner: UsbPeripheralPortOwner? = null): Boolean = synchronized(lock) {
        if (owner == null) openHandles.isNotEmpty()
        else openHandles.keys.any { it.owner == owner }
    }

    fun hasPendingOpens(owner: UsbPeripheralPortOwner? = null): Boolean = synchronized(lock) {
        if (owner == null) inFlightOpens.isNotEmpty()
        else inFlightOpens.any { it.owner == owner }
    }

    fun hasAnyActivity(owner: UsbPeripheralPortOwner? = null): Boolean = synchronized(lock) {
        val handles = if (owner == null) openHandles.isNotEmpty() else openHandles.keys.any { it.owner == owner }
        val opens = if (owner == null) inFlightOpens.isNotEmpty() else inFlightOpens.any { it.owner == owner }
        handles || opens
    }

    fun remainingSettleDelayMs(nowElapsedMs: Long, settleWindowMs: Long): Long = synchronized(lock) {
        if (settleWindowMs <= 0L || lastClosedElapsedMs == Long.MIN_VALUE) return 0L
        val elapsed = (nowElapsedMs - lastClosedElapsedMs).coerceAtLeast(0L)
        (settleWindowMs - elapsed).coerceAtLeast(0L)
    }

    private fun recordClosedLocked(nowElapsedMs: Long) {
        if (lastClosedElapsedMs == Long.MIN_VALUE || nowElapsedMs > lastClosedElapsedMs) {
            lastClosedElapsedMs = nowElapsedMs
        }
    }
}

/** Process-wide registry shared by [ScoreUsbMidiTransport] and Android External MIDI on the USB-MIDI peripheral port. */
internal val ProcessUsbPeripheralPortHandles = UsbPeripheralPortHandleRegistry()

/** Result of one attempt to open Android's USB-MIDI peripheral device and its port 0 pair. */
internal sealed interface ScoreUsbPortOutcome<out T> {
    data object PortAbsent : ScoreUsbPortOutcome<Nothing>
    data object DeviceOpenRefused : ScoreUsbPortOutcome<Nothing>
    data object PortsBusy : ScoreUsbPortOutcome<Nothing>
    data class Opened<T>(val handle: T) : ScoreUsbPortOutcome<T>
}

/**
 * Coordinates releasing Jammer's own Score USB and External MIDI holds on the
 * Android USB-MIDI peripheral port and acquiring port 0 for
 * [ScoreUsbMidiTransport] without false "USB mode is set to Charging" or
 * false "already in use by another app" diagnostics.
 *
 * Kept free of Android framework types so JVM unit tests exercise the exact
 * yield, self-close, asynchronous-close settle/retry window, self-hold guard,
 * and diagnostic-mapping logic.
 */
internal class ScoreUsbPortAcquisition<T>(
    private val releaseExternalMidiPeripheralPort: () -> Boolean,
    private val closeCurrentHandle: () -> Unit,
    private val openDeviceAndPorts: (onResult: (ScoreUsbPortOutcome<T>) -> Unit) -> Unit,
    private val scheduleRetry: (delayMs: Long, action: () -> Unit) -> Unit,
    private val onOpened: (T) -> Unit,
    private val onDiscardLateHandle: (T) -> Unit,
    private val onDiagnostic: (diagnosticCode: String) -> Unit,
    private val onPortAbsent: () -> Unit = {},
    private val closeAllOwnHandles: () -> Boolean = {
        closeCurrentHandle()
        false
    },
    private val sweepRemainingOwnHandles: () -> Boolean = { false },
    private val hasOwnPeripheralPortHold: () -> Boolean = { false },
    private val remainingSettleDelayMs: () -> Long = { 0L },
    private val onSelfPortClosePending: () -> Unit = {},
    private val portBusyRetryDelaysMs: List<Long> = DefaultPortBusyRetryDelaysMs,
) {
    private var generation = 0

    var inFlight: Boolean = false
        private set

    /**
     * Releases any prior Score USB handle and any External MIDI hold on the
     * Android USB-MIDI peripheral port BEFORE opening port 0. When Jammer just
     * closed one of its own handles, waits for Android's asynchronous close
     * settle window first, and if port 0 still reports busy retries across
     * [portBusyRetryDelaysMs] while re-releasing any own hold. Never emits
     * `usbmidi.android-port-busy` while Jammer itself still holds or has an
     * in-flight open on the peripheral port; only if another app genuinely
     * holds port 0 after Jammer has released all of its own handles and
     * exhausted the retry budget does it emit `usbmidi.android-port-busy` —
     * and never `usbmidi.android-usb-mode-charging`, because the peripheral
     * port's presence already proves the phone is in MIDI mode.
     */
    fun acquire() {
        val expected = ++generation
        inFlight = true
        val closedSelf = closeAllOwnHandles()
        val releasedExternal = releaseExternalMidiPeripheralPort()
        val swept = sweepRemainingOwnHandles()
        val settleMs = remainingSettleDelayMs().coerceAtLeast(0L)
        if (settleMs > 0L) {
            scheduleRetry(settleMs) {
                if (expected != generation) return@scheduleRetry
                closeAllOwnHandles()
                releaseExternalMidiPeripheralPort()
                sweepRemainingOwnHandles()
                attemptOpen(expected, attempt = 0, releasedOwnInAcquire = true)
            }
        } else {
            attemptOpen(
                expected = expected,
                attempt = 0,
                releasedOwnInAcquire = closedSelf || releasedExternal || swept,
            )
        }
    }

    /** Cancels any in-flight open or scheduled retry; late handles are discarded cleanly. */
    fun cancel() {
        generation += 1
        inFlight = false
    }

    private fun attemptOpen(expected: Int, attempt: Int, releasedOwnInAcquire: Boolean) {
        if (expected != generation) return
        openDeviceAndPorts { outcome ->
            if (expected != generation) {
                if (outcome is ScoreUsbPortOutcome.Opened) onDiscardLateHandle(outcome.handle)
                return@openDeviceAndPorts
            }
            when (outcome) {
                is ScoreUsbPortOutcome.Opened -> {
                    inFlight = false
                    onOpened(outcome.handle)
                }
                ScoreUsbPortOutcome.PortAbsent -> {
                    inFlight = false
                    onPortAbsent()
                }
                ScoreUsbPortOutcome.DeviceOpenRefused -> {
                    val closedSelf = closeAllOwnHandles()
                    val releasedExternal = releaseExternalMidiPeripheralPort()
                    val swept = sweepRemainingOwnHandles()
                    val stillSelfHeld = closedSelf || releasedExternal || swept || hasOwnPeripheralPortHold()
                    if ((releasedOwnInAcquire || stillSelfHeld) && attempt < portBusyRetryDelaysMs.size) {
                        scheduleRetry(portBusyRetryDelaysMs[attempt]) {
                            attemptOpen(expected, attempt + 1, releasedOwnInAcquire = true)
                        }
                    } else if (stillSelfHeld) {
                        inFlight = false
                        onSelfPortClosePending()
                    } else {
                        inFlight = false
                        onDiagnostic(DiagnosticPermissionPending)
                    }
                }
                ScoreUsbPortOutcome.PortsBusy -> {
                    val closedSelf = closeAllOwnHandles()
                    val releasedExternal = releaseExternalMidiPeripheralPort()
                    val swept = sweepRemainingOwnHandles()
                    val stillSelfHeld = closedSelf || releasedExternal || swept || hasOwnPeripheralPortHold()
                    val totalRetries = if (stillSelfHeld) {
                        portBusyRetryDelaysMs.size + MaxSelfHoldExtraRetries
                    } else {
                        portBusyRetryDelaysMs.size
                    }
                    if (attempt < totalRetries) {
                        val delayMs = portBusyRetryDelaysMs.getOrElse(attempt) {
                            portBusyRetryDelaysMs.lastOrNull() ?: PortBusyRetryDelayMs
                        }
                        scheduleRetry(delayMs) {
                            attemptOpen(
                                expected = expected,
                                attempt = attempt + 1,
                                releasedOwnInAcquire = releasedOwnInAcquire || stillSelfHeld,
                            )
                        }
                    } else if (stillSelfHeld) {
                        inFlight = false
                        onSelfPortClosePending()
                    } else {
                        inFlight = false
                        onDiagnostic(DiagnosticPortBusy)
                    }
                }
            }
        }
    }

    companion object {
        val DefaultPortBusyRetryDelaysMs: List<Long> = listOf(150L, 250L, 400L, 600L, 800L)
        const val MaxPortBusyRetries = 5
        const val MaxSelfHoldExtraRetries = 4
        const val PortBusyRetryDelayMs = 150L
        const val DefaultSelfCloseSettleDelayMs = 150L
        const val DiagnosticPermissionPending = "usbmidi.android-permission-pending"
        const val DiagnosticPortBusy = "usbmidi.android-port-busy"
    }
}

/**
 * Coordinates Android's USB-MIDI peripheral-port presence, automatic port
 * re-open, and Score handshake recovery against [ScoreUsbPortAcquisition] and
 * the shared Rust `TransportMachine`.
 *
 * Derives USB cable presence from the same Android `MidiManager` USB-MIDI
 * peripheral-port check used by Connect > External MIDI so the MeloPresto
 * Score USB section never displays `usbmidi.cable-not-detected` while
 * External MIDI shows "USB MIDI ready". Kept free of Android framework types
 * so JVM unit tests exercise re-enumeration, missed callbacks, stale-port
 * failures, handshake retries, self-close coordination, and zero Wi-Fi
 * fallback deterministically.
 */
internal class ScoreUsbConnectionCoordinator<H>(
    private val isPeripheralPortPresent: () -> Boolean,
    private val hasActiveSession: () -> Boolean,
    private val isActiveSessionVerified: () -> Boolean,
    private val activeSessionDeviceId: () -> Int? = { null },
    private val releaseExternalMidiPeripheralPort: () -> Boolean,
    private val closePortsOnly: () -> Unit,
    private val closeScorePair: () -> Unit,
    private val openDeviceAndPorts: (onResult: (ScoreUsbPortOutcome<H>) -> Unit) -> Unit,
    private val activateOpenedPorts: (H) -> Unit,
    private val discardLateHandle: (H) -> Unit,
    private val applyEvent: (String) -> Unit,
    private val schedule: (delayMs: Long, action: () -> Unit) -> () -> Unit,
    private val nowElapsedMs: () -> Long,
    private val closeAllOwnHandlesForAcquire: () -> Boolean = {
        closePortsOnly()
        false
    },
    private val sweepRemainingOwnHandles: () -> Boolean = { false },
    private val cancelInFlightOpens: () -> Unit = {},
    private val hasOwnPeripheralPortHold: () -> Boolean = { false },
    private val remainingSettleDelayMs: () -> Long = { 0L },
    private val cableAbsenceGraceMs: Long = DefaultCableAbsenceGraceMs,
    private val autoReattachCooldownMs: Long = DefaultAutoReattachCooldownMs,
    private val maxRetryBackoffMs: Long = DefaultMaxRetryBackoffMs,
    private val reprobeIntervalMs: Long = DefaultReprobeIntervalMs,
) {
    var isWatching: Boolean = false
        private set

    private var lastAutoReattachElapsedMs: Long = Long.MIN_VALUE
    private var consecutiveRecoveryFailures: Int = 0
    private var reportedCableAbsent: Boolean = false
    private var lastOpenFailureDiagnostic: String? = null

    private var cancelDetachGrace: (() -> Unit)? = null
    private var cancelReattachRetry: (() -> Unit)? = null
    private var cancelReprobe: (() -> Unit)? = null
    private var cancelPortBusyRetry: (() -> Unit)? = null

    private val acquisition = ScoreUsbPortAcquisition<H>(
        releaseExternalMidiPeripheralPort = releaseExternalMidiPeripheralPort,
        closeCurrentHandle = closePortsOnly,
        openDeviceAndPorts = openDeviceAndPorts,
        scheduleRetry = { delayMs, action ->
            cancelPortBusyRetry?.invoke()
            cancelPortBusyRetry = schedule(delayMs) {
                cancelPortBusyRetry = null
                action()
            }
        },
        onOpened = { handle ->
            if (!isWatching) {
                discardLateHandle(handle)
            } else {
                reportedCableAbsent = false
                lastOpenFailureDiagnostic = null
                applyEvent(EventCableAttached)
                activateOpenedPorts(handle)
            }
        },
        onDiscardLateHandle = discardLateHandle,
        onDiagnostic = { code ->
            if (isWatching) {
                lastOpenFailureDiagnostic = code
                reportedCableAbsent = false
                applyEvent("""{"event":"UsbCableUnusable","diagnostic_code":"$code"}""")
            }
        },
        onPortAbsent = {
            if (isWatching) {
                if (isPeripheralPortPresent()) {
                    scheduleReattach(immediateIfAllowed = false)
                } else {
                    scheduleCableAbsenceCheck(absenceEventJson = EventUsbNoCableAfterWait)
                }
            }
        },
        closeAllOwnHandles = closeAllOwnHandlesForAcquire,
        sweepRemainingOwnHandles = sweepRemainingOwnHandles,
        hasOwnPeripheralPortHold = hasOwnPeripheralPortHold,
        remainingSettleDelayMs = remainingSettleDelayMs,
        onSelfPortClosePending = {
            if (isWatching) {
                lastOpenFailureDiagnostic = null
                reportedCableAbsent = false
                if (isPeripheralPortPresent()) {
                    applyEvent(EventCableAttached)
                    scheduleReattach(immediateIfAllowed = false)
                } else {
                    scheduleCableAbsenceCheck(absenceEventJson = EventUsbNoCableAfterWait)
                }
            }
        },
    )

    fun startWatching() {
        val hadActiveSession = hasActiveSession()
        isWatching = true
        lastOpenFailureDiagnostic = null
        consecutiveRecoveryFailures = 0
        cancelPendingTimers()
        cancelAcquisition()
        if (hadActiveSession) {
            closeScorePair()
        }
        scheduleNextReprobe()
        if (isPeripheralPortPresent()) {
            reportedCableAbsent = false
            beginAcquire()
        } else {
            closePortsOnly()
            scheduleCableAbsenceCheck(absenceEventJson = EventUsbNoCableAfterWait)
        }
    }

    fun stopWatching() {
        isWatching = false
        reportedCableAbsent = false
        lastOpenFailureDiagnostic = null
        consecutiveRecoveryFailures = 0
        cancelPendingTimers()
        cancelAcquisition()
        closePortsOnly()
        closeScorePair()
    }

    fun onPeripheralPortAdded(addedDeviceId: Int? = null) {
        if (!isWatching) return
        cancelDetachGrace()
        lastOpenFailureDiagnostic = null
        consecutiveRecoveryFailures = 0
        if (reportedCableAbsent) {
            reportedCableAbsent = false
            applyEvent(EventCableAttached)
        }
        val currentId = activeSessionDeviceId()
        if (addedDeviceId != null && hasActiveSession() && currentId == addedDeviceId) {
            return
        }
        beginAcquire()
    }

    fun onPeripheralPortRemoved(removedDeviceId: Int? = null) {
        if (!isWatching) return
        val currentId = activeSessionDeviceId()
        if (removedDeviceId != null && currentId != null && removedDeviceId != currentId) {
            return
        }
        val wasVerified = isActiveSessionVerified()
        cancelAcquisition()
        cancelReattachRetry()
        closePortsOnly()
        closeScorePair()

        if (isPeripheralPortPresent()) {
            handleRecoveryWhilePortPresent(wasVerified = wasVerified, immediateIfAllowed = true)
        } else if (wasVerified) {
            reportedCableAbsent = true
            applyEvent(EventCableDetached)
        } else {
            scheduleCableAbsenceCheck(absenceEventJson = EventCableDetached)
        }
    }

    fun onStalePortFailure() {
        if (!isWatching) return
        val wasVerified = isActiveSessionVerified()
        cancelAcquisition()
        closePortsOnly()
        closeScorePair()

        if (isPeripheralPortPresent()) {
            handleRecoveryWhilePortPresent(wasVerified = wasVerified, immediateIfAllowed = true)
        } else if (wasVerified) {
            reportedCableAbsent = true
            applyEvent(EventCableDetached)
        } else {
            scheduleCableAbsenceCheck(absenceEventJson = EventCableDetached)
        }
    }

    fun onSessionError(wasVerified: Boolean) {
        if (!isWatching) return
        cancelAcquisition()
        closePortsOnly()
        closeScorePair()

        if (isPeripheralPortPresent()) {
            handleRecoveryWhilePortPresent(wasVerified = wasVerified, immediateIfAllowed = false)
        } else if (wasVerified) {
            reportedCableAbsent = true
            applyEvent(EventCableDetached)
        } else {
            scheduleCableAbsenceCheck(absenceEventJson = EventCableDetached)
        }
    }

    fun onLinkVerified() {
        if (!isWatching) return
        consecutiveRecoveryFailures = 0
        reportedCableAbsent = false
        lastOpenFailureDiagnostic = null
        cancelDetachGrace()
        cancelReattachRetry()
        applyEvent(EventUsbLinkVerified)
    }

    fun reprobe() {
        if (!isWatching) return
        val present = isPeripheralPortPresent()
        if (present) {
            cancelDetachGrace()
            if (reportedCableAbsent) {
                reportedCableAbsent = false
                if (lastOpenFailureDiagnostic == null) {
                    applyEvent(EventCableAttached)
                }
            }
            if (!hasActiveSession() && !acquisition.inFlight && cancelReattachRetry == null && lastOpenFailureDiagnostic == null) {
                beginAcquire()
            }
        } else {
            if (hasActiveSession()) {
                val wasVerified = isActiveSessionVerified()
                cancelAcquisition()
                cancelReattachRetry()
                closePortsOnly()
                closeScorePair()
                if (wasVerified) {
                    reportedCableAbsent = true
                    applyEvent(EventCableDetached)
                } else {
                    scheduleCableAbsenceCheck(absenceEventJson = EventCableDetached)
                }
            } else if (!acquisition.inFlight && !reportedCableAbsent && cancelDetachGrace == null) {
                scheduleCableAbsenceCheck(absenceEventJson = EventUsbNoCableAfterWait)
            }
        }
    }

    private fun cancelAcquisition() {
        acquisition.cancel()
        cancelPortBusyRetry?.invoke()
        cancelPortBusyRetry = null
        cancelInFlightOpens()
    }

    private fun beginAcquire() {
        if (!isWatching) return
        cancelDetachGrace()
        cancelReattachRetry()
        lastOpenFailureDiagnostic = null
        acquisition.acquire()
    }

    private fun handleRecoveryWhilePortPresent(
        wasVerified: Boolean,
        immediateIfAllowed: Boolean,
    ) {
        cancelDetachGrace()
        reportedCableAbsent = false
        if (wasVerified) {
            applyEvent(EventUsbTransportErrorWaiting)
        } else {
            applyEvent(EventCableAttached)
        }
        scheduleReattach(immediateIfAllowed = immediateIfAllowed)
    }

    private fun scheduleReattach(immediateIfAllowed: Boolean) {
        cancelReattachRetry()
        val nowMs = nowElapsedMs()
        val elapsedSinceLastMs = if (lastAutoReattachElapsedMs == Long.MIN_VALUE) {
            Long.MAX_VALUE
        } else {
            (nowMs - lastAutoReattachElapsedMs).coerceAtLeast(0L)
        }
        if (elapsedSinceLastMs >= maxRetryBackoffMs) {
            consecutiveRecoveryFailures = 0
        }
        val backoffMs = computeRecoveryBackoffMs(consecutiveRecoveryFailures)
        val delayMs = when {
            immediateIfAllowed && elapsedSinceLastMs >= autoReattachCooldownMs -> 0L
            immediateIfAllowed -> (backoffMs - elapsedSinceLastMs).coerceAtLeast(MinimumRetryDelayMs)
            else -> backoffMs
        }
        consecutiveRecoveryFailures = (consecutiveRecoveryFailures + 1).coerceAtMost(MaxBackoffSteps)
        if (delayMs == 0L) {
            lastAutoReattachElapsedMs = nowMs
            beginAcquire()
        } else {
            cancelReattachRetry = schedule(delayMs) {
                cancelReattachRetry = null
                if (!isWatching) return@schedule
                if (isPeripheralPortPresent()) {
                    lastAutoReattachElapsedMs = nowElapsedMs()
                    beginAcquire()
                } else {
                    scheduleCableAbsenceCheck(absenceEventJson = EventCableDetached)
                }
            }
        }
    }

    private fun computeRecoveryBackoffMs(failures: Int): Long {
        if (failures <= 1) return autoReattachCooldownMs
        var delay = autoReattachCooldownMs
        repeat((failures - 1).coerceAtMost(MaxBackoffSteps)) {
            delay = (delay * 2L).coerceAtMost(maxRetryBackoffMs)
        }
        return delay
    }

    private fun scheduleCableAbsenceCheck(absenceEventJson: String) {
        cancelDetachGrace()
        cancelDetachGrace = schedule(cableAbsenceGraceMs) {
            cancelDetachGrace = null
            if (!isWatching) return@schedule
            if (isPeripheralPortPresent()) {
                if (!hasActiveSession() && !acquisition.inFlight && cancelReattachRetry == null && lastOpenFailureDiagnostic == null) {
                    beginAcquire()
                } else if (reportedCableAbsent) {
                    reportedCableAbsent = false
                    applyEvent(EventCableAttached)
                }
            } else {
                reportedCableAbsent = true
                applyEvent(absenceEventJson)
            }
        }
    }

    private fun scheduleNextReprobe() {
        cancelReprobe()
        if (!isWatching || reprobeIntervalMs <= 0L) return
        cancelReprobe = schedule(reprobeIntervalMs) {
            cancelReprobe = null
            if (!isWatching) return@schedule
            reprobe()
            scheduleNextReprobe()
        }
    }

    private fun cancelDetachGrace() {
        cancelDetachGrace?.invoke()
        cancelDetachGrace = null
    }

    private fun cancelReattachRetry() {
        cancelReattachRetry?.invoke()
        cancelReattachRetry = null
    }

    private fun cancelReprobe() {
        cancelReprobe?.invoke()
        cancelReprobe = null
    }

    private fun cancelPendingTimers() {
        cancelDetachGrace()
        cancelReattachRetry()
        cancelReprobe()
        cancelPortBusyRetry?.invoke()
        cancelPortBusyRetry = null
    }

    companion object {
        const val DefaultCableAbsenceGraceMs = 750L
        const val DefaultAutoReattachCooldownMs = 1_000L
        const val DefaultMaxRetryBackoffMs = 3_000L
        const val DefaultReprobeIntervalMs = 1_500L
        private const val MinimumRetryDelayMs = 150L
        private const val MaxBackoffSteps = 4

        const val EventCableAttached = """{"event":"CableAttached"}"""
        const val EventCableDetached = """{"event":"CableDetached"}"""
        const val EventUsbLinkVerified = """{"event":"UsbLinkVerified"}"""
        const val EventUsbNoCableAfterWait =
            """{"event":"UsbNoCableAfterWait","diagnostic_code":"usbmidi.cable-not-detected"}"""
        const val EventUsbTransportErrorWaiting =
            """{"event":"UsbTransportError","diagnostic_code":"transport.usb-selected-waiting"}"""
    }
}

/** Shared Android `MidiManager` peripheral-port matcher used by both Score USB and External MIDI. */
internal fun MidiDeviceInfo.isUsbPeripheralPort(): Boolean = matchesUsbPeripheralPort(
    name = properties.getString(MidiDeviceInfo.PROPERTY_NAME),
    product = properties.getString(MidiDeviceInfo.PROPERTY_PRODUCT),
)

/** Shared Android `MidiManager` query for the class-compliant USB-MIDI peripheral port. */
internal fun MidiManager.findUsbPeripheralPort(): MidiDeviceInfo? =
    getDevicesForTransport(MidiManager.TRANSPORT_MIDI_BYTE_STREAM).firstOrNull { it.isUsbPeripheralPort() }

/** The exact device name stock Android assigns the USB peripheral-mode MIDI port. */
internal const val UsbPeripheralPortName = "USB Peripheral Port"

/**
 * Matches Android's class-compliant USB-MIDI peripheral port across AOSP and
 * OEM builds. Stock AOSP reports `PROPERTY_NAME == "USB Peripheral Port"`,
 * but a physical Samsung Galaxy Z Fold instead reports
 * `PROPERTY_NAME == "Android USB Peripheral Port"` with
 * `PROPERTY_PRODUCT == "USB Peripheral Port"` — a strict equality check on
 * [MidiDeviceInfo.PROPERTY_NAME] alone left Jammer stuck in
 * `usbmidi.cable-not-detected` on that device, sending zero SysEx bytes.
 * Matching on either property, case-insensitively, covers both shapes.
 */
internal fun matchesUsbPeripheralPort(name: String?, product: String?): Boolean =
    product?.equals(UsbPeripheralPortName, ignoreCase = true) == true ||
        name?.contains(UsbPeripheralPortName, ignoreCase = true) == true

/** Decodes the `["base64...", ...]` JSON array [JammerAudioEngine.encodeUsbMidi] returns. */
internal fun decodeBase64MessageArray(json: String): List<ByteArray> = runCatching {
    val decoder = Base64.getDecoder()
    Json.parseToJsonElement(json).jsonArray.map { element ->
        decoder.decode(element.jsonPrimitive.content)
    }
}.getOrDefault(emptyList())
