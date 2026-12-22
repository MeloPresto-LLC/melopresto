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
import java.util.concurrent.locks.LockSupport
import java.util.concurrent.LinkedBlockingQueue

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
) {
    private var device: MidiDevice? = null
    private var inputPort: MidiInputPort? = null
    private var outputPort: MidiOutputPort? = null
    private var paceThread: Thread? = null
    private var outgoingPump: Thread? = null
    private var statusWatch: Thread? = null
    private val outbox = LinkedBlockingQueue<ByteArray>()
    @Volatile private var closed = false
    private var nextMessageId = 0

    private val deviceCallback = object : MidiManager.DeviceCallback() {
        override fun onDeviceAdded(info: MidiDeviceInfo) {
            if (info.isUsbPeripheralPort()) onCableAttached()
        }
        override fun onDeviceRemoved(info: MidiDeviceInfo) {
            if (info.isUsbPeripheralPort()) onCableDetached()
        }
    }

    private val mainThreadExecutor = java.util.concurrent.Executor { command -> Handler(Looper.getMainLooper()).post(command) }

    /** Registers for USB peripheral-port enumeration; call once per app session. */
    fun startWatching() {
        midiManager.registerDeviceCallback(MidiManager.TRANSPORT_MIDI_BYTE_STREAM, mainThreadExecutor, deviceCallback)
        if (peripheralPortInfo() != null) onCableAttached() else applyEvent("""{"event":"UsbNoCableAfterWait","diagnostic_code":"usbmidi.cable-not-detected"}""")
    }

    fun stopWatching() {
        midiManager.unregisterDeviceCallback(deviceCallback)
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
        val info = peripheralPortInfo() ?: return
        midiManager.openDevice(info, { opened ->
            if (opened == null) {
                applyEvent("""{"event":"UsbCableUnusable","diagnostic_code":"usbmidi.android-permission-pending"}""")
                return@openDevice
            }
            val input = opened.openInputPort(0)
            val output = opened.openOutputPort(0)
            if (input == null || output == null) {
                opened.close()
                applyEvent("""{"event":"UsbCableUnusable","diagnostic_code":"usbmidi.android-usb-mode-charging"}""")
                return@openDevice
            }
            device = opened
            inputPort = input
            outputPort = output
            closed = false
            output.connect(receiver)
            startPacing(input)
            startOutgoingPump()
            startStatusWatch()
            applyEvent("""{"event":"CableAttached"}""")
            engine.openUsbMidiSession()
        }, Handler(Looper.getMainLooper()))
    }

    private fun onCableDetached() {
        close()
        applyEvent("""{"event":"CableDetached"}""")
    }

    private val receiver = object : MidiReceiver() {
        override fun onSend(msg: ByteArray, offset: Int, count: Int, timestamp: Long) {
            val sysex = msg.copyOfRange(offset, offset + count)
            engine.feedUsbMidiSysex(sysex)?.let { decoded -> onMessageDecoded(decoded) }
        }
    }

    /**
     * Called once a complete, checksum-verified ScoreWire message has
     * reassembled; see the class doc. `decodedJson` is
     * `{"kind":...,"message_id":...,"payload_base64":...}`; only the
     * `UmpStream` kind carries session bytes, which this hands to the live
     * `Destination::UsbMidi` session as incoming bytes.
     */
    private fun onMessageDecoded(decodedJson: String) {
        val decoded = org.json.JSONObject(decodedJson)
        if (decoded.optString("kind") == "UmpStream") {
            val payload = android.util.Base64.decode(decoded.getString("payload_base64"), android.util.Base64.NO_WRAP)
            engine.pushUsbMidiIncoming(payload)
        }
    }

    /** Moves every outgoing byte the live session writes into [outbox], ScoreWire-encoded, for [startPacing] to send. */
    private fun startOutgoingPump() {
        val thread = Thread({
            while (!closed) {
                val payload = engine.takeUsbMidiOutgoing()
                if (payload != null) {
                    send("UmpStream", nextMessageId(), payload)
                } else {
                    Thread.sleep(2)
                }
            }
        }, "ScoreUsbMidiOutgoingPump")
        thread.isDaemon = true
        thread.start()
        outgoingPump = thread
    }

    private fun nextMessageId(): Int {
        val id = nextMessageId
        nextMessageId = (nextMessageId + 1) and 0x3FFF // 14-bit, matching the ScoreWire frame header.
        return id
    }

    /**
     * Polls the session [engine.openUsbMidiSession] started and drives
     * `UsbLinkVerified` once a MIDI-CI exchange actually completes — cable
     * presence alone never reaches that state, by design. A session that
     * later reports an error is treated as a lost link: notes stop reaching
     * Score exactly as a cable drop would, and Jammer must not silently
     * fall back to Wi-Fi.
     */
    private fun startStatusWatch() {
        val thread = Thread({
            var verified = false
            while (!closed) {
                val status = engine.scorePairStatus()?.let { org.json.JSONObject(it) }
                when (status?.optString("state")) {
                    null, "connecting", "closed" -> {}
                    "error" -> if (verified) {
                        verified = false
                        applyEvent("""{"event":"CableDetached"}""")
                    }
                    else -> if (!verified) {
                        verified = true
                        applyEvent("""{"event":"UsbLinkVerified"}""")
                    }
                }
                Thread.sleep(200)
            }
        }, "ScoreUsbMidiStatus")
        thread.isDaemon = true
        thread.start()
        statusWatch = thread
    }

    /** Queues one ScoreWire-framed payload; [startPacing] enforces the minimum inter-message gap. */
    private fun send(kind: String, messageId: Int, payload: ByteArray) {
        val messagesJson = engine.encodeUsbMidi(kind, messageId, payload)
        decodeBase64MessageArray(messagesJson).forEach(outbox::put)
    }

    private fun startPacing(input: MidiInputPort) {
        val thread = Thread({
            while (!closed) {
                val message = outbox.poll(200, java.util.concurrent.TimeUnit.MILLISECONDS) ?: continue
                input.send(message, 0, message.size)
                LockSupport.parkNanos(MinInterMessageGapNanos)
            }
        }, "ScoreUsbMidiPace")
        thread.isDaemon = true
        thread.start()
        paceThread = thread
    }

    private fun applyEvent(eventJson: String) {
        engine.applyUsbTransportEvent(eventJson)
    }

    private fun close() {
        closed = true
        engine.closeScorePair()
        outputPort?.disconnect(receiver)
        inputPort?.close()
        outputPort?.close()
        device?.close()
        inputPort = null
        outputPort = null
        device = null
        paceThread = null
        outgoingPump = null
        statusWatch = null
    }

    companion object {
        /** Mirrors `melo_realtime_session::score_usb_midi::MIN_INTER_MESSAGE_GAP` (3 ms). */
        private const val MinInterMessageGapNanos = 3_000_000L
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
internal fun decodeBase64MessageArray(json: String): List<ByteArray> {
    val array = org.json.JSONArray(json)
    return (0 until array.length()).map { index ->
        android.util.Base64.decode(array.getString(index), android.util.Base64.NO_WRAP)
    }
}
