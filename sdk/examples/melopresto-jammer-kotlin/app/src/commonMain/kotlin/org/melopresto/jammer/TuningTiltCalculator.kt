// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2

/**
 * Computes screen-relative lean in [-1, 1] from a device-to-world quaternion
 * relative to the pose captured when the Tuning Bend preview opened, using the
 * same 2° dead zone and 60° limits as the Rust motion engine.
 */
internal class TuningTiltCalculator {
    private var rest: Pose? = null
    private var screenTurns = 0

    fun read(
        valid: Boolean,
        timestampNs: Long,
        qw: Float,
        qx: Float,
        qy: Float,
        qz: Float,
        screenQuarterTurns: Int,
        nowNs: Long,
    ): Float? {
        if (!valid || nowNs - timestampNs !in 0L..500_000_000L) {
            rest = null
            return null
        }
        val current = Pose(qw, qx, qy, qz)
        if (!current.hasRotation()) {
            rest = null
            return null
        }
        val origin = rest
        if (origin == null || screenTurns != screenQuarterTurns) {
            rest = current
            screenTurns = screenQuarterTurns
            return 0f
        }
        val degrees = origin.leanDegrees(current, screenTurns)
        return if (abs(degrees) <= 2f) 0f else (degrees / 60f).coerceIn(-1f, 1f)
    }

    fun reset() {
        rest = null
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
            return (yaw * (180.0 / PI)).toFloat()
        }
    }
}
