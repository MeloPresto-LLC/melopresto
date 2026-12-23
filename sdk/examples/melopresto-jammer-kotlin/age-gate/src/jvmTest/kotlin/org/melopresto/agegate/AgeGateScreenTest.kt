// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsFocused
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.isSelectable
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performKeyInput
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.pressKey
import androidx.compose.ui.test.printToString
import androidx.compose.ui.test.requestFocus
import androidx.compose.ui.test.runComposeUiTest
import androidx.compose.ui.test.runSkikoComposeUiTest
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import java.nio.file.Files
import java.nio.file.Path
import javax.imageio.ImageIO
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

@OptIn(ExperimentalTestApi::class)
class AgeGateScreenTest {
    private class MemoryStore(var record: AgeGateRecord? = null) : AgeGateStore {
        override fun read() = record
        override fun write(record: AgeGateRecord) { this.record = record }
    }

    private val store = MemoryStore()

    private fun jammerColors() = lightColorScheme(
        primary = Color(0xFF4A2220),
        onPrimary = Color(0xFFF6EFE2),
        primaryContainer = Color(0xFFF6EFE2),
        onPrimaryContainer = Color(0xFF4A2220),
        secondary = Color(0xFF4A2220),
        onSecondary = Color(0xFFF6EFE2),
        secondaryContainer = Color(0xFFC9A44C),
        onSecondaryContainer = Color(0xFF4A2220),
        tertiary = Color(0xFFA8813A),
        onTertiary = Color(0xFF4A2220),
        background = Color(0xFFC9A44C),
        onBackground = Color(0xFF4A2220),
        surface = Color(0xFFF6EFE2),
        onSurface = Color(0xFF4A2220),
        surfaceVariant = Color(0xFFF6EFE2),
        surfaceContainer = Color(0xFFF6EFE2),
        surfaceContainerLow = Color(0xFFF6EFE2),
        surfaceContainerLowest = Color(0xFFF6EFE2),
        surfaceContainerHigh = Color(0xFFF6EFE2),
        surfaceContainerHighest = Color(0xFFF6EFE2),
        onSurfaceVariant = Color(0xFF4A2220),
        surfaceTint = Color(0xFFF6EFE2),
        outline = Color(0xFF4A2220),
        outlineVariant = Color(0xFF4A2220),
        inverseSurface = Color(0xFF4A2220),
        inverseOnSurface = Color(0xFFF6EFE2),
        inversePrimary = Color(0xFFC9A44C),
    )

    private fun ComposeUiTest.showGate(
        requiresUsState: Boolean = false,
        appName: String = "Jammer Shujaa",
    ) {
        val gate = AgeGate(store, readsAgeSignal = false, requiresUsState = requiresUsState) { CalendarDay(2026, 12, 23) }
        setContent { AgeGateScreen(gate, appName) }
    }

    private fun ComposeUiTest.choose(picker: String, option: String) {
        onNodeWithTag("ageGate.$picker").performClick()
        onNode(hasText(option) and hasClickAction()).performScrollTo().performClick()
        waitForIdle()
    }

    @Test
    fun nonUsBirthDateStartsEmptyNamesNoAgeAndSkipsStatePicker() = runComposeUiTest {
        showGate(requiresUsState = false)
        onNodeWithText("Your date of birth").assertExists()
        assertEquals(2, onAllNodesWithText("Choose").fetchSemanticsNodes().size)
        assertEquals(0, onAllNodesWithText("18", substring = true).fetchSemanticsNodes().size)
        assertEquals(0, onAllNodesWithText("Connecticut", substring = true).fetchSemanticsNodes().size)
        onNodeWithTag("ageGate.state").assertDoesNotExist()
        onNodeWithTag("ageGate.continue").assertIsNotEnabled()
        choose("month", "May")
        onNodeWithTag("ageGate.continue").assertIsNotEnabled()
        choose("year", "1990")
        onNodeWithTag("ageGate.continue").assertIsEnabled()
    }

    @Test
    fun usBirthDateStartsNeutralWithStatePickerAndNamesNeitherAgeNorConnecticut() = runComposeUiTest {
        showGate(requiresUsState = true)
        onNodeWithText("Your date of birth and state").assertExists()
        assertEquals(3, onAllNodesWithText("Choose").fetchSemanticsNodes().size)
        assertEquals(0, onAllNodesWithText("18", substring = true).fetchSemanticsNodes().size)
        assertEquals(0, onAllNodesWithText("Connecticut", substring = true).fetchSemanticsNodes().size)
        onNodeWithTag("ageGate.continue").assertIsNotEnabled()
        choose("month", "May")
        choose("year", "1990")
        onNodeWithTag("ageGate.continue").assertIsNotEnabled()
        choose("state", "California")
        onNodeWithTag("ageGate.continue").assertIsEnabled()
    }

    @Test
    fun aSystemThatNeverAnswersDoesNotHoldUpTheBirthDate() = runComposeUiTest {
        val gate = AgeGate(store, readsAgeSignal = true, requiresUsState = true) { CalendarDay(2026, 12, 23) }
        mainClock.autoAdvance = false
        setContent { AgeGateScreen(gate, "Jammer Shujaa") }
        mainClock.advanceTimeBy(9_000)
        assertEquals(AgeGateStep.AwaitingSignal, gate.step)
        mainClock.advanceTimeBy(2_000)
        assertEquals(AgeGateStep.BirthDate, gate.step)
    }

    @Test
    fun adultReachesTheTermsWithConnecticutConfirmationAndAccepts() = runComposeUiTest {
        showGate(requiresUsState = true, appName = "Jammer Shujaa")
        choose("month", "May")
        choose("year", "1990")
        choose("state", "Texas")
        onNodeWithTag("ageGate.continue").performClick()
        assertNull(store.record)
        onNodeWithText("not a Connecticut resident", substring = true).assertExists()
        onNodeWithText("within 15 days", substring = true).assertExists()
        onNodeWithTag("ageGate.accept").performClick()
        waitForIdle()
        assertEquals(AgeGateRecord.Passed, store.record)
    }

    @Test
    fun connecticutShowsExactUnavailableMessageAndStoresNothing() = runComposeUiTest {
        showGate(requiresUsState = true, appName = "Jammer Shujaa")
        choose("month", "May")
        choose("year", "1990")
        choose("state", "Connecticut")
        onNodeWithTag("ageGate.continue").performClick()
        onNodeWithText("Jammer Shujaa isn't available in your state yet.").assertExists()
        assertEquals(0, onAllNodes(hasClickAction()).fetchSemanticsNodes().size)
        assertNull(store.record)
    }

    @Test
    fun usAdultSignalShowsNeutralStateScreenAndBlocksConnecticut() = runComposeUiTest {
        val gate = AgeGate(store, readsAgeSignal = true, requiresUsState = true) { CalendarDay(2026, 12, 23) }
        gate.receiveSignal(AgeSignal.Adult)
        setContent { AgeGateScreen(gate, "Jammer Shujaa") }
        onNodeWithText("Your state of residence").assertExists()
        assertEquals(1, onAllNodesWithText("Choose").fetchSemanticsNodes().size)
        assertEquals(0, onAllNodesWithText("Connecticut", substring = true).fetchSemanticsNodes().size)
        onNodeWithTag("ageGate.continue").assertIsNotEnabled()
        choose("state", "Connecticut")
        onNodeWithTag("ageGate.continue").assertIsEnabled()
        onNodeWithTag("ageGate.continue").performClick()
        onNodeWithText("Jammer Shujaa isn't available in your state yet.").assertExists()
        assertNull(store.record)
    }

    @Test
    fun under18SeesAFinalScreenWithNothingToPress() = runComposeUiTest {
        showGate(requiresUsState = true, appName = "Jammer Shujaa")
        choose("month", "May")
        choose("year", "2012")
        choose("state", "California")
        onNodeWithTag("ageGate.continue").performClick()
        onNodeWithText("Jammer Shujaa is not available for you.").assertExists()
        assertEquals(0, onAllNodes(hasClickAction()).fetchSemanticsNodes().size)
        assertEquals(AgeGateRecord.LockedOut, store.record)
    }

    private fun ComposeUiTest.keepPicture(name: String, root: Int = 0) {
        val folder = Path.of(System.getProperty("agegate.screenEvidence") ?: return)
        Files.createDirectories(folder)
        val node = onAllNodes(isRoot())[root]
        ImageIO.write(node.captureToImage().toAwtImage(), "png", folder.resolve("$name.png").toFile())
        Files.writeString(folder.resolve("$name.txt"), node.printToString())
    }

    @Test
    fun pickersAreKeyboardFocusableAndExposeSelectionState() = runComposeUiTest {
        showGate(requiresUsState = true)
        for ((tag, option) in listOf("ageGate.month" to "May", "ageGate.state" to "California")) {
            val picker = onNodeWithTag(tag)
            picker.assert(SemanticsMatcher.expectValue(SemanticsProperties.StateDescription, "Collapsed"))
            picker.requestFocus()
            picker.assertIsFocused()
            picker.performKeyInput { pressKey(Key.Spacebar) }
            waitForIdle()
            picker.assert(SemanticsMatcher.expectValue(SemanticsProperties.StateDescription, "Expanded"))
            onNode(hasText(option) and hasClickAction()).performScrollTo().performClick()
            waitForIdle()
            picker.assert(SemanticsMatcher.expectValue(SemanticsProperties.StateDescription, "Collapsed"))
            picker.performClick()
            waitForIdle()
            onNode(hasText(option) and hasClickAction() and isSelectable()).assertIsSelected()
            onNode(hasText(option) and hasClickAction() and isSelectable()).performClick()
            waitForIdle()
        }
    }

    @Test
    fun rendersAndroidThemeScreensForPhoneViewport() = runSkikoComposeUiTest(
        size = Size(1080f, 2400f),
        density = Density(2.625f),
    ) {
        val adultStore = MemoryStore()
        val adultGate = AgeGate(adultStore, readsAgeSignal = false, requiresUsState = true) { CalendarDay(2026, 12, 23) }
        setContent {
            MaterialTheme(colorScheme = jammerColors()) {
                AgeGateScreen(adultGate, "Jammer Shujaa", modifier = Modifier.padding(top = 36.dp, bottom = 24.dp))
            }
        }
        waitForIdle()
        keepPicture("android_birth_empty")
        onNodeWithTag("ageGate.month").performClick()
        waitForIdle()
        keepPicture("android_birth_month_menu", root = 1)
        onNode(hasText("May") and hasClickAction()).performScrollTo().performClick()
        waitForIdle()
        onNodeWithTag("ageGate.year").performClick()
        waitForIdle()
        keepPicture("android_birth_year_menu", root = 1)
        onNode(hasText("1990") and hasClickAction()).performScrollTo().performClick()
        waitForIdle()
        onNodeWithTag("ageGate.state").performClick()
        waitForIdle()
        keepPicture("android_birth_state_menu", root = 1)
        onNode(hasText("California") and hasClickAction()).performScrollTo().performClick()
        waitForIdle()
        keepPicture("android_birth_chosen")
        onNodeWithTag("ageGate.continue").performClick()
        waitForIdle()
        keepPicture("android_terms")
        onNodeWithTag("ageGate.accept").performClick()
        waitForIdle()
        assertEquals(AgeGateRecord.Passed, adultStore.record)
    }

    @Test
    fun rendersAndroidThemeStateOnlyAndConnecticutScreensForPhoneViewport() = runSkikoComposeUiTest(
        size = Size(1080f, 2400f),
        density = Density(2.625f),
    ) {
        val ctStore = MemoryStore()
        val ctGate = AgeGate(ctStore, readsAgeSignal = true, requiresUsState = true) { CalendarDay(2026, 12, 23) }
        ctGate.receiveSignal(AgeSignal.Adult)
        setContent {
            MaterialTheme(colorScheme = jammerColors()) {
                AgeGateScreen(ctGate, "Jammer Shujaa", modifier = Modifier.padding(top = 36.dp, bottom = 24.dp))
            }
        }
        waitForIdle()
        keepPicture("android_state_only")
        onNodeWithTag("ageGate.state").performClick()
        waitForIdle()
        onNode(hasText("Connecticut") and hasClickAction()).performScrollTo().performClick()
        waitForIdle()
        onNodeWithTag("ageGate.continue").performClick()
        waitForIdle()
        onNodeWithText("Jammer Shujaa isn't available in your state yet.").assertExists()
        keepPicture("android_state_unavailable")
        assertNull(ctStore.record)
    }

    @Test
    fun rendersAndroidThemeBlockedScreenForPhoneViewport() = runSkikoComposeUiTest(
        size = Size(1080f, 2400f),
        density = Density(2.625f),
    ) {
        val blockedStore = MemoryStore(AgeGateRecord.LockedOut)
        val blockedGate = AgeGate(blockedStore, readsAgeSignal = false, requiresUsState = true) { CalendarDay(2026, 12, 23) }
        setContent {
            MaterialTheme(colorScheme = jammerColors()) {
                AgeGateScreen(blockedGate, "Jammer Shujaa", modifier = Modifier.padding(top = 36.dp, bottom = 24.dp))
            }
        }
        waitForIdle()
        onNodeWithText("Jammer Shujaa is not available for you.").assertExists()
        keepPicture("android_blocked")
    }
}
