// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.json.JSONObject
import java.util.Locale

internal data class StateCue(val index:UInt,val atUs:Long,val requireGesture:Boolean,val description:String,val tuningDescription:String)
internal class StateTimeline(json:String) {
    private val states=JSONObject(json).getJSONArray("states").let {values->(0 until values.length()).map {i->val state=values.getJSONObject(i)
        fun number(key:String)=String.format(Locale.ROOT,"%.3f",state.getDouble(key)).trimEnd('0').trimEnd('.')
        StateCue(state.getInt("index").toUInt(),state.getLong("at_us"),state.getBoolean("require_gesture"),
            "${state.getString("tonic_label")} · ${state.getString("mode")} mode · Re₀ ${number("reference_hz")} Hz",
            "Period ${number("period_cents")} cents · Generator ${number("generator_cents")} cents · Tone Diamond ${number("tone_diamond_x")}, ${number("tone_diamond_y")}")
    }}
    fun current(atUs:Long):StateCue {
        var low=0;var high=states.size
        while(low<high){val middle=(low+high)/2;if(states[middle].atUs<=atUs)low=middle+1 else high=middle}
        return states[(low-1).coerceAtLeast(0)]
    }
    fun next(current:StateCue):StateCue?=states.getOrNull(current.index.toInt()+1)
}
