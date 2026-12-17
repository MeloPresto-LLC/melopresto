// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.audio
import org.json.JSONObject
import java.nio.file.Path

data class RenderedAudio(val path:Path,val sampleRate:Int,val frames:Long,val countInFrames:Long,val peak:Float,val pluginLatencyFrames:Int,val profileTransactions:Int=0,val pitchUpdates:Int=0,val pluginState:ByteArray?=null,val pluginId:String="")

/** Preparation lifecycle only: Rust owns the VST3 rendering and sample file. */
class Vst3Renderer(private val nativeLibrary:Path) {
    fun render(plugin:Path,planJson:String,destination:Path,backingRoot:Path?=null,sound:String?=null,cancelled:()->Boolean={false}):RenderedAudio {
        val api=RustOutput.api
        val cancellation=RenderCancellation {if(cancelled())1 else 0}
        val result=checkNotNull(api.melo_output_render(nativeLibrary.toString(),sound ?: defaultSound(plugin),planJson,destination.toString(),backingRoot?.toString(),RustOutput.receiverProfiles,cancellation)){api.melo_output_error()}
        try {
            val metadata=JSONObject(result.getString(0,"UTF-8"))
            val state=metadata.optJSONArray("plugin_state")?.let{bytes->ByteArray(bytes.length()){bytes.getInt(it).toByte()}}
            return RenderedAudio(destination,metadata.getInt("sample_rate"),metadata.getLong("frames"),metadata.getLong("count_in_frames"),metadata.getDouble("peak").toFloat(),metadata.getInt("plugin_latency_frames"),metadata.getInt("profile_transactions"),metadata.getInt("pitch_update_count"),state,metadata.getString("plugin_id"))
        }finally{api.melo_output_free_string(result)}
    }
    fun inspect(plugin:JSONObject,effect:Boolean):JSONObject {
        val api=RustOutput.api
        val source=JSONObject().put("version",1).put("instrument",plugin).put("effects",org.json.JSONArray()).toString()
        val result=checkNotNull(api.melo_output_inspect_sound(nativeLibrary.toString(),source,if(effect)1 else 0)){api.melo_output_error()}
        return try{JSONObject(result.getString(0,"UTF-8"))}finally{api.melo_output_free_string(result)}
    }
    fun snapshotSound(source:String):String {
        val api=RustOutput.api
        val result=checkNotNull(api.melo_output_snapshot_sound(nativeLibrary.toString(),source)){api.melo_output_error()}
        return try{result.getString(0,"UTF-8")}finally{api.melo_output_free_string(result)}
    }
    companion object {fun defaultSound(plugin:Path)=JSONObject().put("version",1).put("instrument",JSONObject().put("path",plugin.toString()).put("parameters",org.json.JSONArray()).put("state",JSONObject.NULL)).put("effects",org.json.JSONArray()).toString()}
}
