// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.platform.macos
import java.nio.file.Path
import org.melopresto.shujaa.platform.DesktopServices
import org.melopresto.shujaa.platform.JvmDesktopServices
fun macServices():DesktopServices {
    check(System.getProperty("os.name").contains("Mac",ignoreCase=true)) {"This package targets macOS"}
    val data=System.getProperty("shujaa.dataDirectory")?.let(Path::of)
        ?: System.getenv("SHUJAA_DATA_DIRECTORY")?.let(Path::of)
        ?: Path.of(System.getProperty("user.home"),"Library","Application Support","MeloPresto","Jammer Shujaa")
    val bundled=System.getProperty("compose.application.resources.dir")?.let {BundledInstrument.install(Path.of(it),data)}
    return JvmDesktopServices(data,listOfNotNull(bundled,Path.of(System.getProperty("user.home"),"Library","Audio","Plug-Ins","VST3"),Path.of("/Library/Audio/Plug-Ins/VST3"),
        Path.of(System.getProperty("user.home"),"Library","Audio","Plug-Ins","CLAP"),Path.of("/Library/Audio/Plug-Ins/CLAP")),MacAgeSignal()::read)
}
