// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import android.media.midi.MidiDevice
import android.media.midi.MidiDeviceInfo
import android.media.midi.MidiInputPort
import android.media.midi.MidiManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.util.concurrent.atomic.AtomicBoolean
import org.melopresto.jammer.uniffi.RealtimePlatformSessionBridge
import org.json.JSONArray
import org.json.JSONObject

internal interface JammerRealtimeEventOutput {
    fun noteOn2032(note: Int, velocity: Float)
    fun noteOff2032(note: Int)
    fun updateMotion(snapshotJson: String)
    fun reset(reason: String)
}

internal object JammerRealtimeOutputRegistry {
    @Volatile
    private var output: JammerRealtimeEventOutput? = null

    fun install(value: JammerRealtimeEventOutput?) {
        output?.reset("destination-replaced")
        output = value
    }

    fun current(): JammerRealtimeEventOutput? = output
}

internal interface RealtimeSessionPort {
    fun connect(route: String, mode: String)
    fun requestRoute(route: String, mode: String): Boolean
    fun takeNextJson(): String?
    fun resetJson(): String
    fun disconnect()
}

internal class UniffiRealtimeSessionPort(
    private val bridge: RealtimePlatformSessionBridge = RealtimePlatformSessionBridge(32u, 96u),
) : RealtimeSessionPort {
    override fun connect(route: String, mode: String) = bridge.connect(route, mode)
    override fun requestRoute(route: String, mode: String) = bridge.requestRoute(route, mode)
    override fun takeNextJson() = bridge.takeNextJson()
    override fun resetJson() = bridge.resetJson()
    override fun disconnect() = bridge.disconnect()
}

internal interface RealtimePacketSink : AutoCloseable {
    fun send(packet: ByteArray)

    /**
     * Sends a packet with its `after_note_on` mark: a marked packet must
     * reach the receiver distinctly after the Note On of the same note,
     * clearing transport and audio-buffer quantization rather than collapsing
     * onto the Note On. A transport that sends in order and cannot time a
     * step sends it as any other packet.
     */
    fun send(packet: ByteArray, afterNoteOn: Boolean) = send(packet)

    /**
     * How long, in nanoseconds, until every byte sent so far has left for the
     * receiver. A sink that hands each packet over whole before `send`
     * returns has nothing still to send.
     */
    fun nanosUntilSent(): Long = 0L
}

/**
 * A MIDI 1.0 port that never lets more than [BurstBytes] bytes run ahead of
 * MIDI 1.0's own rate (31,250 baud, ten bits a byte: 320 microseconds a byte).
 * A receiver's setup handed to an Android USB MIDI port in one burst of 288
 * bytes arrived cut after 259 bytes, part of a message among the lost; the
 * bytes beyond what the link holds were dropped. Here a packet that would
 * take the bytes ahead of the line beyond the burst waits, on the sending
 * thread, until the line has taken enough; every packet is sent whole and in
 * order. A chord's notes and bends stay within the burst and go at once.
 * [nanosUntilSent] states when the line will have taken everything.
 */
internal class PacedMidiPacketSink(
    private val inner: RealtimePacketSink,
    private val nanoTime: () -> Long = System::nanoTime,
    private val sleepNanos: (Long) -> Unit = { java.util.concurrent.locks.LockSupport.parkNanos(it) },
) : RealtimePacketSink {
    private val paceLock = Any()

    /** When the line will have taken every byte handed over. */
    private var busyUntilNanos = 0L

    override fun send(packet: ByteArray) = send(packet, afterNoteOn = false)

    override fun send(packet: ByteArray, afterNoteOn: Boolean) = synchronized(paceLock) {
        var now = nanoTime()
        val wait = busyUntilNanos + (packet.size - BurstBytes) * NanosPerByte - now
        if (wait > 0) {
            sleepNanos(wait)
            now = nanoTime()
        }
        inner.send(packet, afterNoteOn)
        busyUntilNanos = maxOf(busyUntilNanos, now) + packet.size * NanosPerByte
    }

    override fun nanosUntilSent(): Long = synchronized(paceLock) {
        maxOf(0L, busyUntilNanos - nanoTime(), inner.nanosUntilSent())
    }

    override fun close() = inner.close()

    companion object {
        const val BurstBytes = 128
        const val NanosPerByte = 320_000L
    }
}

internal data class AndroidPlatformDispatch(
    val route: String,
    val packets: List<ByteArray>,
) {
    companion object {
        fun parse(json: String): AndroidPlatformDispatch {
            val objectValue = JSONObject(json)
            return AndroidPlatformDispatch(
                route = objectValue.getString("route"),
                packets = objectValue.getJSONArray("packets").byteArrays(),
            )
        }

        fun parseArray(json: String): List<AndroidPlatformDispatch> {
            val array = JSONArray(json)
            return (0 until array.length()).map { parse(array.getJSONObject(it).toString()) }
        }
    }
}

private fun JSONArray.byteArray(): ByteArray = ByteArray(length()) { getInt(it).toByte() }

private fun JSONArray.byteArrays(): List<ByteArray> = (0 until length()).map { getJSONArray(it).byteArray() }

/** Sends the engine's MIDI port packets in order, each with the `after_note_on` mark the engine gave it. */
private fun JSONArray.sendMarkedTo(sink: RealtimePacketSink) {
    for (index in 0 until length()) {
        val packet = getJSONObject(index)
        sink.send(packet.getJSONArray("bytes").byteArray(), packet.getBoolean("after_note_on"))
    }
}

internal class AndroidRealtimeOutput(
    private val session: RealtimeSessionPort,
    private val status: (String) -> Unit = {},
) : AutoCloseable {
    private var route: String? = null
    private var sink: RealtimePacketSink? = null
    private var pending: Pair<String, RealtimePacketSink>? = null

    fun connect(route: String, mode: String, sink: RealtimePacketSink) {
        session.connect(route, mode)
        this.route = route
        this.sink = sink
        status("Connected: $route")
    }

    fun requestRoute(route: String, mode: String, sink: RealtimePacketSink): Boolean {
        val immediate = session.requestRoute(route, mode)
        if (immediate) {
            this.sink?.close()
            this.route = route
            this.sink = sink
        } else {
            pending?.second?.close()
            pending = route to sink
        }
        return immediate
    }

    fun drain() {
        while (true) {
            val dispatch = session.takeNextJson()?.let(AndroidPlatformDispatch::parse) ?: return
            send(dispatch)
        }
    }

    fun reset() {
        AndroidPlatformDispatch.parseArray(session.resetJson()).forEach(::send)
    }

    fun disconnect() {
        if (sink != null) reset()
        sink?.close()
        pending?.second?.close()
        sink = null
        pending = null
        route = null
        session.disconnect()
        status("Disconnected")
    }

    override fun close() = disconnect()

    private fun send(dispatch: AndroidPlatformDispatch) {
        if (dispatch.route != route) {
            val next = pending?.takeIf { it.first == dispatch.route }
                ?: error("No connected Android sink for ${dispatch.route}")
            sink?.close()
            route = next.first
            sink = next.second
            pending = null
        }
        val activeSink = checkNotNull(sink) { "Real-time output is disconnected" }
        dispatch.packets.forEach(activeSink::send)
    }
}

internal enum class AndroidMidiTransport {
    MIDI1_BYTES,
    UMP,
}

/** A MIDI destination as Android lists it. Which mode it is sent is not decided here: the shared selection decides it from the destination's receiver profile. */
internal data class AndroidMidiDestination(
    val info: MidiDeviceInfo,
    val name: String,
    val version: String,
    val transport: AndroidMidiTransport,
    val protocol: Int,
) {
    val route: String = "android-midi:${info.id}:$transport"
}

/** The engine's side of the MIDI port output: Rust selects the mode and forms every byte. */
internal interface MidiPortEngine {
    /**
     * Opens the output for a destination. [receiverJson] is what the jammist
     * states about the receiver behind it, as one entry's `receiver` text from
     * [routesJson]; an empty text states nothing. The reply states the
     * mode, the profile in use, the reason, the setup packets, the entry in
     * effect, who decided it, and a stored receiver the engine does not know.
     * Throws when the destination or the statement cannot be served.
     */
    fun openJson(name: String, version: String, route: String, transport: String, profilesJson: String, receiverJson: String): String
    /** The supported routes of this destination, with their receiver statements and recommendation, as JSON. */
    fun routesJson(name: String, version: String, route: String, transport: String, profilesJson: String): String
    /** The packets for the notes played since the last call, in order: a JSON list of `{"bytes": [...], "after_note_on": true or false}`. */
    fun takeJson(): String
    /** Closes the output; the reply holds the packets that release what it held. */
    fun closeJson(): String
}

/**
 * What the shared selection chose for a MIDI port. [route] is the engine's
 * one word for how a note's pitch is carried: `mpe`, `key_number_only` or
 * `other`. [receiverInEffect] is the `receiver` text of the listed entry in
 * effect, as the engine states it; [decidedByPortName] is true when nothing
 * was stated and the port's name decided; [receiverStated] is the
 * `receiver` text of the listed entry the port was opened with, which is the
 * entry that states nothing when nothing was stated; [storedReceiverNotUsed] is the
 * engine's words for why a stored statement was not used, when it could not
 * be read or the selection refused it; the port then opened with nothing
 * stated.
 */
internal data class MidiPortSelection(
    val mode: String,
    val route: String,
    val profile: String?,
    val reason: String,
    val receiverInEffect: String?,
    val decidedByPortName: Boolean,
    val receiverStated: String,
    val storedReceiverNotUsed: String?,
)

private fun JSONObject.textOrNull(key: String): String? = if (isNull(key)) null else getString(key)

/**
 * Sends the notes the jammist plays to one Android MIDI destination. It carries
 * packets only: the session crate selects the mode, the shared projector forms
 * the bytes, and the engine states each note's pitch. Each packet goes to the
 * port in the engine's order and with its `after_note_on` mark.
 */
internal class JammerMidiPortOutput(
    private val engine: MidiPortEngine,
    private val status: (String) -> Unit = {},
    /** Waits this many nanoseconds; a test hands in its own. */
    private val waitNanos: (Long) -> Unit = { java.util.concurrent.locks.LockSupport.parkNanos(it) },
) : AutoCloseable {
    private var sink: RealtimePacketSink? = null
    @Volatile private var pump: Thread? = null
    /**
     * Held for each block the engine hands over (a setup, the packets of the
     * notes played, the releases at a close), from its first packet to its
     * last, so that a close never falls between the packets of a block: a
     * receiver is never left between a parameter's select and its data entry.
     */
    private val blockLock = Any()

    /**
     * Opens the destination and sends what prepares the receiver. Whatever
     * fails, nothing is left open: on a refusal the sink is closed, on any
     * failure after the engine opened its output that output is closed too,
     * and the cause is thrown.
     */
    fun connect(destination: MidiPortTarget, profilesJson: String, receiverJson: String, sink: RealtimePacketSink): MidiPortSelection {
        close()
        val reply = try {
            engine.openJson(destination.name, destination.version, destination.route, destination.transport, profilesJson, receiverJson)
        } catch (refusal: Exception) {
            runCatching { sink.close() }
            throw refusal
        }
        try {
            val description = JSONObject(reply)
            val selection = MidiPortSelection(
                mode = description.getString("mode"),
                route = description.getString("route"),
                profile = description.textOrNull("profile"),
                reason = description.getString("reason"),
                receiverInEffect = description.textOrNull("receiver_in_effect"),
                decidedByPortName = description.getString("receiver_decided_by") == "port_name",
                receiverStated = description.getString("receiver_stated"),
                storedReceiverNotUsed = description.textOrNull("stored_receiver_not_used"),
            )
            synchronized(blockLock) {
                description.getJSONArray("setup").sendMarkedTo(sink)
                this.sink = sink
            }
            status("MIDI out: ${destination.name} (${selection.mode})")
            return selection
        } catch (failure: Exception) {
            runCatching { engine.closeJson() }
            runCatching { sink.close() }
            throw failure
        }
    }

    /**
     * Sends the packets for the notes played since the last call, in order.
     * Returns false when the destination refused a packet, which is what an
     * Android MIDI port does once its device has gone.
     */
    fun pump(): Boolean = synchronized(blockLock) {
        val active = sink ?: return true
        try {
            JSONArray(engine.takeJson()).sendMarkedTo(active)
            true
        } catch (failure: Exception) {
            false
        }
    }

    /**
     * Starts a thread that pumps about once a millisecond until [close].
     * When a send fails the thread stops and calls [lost] once.
     */
    fun start(lost: () -> Unit = {}) {
        if (pump != null) return
        val thread = Thread({
            while (pump === Thread.currentThread()) {
                if (!pump()) {
                    runCatching(lost)
                    break
                }
                java.util.concurrent.locks.LockSupport.parkNanos(1_000_000L)
            }
        }, "melo-midi-port")
        thread.isDaemon = true
        // The field is set before the thread runs, so the thread can never find itself not yet started.
        pump = thread
        thread.start()
    }

    /**
     * Releases every held note at the destination and closes it, never in
     * the middle of a block: a block the pump has begun is finished first.
     * The port is closed only once every byte sent to it has left (waiting at
     * most [MaxDeliveryWaitNanos]), because a port closed sooner drops what
     * it still holds, part of a message or of a parameter's sequence among
     * it. A destination whose device has gone refuses the releases; its port
     * is closed all the same.
     */
    override fun close() {
        val thread = pump
        pump = null
        if (thread !== Thread.currentThread()) thread?.join(200)
        synchronized(blockLock) {
            val active = sink ?: return
            sink = null
            try {
                JSONArray(engine.closeJson()).sendMarkedTo(active)
            } catch (failure: Exception) {
                // The device has gone: there is nothing left to release the notes at.
            } finally {
                val remaining = runCatching { active.nanosUntilSent() }.getOrDefault(0L)
                if (remaining > 0) waitNanos(minOf(remaining, MaxDeliveryWaitNanos))
                runCatching { active.close() }
                status("MIDI out: closed")
            }
        }
    }

    companion object {
        /** The longest a close waits for the bytes already sent to leave: a block far longer than any setup. */
        const val MaxDeliveryWaitNanos = 500_000_000L
    }
}

/** What the shared selection is told about a destination. */
internal data class MidiPortTarget(val name: String, val version: String, val route: String, val transport: String)

internal fun AndroidMidiDestination.target(): MidiPortTarget = MidiPortTarget(name, version, route, transport.name)

/** The packaged receiver profiles, one JSON array; Rust reads them. */
internal fun receiverProfilesJson(context: android.content.Context): String =
    context.assets.open("receiver-profiles.json").use { it.readBytes().toString(Charsets.UTF_8) }

internal class AndroidMidiDestinationCatalog(private val midiManager: MidiManager) {
    @Suppress("DEPRECATION")
    fun destinations(): List<AndroidMidiDestination> {
        if (Build.VERSION.SDK_INT < 33) {
            return midiManager.devices.map { it.destination(AndroidMidiTransport.MIDI1_BYTES) }
        }
        val byteDevices = midiManager
            .getDevicesForTransport(MidiManager.TRANSPORT_MIDI_BYTE_STREAM)
            .map { it.destination(AndroidMidiTransport.MIDI1_BYTES) }
        val umpDevices = midiManager
            .getDevicesForTransport(MidiManager.TRANSPORT_UNIVERSAL_MIDI_PACKETS)
            .map { it.destination(AndroidMidiTransport.UMP) }
        return byteDevices + umpDevices
    }

    private fun MidiDeviceInfo.destination(transport: AndroidMidiTransport): AndroidMidiDestination {
        val displayName = properties.getString(MidiDeviceInfo.PROPERTY_NAME) ?: "Android MIDI $id"
        val version = properties.getString(MidiDeviceInfo.PROPERTY_VERSION) ?: ""
        val protocol = if (Build.VERSION.SDK_INT >= 33) defaultProtocol else MidiDeviceInfo.PROTOCOL_UNKNOWN
        return AndroidMidiDestination(this, displayName, version, transport, protocol)
    }
}

internal class AndroidMidiDestinationOpener(
    private val midiManager: MidiManager,
    private val peripheralHandles: UsbPeripheralPortHandleRegistry = ProcessUsbPeripheralPortHandles,
) {
    /** Opens one writable port of the device, by the port's number. */
    fun open(
        destination: AndroidMidiDestination,
        portNumber: Int,
        isCancelled: () -> Boolean = { false },
        result: (Result<RealtimePacketSink>) -> Unit,
    ) {
        val isPeripheral = destination.info.isUsbPeripheralPort()
        val openToken = if (isPeripheral) {
            peripheralHandles.beginOpen(UsbPeripheralPortOwner.ExternalMidi)
        } else null
        midiManager.openDevice(destination.info, { device ->
            if (openToken != null) peripheralHandles.endOpen(openToken)
            if (isCancelled() || openToken?.isCancelled == true) {
                if (device != null) {
                    runCatching { device.close() }
                    if (isPeripheral) peripheralHandles.noteHandleClosed(SystemClock.elapsedRealtime())
                }
                result(Result.failure(IllegalStateException("The MIDI destination open was cancelled")))
                return@openDevice
            }
            if (device == null) {
                result(Result.failure(IllegalStateException("Android refused the MIDI destination")))
                return@openDevice
            }
            val port = runCatching { device.openInputPort(portNumber) }.getOrNull()
            if (port == null) {
                runCatching { device.close() }
                if (isPeripheral) peripheralHandles.noteHandleClosed(SystemClock.elapsedRealtime())
                result(Result.failure(IllegalStateException("The MIDI destination's port $portNumber is in use or is not writable")))
            } else {
                val baseSink = AndroidMidiPacketSink(
                    device = device,
                    port = port,
                    transport = destination.transport,
                    peripheralHandles = if (isPeripheral) peripheralHandles else null,
                )
                if (isCancelled() || openToken?.isCancelled == true) {
                    runCatching { baseSink.close() }
                    result(Result.failure(IllegalStateException("The MIDI destination open was cancelled")))
                    return@openDevice
                }
                // Paced: a burst longer than the link holds loses its end (see PacedMidiPacketSink).
                result(Result.success(paceMidiDestination(baseSink, destination.transport)))
            }
        }, Handler(Looper.getMainLooper()))
    }
}

/** MIDI 1 cable pacing is independent of the bounded native MIDI 2 state scheduler. */
internal fun paceMidiDestination(sink: RealtimePacketSink, transport: AndroidMidiTransport): RealtimePacketSink =
    if (transport == AndroidMidiTransport.MIDI1_BYTES) PacedMidiPacketSink(sink) else sink

/**
 * Computes monotonic nanosecond timestamps for Android MIDI port packets,
 * mirroring iOS `MeloPrestoMidiOutput.steppedTimestamp`.
 *
 * Delay added to a packet marked `after_note_on` so its Android MIDI timestamp
 * clears USB-MIDI, BLE-MIDI, host CoreMIDI / JACK, and low-latency audio-buffer
 * quantization rather than collapsing onto the Note On it follows. A +1 ns step
 * collapses into the same USB-MIDI / CoreMIDI packet (0-sample delta). 3 ms
 * (144 samples at 48 kHz) survives wire quantization and low-latency audio
 * buffer periods (up to 128 samples at 48 kHz) while remaining inaudibly close
 * to note onset.
 */
internal class AndroidMidiTimestampStamper(
    private val nanoTime: () -> Long = System::nanoTime,
    private val afterNoteOnDelayNanos: Long = AfterNoteOnDelayNanos,
) {
    private val lock = Any()
    private var lastTimestampNanos: Long? = null

    init {
        require(afterNoteOnDelayNanos >= 0L) { "afterNoteOnDelayNanos must be non-negative" }
    }

    /** Returns the next monotonic timestamp in nanoseconds. Thread-safe and non-blocking. */
    fun nextTimestamp(afterNoteOn: Boolean): Long = synchronized(lock) {
        val next = steppedTimestamp(
            nowNanos = nanoTime(),
            lastNanos = lastTimestampNanos,
            afterNoteOn = afterNoteOn,
            delayNanos = afterNoteOnDelayNanos,
        )
        lastTimestampNanos = next
        next
    }

    /** Nanoseconds until the most recently stamped packet's scheduled time, or 0 if already elapsed. */
    fun nanosUntilLastStamp(): Long = synchronized(lock) {
        val last = lastTimestampNanos ?: return 0L
        val now = nanoTime()
        if (last <= now) {
            0L
        } else {
            val diff = last - now
            if (diff < 0L) Long.MAX_VALUE else diff
        }
    }

    companion object {
        const val AfterNoteOnDelayNanos: Long = 3_000_000L

        /**
         * Pure timestamp step function (mirrors iOS `MeloPrestoMidiOutput.steppedTimestamp`).
         *
         * - For the first packet (`lastNanos == null`), returns [nowNanos] regardless of [afterNoteOn].
         * - For a subsequent packet marked [afterNoteOn], steps at least [delayNanos] past [lastNanos],
         *   returning `maxOf(nowNanos, lastNanos + delayNanos)` (saturating at [Long.MAX_VALUE]).
         * - For an unmarked subsequent packet, preserves monotonicity by returning
         *   `maxOf(nowNanos, lastNanos)` so later packets (note-off, rapid retrigger, subsequent
         *   bends) are never stamped before a delayed `after_note_on` packet.
         */
        fun steppedTimestamp(
            nowNanos: Long,
            lastNanos: Long?,
            afterNoteOn: Boolean,
            delayNanos: Long = AfterNoteOnDelayNanos,
        ): Long {
            require(delayNanos >= 0L) { "delayNanos must be non-negative" }
            if (lastNanos == null) return nowNanos
            val prior = if (afterNoteOn) {
                if (lastNanos > Long.MAX_VALUE - delayNanos) Long.MAX_VALUE else lastNanos + delayNanos
            } else {
                lastNanos
            }
            return maxOf(nowNanos, prior)
        }
    }
}

/**
 * Stamps and forwards packets to an Android MIDI port (or a test double).
 * Applies the 3 ms `after_note_on` step uniformly to both MIDI 1.0 byte-stream
 * and native MIDI 2.0 UMP transports (matching iOS `MeloPrestoMidiOutput`),
 * validates UMP 32-bit word framing, and serializes timestamp assignment with
 * emission so concurrent callers never emit out-of-order timestamps.
 */
internal class StampedMidiPacketSink(
    private val transport: AndroidMidiTransport,
    private val emit: (packet: ByteArray, offset: Int, count: Int, timestampNanos: Long) -> Unit,
    private val onClose: () -> Unit = {},
    private val stamper: AndroidMidiTimestampStamper = AndroidMidiTimestampStamper(),
) : RealtimePacketSink {
    private val sendLock = Any()

    override fun send(packet: ByteArray) = send(packet, afterNoteOn = false)

    override fun send(packet: ByteArray, afterNoteOn: Boolean) {
        if (transport == AndroidMidiTransport.UMP) {
            require(packet.isNotEmpty() && packet.size % 4 == 0) {
                "Android UMP packets must be a nonzero multiple of four bytes"
            }
        }
        synchronized(sendLock) {
            val stamp = stamper.nextTimestamp(afterNoteOn)
            emit(packet, 0, packet.size, stamp)
        }
    }

    override fun nanosUntilSent(): Long = stamper.nanosUntilLastStamp()

    override fun close() = onClose()
}

private class AndroidMidiPacketSink(
    private val device: MidiDevice,
    private val port: MidiInputPort,
    transport: AndroidMidiTransport,
    private val peripheralHandles: UsbPeripheralPortHandleRegistry? = null,
) : RealtimePacketSink {
    private val closed = AtomicBoolean(false)
    private val registryToken: UsbPeripheralPortHandleToken? = peripheralHandles?.register(
        UsbPeripheralPortOwner.ExternalMidi,
    ) {
        closeNow()
    }
    private val delegate = StampedMidiPacketSink(
        transport = transport,
        emit = port::send,
        onClose = ::closeNow,
    )

    private fun closeNow() {
        if (!closed.compareAndSet(false, true)) return
        runCatching { port.close() }
        runCatching { device.close() }
        registryToken?.let { token ->
            peripheralHandles?.unregister(token, SystemClock.elapsedRealtime())
        }
    }

    override fun send(packet: ByteArray) = delegate.send(packet)
    override fun send(packet: ByteArray, afterNoteOn: Boolean) = delegate.send(packet, afterNoteOn)
    override fun nanosUntilSent(): Long = delegate.nanosUntilSent()
    override fun close() = delegate.close()
}

internal class AndroidOscUdpSink(host: String, private val port: Int) : RealtimePacketSink {
    private val address = InetAddress.getByName(host)
    private val socket = DatagramSocket()

    override fun send(packet: ByteArray) {
        socket.send(DatagramPacket(packet, packet.size, address, port))
    }

    override fun close() = socket.close()
}
