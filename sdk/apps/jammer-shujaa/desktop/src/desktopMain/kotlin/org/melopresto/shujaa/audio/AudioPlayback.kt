// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.audio

import com.sun.jna.Callback
import com.sun.jna.Library
import com.sun.jna.Native
import com.sun.jna.Pointer
import com.sun.jna.ptr.LongByReference
import java.nio.file.Files

internal fun interface RenderCancellation:Callback {fun invoke():Int}
internal interface OutputApi:Library {
    fun melo_output_render(library:String,plugin:String,plan:String,destination:String,backingRoot:String?,profiles:String?,cancel:RenderCancellation):Pointer?
    fun melo_output_inspect_sound(library:String,source:String,effect:Int):Pointer?
    fun melo_output_snapshot_sound(library:String,source:String):Pointer?
    fun melo_output_free_string(value:Pointer)
    fun melo_output_now_ns():Long
    fun melo_output_open(path:String,rate:Int,peak:Float,gates:String,countInFrames:Long):Pointer?
    fun melo_output_start(device:Pointer,at:Long):Int
    fun melo_output_clock(device:Pointer,host:LongByReference,frame:LongByReference):Int
    fun melo_output_release_gate(device:Pointer,index:Int):Int
    fun melo_output_pause(device:Pointer,limit:Long):Int
    fun melo_output_frozen(device:Pointer):Pointer?
    fun melo_output_resume(device:Pointer,at:Long):Long
    fun melo_output_take_transitions(device:Pointer):Pointer?
    fun melo_output_route(device:Pointer):Pointer?
    fun melo_output_close(device:Pointer)
    fun melo_output_error():String
}
internal object RustOutput {
    val api:OutputApi by lazy {
        val override=System.getProperty("shujaa.outputLibrary")
        val path=override ?: run {
            val name=System.mapLibraryName("melo_audio_output")
            val input=checkNotNull(javaClass.getResourceAsStream("/native/${System.getProperty("os.arch")}/$name")){"The packaged Rust audio output library is missing"}
            val folder=Files.createTempDirectory("shujaa-output-")
            folder.toFile().deleteOnExit()
            folder.resolve(name).also {file->input.use{Files.copy(it,file)};file.toFile().deleteOnExit()}.toString()
        }
        Native.load(path,OutputApi::class.java)
    }
    /** The packaged synthesizer profiles, one JSON array. Rust reads them; nothing here interprets them. */
    val receiverProfiles:String by lazy {
        checkNotNull(javaClass.getResourceAsStream("/receiver-profiles.json")){"The packaged synthesizer profiles are missing"}.use{it.readBytes().toString(Charsets.UTF_8)}
    }
}

/** Lifecycle and clock bridge only. Rust owns file reading, sample buffers,
 * gain, device callbacks, scheduled playback and the hardware timeline. */
class AudioPlayback(audio:RenderedAudio,gatesJson:String="[]"):AutoCloseable {
    private val api=RustOutput.api
    private var startNs=0L
    private val host=LongByReference()
    private val frame=LongByReference()
    // Establish the relation between monotonic clocks explicitly; no assumption
    // about the JVM's platform epoch. Use the tightest of repeated brackets.
    private val offset:Long=run {
        var best=Long.MAX_VALUE;var result=0L
        repeat(16){val before=System.nanoTime();val native=api.melo_output_now_ns();val after=System.nanoTime();if(after-before<best){best=after-before;result=before+(after-before)/2-native}}
        check(best<=1_000_000){"Could not establish the Rust audio clock relation"};result
    }
    private var handle:Pointer?=checkNotNull(api.melo_output_open(audio.path.toString(),audio.sampleRate,audio.peak,gatesJson,audio.countInFrames)){api.melo_output_error()}
    @Synchronized fun releaseGate(index:Int){check(api.melo_output_release_gate(checkNotNull(handle),index)==1){api.melo_output_error()}}
    @Synchronized fun route():String {
        val value=checkNotNull(api.melo_output_route(checkNotNull(handle))){api.melo_output_error()}
        return try{value.getString(0)}finally{api.melo_output_free_string(value)}
    }
    @Synchronized fun pauseBefore(limit:Long){check(api.melo_output_pause(checkNotNull(handle),limit)==1){api.melo_output_error()}}
    @Synchronized fun frozen():String {
        val value=checkNotNull(api.melo_output_frozen(checkNotNull(handle))){api.melo_output_error()}
        return try{value.getString(0)}finally{api.melo_output_free_string(value)}
    }
    @Synchronized fun resume(atHostNs:Long):Long=api.melo_output_resume(checkNotNull(handle),atHostNs-offset).also{check(it>=0){api.melo_output_error()}}
    @Synchronized fun takeTransitions():String {
        val value=checkNotNull(api.melo_output_take_transitions(checkNotNull(handle))){api.melo_output_error()}
        return try{value.getString(0)}finally{api.melo_output_free_string(value)}
    }
    @Synchronized fun start(atHostNs:Long){
        check(startNs==0L)
        check(api.melo_output_start(checkNotNull(handle),atHostNs-offset)==1){api.melo_output_error()}
        startNs=atHostNs
    }
    @Synchronized fun clockSample():Pair<Long,Long>? {
        if(startNs==0L||System.nanoTime()<startNs)return null
        check(api.melo_output_clock(checkNotNull(handle),host,frame)==1){api.melo_output_error()}
        if(frame.value<0)return null
        return (host.value+offset) to frame.value
    }
    @Synchronized override fun close(){handle?.let(api::melo_output_close);handle=null}
}
