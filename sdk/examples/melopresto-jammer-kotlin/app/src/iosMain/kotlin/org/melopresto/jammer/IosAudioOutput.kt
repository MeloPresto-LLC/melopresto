// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package org.melopresto.jammer

import kotlinx.cinterop.ByteVar
import kotlinx.cinterop.CPointer
import kotlinx.cinterop.toKString
import kotlinx.cinterop.addressOf
import kotlinx.cinterop.usePinned
import kotlinx.cinterop.IntVar
import kotlinx.cinterop.alloc
import kotlinx.cinterop.memScoped
import kotlinx.cinterop.ptr
import kotlinx.cinterop.value
import cnames.structs.MeloIosAudio
import melo_ios_kernel.melo_ios_audio_all_off
import melo_ios_kernel.melo_ios_audio_create
import melo_ios_kernel.melo_ios_audio_destroy
import melo_ios_kernel.melo_ios_audio_midi_port_close_json
import melo_ios_kernel.melo_ios_audio_midi_port_open_json
import melo_ios_kernel.melo_ios_audio_midi_port_options_json
import melo_ios_kernel.melo_ios_audio_midi_port_routes_json
import melo_ios_kernel.melo_ios_audio_midi_port_take_json
import melo_ios_kernel.melo_ios_audio_score_open_json
import melo_ios_kernel.melo_ios_audio_score_pair_available
import melo_ios_kernel.melo_ios_audio_score_pair_json
import melo_ios_kernel.melo_ios_audio_score_usb_listen_json
import melo_ios_kernel.melo_ios_audio_score_usb_pair_json
import melo_ios_kernel.melo_ios_audio_score_status_json
import melo_ios_kernel.melo_ios_audio_score_close
import melo_ios_kernel.melo_ios_audio_usb_transport_state_json
import melo_ios_kernel.melo_ios_audio_usb_transport_apply_event_json
import melo_ios_kernel.melo_ios_audio_note_off
import melo_ios_kernel.melo_ios_audio_process_controls
import melo_ios_kernel.melo_ios_audio_note_on
import melo_ios_kernel.melo_ios_audio_start
import melo_ios_kernel.melo_ios_audio_stop
import melo_ios_kernel.melo_ios_audio_string_free
import melo_ios_kernel.melo_ios_audio_auv3_open_json
import melo_ios_kernel.melo_ios_audio_auv3_take
import melo_ios_kernel.melo_ios_audio_auv3_release
import melo_ios_kernel.melo_ios_audio_auv3_close
import melo_ios_kernel.melo_ios_audio_submit_motion_sample
import melo_ios_kernel.melo_ios_audio_set_shift_active
import melo_ios_kernel.melo_ios_audio_blue_axis_consonance_cue
import melo_ios_kernel.melo_ios_audio_motion_expression_snapshot_json
import melo_ios_kernel.melo_ios_audio_silence_now
import melo_ios_kernel.melo_ios_audio_shift_delta_from_do0
import melo_ios_kernel.melo_ios_audio_transpose_reference
import melo_ios_kernel.melo_ios_audio_select_tuning_preset
import melo_ios_kernel.melo_ios_audio_note_pitch_labels_json
import melo_ios_kernel.melo_ios_audio_prepare_snapshot_json
import melo_ios_kernel.melo_ios_audio_set_motion_axis_config_json
import melo_ios_kernel.melo_ios_audio_tuning_bend_continuum_json
import melo_ios_kernel.melo_ios_audio_pitch_bend_range_presets_json
import melo_ios_kernel.melo_ios_audio_edo_generator_cents
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.float
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/** Native output lifecycle and Rust-projected MIDI port calls for the iOS app. */
class IosAudioOutput(libraryJson: String) {
    private var handle: CPointer<MeloIosAudio>? = melo_ios_audio_create(libraryJson)
    private val hostedWords = IntArray(4096)

    init {
        require(handle != null) { "MeloPresto Sound library or iOS audio output could not be opened" }
    }

    fun openScoreJson(address: String): String = ownedString(melo_ios_audio_score_open_json(requireHandle(), address))

    fun scorePairingAvailable(): Boolean = melo_ios_audio_score_pair_available() != 0

    fun pairScoreJson(invitationJson: String): String =
        ownedString(melo_ios_audio_score_pair_json(requireHandle(), invitationJson))

    /**
     * Binds the `usbmuxd` loopback listener on `127.0.0.1:49283` immediately
     * without requiring any prior Wi-Fi invitation and returns the initial
     * status JSON. Score delivers its freshly generated USB invitation in the
     * `MPUI` v1 preamble over the tunnelled stream before the TLS 1.3 handshake.
     */
    fun listenScoreUsbJson(): String =
        ownedString(melo_ios_audio_score_usb_listen_json(requireHandle()))

    /**
     * Starts the `usbmuxd` loopback listener with an explicit invitation JSON
     * (or preamble-listening mode if empty). Poll [scoreStatusJson] for progress.
     */
    fun pairScoreUsbJson(invitationJson: String): String =
        ownedString(melo_ios_audio_score_usb_pair_json(requireHandle(), invitationJson))

    fun scoreStatusJson(): String = ownedString(melo_ios_audio_score_status_json(requireHandle()))

    fun closeScore() = melo_ios_audio_score_close(requireHandle())

    fun usbTransportStateJson(): String = ownedString(melo_ios_audio_usb_transport_state_json(requireHandle()))

    fun applyUsbTransportEventJson(eventJson: String): String =
        ownedString(melo_ios_audio_usb_transport_apply_event_json(requireHandle(), eventJson))

    fun start(): Boolean = melo_ios_audio_start(requireHandle()) == 0

    fun stop(): Boolean = melo_ios_audio_stop(requireHandle()) == 0

    fun processControls() = melo_ios_audio_process_controls(requireHandle())

    fun noteOn(note: Int, velocity: Float, capturedNs: Long) {
        if (note >= 0) melo_ios_audio_note_on(requireHandle(), note.toUShort(), velocity, capturedNs.toULong())
    }

    fun noteOff(note: Int, capturedNs: Long) {
        if (note >= 0) melo_ios_audio_note_off(requireHandle(), note.toUShort(), capturedNs.toULong())
    }

    fun allOff() = melo_ios_audio_all_off(requireHandle())

    fun silenceNow() = melo_ios_audio_silence_now(requireHandle())

    fun shiftDeltaFromDo0(nPer: Int, nGen: Int): ShiftTransposeDelta? = memScoped {
        val deltaPer = alloc<IntVar>()
        val deltaGen = alloc<IntVar>()
        if (melo_ios_audio_shift_delta_from_do0(nPer, nGen, deltaPer.ptr, deltaGen.ptr) == 0.toUByte()) null
        else ShiftTransposeDelta(deltaPer.value, deltaGen.value)
    }

    fun transposeReference(delta: ShiftTransposeDelta, capturedNs: Long): Boolean =
        melo_ios_audio_transpose_reference(requireHandle(), delta.nPer, delta.nGen, capturedNs.toULong()) != 0.toUByte()

    fun selectTuningPreset(index: Int, capturedNs: Long): Boolean =
        melo_ios_audio_select_tuning_preset(requireHandle(), index, capturedNs.toULong()) != 0.toUByte()

    fun notePitchLabelsJson(flatPositionsJson: String): String =
        ownedString(melo_ios_audio_note_pitch_labels_json(requireHandle(), flatPositionsJson))

    fun prepareSnapshotJson(snapshotJson: String, presetsJson: String, referenceNamesJson: String): String =
        ownedString(melo_ios_audio_prepare_snapshot_json(requireHandle(), snapshotJson, presetsJson, referenceNamesJson))

    fun submitMotionSample(
        timestampNs: Long,
        valid: Boolean,
        qw: Float,
        qx: Float,
        qy: Float,
        qz: Float,
        screenQuarterTurns: Int,
    ) = melo_ios_audio_submit_motion_sample(
        requireHandle(), timestampNs, if (valid) 1.toUByte() else 0.toUByte(),
        qw, qx, qy, qz, screenQuarterTurns.toUByte(),
    )

    fun setShiftActive(active: Boolean) = melo_ios_audio_set_shift_active(requireHandle(), if (active) 1.toUByte() else 0.toUByte())

    fun blueAxisConsonanceCue(): Boolean = melo_ios_audio_blue_axis_consonance_cue(requireHandle()) != 0.toUByte()

    fun motionExpressionSnapshotJson(): String = ownedString(melo_ios_audio_motion_expression_snapshot_json(requireHandle()))

    /**
     * Sets what the jammist's assigned mode does with the Roll motion axis
     * (issue #10); see [JammerMotionAxisPort.setMotionAxisConfig].
     */
    fun setMotionAxisConfig(config: MotionAxisConfig): Boolean =
        melo_ios_audio_set_motion_axis_config_json(requireHandle(), config.toJson()) != 0.toUByte()

    fun openAuv3Json(
        serial: Long,
        componentId: String,
        componentVersion: Int,
        takesMidiBytes: Boolean,
        takesUniversalMidiPackets: Boolean,
        profilesJson: String,
    ): String = ownedString(melo_ios_audio_auv3_open_json(
        requireHandle(), serial.toULong(), componentId, componentVersion.toUInt(),
        if (takesMidiBytes) 1.toUByte() else 0.toUByte(),
        if (takesUniversalMidiPackets) 1.toUByte() else 0.toUByte(), profilesJson,
    ))

    /** Framed ordered UMP words from the shared projector. */
    fun takeAuv3Words(serial: Long): IntArray {
        val count = hostedWords.usePinned { pinned ->
            melo_ios_audio_auv3_take(requireHandle(), serial.toULong(), pinned.addressOf(0), hostedWords.size.toULong())
        }
        return hostedWords.copyOf(count.toInt())
    }

    fun releaseAuv3(serial: Long) = melo_ios_audio_auv3_release(requireHandle(), serial.toULong())

    fun closeAuv3(serial: Long): Long = melo_ios_audio_auv3_close(requireHandle(), serial.toULong()).toLong()

    fun openMidiPortJson(
        name: String,
        version: String,
        route: String,
        transport: String,
        profilesJson: String,
        receiverJson: String,
    ): String = ownedString(melo_ios_audio_midi_port_open_json(requireHandle(), name, version, route, transport, profilesJson, receiverJson))

    fun takeMidiPortJson(): String = ownedString(melo_ios_audio_midi_port_take_json(requireHandle()))

    fun closeMidiPortJson(): String = ownedString(melo_ios_audio_midi_port_close_json(requireHandle()))

    fun close() {
        val value = handle ?: return
        allOff()
        melo_ios_audio_stop(value)
        melo_ios_audio_destroy(value)
        handle = null
    }

    private fun requireHandle(): CPointer<MeloIosAudio> = requireNotNull(handle) { "iOS audio output is closed" }

    companion object {
        fun midiPortRoutesJson(name: String, version: String, route: String, transport: String, profilesJson: String): String =
            ownedString(melo_ios_audio_midi_port_routes_json(name, version, route, transport, profilesJson))

        fun midiPortOptionsJson(profilesJson: String): String =
            ownedString(melo_ios_audio_midi_port_options_json(profilesJson))

        private val tuningContinuum by lazy {
            parseTuningContinuum(ownedString(melo_ios_audio_tuning_bend_continuum_json()))
        }

        fun tuningBendContinuumCents(): Pair<Float, Float> = tuningContinuum.bounds
        fun notableTuningLandmarks(): List<TuningLandmark> = tuningContinuum.landmarks

        /** The named Pitch Bend range presets the UI offers. Needs no live engine. */
        fun pitchBendRangePresets(): List<PitchBendRangePreset> =
            Json.parseToJsonElement(ownedString(melo_ios_audio_pitch_bend_range_presets_json())).jsonArray.map { element ->
                val entry = element.jsonObject
                PitchBendRangePreset(entry["name"]!!.jsonPrimitive.content, entry["cents"]!!.jsonPrimitive.float)
            }

        /** The generator width, in cents, of N-edo nearest the rank-2 fifth-generated representation. */
        fun edoGeneratorCents(stepsPerOctave: Int): Float =
            melo_ios_audio_edo_generator_cents(stepsPerOctave.toUInt())

        private fun ownedString(pointer: CPointer<ByteVar>?): String {
            require(pointer != null) { "The Rust MIDI port request failed" }
            return try {
                pointer.toKString()
            } finally {
                melo_ios_audio_string_free(pointer)
            }
        }
    }
}

/** Latest CoreMotion attitude sample exposed to the silent Tuning Axis preview. */
data class IosMotionPreviewSample(
    val timestampNs: Long,
    val valid: Boolean,
    val qw: Float,
    val qx: Float,
    val qy: Float,
    val qz: Float,
    val screenQuarterTurns: Int,
)

/** App-level destination for canonical events; Swift may forward them to a selected host. */
interface IosNoteEventSink : JammerShiftPort {
    fun onNoteOn(note: Int, velocity: Float, capturedNs: Long)
    fun onNoteOff(note: Int, capturedNs: Long)
    fun onAllOff()
    fun setPlayModeActive(active: Boolean)
    /** Forwards to the Swift coordinator's own [IosAudioOutput]; see [JammerMotionAxisPort.setMotionAxisConfig]. */
    fun setMotionAxisConfig(config: MotionAxisConfig): Boolean
    /** Starts or stops silent CoreMotion sampling while the Tuning Axis preview is visible. */
    fun setTuningPreviewActive(active: Boolean)
    fun latestTuningPreviewSample(): IosMotionPreviewSample?
}

/**
 * [JammerMotionAxisPort] over an [IosNoteEventSink]: the one method that
 * needs a live engine (`setMotionAxisConfig`) forwards to the Swift
 * coordinator's own [IosAudioOutput]; the kernel facts need no
 * handle, so they call the native engine directly.
 */
class IosNoteEventSinkMotionAxisPort(private val sink: IosNoteEventSink) : JammerMotionAxisPort {
    override fun setMotionAxisConfig(config: MotionAxisConfig): Boolean = sink.setMotionAxisConfig(config)
    override fun tuningBendContinuumCents(): Pair<Float, Float> = IosAudioOutput.tuningBendContinuumCents()
    override fun notableTuningLandmarks() = IosAudioOutput.notableTuningLandmarks()
    override fun edoGeneratorCents(stepsPerOctave: Int): Float = IosAudioOutput.edoGeneratorCents(stepsPerOctave)
    override fun pitchBendRangePresets(): List<PitchBendRangePreset> = IosAudioOutput.pitchBendRangePresets()
}

/** [JammerScoreUsbPort] over the `melo_ios_audio_usb_transport_*` C ABI. */
class IosAudioOutputScoreUsbPort(private val output: IosAudioOutput) : JammerScoreUsbPort {
    override fun transportSnapshotJson(): String = output.usbTransportStateJson()
    override fun applyTransportEvent(eventJson: String): String = output.applyUsbTransportEventJson(eventJson)
}
