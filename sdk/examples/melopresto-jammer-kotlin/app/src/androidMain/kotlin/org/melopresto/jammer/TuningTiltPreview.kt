// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

/**
 * The engine captures rest on the first note and exports no tuning value in
 * its motion snapshot. For a silent preview, take rest when the meter opens
 * and follow the same screen-relative lean, 2° dead zone and 60° limits.
 */
internal class TuningTiltPreview {
    private val calculator = TuningTiltCalculator()

    fun read(sample: JammerMotionSampleHolder, nowNs: Long): Float? =
        calculator.read(
            valid = sample.valid,
            timestampNs = sample.timestampNs,
            qw = sample.qw,
            qx = sample.qx,
            qy = sample.qy,
            qz = sample.qz,
            screenQuarterTurns = sample.screenQuarterTurns,
            nowNs = nowNs,
        )
}
