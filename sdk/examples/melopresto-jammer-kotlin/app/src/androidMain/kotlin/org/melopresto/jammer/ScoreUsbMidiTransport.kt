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
 * MeloPresto Score (`USB_TRANSPORT_UX_SPEC.md` §5.4-5.6; architecture
 * proposal §5.1). Stock Android surfaces one MIDI device named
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
 * What this class does *not* yet do: hand a reassembled `UmpStream`
 * payload to the MIDI-CI/UMP session that the Wi-Fi `ScoreSender` already
 * runs. That needs a `Destination::UsbMidi` transport variant in the
 * engine's `score_sender.rs` (the "unified transport abstraction" the
 * architecture proposal's §3 describes) so the one session state machine
 * drives USB exactly as it drives Wi-Fi; wiring that is tracked as
 * follow-up work and is not faked here.
 */
internal class ScoreUsbMidiTransport(
    private val midiManager: MidiManager,
    private val engine: JammerAudioEngine,
) {
    private var device: MidiDevice? = null
    private var inputPort: MidiInputPort? = null
    private var outputPort: MidiOutputPort? = null
    private var paceThread: Thread? = null
    private val outbox = LinkedBlockingQueue<ByteArray>()
    @Volatile private var closed = false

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

    private fun MidiDeviceInfo.isUsbPeripheralPort(): Boolean =
        properties.getString(MidiDeviceInfo.PROPERTY_NAME) == UsbPeripheralPortName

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
            applyEvent("""{"event":"CableAttached"}""")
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
     * `{"kind":...,"message_id":...,"payload_base64":...}` — follow-up work
     * hands its payload to a USB-MIDI `Destination` on the Rust session once
     * that transport variant exists.
     */
    @Suppress("UNUSED_PARAMETER")
    private fun onMessageDecoded(decodedJson: String) {}

    /** Queues one ScoreWire-framed payload; [startPacing] enforces the minimum inter-message gap. */
    fun send(kind: String, messageId: Int, payload: ByteArray) {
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
        outputPort?.disconnect(receiver)
        inputPort?.close()
        outputPort?.close()
        device?.close()
        inputPort = null
        outputPort = null
        device = null
        paceThread = null
    }

    companion object {
        /** The exact device name stock Android assigns the USB peripheral-mode MIDI port. */
        private const val UsbPeripheralPortName = "USB Peripheral Port"

        /** Mirrors `melo_realtime_session::score_usb_midi::MIN_INTER_MESSAGE_GAP` (3 ms). */
        private const val MinInterMessageGapNanos = 3_000_000L
    }
}

/** Decodes the `["base64...", ...]` JSON array [JammerAudioEngine.encodeUsbMidi] returns. */
internal fun decodeBase64MessageArray(json: String): List<ByteArray> {
    val array = org.json.JSONArray(json)
    return (0 until array.length()).map { index ->
        android.util.Base64.decode(array.getString(index), android.util.Base64.NO_WRAP)
    }
}
