// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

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

    /** The generator width, in cents, of N-edo nearest the rank-2 fifth-generated representation. */
    fun edoGeneratorCents(stepsPerOctave: Int): Float

    /** The named Pitch Bend range presets the UI offers. */
    fun pitchBendRangePresets(): List<PitchBendRangePreset>
}
