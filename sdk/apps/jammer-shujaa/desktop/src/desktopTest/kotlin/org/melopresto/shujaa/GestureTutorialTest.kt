// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.melopresto.shujaa.platform.JvmDesktopServices
import java.nio.file.Files
import java.nio.file.Path
import kotlin.test.*

class GestureTutorialTest {
    @Test fun relocatedAppInstallsBundledVideoBeforeLaunchingAndReplacesStaleCopy() {
        val root=Files.createTempDirectory("shujaa-relocated-tutorial")
        val launched=mutableListOf<Path>()
        val services=JvmDesktopServices(root,emptyList()){path->assertTrue(Files.size(path)>10000);launched.add(path)}
        val expected=checkNotNull(javaClass.getResourceAsStream("/tutorials/key-change-gesture.mp4")).use{it.readBytes()}
        val first=services.openGestureTutorial()
        assertTrue(first.startsWith(root));assertContentEquals(expected,Files.readAllBytes(first))
        Files.writeString(first,"stale video")
        assertEquals(first,services.openGestureTutorial());assertContentEquals(expected,Files.readAllBytes(first))
        assertEquals(listOf(first,first),launched)
        Files.list(first.parent).use{assertEquals(1,it.count(),"No temporary video remains after launch")}
    }
}
