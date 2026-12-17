// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import org.json.JSONArray
import org.json.JSONObject
import org.melopresto.shujaa.audio.Vst3Renderer
import org.melopresto.shujaa.platform.*
import java.nio.file.Path

@Composable fun SoundScreen(initial:String,services:DesktopServices,library:LocalLibrary,onExit:()->Unit,onUse:(String)->Unit) {
    var setup by remember {mutableStateOf(initial)}
    var name by remember {mutableStateOf("")}
    var path by remember {mutableStateOf("")}
    var message by remember {mutableStateOf("")}
    var busy by remember {mutableStateOf(false)}
    var editing by remember {mutableStateOf<Pair<Int,JSONObject>?>(null)}
    val scope=rememberCoroutineScope()
    val renderer=remember {Vst3Renderer(services.audioHostLibrary())}
    val presets=remember{runCatching{library.sounds()}.getOrElse{message=it.message.orEmpty();emptyList()}}
    val plugins=remember{services.instrumentPlugins()}
    fun configure(index:Int,plugin:JSONObject) {
        busy=true
        scope.launch {try{val inspected=withContext(Dispatchers.IO){renderer.inspect(plugin,index>=0)};editing=index to inspected;message=""}
        catch(e:CancellationException){throw e}catch(e:Exception){message=e.message ?: "The plug-in could not be opened"}finally{busy=false}}
    }
    fun useSound(save:Boolean) {
        busy=true
        scope.launch {try{val saved=withContext(Dispatchers.IO){renderer.snapshotSound(setup).also{if(save)library.saveSound(name,it)}};onUse(saved)}
        catch(e:CancellationException){throw e}catch(e:Exception){message=e.message ?: "The sound could not be saved"}finally{busy=false}}
    }
    editing?.let {(index,inspection)->
        PluginControls(inspection,renderer,index>=0,{editing=null}) {configured->
            val changed=JSONObject(setup)
            if(index<0)changed.put("instrument",configured) else changed.getJSONArray("effects").put(index,configured)
            setup=changed.toString();editing=null
        }
        return
    }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(28.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text("Sound and effects",style=MaterialTheme.typography.headlineLarge);OutlinedButton(onClick=onExit,enabled=!busy){Text("Cancel")}}
        Text("The Mac sound plays the accompaniment and optional target notes. MeloPresto Jammer keeps its own Rust instrument sound. Effects process the Mac mix in the order shown.")
        Text("Controls exposed by the plug-in are available here. Song tuning takes precedence over a sound’s tuning controls during playback.")
        if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        if(message.isNotEmpty())Text(message,color=MaterialTheme.colorScheme.error)
        if(presets.isNotEmpty())Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            var expanded by remember{mutableStateOf(false)}
            Box{OutlinedButton(onClick={expanded=true},enabled=!busy){Text("Load saved sound")};DropdownMenu(expanded,{expanded=false}){presets.forEach{saved->DropdownMenuItem(text={Text(saved.name)},onClick={runCatching{library.readSound(saved.id)}.onSuccess{setup=it;name=saved.name}.onFailure{message=it.message.orEmpty()};expanded=false})}}}
        }
        val document=JSONObject(setup)
        val instrument=document.getJSONObject("instrument")
        Text("Instrument",style=MaterialTheme.typography.titleLarge)
        Text(instrument.getString("path"))
        OutlinedButton(onClick={configure(-1,instrument)},enabled=!busy){Text("Edit instrument controls")}
        Text("Effects",style=MaterialTheme.typography.titleLarge)
        val effects=document.getJSONArray("effects")
        if(effects.length()==0)Text("No effects")
        for(i in 0 until effects.length()) {
            val effect=effects.getJSONObject(i)
            Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                Text("${i+1}. ${Path.of(effect.getString("path")).fileName}",Modifier.weight(1f))
                OutlinedButton(onClick={configure(i,effect)},enabled=!busy){Text("Edit")}
                OutlinedButton(onClick={val previous=effects.getJSONObject(i-1);effects.put(i-1,effect);effects.put(i,previous);setup=document.toString()},enabled=!busy && i>0){Text("Move up")}
                OutlinedButton(onClick={effects.remove(i);setup=document.toString()},enabled=!busy){Text("Remove")}
            }
        }
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            var expanded by remember {mutableStateOf(false)}
            Box{OutlinedButton(onClick={expanded=true},enabled=!busy){Text("Installed plug-ins")};DropdownMenu(expanded,{expanded=false}){plugins.forEach{candidate->DropdownMenuItem(text={Text(candidate.fileName.toString())},onClick={path=candidate.toString();expanded=false})}}}
            OutlinedTextField(path,{path=it},Modifier.weight(1f),singleLine=true,label={Text("VST3 or CLAP plug-in path")})
        }
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick={configure(-1,JSONObject().put("path",path))},enabled=!busy && path.isNotBlank()){Text("Use as instrument")}
            OutlinedButton(onClick={configure(effects.length(),JSONObject().put("path",path))},enabled=!busy && path.isNotBlank() && effects.length()<8){Text("Add as effect")}
        }
        HorizontalDivider()
        OutlinedTextField(name,{name=it},singleLine=true,label={Text("Save sound as")})
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            Button(onClick={useSound(true)},enabled=!busy && name.isNotBlank()){Text("Save and use")}
            OutlinedButton(onClick={useSound(false)},enabled=!busy){Text("Use for this session")}
        }
        Text("Changing the instrument or effect settings may require a new timing calibration.",style=MaterialTheme.typography.bodySmall)
    }
}

@Composable private fun PluginControls(inspection:JSONObject,renderer:Vst3Renderer,effect:Boolean,onExit:()->Unit,onApply:(JSONObject)->Unit) {
    var plugin by remember(inspection){mutableStateOf(inspection.getJSONObject("plugin").toString())}
    var search by remember{mutableStateOf("")}
    var page by remember{mutableIntStateOf(0)}
    var error by remember{mutableStateOf("")}
    var busy by remember{mutableStateOf(false)}
    val scope=rememberCoroutineScope()
    val all=inspection.getJSONArray("parameters")
    val filtered=(0 until all.length()).map(all::getJSONObject).filter{it.getString("title").contains(search,true)}
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(28.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text(inspection.getString("name"),style=MaterialTheme.typography.headlineLarge);OutlinedButton(onClick=onExit,enabled=!busy){Text("Cancel controls")}}
        Text("Normalized controls range from 0 to 1. Stepped controls snap to the plug-in’s supported values. Vendor-specific controls that are not exposed as parameters are unavailable here.")
        if(inspection.getJSONObject("plugin").isNull("state"))Text("This plug-in does not provide saved state. Exposed parameter values can be saved, but its private settings and timing calibration cannot be restored.")
        if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        if(error.isNotEmpty())Text(error,color=MaterialTheme.colorScheme.error)
        OutlinedTextField(search,{search=it;page=0},singleLine=true,label={Text("Find a control")})
        if(all.length()==0)Text("This plug-in exposes no parameters.")
        for(parameter in filtered.drop(page*40).take(40)) {
            val document=JSONObject(plugin);val values=document.optJSONArray("parameters") ?: JSONArray()
            val id=parameter.getLong("id")
            val index=(0 until values.length()).firstOrNull{values.getJSONObject(it).getLong("id")==id}
            val value=if(index==null)parameter.getDouble("value") else values.getJSONObject(index).getDouble("value")
            val steps=parameter.getInt("steps")
            Text("${parameter.getString("title")} · ${"%.4f".format(value)}${if(parameter.getInt("flags") and 2!=0)" · read only" else ""}")
            Slider(value.toFloat(),{changed->
                val normalized=if(steps>0)kotlin.math.round(changed.toDouble()*steps)/steps else changed.toDouble()
                val item=JSONObject().put("id",id).put("value",normalized)
                if(index==null)values.put(item) else values.put(index,item)
                document.put("parameters",values);plugin=document.toString()
            },enabled=!busy && parameter.getInt("flags") and 2==0)
        }
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick={page--},enabled=!busy && page>0){Text("Previous controls")}
            Text("${page*40+1}–${minOf((page+1)*40,filtered.size)} of ${filtered.size}")
            OutlinedButton(onClick={page++},enabled=!busy && (page+1)*40<filtered.size){Text("More controls")}
        }
        Button(onClick={busy=true;scope.launch{try{val saved=withContext(Dispatchers.IO){renderer.inspect(JSONObject(plugin),effect)};onApply(saved.getJSONObject("plugin"))}catch(e:CancellationException){throw e}catch(e:Exception){error=e.message.orEmpty()}finally{busy=false}}},enabled=!busy){Text("Apply controls")}
    }
}
