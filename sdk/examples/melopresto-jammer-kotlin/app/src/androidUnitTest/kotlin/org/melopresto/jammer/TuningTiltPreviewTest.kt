// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.math.cos
import kotlin.math.sin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class TuningTiltPreviewTest {
    private val sample = JammerMotionSampleHolder()
    private val preview = TuningTiltPreview()

    private fun lean(degrees: Double, turns: Int = 0): Float? {
        val angle = Math.toRadians(degrees) / 2
        sample.updateQuaternion(10L, floatArrayOf(cos(angle).toFloat(), 0f, 0f, sin(angle).toFloat()), turns)
        return preview.read(sample, 10L)
    }

    @Test
    fun tiltIsRelativeToTheOpeningPoseWithADeadZoneAndLimits() {
        assertEquals(0f, lean(15.0))
        assertEquals(0f, lean(16.0))
        assertEquals(-0.5f, lean(-15.0)!!, 0.0001f)
        assertEquals(0.5f, lean(45.0)!!, 0.0001f)
        assertEquals(-1f, lean(-50.0))
        assertEquals(1f, lean(80.0))
    }

    @Test
    fun interruptionOrDisplayRotationRequiresAFreshCenter() {
        assertNull(preview.read(sample, 1L))
        sample.updateQuaternion(1L, FloatArray(4))
        assertNull(preview.read(sample, 1L))
        assertEquals(0f, lean(0.0))
        assertNull(preview.read(sample, 600_000_000L))
        assertEquals(0f, lean(20.0))
        assertEquals(0f, lean(90.0, turns = 1))
        assertEquals(0.5f, lean(120.0, turns = 1)!!, 0.0001f)
        sample.invalidate()
        assertNull(preview.read(sample, 11L))
    }
}
