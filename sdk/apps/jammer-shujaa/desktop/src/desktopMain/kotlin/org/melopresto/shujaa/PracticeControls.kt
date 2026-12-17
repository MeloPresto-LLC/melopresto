// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import org.melopresto.shujaa.bindings.practiceCatalog

/** Presentation of authored sections and parts. Excerpt construction and
 * validation happen in Rust when the user prepares the selected interval. */
@Composable fun PracticeControls(source:String,selection:String,enabled:Boolean,onSelection:(String)->Unit,onError:(String)->Unit) {
    val song=remember(source){JSONObject(source)}
    val request=remember(selection){JSONObject(selection)}
    val part=request.optString("part_id").takeUnless{it.isEmpty() || it=="null"}
    val catalog=remember(source,part){JSONObject(practiceCatalog(source,part))}
    var start by remember(selection){mutableStateOf((request.getLong("start_us")/1_000_000.0).toString())}
    var end by remember(selection){mutableStateOf((request.getLong("end_us")/1_000_000.0).toString())}
    fun select(change:(JSONObject)->Unit) {val value=JSONObject(selection);change(value);onSelection(value.toString())}
    Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
        var sectionsOpen by remember{mutableStateOf(false)}
        Box {
            OutlinedButton(enabled=enabled,onClick={sectionsOpen=true}){Text("Choose section")}
            DropdownMenu(sectionsOpen,{sectionsOpen=false}) {
                DropdownMenuItem(text={Text("Complete song")},onClick={select{it.put("start_us",0).put("end_us",song.getLong("duration_us"))};sectionsOpen=false})
                val sections=catalog.getJSONArray("sections")
                for(i in 0 until sections.length()) {
                    val section=sections.getJSONObject(i)
                    DropdownMenuItem(text={Text(section.getString("name"))},onClick={select{it.put("start_us",section.getLong("start_us")).put("end_us",section.getLong("end_us"))};sectionsOpen=false})
                }
            }
        }
        var partsOpen by remember{mutableStateOf(false)}
        val parts=song.getJSONArray("parts")
        val partName=(0 until parts.length()).map{parts.getJSONObject(it)}.firstOrNull{it.getString("id")==part}?.getString("name") ?: "All target parts"
        Box {
            OutlinedButton(enabled=enabled,onClick={partsOpen=true}){Text(partName)}
            DropdownMenu(partsOpen,{partsOpen=false}) {
                DropdownMenuItem(text={Text("All target parts")},onClick={select{it.put("part_id",JSONObject.NULL)};partsOpen=false})
                for(i in 0 until parts.length()) {val candidate=parts.getJSONObject(i);DropdownMenuItem(text={Text(candidate.getString("name"))},onClick={select{it.put("part_id",candidate.getString("id"))};partsOpen=false})}
            }
        }
        OutlinedTextField(start,{start=it},label={Text("Start (seconds)")},singleLine=true,enabled=enabled,modifier=Modifier.width(160.dp))
        OutlinedTextField(end,{end=it},label={Text("End (seconds)")},singleLine=true,enabled=enabled,modifier=Modifier.width(160.dp))
        TextButton(enabled=enabled,onClick={runCatching {
            val begin=start.toDouble();val finish=end.toDouble()
            require(begin.isFinite() && finish.isFinite() && begin>=0 && finish>begin && finish<=song.getLong("duration_us")/1_000_000.0){"Choose a positive interval inside the song."}
            select{it.put("start_us",(begin*1_000_000).toLong()).put("end_us",(finish*1_000_000).toLong())}
        }.onFailure{onError(it.message ?: "Invalid interval")}}){Text("Use interval")}
    }
}
