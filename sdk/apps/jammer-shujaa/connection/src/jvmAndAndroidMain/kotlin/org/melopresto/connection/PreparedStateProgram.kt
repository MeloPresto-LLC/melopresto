// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import org.json.JSONArray
import org.json.JSONObject

data class StateCommand(val index:Int,val label:String,val tuningJson:String)

/** Reads Rust-authored context and opaque command indices. Kernel bindings
 * validate each musical snapshot; this reader checks transaction consistency. */
class PreparedStateProgram(val json:String) {
    private val value=JSONObject(json)
    private val presets=value.getJSONArray("presets")
    val commands:List<StateCommand>
    val initialLabel:String
    val tuningBankJson:String
    /** Which pitch each state's Reference Pitch is, which its tuning's
     * frequency does not state: `{"initial": identity, "presets": [identity, …]}`,
     * each identity a pitch name and the key changes made since, in the
     * Kernel's shape `{"initial":{"step","alter","octave"},"displacement":{"nPer","nGen"}}`.
     * The Kernel checks each name when the phone prepares its sound. */
    val referenceIdentitiesJson:String
    init {
        require(value.keys().asSequence().toSet()==setOf("version","initial_context","presets","steps") && integer(value.get("version"))==3L) {"Unsupported state program version"}
        require(presets.length() in 1..256)
        commands=(0 until presets.length()).map {i->val preset=presets.getJSONObject(i);StateCommand(i,preset.getString("label"),preset.getJSONObject("tuning").toString())}
        initialLabel=value.getJSONObject("initial_context").getString("label")
        tuningBankJson=JSONArray().also {out->commands.forEach{out.put(JSONObject(it.tuningJson))}}.toString()
        fun reference(context:JSONObject):JSONObject {
            require(context.has("reference") && !context.isNull("reference")) {"A state must state its Reference Pitch"}
            val identity=context.getJSONObject("reference")
            require(identity.keys().asSequence().toSet()==setOf("initial","displacement"))
            val name=identity.getJSONObject("initial")
            require(name.keys().asSequence().toSet()==setOf("step","alter","octave") && name.get("step") is String && name.getString("step").length==1)
            integer(name.get("alter"));integer(name.get("octave"))
            val displacement=identity.getJSONObject("displacement")
            require(displacement.keys().asSequence().toSet()==setOf("nPer","nGen"))
            integer(displacement.get("nPer"));integer(displacement.get("nGen"))
            return identity
        }
        referenceIdentitiesJson=JSONObject().put("initial",reference(value.getJSONObject("initial_context")))
            .put("presets",JSONArray().also {out->for(i in 0 until presets.length())out.put(reference(presets.getJSONObject(i)))}).toString()
    }
    fun verify(manifest:ByteArray,snapshot:String,noteIndex:(Int,Int)->Int,verifySnapshot:(String)->Unit,verifyPrepared:(String,String)->Unit) {
        val source=JSONObject(manifest.decodeToString(throwOnInvalidSequence=true))
        val revisions=source.getJSONArray("state_revisions")
        val steps=value.getJSONArray("steps")
        require(steps.length()==revisions.length() && steps.length()>0) {"State program does not match the manifest"}
        var previousAt=-1L;var previousRevision=0L;var gestures=false
        for(i in 0 until steps.length()) {
            val step=steps.getJSONObject(i)
            require(step.keys().asSequence().toSet()==setOf("at_us","revision","preset_index","require_gesture"))
            val at=integer(step.get("at_us"));val revision=integer(step.get("revision"));val index=integer(step.get("preset_index"))
            require(at>previousAt && (i!=0 || at==0L) && revision>previousRevision && revision==integer(revisions.get(i)) && index in 0L until presets.length().toLong())
            require(step.get("require_gesture") is Boolean)
            val gesture=step.getBoolean("require_gesture");gestures=gestures || gesture
            require(i==0 || gesture) {"Automatic authored state changes are not yet supported by this phone"}
            previousAt=at;previousRevision=revision
        }
        val capabilities=source.getJSONArray("required_capabilities").let{list->(0 until list.length()).map{list.getString(it)}.toSet()}
        require(("authored-state-changes" in capabilities)==(steps.length()>1) && ("live-state-gestures" in capabilities)==gestures) {"State program capabilities disagree with the manifest"}
        fun verifyContext(context:JSONObject):String {
            require(context.keys().asSequence().toSet()==setOf("tonic","mode","tuning","label","reference"))
            require(context.get("mode") is String && context.getString("mode").length in 1..64)
            require(context.get("label") is String && context.getString("label").isNotBlank())
            val tonic=context.getJSONArray("tonic");require(tonic.length()==2)
            val period=integer(tonic.get(0));val generator=integer(tonic.get(1))
            require(period in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() && generator in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() && noteIndex(period.toInt(),generator.toInt())>=0)
            return JSONObject(snapshot).put("tuning",context.getJSONObject("tuning")).toString().also(verifySnapshot)
        }
        val initial=verifyContext(value.getJSONObject("initial_context"))
        verifyPrepared(initial,snapshot)
        for(i in 0 until presets.length())verifyContext(presets.getJSONObject(i))
    }
    private fun integer(value:Any):Long {require(value is Number);return value.toString().toLongOrNull() ?: error("Program integer is not exact")}
}
