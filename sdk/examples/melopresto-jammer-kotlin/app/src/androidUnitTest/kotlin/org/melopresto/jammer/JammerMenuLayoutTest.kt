// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import java.io.File
import kotlin.test.Test
import kotlin.test.assertContains
import kotlin.test.assertTrue

class JammerMenuLayoutTest {
    private fun source(name: String) = File("src/commonMain/kotlin/org/melopresto/jammer/$name.kt").readText()

    private fun String.assertOrder(vararg items: String) {
        val positions = items.map { indexOf(it) }
        assertTrue(positions.all { it >= 0 } && positions.zipWithNext().all { (a, b) -> a < b }, items.joinToString())
    }

    @Test
    fun playTabPlacesTheMirrorSwitchBeforeCalibration() {
        val play = source("JammerMenuContent").substringAfter("JammerMenuTab.Play ->")
            .substringBefore("JammerMenuTab.Motion ->")
        play.assertOrder(
            "Button-field layout", "role = Role.Switch", "Mirror the button field",
            "Fit to your hand", "fingerWidthLabel(", "calibrationContent?.invoke()",
        )
        assertContains(play, "onValueChange = actions.mirror")
    }

    @Test
    fun instrumentScreenExposesFieldAndPerNoteAccessibilitySemantics() {
        val screen = source("JammerInstrumentScreen")
        assertContains(screen, "MeloPresto button field;")
        assertContains(screen, "FieldNoteSemantics(")
        assertContains(screen, "NoteButtonLabels.description(")
    }

    @Test
    fun menuExposesHeadingAndDropdownSemantics() {
        val menu = source("JammerMenuContent")
        assertContains(menu, "heading()")
        assertContains(menu, "role = Role.DropdownList")
        assertContains(menu, "stateDescription = \"Opens in browser\"")
    }

    @Test
    fun calibrationShowsInstructionsBeforeThePressTarget() {
        val panel = source("FingertipWidthPress").substringAfter("fun FingertipWidthPress(")
        panel.assertOrder("FingertipPressCaption", "Canvas(", "Fingertip press box")
    }

    @Test
    fun rangeSliderAndBothThumbsUseTheSameEnabledState() {
        val slider = source("MotionAxisControl").substringAfter("private fun TuningAxisSlider(").substringBefore("\n}")
        slider.assertOrder("val enabled = state.sliderEnabled", "RangeSlider(", "enabled = enabled",
            ".clearAndSetSemantics {}", "TuningHandles(state, Modifier.align(Alignment.Center)) { TuningThumb(enabled) }")
    }
}
