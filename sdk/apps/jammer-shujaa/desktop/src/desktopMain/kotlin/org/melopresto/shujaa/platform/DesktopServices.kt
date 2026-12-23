// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.platform

import java.awt.FileDialog
import java.awt.Frame
import java.net.Inet4Address
import java.net.NetworkInterface
import java.nio.file.Files
import java.nio.file.Path
import java.util.UUID
import javax.jmdns.JmDNS
import javax.jmdns.ServiceInfo
import org.melopresto.agegate.AgeSignal
import org.melopresto.connection.NetworkMidi

interface DesktopServices {
    val dataDirectory:Path
    fun chooseSong():Path?
    fun exportSong(suggestedName:String,content:String):Path?
    fun loadKernelBindings()
    fun audioHostLibrary():Path
    fun instrumentPlugins():List<Path>
    fun openGestureTutorial():Path
    /** What the operating system says about the person's age, asked over [window]. */
    suspend fun readAgeSignal(window:java.awt.Window):AgeSignal
}

/** No Cocoa calls in presentation code. Windows can supply this same boundary. */
/** The plug-in bundle kinds the audio hosts load: VST3 and CLAP (the CLever Audio Plug-in interface). */
private val PLUGIN_KINDS=listOf(".vst3",".clap")
class JvmDesktopServices(override val dataDirectory:Path,private val pluginDirectories:List<Path>,private val ageSignal:suspend (java.awt.Window)->AgeSignal={AgeSignal.Unavailable},private val openFile:(Path)->Unit={java.awt.Desktop.getDesktop().open(it.toFile())}):DesktopServices {
    override suspend fun readAgeSignal(window:java.awt.Window)=ageSignal(window)
    override fun openGestureTutorial():Path {
        val source=checkNotNull(javaClass.getResourceAsStream("/tutorials/key-change-gesture.mp4")){"The bundled gesture video is missing. Reinstall Jammer Shujaa."}
        val directory=dataDirectory.resolve("tutorials");Files.createDirectories(directory)
        val target=directory.resolve("key-change-gesture.mp4")
        val temporary=Files.createTempFile(directory,".gesture-",".mp4")
        try {
            source.use{Files.copy(it,temporary,java.nio.file.StandardCopyOption.REPLACE_EXISTING)}
            Files.move(temporary,target,java.nio.file.StandardCopyOption.ATOMIC_MOVE,java.nio.file.StandardCopyOption.REPLACE_EXISTING)
        }finally{Files.deleteIfExists(temporary)}
        openFile(target);return target
    }
    override fun instrumentPlugins():List<Path> = pluginDirectories.filter(Files::isDirectory).flatMap {folder->Files.list(folder).use {paths->paths.filter {name->PLUGIN_KINDS.any {name.fileName.toString().endsWith(it,ignoreCase=true)}}.toList()}}.distinct().sortedBy{it.fileName.toString()}
    override fun audioHostLibrary():Path {
        System.getProperty("shujaa.hostLibrary")?.let {return Path.of(it)}
        // The CLAP host is unpacked beside the VST3 host; Rust finds it there by name.
        val directory=Files.createTempDirectory("shujaa-audio-host-")
        directory.toFile().deleteOnExit()
        val unpacked=listOf("melo_vst3_host","melo_clap_host").map {library->
            val name=System.mapLibraryName(library)
            val source=checkNotNull(javaClass.getResourceAsStream("/native/${System.getProperty("os.arch")}/$name")) {"The packaged audio host $name is missing"}
            directory.resolve(name).also {path->source.use{Files.copy(it,path)};path.toFile().deleteOnExit()}
        }
        return unpacked.first()
    }
    override fun chooseSong():Path? = dialog("Import a song",FileDialog.LOAD,null)
    override fun exportSong(suggestedName:String,content:String):Path? {
        val chosen=dialog("Export corrected song",FileDialog.SAVE,suggestedName) ?: return null
        Files.writeString(chosen,content);return chosen
    }
    private fun dialog(title:String,mode:Int,name:String?):Path? {
        val dialog=FileDialog(null as Frame?,title,mode)
        try {if(name!=null)dialog.file=name;dialog.isVisible=true;return dialog.file?.let {Path.of(dialog.directory,it)}}
        finally {dialog.dispose()}
    }
    override fun loadKernelBindings() {
        val override=System.getProperty("shujaa.nativeDir")?.let(Path::of)
        val library=System.mapLibraryName("jammer_shujaa_bindings")
        val path=if(override!=null)override.resolve(library) else {
            val resource="/native/${System.getProperty("os.arch")}/$library"
            val input=checkNotNull(javaClass.getResourceAsStream(resource)) {"The packaged Kernel library is missing. Reinstall Jammer Shujaa."}
            val folder=Files.createTempDirectory("shujaa-native-")
            input.use {Files.copy(it,folder.resolve(library))}
            folder.resolve(library).also {it.toFile().deleteOnExit();folder.toFile().deleteOnExit()}
        }
        require(Files.isRegularFile(path)) {"Kernel library is missing: $path"}
        System.setProperty("uniffi.component.jammer_shujaa_bindings.libraryOverride",path.toAbsolutePath().toString())
    }
}

/** One advertisement per live LAN interface; closing withdraws the endpoint. */
class MidiDiscovery(private val name:String,private val port:Int,private val instance:String):AutoCloseable {
    private val publishers=mutableListOf<JmDNS>()
    val addresses:List<String>
    init {
        DiscoveryTimers.install()
        val interfaces=NetworkInterface.getNetworkInterfaces().toList().filter {it.isUp && !it.isLoopback && !it.isPointToPoint}
        val hosts=interfaces.flatMap {it.inetAddresses.toList()}.filterIsInstance<Inet4Address>().filter {!it.isLinkLocalAddress}
        addresses=hosts.map {"${it.hostAddress}:$port"}
        try {hosts.forEach {address->
            val dns=JmDNS.create(address,"shujaa-$instance")
            publishers.add(dns)
            dns.registerService(ServiceInfo.create(NetworkMidi.SERVICE_TYPE,"$instance-Shujaa",port,0,0,mapOf("UMPEndpointName" to name,"ProductInstanceId" to instance)))
        }} catch(error:Exception) {close();throw error}
    }
    override fun close() {
        val closing=publishers.toList();publishers.clear()
        var failure:Throwable?=null
        // JmDNS.close owns goodbye, cancellation and socket teardown. A separate
        // unregister pass races its recovery state machine.
        closing.forEach {dns->runCatching {try {dns.close()} finally {DiscoveryTimers.cancelOwned(dns as javax.jmdns.impl.JmDNSImpl)}}.onFailure {if(failure==null)failure=it}}
        failure?.let {throw IllegalStateException("Could not close MIDI discovery",it)}
    }
}
