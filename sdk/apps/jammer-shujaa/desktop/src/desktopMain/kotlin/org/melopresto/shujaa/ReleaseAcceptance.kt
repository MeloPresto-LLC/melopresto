// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import org.json.JSONObject
import org.melopresto.shujaa.platform.macos.macServices
import org.melopresto.shujaa.platform.LocalLibrary
import org.melopresto.shujaa.bindings.validateSong
import org.melopresto.shujaa.audio.Vst3Renderer
import java.nio.file.Files
import java.nio.file.Path

/** Explicit packaged-runtime acceptance entry point; never invoked by the game launcher. */
fun runReleaseAcceptance(args:Array<String>) {
    require(args.size==1){"Supply an empty acceptance data directory"}
    val root=Path.of(args[0]).toAbsolutePath()
    require(!Files.exists(root)){"Acceptance data directory already exists"}
    System.setProperty("shujaa.dataDirectory",root.toString())
    val services=macServices();services.loadKernelBindings()
    val library=LocalLibrary(root,::validateSong)
    val songs=StarterSongs.install(library);check(songs.size==6)
    val profile=library.createProfile("Packaged acceptance")
    val plugin=services.instrumentPlugins().first{it.fileName.toString()=="MeloPresto Synth.vst3"}
    check(plugin.startsWith(root)){"Bundled instrument was not preferred"}
    val renderer=Vst3Renderer(services.audioHostLibrary())
    val sound=renderer.snapshotSound(Vst3Renderer.defaultSound(plugin))
    library.saveSound("Bundled instrument",sound)
    val reopened=LocalLibrary(root,::validateSong)
    check(reopened.profiles().single()==profile && reopened.songs().size==6)
    check(JSONObject(checkNotNull(reopened.selectedSound())).similar(JSONObject(sound)))
    val plan="""{"sample_rate":48000,"count_in_frames":0,"duration_frames":48000,"events":[{"frame":1000,"kind":1,"note_id":1,"pitch_or_type":60,"value":0.8,"tuning_cents":0},{"frame":24000,"kind":2,"note_id":1,"pitch_or_type":60,"value":0,"tuning_cents":0}]}"""
    val rendered=renderer.render(plugin,plan,root.resolve("delayed-vst3.f32"),sound=sound)
    check(rendered.frames==48000L && rendered.peak>0.00001f)
    val receipt=JSONObject().put("passed",true).put("songs",songs.size).put("profile_reopened",true).put("sound_reopened",true).put("plugin",plugin.toString()).put("frames",rendered.frames).put("peak",rendered.peak).put("runtime",System.getProperty("java.home"))
    Files.writeString(root.resolve("package-runtime.json"),receipt.toString(2));println(receipt)
}
