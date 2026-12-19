// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals

class IosTuningContinuumTest {
    @Test
    fun additionalLandmarksUseTheNativeFifths() {
        assertEquals(692.3077f, IosAudioOutput.edoGeneratorCents(26), 0.0001f)
        assertEquals(696.7742f, IosAudioOutput.edoGeneratorCents(31), 0.0001f)
        assertEquals(705.8824f, IosAudioOutput.edoGeneratorCents(17), 0.0001f)
    }

    @Test
    fun nativeLandmarksSpanTheContinuumInGeneratorOrder() {
        val marks = IosAudioOutput.notableTuningLandmarks()
        assertEquals(
            listOf("7-edo", "19-edo", "¼-comma meantone", "12-edo", "Pythagorean", "5-edo"),
            marks.map { it.name },
        )
        assertEquals(IosAudioOutput.tuningBendContinuumCents(), marks.first().cents to marks.last().cents)
        val expected = listOf(685.7143f, 694.73684f, 696.57843f, 700f, 701.955f, 720f)
        marks.forEachIndexed { index, mark -> assertEquals(expected[index], mark.cents, 0.0001f) }
        for ((index, steps) in listOf(0 to 7, 1 to 19, 3 to 12, 5 to 5)) {
            assertEquals(IosAudioOutput.edoGeneratorCents(steps), marks[index].cents)
        }
    }
}
