// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.float
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

data class TuningLandmark(val name: String, val cents: Float)

internal data class TuningContinuum(
    val bounds: Pair<Float, Float>,
    val landmarks: List<TuningLandmark>,
)

internal fun parseTuningContinuum(json: String): TuningContinuum {
    val data = Json.parseToJsonElement(json).jsonObject
    return TuningContinuum(
        data.getValue("min_cents").jsonPrimitive.float to data.getValue("max_cents").jsonPrimitive.float,
        data.getValue("landmarks").jsonArray.map {
            val entry = it.jsonObject
            TuningLandmark(entry.getValue("name").jsonPrimitive.content, entry.getValue("cents").jsonPrimitive.float)
        },
    )
}

/**
 * The shared motion-axis assignment (issue #10): all musical answers come
 * from Rust, including the kernel's own diatonic Valid Tuning Range and the
 * N-edo (N-step equal division of the octave) generator widths a named
 * preset resolves to. The UI never hardcodes a tuning number of its own.
 */
interface JammerMotionAxisPort {
    /** Sets the jammist's whole choice; `false` if the engine refused it. */
    fun setMotionAxisConfig(config: MotionAxisConfig): Boolean

    /** The kernel's diatonic Valid Tuning Range, in generator cents: `(min, max)`. */
    fun tuningBendContinuumCents(): Pair<Float, Float>

    fun notableTuningLandmarks(): List<TuningLandmark>

    /** The generator width, in cents, of N-edo nearest the rank-2 fifth-generated representation. */
    fun edoGeneratorCents(stepsPerOctave: Int): Float

    /** The named Pitch Bend range presets the UI offers. */
    fun pitchBendRangePresets(): List<PitchBendRangePreset>
}

/** Supplement the kernel's named landmarks with fifths from the same generator. */
internal fun JammerMotionAxisPort.tuningAxisLandmarks(): List<TuningLandmark> {
    val named = notableTuningLandmarks()
    val additional = listOf(26, 31, 17).map { TuningLandmark("$it-edo", edoGeneratorCents(it)) }
    return (named + additional).distinctBy { it.name }.sortedBy { it.cents }
}
