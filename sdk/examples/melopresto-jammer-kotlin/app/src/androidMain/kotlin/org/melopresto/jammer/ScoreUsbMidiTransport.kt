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
) {
    private data class OpenedPeripheralPorts(
        val device: MidiDevice,
        val input: MidiInputPort,
        val output: MidiOutputPort,
    ) {
        fun closeQuietly() {
            runCatching { input.close() }
            runCatching { output.close() }
            runCatching { device.close() }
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
     * its own [ScoreUsbMidiSysExAccumulator], and its own worker threads so a
     * reopen ("Check again", "Retry USB", or USB re-enumeration) can never leave
     * an earlier session's threads sending on a closed [MidiInputPort] or
     * consuming packets meant for the replacement session.
     */
    private class ActiveSession(
        val device: MidiDevice,
        val output: MidiOutputPort,
        val pacing: ScoreUsbPacingSession,
        val sysExAccumulator: ScoreUsbMidiSysExAccumulator,
        val receiver: MidiReceiver,
    ) {
        val closed = AtomicBoolean(false)
        @Volatile var outgoingPump: Thread? = null
        @Volatile var statusWatch: Thread? = null

        fun close() {
            if (!closed.compareAndSet(false, true)) return
            pacing.close()
            outgoingPump?.interrupt()
            statusWatch?.interrupt()
            outgoingPump = null
            statusWatch = null
            sysExAccumulator.reset()
            runCatching { output.disconnect(receiver) }
            runCatching { output.close() }
            runCatching { device.close() }
        }
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    @Volatile private var activeSession: ActiveSession? = null
    private var watching = false
    private var nextMessageId = 0
    private var lastAutoReattachElapsedMs = 0L

    private val acquisition = ScoreUsbPortAcquisition<OpenedPeripheralPorts>(
        releaseExternalMidiPeripheralPort = releaseExternalMidiPeripheralPort,
        closeCurrentHandle = ::closePortsOnly,
        openDeviceAndPorts = ::openPeripheralPorts,
        scheduleRetry = { delayMs, action -> mainHandler.postDelayed(action, delayMs) },
        onOpened = ::activateOpenedPorts,
        onDiscardLateHandle = { it.closeQuietly() },
        onDiagnostic = { code -> applyEvent("""{"event":"UsbCableUnusable","diagnostic_code":"$code"}""") },
    )

    private val deviceCallback = object : MidiManager.DeviceCallback() {
        override fun onDeviceAdded(info: MidiDeviceInfo) {
            if (info.isUsbPeripheralPort()) onCableAttached()
        }
        override fun onDeviceRemoved(info: MidiDeviceInfo) {
            if (info.isUsbPeripheralPort()) onCableDetached()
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
        if (peripheralPortInfo() != null) {
            onCableAttached()
        } else {
            applyEvent("""{"event":"UsbNoCableAfterWait","diagnostic_code":"usbmidi.cable-not-detected"}""")
        }
    }

    /** Re-runs the automatic External MIDI yield and peripheral-port attach flow (Retry USB / Check again). */
    fun retryAttach() = startWatching()

    fun stopWatching() {
        if (watching) {
            runCatching { midiManager.unregisterDeviceCallback(deviceCallback) }
            watching = false
        }
        close()
    }

    /** The "USB Peripheral Port" device, present only while the phone's USB function is set to MIDI. */
    private fun peripheralPortInfo(): MidiDeviceInfo? =
        midiManager.getDevicesForTransport(MidiManager.TRANSPORT_MIDI_BYTE_STREAM).firstOrNull { it.isUsbPeripheralPort() }

    private fun MidiDeviceInfo.isUsbPeripheralPort(): Boolean = matchesUsbPeripheralPort(
        name = properties.getString(MidiDeviceInfo.PROPERTY_NAME),
        product = properties.getString(MidiDeviceInfo.PROPERTY_PRODUCT),
    )

    private fun onCableAttached() {
        acquisition.acquire()
    }

    private fun openPeripheralPorts(onResult: (ScoreUsbPortOutcome<OpenedPeripheralPorts>) -> Unit) {
        val info = peripheralPortInfo()
        if (info == null) {
            applyEvent("""{"event":"UsbNoCableAfterWait","diagnostic_code":"usbmidi.cable-not-detected"}""")
            return
        }
        midiManager.openDevice(info, { opened ->
            if (opened == null) {
                onResult(ScoreUsbPortOutcome.DeviceOpenRefused)
                return@openDevice
            }
            val input = opened.openInputPort(0)
            val output = opened.openOutputPort(0)
            if (input == null || output == null) {
                runCatching { input?.close() }
                runCatching { output?.close() }
                runCatching { opened.close() }
                onResult(ScoreUsbPortOutcome.PortsBusy)
                return@openDevice
            }
            onResult(ScoreUsbPortOutcome.Opened(OpenedPeripheralPorts(opened, input, output)))
        }, mainHandler)
    }

    private fun activateOpenedPorts(opened: OpenedPeripheralPorts) {
        closePortsOnly()
        val sysExAccumulator = ScoreUsbMidiSysExAccumulator()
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
                    engine.feedUsbMidiSysex(frame)?.let { decoded -> onMessageDecoded(decoded) }
                }
            }
        }
        session = ActiveSession(
            device = opened.device,
            output = opened.output,
            pacing = pacing,
            sysExAccumulator = sysExAccumulator,
            receiver = receiver,
        )
        activeSession = session
        opened.output.connect(receiver)
        pacing.start("ScoreUsbMidiPace")
        startOutgoingPump(session)
        startStatusWatch(session)
        applyEvent("""{"event":"CableAttached"}""")
        val initialStatus = engine.openUsbMidiSession()
        if (parseScorePairState(initialStatus) == "error" && engine.start()) {
            engine.openUsbMidiSession()
        }
    }

    private fun handleStalePortFailure(failedSession: ActiveSession) {
        mainHandler.post {
            if (activeSession !== failedSession) return@post
            closePortsOnly()
            if (!watching) return@post
            val nowMs = SystemClock.elapsedRealtime()
            if (peripheralPortInfo() != null && nowMs - lastAutoReattachElapsedMs >= AutoReattachCooldownMs) {
                lastAutoReattachElapsedMs = nowMs
                onCableAttached()
            } else {
                applyEvent("""{"event":"CableDetached"}""")
            }
        }
    }

    private fun onCableDetached() {
        close()
        applyEvent("""{"event":"CableDetached"}""")
    }

    /**
     * Called once a complete, checksum-verified ScoreWire message has
     * reassembled; see the class doc. `decodedJson` is
     * `{"kind":...,"message_id":...,"payload_base64":...}`; only the
     * `UmpStream` kind carries session bytes, which this hands to the live
     * `Destination::UsbMidi` session as incoming bytes.
     */
    private fun onMessageDecoded(decodedJson: String) {
        parseDecodedUmpPayload(decodedJson)?.let { payload ->
            engine.pushUsbMidiIncoming(payload)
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
                val eventJson = tracker.onStatusJson(engine.scorePairStatus())
                if (eventJson != null && !session.closed.get()) {
                    applyEvent(eventJson)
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
    }

    private fun close() {
        acquisition.cancel()
        closePortsOnly()
        engine.closeScorePair()
    }

    companion object {
        /** Mirrors `melo_realtime_session::score_usb_midi::MIN_INTER_MESSAGE_GAP` (3 ms). */
        private const val MinInterMessageGapNanos = 3_000_000L

        /** Bounds automatic re-attach after an unexpected port close so a broken device cannot spin. */
        private const val AutoReattachCooldownMs = 1_000L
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
    private val outbox = LinkedBlockingQueue<ByteArray>()
    @Volatile private var worker: Thread? = null

    val isClosed: Boolean get() = closed.get()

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
            synchronized(sendLock) {
                runCatching { sender.close() }
            }
            if (wasOpen) {
                onSendFailure(failure)
            }
            return false
        }
        return true
    }

    fun close() {
        if (!closed.compareAndSet(false, true)) return
        outbox.clear()
        val currentWorker = worker
        worker = null
        currentWorker?.interrupt()
        synchronized(sendLock) {
            runCatching { sender.close() }
        }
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

/**
 * Translates `JammerAudioEngine.scorePairStatus()` snapshots into transport
 * state-machine events. Only `"ready"` verifies the USB link (never cable
 * presence alone, and never `"waiting_for_staff"` before Score confirms the
 * staff); a verified link that later reports `"error"` emits `CableDetached`.
 */
internal class ScoreUsbStatusTracker {
    var verified: Boolean = false
        private set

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

/** Result of one attempt to open Android's USB-MIDI peripheral device and its port 0 pair. */
internal sealed interface ScoreUsbPortOutcome<out T> {
    data object DeviceOpenRefused : ScoreUsbPortOutcome<Nothing>
    data object PortsBusy : ScoreUsbPortOutcome<Nothing>
    data class Opened<T>(val handle: T) : ScoreUsbPortOutcome<T>
}

/**
 * Coordinates releasing Jammer's own External MIDI hold on the USB peripheral
 * port and acquiring port 0 for [ScoreUsbMidiTransport] without false
 * "USB mode is set to Charging" diagnostics.
 *
 * Kept free of Android framework types so JVM unit tests exercise the exact
 * yield, self-close, bounded retry, and diagnostic-mapping logic.
 */
internal class ScoreUsbPortAcquisition<T>(
    private val releaseExternalMidiPeripheralPort: () -> Boolean,
    private val closeCurrentHandle: () -> Unit,
    private val openDeviceAndPorts: (onResult: (ScoreUsbPortOutcome<T>) -> Unit) -> Unit,
    private val scheduleRetry: (delayMs: Long, action: () -> Unit) -> Unit,
    private val onOpened: (T) -> Unit,
    private val onDiscardLateHandle: (T) -> Unit,
    private val onDiagnostic: (diagnosticCode: String) -> Unit,
) {
    private var generation = 0

    /**
     * Releases any prior Score USB handle and any External MIDI hold on the USB
     * peripheral port BEFORE opening port 0. If port 0 still reports busy on
     * the first attempt (for example while an in-flight External MIDI close is
     * finishing over Binder IPC), yields again and performs one bounded retry
     * automatically. Only if port 0 remains unavailable after that retry does
     * it emit `usbmidi.android-port-busy` — never `usbmidi.android-usb-mode-charging`,
     * because the peripheral port's presence already proves the phone is in MIDI mode.
     */
    fun acquire() {
        val expected = ++generation
        closeCurrentHandle()
        releaseExternalMidiPeripheralPort()
        attemptOpen(expected, attempt = 0)
    }

    /** Cancels any in-flight open or scheduled retry; late handles are discarded cleanly. */
    fun cancel() {
        generation += 1
    }

    private fun attemptOpen(expected: Int, attempt: Int) {
        if (expected != generation) return
        openDeviceAndPorts { outcome ->
            if (expected != generation) {
                if (outcome is ScoreUsbPortOutcome.Opened) onDiscardLateHandle(outcome.handle)
                return@openDeviceAndPorts
            }
            when (outcome) {
                is ScoreUsbPortOutcome.Opened -> onOpened(outcome.handle)
                ScoreUsbPortOutcome.DeviceOpenRefused -> onDiagnostic(DiagnosticPermissionPending)
                ScoreUsbPortOutcome.PortsBusy -> {
                    if (attempt < MaxPortBusyRetries) {
                        releaseExternalMidiPeripheralPort()
                        scheduleRetry(PortBusyRetryDelayMs) {
                            attemptOpen(expected, attempt + 1)
                        }
                    } else {
                        onDiagnostic(DiagnosticPortBusy)
                    }
                }
            }
        }
    }

    companion object {
        const val MaxPortBusyRetries = 1
        const val PortBusyRetryDelayMs = 150L
        const val DiagnosticPermissionPending = "usbmidi.android-permission-pending"
        const val DiagnosticPortBusy = "usbmidi.android-port-busy"
    }
}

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
