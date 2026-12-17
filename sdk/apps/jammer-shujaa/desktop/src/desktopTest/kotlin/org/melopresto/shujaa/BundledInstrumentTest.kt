// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import org.melopresto.shujaa.platform.macos.macServices
import java.nio.file.Files
import kotlin.test.*

class BundledInstrumentTest {
    @Test fun instrumentSurvivesAppRelocationAndUpdatesWithoutChangingSavedPaths() {
        val root=Files.createTempDirectory("shujaa-bundle-test")
        val resources=root.resolve("Moved App/resources")
        val plugin=resources.resolve("instruments/MeloPresto Synth.vst3/Contents/MacOS/MeloPresto Synth")
        Files.createDirectories(plugin.parent);Files.writeString(plugin,"first instrument")
        plugin.toFile().setExecutable(true)
        val data=root.resolve("fresh data")
        val keys=listOf("compose.application.resources.dir","shujaa.dataDirectory")
        val previous=keys.associateWith(System::getProperty)
        try {
            System.setProperty(keys[0],resources.toString());System.setProperty(keys[1],data.toString())
            val first=macServices().instrumentPlugins().first{it.fileName.toString()=="MeloPresto Synth.vst3"}
            assertTrue(first.startsWith(data),"Bundled sound must use a stable per-version local path")
            val cached=first.resolve("Contents/MacOS/MeloPresto Synth")
            assertEquals("first instrument",Files.readString(cached));assertTrue(Files.isExecutable(cached))
            val moved=resources.resolveSibling("Relocated resources")
            Files.move(resources,moved);System.setProperty(keys[0],moved.toString())
            assertEquals(first,macServices().instrumentPlugins().first{it.fileName.toString()=="MeloPresto Synth.vst3"})
            Files.writeString(moved.resolve(resources.relativize(plugin)),"updated instrument")
            val second=macServices().instrumentPlugins().first{it.fileName.toString()=="MeloPresto Synth.vst3"}
            assertNotEquals(first,second);assertEquals("first instrument",Files.readString(cached))
            assertEquals("updated instrument",Files.readString(second.resolve("Contents/MacOS/MeloPresto Synth")))
            Files.writeString(second.resolve("Contents/MacOS/MeloPresto Synth"),"damaged cache")
            assertFailsWith<IllegalStateException>{macServices()}
        } finally {
            previous.forEach{(key,value)->if(value==null)System.clearProperty(key) else System.setProperty(key,value)}
            Files.walk(root).use{it.sorted(Comparator.reverseOrder()).forEach(Files::delete)}
        }
    }
}
