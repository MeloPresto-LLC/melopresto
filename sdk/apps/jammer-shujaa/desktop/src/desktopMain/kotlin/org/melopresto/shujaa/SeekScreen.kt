// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import org.json.JSONObject
import org.melopresto.shujaa.bindings.prepareSeek
import java.math.BigDecimal

@Composable internal fun SeekScreen(source:String,context:String,onDismiss:()->Unit,onPrepared:(JSONObject)->Unit) {
    val details=remember(context){JSONObject(context)}
    val range=details.getJSONObject("range")
    fun seconds(us:Long)=BigDecimal.valueOf(us,6).stripTrailingZeros().toPlainString()
    var position by remember(context){mutableStateOf(seconds(details.getLong("from_source_us")))}
    var expanded by remember{mutableStateOf(false)}
    var busy by remember{mutableStateOf(false)}
    var error by remember{mutableStateOf<String?>(null)}
    val scope=rememberCoroutineScope()
    val sections=remember(source,context){JSONObject(source).getJSONArray("sections").let{list->(0 until list.length()).map{list.getJSONObject(it)}.filter{it.getLong("start_us")>=range.getLong("start_us") && it.getLong("start_us")<range.getLong("end_us")}}}
    Column(Modifier.fillMaxSize().padding(40.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
        Text("Seek in this song",style=MaterialTheme.typography.headlineMedium)
        Text(JSONObject(source).getString("title"),style=MaterialTheme.typography.titleMedium)
        Column(Modifier.widthIn(max=640.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
            Text("Seeking starts a new unscored Practice attempt with a fresh count-in. Your unfinished score is not carried forward.")
            Text("Original song interval: ${seconds(range.getLong("start_us"))}–${seconds(range.getLong("end_us"))} seconds")
            OutlinedTextField(position,{position=it;error=null},label={Text("Position in original song (seconds)")},singleLine=true,enabled=!busy,modifier=Modifier.fillMaxWidth())
            Box {
                OutlinedButton(onClick={expanded=true},enabled=!busy && sections.isNotEmpty()){Text("Choose a section start")}
                DropdownMenu(expanded,{expanded=false}){sections.forEach{section->DropdownMenuItem(text={Text("${section.getString("name")} · ${seconds(section.getLong("start_us"))} s")},onClick={position=seconds(section.getLong("start_us"));expanded=false;error=null})}}
            }
            error?.let{Text(it,color=MaterialTheme.colorScheme.error)}
            if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        }
        Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
        OutlinedButton(onClick=onDismiss,enabled=!busy){Text("Keep paused")}
        Button(enabled=!busy,onClick={
        busy=true;error=null
        scope.launch {
            try {
                val target=runCatching{BigDecimal(position).movePointRight(6).longValueExact()}.getOrElse{throw IllegalArgumentException("Enter seconds with at most six decimal places.")}
                val prepared=withContext(Dispatchers.IO){JSONObject(prepareSeek(source,context,target))}
                onPrepared(prepared)
            }catch(e:CancellationException){throw e}catch(e:Exception){error=e.readableMessage("Could not seek to this position")}finally{busy=false}
        }
        }){Text("Begin Practice here")}
        }
    }
}
