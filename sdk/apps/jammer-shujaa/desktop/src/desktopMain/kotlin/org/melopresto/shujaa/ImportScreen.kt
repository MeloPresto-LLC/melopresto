// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import org.json.JSONArray
import org.json.JSONObject
import org.melopresto.shujaa.bindings.*
import java.nio.file.Path

data class ImportSource(val path:Path,val bytes:ByteArray,val draft:JSONObject)
data class ImportLoad(val id:String?=null,val review:ImportSource?=null)

@Composable fun ImportScreen(source:ImportSource,onCancel:()->Unit,onSave:suspend (String)->Unit) {
    val draft=source.draft
    val scope=rememberCoroutineScope()
    var busy by remember {mutableStateOf(false)}
    var error by remember {mutableStateOf<String?>(null)}
    var title by remember {mutableStateOf(draft.getString("title"))}
    var artist by remember {mutableStateOf(draft.getString("artist"))}
    var rights by remember {mutableStateOf("")}
    val sourceContext=draft.optJSONObject("source_context")
    var tonic by remember {mutableStateOf(sourceContext?.getString("tonic_step") ?: "C")}
    var alter by remember {mutableIntStateOf(sourceContext?.getInt("tonic_alter") ?: 0)}
    var octave by remember {mutableStateOf((sourceContext?.getInt("tonic_octave") ?: 4).toString())}
    var mode by remember {mutableIntStateOf(sourceContext?.getInt("mode_rotation") ?: 0)}
    var level by remember {mutableStateOf("medium")}
    val parts=remember {draft.getJSONArray("parts").let {a->(0 until a.length()).map {a.getJSONObject(it)}}}
    var melodyPart by remember {mutableStateOf(parts.first().getString("id"))}
    val modes=remember {JSONArray(interchangeModes()).let {a->(0 until a.length()).map {a.getJSONObject(it)}}}
    val notes=remember {draft.getJSONArray("notes").let {a->(0 until a.length()).map {a.getJSONObject(it)}}}
    var review by remember {mutableStateOf<JSONObject?>(null)}
    var preparedContext by remember {mutableStateOf<String?>(null)}
    val choices=remember {mutableStateMapOf<String,String>()}
    var acknowledged by remember {mutableStateOf(false)}
    fun context()=JSONObject().put("tonic_step",tonic).put("tonic_alter",alter).put("tonic_octave",octave.toInt()).put("mode_rotation",mode).toString()
    fun changeContext(action:()->Unit) {action();review=null;preparedContext=null;choices.clear();acknowledged=false;error=null}
    fun launch(action:suspend ()->Unit) {busy=true;error=null;scope.launch {try{action()}catch(e:CancellationException){throw e}catch(e:Exception){error=e.readableMessage("Import failed")}finally{busy=false}}}
    Column(Modifier.fillMaxSize().padding(24.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
            Column {Text("Review imported music",style=MaterialTheme.typography.headlineLarge);Text("${source.path.fileName} · ${notes.size} notes · ${parts.size} parts")}
            OutlinedButton(enabled=!busy,onClick=onCancel){Text("Cancel import")}
        }
        if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        error?.let {Text(it,color=MaterialTheme.colorScheme.error)}
        LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(12.dp)) {
            item {
                Text("The original file will be preserved. Every pitched note stays in the full arrangement. Confirm the musical context and spelling before saving.")
                Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                    OutlinedTextField(title,{title=it},Modifier.weight(1f),label={Text("Song title")},singleLine=true)
                    OutlinedTextField(artist,{artist=it},Modifier.weight(1f),label={Text("Composer / artist")},singleLine=true)
                    OutlinedTextField(rights,{rights=it},Modifier.weight(1f),label={Text("Source license / usage rights")},singleLine=true)
                }
            }
            item {
                Text("Concert tonic and mode",style=MaterialTheme.typography.titleMedium)
                Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                    ImportPicker("Tonic",tonic,('A'..'G').map{it.toString() to it.toString()},!busy){changeContext{tonic=it}}
                    ImportPicker("Accidental",alter.toString(),listOf("-2" to "Double flat","-1" to "Flat","0" to "Natural","1" to "Sharp","2" to "Double sharp"),!busy){changeContext{alter=it.toInt()}}
                    OutlinedTextField(octave,{changeContext{octave=it}},Modifier.width(110.dp),label={Text("Octave")},singleLine=true,enabled=!busy)
                    ImportPicker("Mode",mode.toString(),modes.map{it.getInt("rotation").toString() to it.getString("label")},!busy){changeContext{mode=it.toInt()}}
                    Button(enabled=!busy,onClick={launch{val chosen=context();val result=withContext(Dispatchers.IO){JSONObject(interchangeCandidates(source.bytes,source.path.fileName.toString(),chosen))};choices.clear();acknowledged=false;preparedContext=chosen;review=result}}){Text("Review note spelling")}
                }
                Text("The melody part supplies tonic-ambit analysis: the melody’s span relative to its tonic. Other parts remain in the score and accompaniment.")
                Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                    ImportPicker("Melody part",melodyPart,parts.map{it.getString("id") to it.getString("name")},!busy){melodyPart=it;acknowledged=false}
                    ImportPicker("Full-score level",level,listOf("easy" to "Easy","medium" to "Medium","hard" to "Hard"),!busy){level=it;acknowledged=false}
                }
            }
            item {
                val notices=draft.getJSONArray("review")
                Text("Source review",style=MaterialTheme.typography.titleMedium)
                for(i in 0 until notices.length())Text(notices.getString(i),Modifier.padding(vertical=3.dp))
            }
            review?.let {model->
                val entries=model.getJSONArray("notes")
                item {Text("Written spelling",style=MaterialTheme.typography.titleMedium);Text("MIDI notes need a spelling choice. MusicXML retains its written spelling, including transposition. Apply one choice to matching pitches only when that spelling is intended throughout.")}
                items(notes.indices.toList(),key={notes[it].getString("id")}) {index->
                    val note=notes[index];val entry=entries.getJSONObject(index);val id=note.getString("id");val options=entry.getJSONArray("options")
                    val labels=(0 until options.length()).map {val o=options.getJSONObject(it);val pitch=o.getJSONObject("projection");o.getJSONObject("note").toString() to "${o.getString("label")} (${pitch.getString("step")}${if(pitch.getInt("alter")==0)"" else if(pitch.getInt("alter")>0)"#".repeat(pitch.getInt("alter")) else "b".repeat(-pitch.getInt("alter"))}${pitch.getInt("octave")})"}
                    Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                        Column(Modifier.width(280.dp)){Text("Note ${index+1} · ${note.getLong("onset_us")/1_000_000.0} s");Text(parts.first{it.getString("id")==note.getString("part_id")}.getString("name"),style=MaterialTheme.typography.bodySmall)}
                        if(entry.getBoolean("requires_choice")) {
                            ImportPicker("Spelling",choices[id] ?: "",listOf("" to "Choose spelling")+labels,!busy){if(it.isEmpty())choices.remove(id)else choices[id]=it;acknowledged=false;error=null}
                            TextButton(enabled=!busy && choices.containsKey(id),onClick={val selected=choices[id]!!;val pitch=note.getJSONObject("pitch").toString();notes.filter{it.getJSONObject("pitch").toString()==pitch}.forEach {choices[it.getString("id")]=selected};acknowledged=false;error=null}){Text("Use for this pitch throughout")}
                        }else Text(labels.single().second,Modifier.padding(top=12.dp))
                    }
                }
            }
        }
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {Checkbox(acknowledged,{acknowledged=it},enabled=!busy && review!=null);Text("I reviewed the source omissions, spelling, musical context, melody part, level and usage rights.",Modifier.padding(top=12.dp))}
        Button(enabled=!busy && acknowledged && review!=null && title.isNotBlank() && rights.isNotBlank(),onClick={launch{
            val accepted=JSONObject().put("context",JSONObject(checkNotNull(preparedContext))).put("title",title).put("artist",artist).put("license",rights).put("melody_part",melodyPart).put("level",level).put("reviewed_source_omissions",acknowledged)
            val selected=JSONObject();choices.forEach{(id,point)->selected.put(id,JSONObject(point))};accepted.put("choices",selected)
            val canonical=withContext(Dispatchers.IO){finishInterchange(source.bytes,source.path.fileName.toString(),accepted.toString())}
            onSave(canonical)
        }}){Text("Save reviewed MeloPresto song")}
    }
}

@Composable internal fun ImportPicker(label:String,selected:String,options:List<Pair<String,String>>,enabled:Boolean,onSelect:(String)->Unit) {
    var expanded by remember {mutableStateOf(false)}
    Box {OutlinedButton(enabled=enabled,onClick={expanded=true}){Text("$label: ${options.firstOrNull{it.first==selected}?.second ?: selected}")};DropdownMenu(expanded,{expanded=false}){options.forEach{(id,name)->DropdownMenuItem(text={Text(name)},onClick={expanded=false;onSelect(id)})}}}
}

internal fun Throwable.readableMessage(fallback:String):String=if(this is GameException.Invalid)detail else message ?: fallback
