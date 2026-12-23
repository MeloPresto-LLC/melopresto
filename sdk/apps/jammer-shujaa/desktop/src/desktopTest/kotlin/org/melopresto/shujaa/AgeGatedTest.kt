// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.printToString
import androidx.compose.ui.test.runSkikoComposeUiTest
import java.nio.file.Files
import java.nio.file.Path
import javax.imageio.ImageIO
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull
import org.melopresto.agegate.AgeGateRecord
import org.melopresto.agegate.AgeGateStore
import org.melopresto.agegate.AgeSignal

/** The gate in the Mac app's own theme. SHUJAA_SCREEN_EVIDENCE names a folder for pictures of each screen. */
@OptIn(ExperimentalTestApi::class)
class AgeGatedTest {
    private val store=object:AgeGateStore {
        var record:AgeGateRecord?=null
        override fun read()=record
        override fun write(record:AgeGateRecord) {this.record=record}
    }
    private var gamesShown=0

    private fun ComposeUiTest.show(signal:AgeSignal,requiresUsState:Boolean=true) {
        setContent {ShujaaTheme {AgeGated(store,{signal},requiresUsState=requiresUsState) {Game()}}}
        waitForIdle()
    }
    @Composable private fun Game() {gamesShown++;Text("Game")}
    private fun ComposeUiTest.choose(picker:String,option:String) {
        onNodeWithTag("ageGate.$picker").performClick()
        onNode(hasText(option) and hasClickAction()).performScrollTo().performClick()
        waitForIdle()
    }
    private fun ComposeUiTest.keepPicture(name:String,root:Int=0) {
        val folder=Path.of(System.getProperty("shujaa.screenEvidence") ?: return)
        Files.createDirectories(folder)
        val node=onAllNodes(isRoot())[root]
        ImageIO.write(node.captureToImage().toAwtImage(),"png",folder.resolve("$name.png").toFile())
        Files.writeString(folder.resolve("$name.txt"),node.printToString())
    }

    @Test fun nonUsAdultSignalOpensTheGameDirectly() = runSkikoComposeUiTest(Size(1280f,820f)) {
        show(AgeSignal.Adult,requiresUsState=false)
        onNodeWithText("Game").assertExists()
        assertEquals(AgeGateRecord.Passed,store.record)
    }

    @Test fun usAdultSignalAsksStateAndBlocksConnecticutWithoutStoring() = runSkikoComposeUiTest(Size(1280f,820f)) {
        show(AgeSignal.Adult,requiresUsState=true)
        onNodeWithText("Your state of residence").assertExists()
        keepPicture("macos_state_only")
        choose("state","Connecticut")
        onNodeWithTag("ageGate.continue").performClick();waitForIdle()
        onNodeWithText("Jammer Shujaa isn't available in your state yet.").assertExists()
        assertEquals(0,gamesShown)
        assertNull(store.record)
        keepPicture("macos_state_unavailable")
    }

    @Test fun usAdultSignalOtherStateReachesGameAfterTerms() = runSkikoComposeUiTest(Size(1280f,820f)) {
        show(AgeSignal.Adult,requiresUsState=true)
        choose("state","Oregon")
        onNodeWithTag("ageGate.continue").performClick();waitForIdle()
        assertEquals(0,gamesShown)
        onNodeWithText("not a Connecticut resident",substring=true).assertExists()
        onNodeWithText("within 15 days",substring=true).assertExists()
        onNodeWithTag("ageGate.accept").performClick();waitForIdle()
        onNodeWithText("Game").assertExists()
        assertEquals(AgeGateRecord.Passed,store.record)
    }

    @Test fun under18SignalNeverShowsTheGame() = runSkikoComposeUiTest(Size(1280f,820f)) {
        show(AgeSignal.Under18,requiresUsState=true)
        onNodeWithText("Jammer Shujaa is not available for you.").assertExists()
        assertEquals(0,gamesShown);assertEquals(AgeGateRecord.LockedOut,store.record)
        keepPicture("macos_blocked")
    }

    @Test fun withoutASignalUsAdultReachesTheGameThroughBirthMonthStateAndTerms() = runSkikoComposeUiTest(Size(1280f,820f)) {
        show(AgeSignal.Unavailable,requiresUsState=true)
        keepPicture("macos_birth_empty")
        onNodeWithTag("ageGate.month").performClick();waitForIdle()
        keepPicture("macos_birth_month_menu",root=1)
        onNode(hasText("May") and hasClickAction()).performScrollTo().performClick();waitForIdle()
        onNodeWithTag("ageGate.year").performClick();waitForIdle()
        keepPicture("macos_birth_year_menu",root=1)
        onNode(hasText("1990") and hasClickAction()).performScrollTo().performClick();waitForIdle()
        onNodeWithTag("ageGate.state").performClick();waitForIdle()
        keepPicture("macos_birth_state_menu",root=1)
        onNode(hasText("California") and hasClickAction()).performScrollTo().performClick();waitForIdle()
        keepPicture("macos_birth_chosen")
        onNodeWithTag("ageGate.continue").performClick();waitForIdle()
        assertEquals(0,gamesShown)
        keepPicture("macos_terms")
        onNodeWithTag("ageGate.accept").performClick();waitForIdle()
        onNodeWithText("Game").assertExists()
    }

    @Test fun aDeclinedSignalNonUsSkipsTheStatePicker() = runSkikoComposeUiTest(Size(1280f,820f)) {
        show(AgeSignal.Declined,requiresUsState=false)
        onNodeWithTag("ageGate.month").assertExists()
        onNodeWithTag("ageGate.state").assertDoesNotExist()
        assertNull(store.record)
    }
}
