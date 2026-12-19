// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.math.abs
import kotlin.math.atan2

/**
 * The engine captures rest on the first note and exports no tuning value in
 * its motion snapshot. For a silent preview, take rest when the meter opens
 * and follow the same screen-relative lean, 2° dead zone and 60° limits.
 */
internal class TuningTiltPreview {
    private var rest: Pose? = null
    private var screenTurns = 0

    fun read(sample: JammerMotionSampleHolder, nowNs: Long): Float? {
        if (!sample.valid || nowNs - sample.timestampNs !in 0L..500_000_000L) {
            rest = null
            return null
        }
        val current = Pose(sample.qw, sample.qx, sample.qy, sample.qz)
        if (!current.hasRotation()) {
            rest = null
            return null
        }
        val origin = rest
        if (origin == null || screenTurns != sample.screenQuarterTurns) {
            rest = current
            screenTurns = sample.screenQuarterTurns
            return 0f
        }
        val degrees = origin.leanDegrees(current, screenTurns)
        return if (abs(degrees) <= 2f) 0f else (degrees / 60f).coerceIn(-1f, 1f)
    }

    private class Pose(val w: Float, val x: Float, val y: Float, val z: Float) {
        fun hasRotation(): Boolean {
            val normSquared = w * w + x * x + y * y + z * z
            return normSquared.isFinite() && normSquared > 1e-12f
        }

        fun leanDegrees(to: Pose, turns: Int): Float {
            // Express the current rotation in the rest frame, then rotate
            // its horizontal axes into the display's coordinate system.
            val rw = w * to.w + x * to.x + y * to.y + z * to.z
            val rx = w * to.x - x * to.w - y * to.z + z * to.y
            val ry = w * to.y + x * to.z - y * to.w - z * to.x
            val rz = w * to.z - x * to.y + y * to.x - z * to.w
            val sx = if (turns % 2 == 0) rx else ry
            val sy = if (turns % 2 == 0) ry else -rx
            val yaw = atan2(2f * (rw * rz + sx * sy), rw * rw + sx * sx - sy * sy - rz * rz)
            return Math.toDegrees(yaw.toDouble()).toFloat()
        }
    }
}
