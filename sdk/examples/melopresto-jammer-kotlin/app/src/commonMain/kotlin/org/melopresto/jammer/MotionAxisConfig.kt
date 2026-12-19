// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

/**
 * The three modes a jammist may assign to the Roll motion axis (issue #10).
 * Musical policy for every mode is decided by Rust; this enum only names
 * the choice. [BlueAxis] is the out-of-the-box default with zero
 * regression to the prior behavior.
 */
enum class MotionAxisMode(internal val wireName: String) {
    BlueAxis("blue_axis"),
    PitchBend("pitch_bend"),
    TuningBend("tuning_bend"),
}

/** Keep the last custom endpoints even while the full continuum is selected. */
internal data class TuningRangePreference(
    val low: Float,
    val high: Float,
    val selected: Boolean,
    val centerFifthCents: Float = DefaultM5Cents,
)

internal const val DefaultM5Cents = 700f

/**
 * The jammist's whole choice of what the Roll motion axis does, shared by
 * Android and iOS. [tuningBendBoundsCents] of `null` sweeps the kernel's
 * full diatonic Valid Tuning Range; a non-null pair bounds Tuning Bend
 * between two jammist-chosen set-points (`atLeft` at Roll's left extreme,
 * `atRight` at its right extreme).
 */
data class MotionAxisConfig(
    val mode: MotionAxisMode = MotionAxisMode.BlueAxis,
    val pitchBendRangeCents: Float = DefaultPitchBendRangeCents,
    val tuningBendBoundsCents: Pair<Float, Float>? = null,
    val centerFifthCents: Float = DefaultM5Cents,
) {
    /** A null range restores the full sweep. Explicit endpoints keep Custom range selected. */
    internal fun withTuningRange(
        range: ClosedFloatingPointRange<Float>?,
        continuum: ClosedFloatingPointRange<Float>,
    ): MotionAxisConfig {
        val bounds = range?.let {
            minOf(it.start, it.endInclusive).coerceIn(continuum) to
                maxOf(it.start, it.endInclusive).coerceIn(continuum)
        }
        val limits = bounds?.let { it.first..it.second } ?: continuum
        return copy(
            mode = MotionAxisMode.TuningBend,
            tuningBendBoundsCents = bounds,
            centerFifthCents = centerFifthCents.coerceIn(limits),
        )
    }

    /** The JSON `melo_api`'s motion-axis config parser reads. */
    fun toJson(): String = buildString {
        append("{\"mode\":\"").append(mode.wireName).append('"')
        append(",\"pitch_bend_range_cents\":").append(pitchBendRangeCents)
        if (mode == MotionAxisMode.TuningBend) {
            append(",\"center_fifth_cents\":").append(centerFifthCents)
        }
        val bounds = tuningBendBoundsCents
        if (bounds != null) {
            append(",\"tuning_bend_bounds_cents\":[")
                .append(bounds.first).append(',').append(bounds.second)
                .append(']')
        }
        append('}')
    }
}

/** The owner-confirmed Pitch Bend default: `±M2` (issue #10, "Pitch Bend Range Confirmed"). */
const val DefaultPitchBendRangeCents: Float = 200f

/**
 * A named Pitch Bend range preset, in MeloPresto interval names, never a
 * banned 12-edo-ism (see `Nomenclature.md`'s 12-edo-isms table).
 */
data class PitchBendRangePreset(val name: String, val cents: Float)

/** The built-in Pitch Bend range presets, in ascending width. */
val DefaultPitchBendRangePresets: List<PitchBendRangePreset> = listOf(
    PitchBendRangePreset("m2", 100f),
    PitchBendRangePreset("M2", 200f),
    PitchBendRangePreset("m3", 300f),
    PitchBendRangePreset("P4", 500f),
    PitchBendRangePreset("P5", 700f),
    PitchBendRangePreset("P8", 1200f),
)
