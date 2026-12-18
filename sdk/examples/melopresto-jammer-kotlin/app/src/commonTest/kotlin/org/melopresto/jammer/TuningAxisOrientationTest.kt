// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals

class TuningAxisOrientationTest {
    @Test
    fun landscapeIsWiderThanTallAndTakesTheHorizontalSlider() {
        assertEquals(TuningAxisOrientation.Horizontal, tuningAxisOrientationFor(widthDp = 800f, heightDp = 400f))
    }

    @Test
    fun portraitIsTallerThanWideAndTakesTheVerticalSlider() {
        assertEquals(TuningAxisOrientation.Vertical, tuningAxisOrientationFor(widthDp = 400f, heightDp = 800f))
    }

    @Test
    fun aSquarePaneIsTreatedAsWideEnoughForTheHorizontalSlider() {
        // Neither axis is strictly wider; the horizontal slider (the
        // landscape choice) is the deterministic tie-break so the decision
        // never flickers between orientations at the exact boundary.
        assertEquals(TuningAxisOrientation.Horizontal, tuningAxisOrientationFor(widthDp = 600f, heightDp = 600f))
    }

    @Test
    fun theDecisionFollowsEveryRotationOnBothPlatforms() {
        // An unfolded Samsung Z Fold (or an iPad) rotated through all four
        // quarter turns must flip the slider's orientation exactly when the
        // wider screen axis changes, on both Android and iOS — this
        // function has no platform dependency, so one assertion covers both.
        val portraitLike = listOf(360f to 780f, 820f to 1180f)
        val landscapeLike = listOf(780f to 360f, 1180f to 820f)
        for ((width, height) in portraitLike) {
            assertEquals(TuningAxisOrientation.Vertical, tuningAxisOrientationFor(width, height), "portrait $width x $height")
        }
        for ((width, height) in landscapeLike) {
            assertEquals(TuningAxisOrientation.Horizontal, tuningAxisOrientationFor(width, height), "landscape $width x $height")
        }
    }
}
