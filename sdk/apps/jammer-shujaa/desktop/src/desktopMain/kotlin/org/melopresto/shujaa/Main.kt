// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Window
import androidx.compose.ui.window.application
import androidx.compose.ui.window.rememberWindowState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.nio.file.Files
import org.melopresto.shujaa.bindings.*
import org.melopresto.shujaa.platform.*
import org.melopresto.shujaa.platform.macos.macServices

private val Ink=Color(0xFFECE7D9)
private val Ground=Color(0xFF101C21)
private val Accent=Color(0xFFB7D779)

fun main(args:Array<String>) {
    if(args.firstOrNull()=="--verify-package") {runReleaseAcceptance(args.drop(1).toTypedArray());return}
    require(args.isEmpty()) {"Unknown application arguments"}
    val services=macServices()
    val failure=runCatching {services.loadKernelBindings()}.exceptionOrNull()?.message
    application {
        Window(onCloseRequest=::exitApplication,title="Jammer Shujaa",state=rememberWindowState(width=1280.dp,height=820.dp)) {
            val display=remember {java.util.concurrent.atomic.AtomicReference(displayRoute(window))}
            LaunchedEffect(Unit){while(true){display.set(displayRoute(window));kotlinx.coroutines.delay(100)}}
            ShujaaTheme {
                Surface(Modifier.fillMaxSize()) {if(failure!=null)Column(Modifier.padding(32.dp)) {Text("Jammer Shujaa",style=MaterialTheme.typography.headlineLarge);Text(failure,Modifier.padding(top=20.dp))} else AgeGated(FileAgeGateStore(services.dataDirectory.resolve("age-gate")),{services.readAgeSignal(window)}) {ShujaaApp(services,display::get)}}
            }
        }
    }
}

private val SurfaceTeal=Color(0xFF1A2B31)
private val SurfaceTealRaised=Color(0xFF21363E)

@Composable internal fun ShujaaTheme(content:@Composable ()->Unit)=MaterialTheme(
    colorScheme=darkColorScheme(
        primary=Accent,
        onPrimary=Ground,
        primaryContainer=SurfaceTeal,
        onPrimaryContainer=Ink,
        secondary=Accent,
        onSecondary=Ground,
        background=Ground,
        onBackground=Ink,
        surface=SurfaceTeal,
        onSurface=Ink,
        surfaceVariant=SurfaceTealRaised,
        onSurfaceVariant=Ink,
        surfaceContainer=SurfaceTealRaised,
        surfaceContainerLow=SurfaceTeal,
        surfaceContainerLowest=Ground,
        surfaceContainerHigh=SurfaceTealRaised,
        surfaceContainerHighest=Color(0xFF29424B),
        outline=Color(0xFF6B858E),
        outlineVariant=Color(0xFF39535C),
    ),
    content=content,
)

@Composable private fun ShujaaApp(services:DesktopServices,display:()->String) {
    val library=remember {LocalLibrary(services.dataDirectory,::validateSong)}
    val scope=rememberCoroutineScope()
    var revision by remember {mutableIntStateOf(0)}
    var message by remember {mutableStateOf<String?>(null)}
    var busy by remember {mutableStateOf(false)}
    var page by remember {mutableStateOf("Songs")}
    var selected by remember {mutableStateOf<String?>(null)}
    var playingArrangement by remember {mutableStateOf<String?>(null)}
    var initialPracticeRequest by remember {mutableStateOf<String?>(null)}
    var resultReview by remember {mutableStateOf<Pair<String,JSONObject>?>(null)}
    var importing by remember {mutableStateOf<ImportSource?>(null)}
    var search by remember {mutableStateOf("")}
    var profileId by remember {mutableStateOf(library.profiles().firstOrNull()?.id ?: library.createProfile("Player 1").id)}
    val songs=remember(revision) {library.songs()}
    val profiles=remember(revision) {library.profiles()}
    val selectedSong=remember(selected,revision) {selected?.let {JSONObject(library.readSong(it))}}
    fun <T> work(action:()->T,done:(T)->String?) {
        busy=true
        scope.launch {try {val result=withContext(Dispatchers.IO) {action()};message=done(result);revision++}catch(error:kotlinx.coroutines.CancellationException) {throw error}catch(error:Exception) {message=error.message ?: "The operation failed"}finally {busy=false}}
    }
    LaunchedEffect(library) {
        work({StarterSongs.install(library)}) {ids->if(selected==null)selected=ids.first();null}
    }
    val playing=playingArrangement
    importing?.let {source->
        ImportScreen(source,{importing=null}) {canonical->
            val id=withContext(Dispatchers.IO){library.importReviewed(source.path,source.bytes,canonical)}
            selected=id;revision++;importing=null;message="Reviewed song imported; original preserved"
        }
        return
    }
    if(playing!=null && selected!=null) {
        val songId=selected!!;val playerId=profileId
        GameScreen(library.readSong(songId),playing,services,profiles.first{it.id==playerId},library,revision,{playingArrangement=null;revision++},{_->message="Performance saved";revision++},initialPracticeRequest,library.songFolder(songId),display)
        return
    }
    resultReview?.let {(songId,model)->NoteReviewDialog(model,{resultReview=null},{request->
        selected=songId;initialPracticeRequest=request;playingArrangement=JSONObject(request).getString("arrangement");resultReview=null
    })}
    Column(Modifier.fillMaxSize().padding(24.dp)) {
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
            Column {Text("Jammer Shujaa",style=MaterialTheme.typography.headlineLarge);Text("Read the music. Play the jammer.",color=Accent)}
            Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {listOf("Songs","Players","Results").forEach {name->if(page==name)Button(onClick={page=name}){Text(name)} else OutlinedButton(onClick={page=name}){Text(name)}}}
        }
        Spacer(Modifier.height(20.dp))
        if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        message?.let {text->Surface(color=MaterialTheme.colorScheme.surfaceVariant,modifier=Modifier.fillMaxWidth().padding(bottom=12.dp)) {Row(Modifier.padding(12.dp),horizontalArrangement=Arrangement.SpaceBetween) {Text(text,Modifier.weight(1f));TextButton(onClick={message=null}){Text("Dismiss")}}}}
        when(page) {
            "Songs" -> Row(Modifier.weight(1f),horizontalArrangement=Arrangement.spacedBy(20.dp)) {
                Column(Modifier.width(300.dp).fillMaxHeight()) {
                    Button(enabled=!busy,onClick={services.chooseSong()?.let {path->work({
                        require(Files.size(path)<=32L*1024*1024) {"Song file is too large"}
                        if(path.fileName.toString().endsWith(".melosong",ignoreCase=true)) {
                            val bytes=Files.readAllBytes(path);val document=JSONObject(bytes.toString(Charsets.UTF_8))
                            if(document.optString("format")=="JiMSchema/JSON")ImportLoad(review=ImportSource(path,bytes,JSONObject(inspectInterchange(bytes,path.fileName.toString()))))
                            else {val version=document.getInt("format_version");ImportLoad(id=when(version) {2->library.importSong(path) {importLegacySong(it,path.fileName.toString())};4->library.importSong(path);3->error("This older song lacks the spelled reference and relative key-change history. Import its original spelled source instead.");else->error("Unsupported song format")})}
                        }else{val bytes=Files.readAllBytes(path);ImportLoad(review=ImportSource(path,bytes,JSONObject(inspectInterchange(bytes,path.fileName.toString()))))}
                    }) {loaded->if(loaded.review!=null){importing=loaded.review;null}else{selected=loaded.id;"Song imported; original preserved"}}}},modifier=Modifier.fillMaxWidth()) {Text("Import song")}
                    OutlinedTextField(search,{search=it},Modifier.fillMaxWidth().padding(vertical=8.dp),label={Text("Search title or artist")},singleLine=true)
                    if(songs.isEmpty())Text("Import a MeloPresto song to begin.",Modifier.padding(vertical=24.dp))
                    LazyColumn(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(8.dp)) {items(songs.filter{it.title.contains(search,true)||it.artist.contains(search,true)},key={it.hash}) {song->Surface(color=if(selected==song.hash)MaterialTheme.colorScheme.surfaceVariant else MaterialTheme.colorScheme.surface,modifier=Modifier.fillMaxWidth().clickable {selected=song.hash}) {Column(Modifier.padding(16.dp)) {Text(song.title,style=MaterialTheme.typography.titleMedium);Text(song.artist,style=MaterialTheme.typography.bodySmall)}}}}
                }
                if(selectedSong!=null && selected!=null) SongDetails(selectedSong,library.readSong(selected!!),services,{message=it},{initialPracticeRequest=null;playingArrangement=it}) else Column(Modifier.padding(32.dp)) {Text("Your music library",style=MaterialTheme.typography.headlineMedium);Text("Songs, corrected copies, and performance records stay on this Mac.",Modifier.padding(top=12.dp))}
            }
            "Players" -> PlayerPanel(profiles,profileId,{profileId=it},{name->work({library.createProfile(name).id}) {id->profileId=id;"Player created"}},{profile->work({library.saveProfile(profile)}){"Calibration refinement saved"}})
            "Results" -> ResultPanel(library.results(profileId),profiles.firstOrNull {it.id==profileId}?.name ?: "Player",songs.associate{it.hash to it.title},busy) {result->
                val songId=result.getString("song_sha256")
                work({songId to JSONObject(practiceNoteReviewFile(library.readSong(songId),library.resultPath(result.getString("id")).toString()))}) {review->resultReview=review;null}
            }
        }
    }
}

@Composable private fun SongDetails(song:JSONObject,original:String,services:DesktopServices,notify:(String)->Unit,play:(String)->Unit) {
    var editing by remember(original) {mutableStateOf(false)}
    val arrangements=song.getJSONArray("arrangements")
    var selectedArrangement by remember(original) {mutableStateOf(arrangements.getJSONObject(0).getString("id"))}
    Column(Modifier.fillMaxSize()) {
        Text(song.getString("title"),style=MaterialTheme.typography.headlineMedium)
        Text("${song.getString("artist")} · ${song.getJSONArray("notes").length()} notes · ${song.getJSONArray("parts").length()} parts",Modifier.padding(top=8.dp))
        Text(song.getString("license"),style=MaterialTheme.typography.bodySmall,modifier=Modifier.padding(top=4.dp))
        Row(Modifier.padding(vertical=16.dp),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            for(i in 0 until arrangements.length()) {
                val arrangement=arrangements.getJSONObject(i)
                if(arrangement.getString("level")!="expert")FilterChip(selected=selectedArrangement==arrangement.getString("id"),onClick={selectedArrangement=arrangement.getString("id")},label={Text(arrangement.getString("name"))})
            }
            Spacer(Modifier.weight(1f))
            OutlinedButton(onClick={editing=!editing}){Text(if(editing)"Close corrections" else "Correct song")}
        }
        if(editing) CorrectionPanel(original,services,notify)
        else Button(onClick={play(selectedArrangement)}){Text("Play this arrangement")}
    }
}

@Composable private fun PlayerPanel(profiles:List<LocalLibrary.Profile>,selected:String,onSelect:(String)->Unit,onCreate:(String)->Unit,onUpdate:(LocalLibrary.Profile)->Unit) {
    var name by remember {mutableStateOf("")}
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Text("Players on this Mac",style=MaterialTheme.typography.headlineMedium)
        profiles.forEach {profile->Row {RadioButton(selected==profile.id,{onSelect(profile.id)});TextButton(onClick={onSelect(profile.id)}){Text(profile.name)}}}
        Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {OutlinedTextField(name,{name=it},label={Text("New player name")},singleLine=true);Button(enabled=name.isNotBlank(),onClick={onCreate(name);name=""}){Text("Add player")}}
        profiles.firstOrNull{it.id==selected}?.let{CalibrationRefinement(it,onUpdate)}
    }
}

@Composable private fun ResultPanel(results:List<JSONObject>,player:String,titles:Map<String,String>,busy:Boolean,review:(JSONObject)->Unit) {
    Column {Text("$player’s performances",style=MaterialTheme.typography.headlineMedium)
        if(results.isEmpty())Text("Completed performances and practice sessions appear here.",Modifier.padding(top=24.dp))
        LazyColumn(Modifier.fillMaxWidth().padding(top=16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {items(results) {result->val view=result.getJSONObject("view");Surface {Column(Modifier.fillMaxWidth().padding(16.dp)) {Text(titles[result.getString("song_sha256")] ?: "Song unavailable",style=MaterialTheme.typography.titleMedium);Text("${if(result.getBoolean("practice"))"Practice" else "Performance"} · ${result.getString("arrangement")}");Text("${view.optLong("score_milli")/1000} points · ${view.optInt("stars")} stars · best streak ${view.optInt("best_streak")}");Text(result.getString("created"),style=MaterialTheme.typography.bodySmall);TextButton(enabled=!busy,onClick={review(result)}){Text("Review notes")}}}}}
    }
}

@Composable private fun CorrectionPanel(original:String,services:DesktopServices,notify:(String)->Unit) {
    val history=remember(original) {SongEdits(original,::validateSong)}
    var revision by remember(original) {mutableIntStateOf(0)}
    val song=remember(revision) {JSONObject(history.document)}
    val notes=song.getJSONArray("notes")
    val parts=song.getJSONArray("parts")
    val classes=remember {org.json.JSONArray(correctionNoteClasses()).let{a->(0 until a.length()).map{a.getJSONArray(it).getInt(0).toString() to a.getJSONArray(it).getString(1)}}}
    var melodyPart by remember(original) {mutableStateOf((0 until parts.length()).map{parts.getJSONObject(it)}.firstOrNull{it.getString("role")=="melody"}?.getString("id") ?: parts.getJSONObject(0).getString("id"))}
    var sectionEditing by remember {mutableStateOf(false)}
    Column(Modifier.fillMaxSize()) {
        Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick={if(history.undo())revision++}){Text("Undo")}
            OutlinedButton(onClick={if(history.redo())revision++}){Text("Redo")}
            FilterChip(selected=!sectionEditing,onClick={sectionEditing=false},label={Text("Notes")})
            FilterChip(selected=sectionEditing,onClick={sectionEditing=true},label={Text("Sections")})
            Button(onClick={runCatching {services.exportSong("${song.getString("title")}-corrected.melosong",history.document)}.onSuccess {if(it!=null)notify("Corrected copy exported")}.onFailure {notify(it.message ?: "Export failed")}}){Text("Export corrected copy")}
        }
        ImportPicker("Melody analysis part",melodyPart,(0 until parts.length()).map{parts.getJSONObject(it).let{p->p.getString("id") to p.getString("name")}},true){melodyPart=it}
        if(sectionEditing) {
            val sections=song.getJSONArray("sections")
            LazyColumn(Modifier.weight(1f).padding(top=12.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {items(sections.length()) {index->key(revision,index){
                val section=sections.getJSONObject(index)
                var name by remember {mutableStateOf(section.getString("name"))}
                var end by remember {mutableStateOf((section.getLong("end_us")/1000.0).toString())}
                var split by remember {mutableStateOf(((section.getLong("start_us")+section.getLong("end_us"))/2000.0).toString())}
                Column {
                    Text("From ${section.getLong("start_us")/1000.0} ms")
                    Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(name,{name=it},Modifier.width(180.dp),label={Text("Section name")},singleLine=true)
                        OutlinedTextField(end,{end=it},Modifier.width(150.dp),label={Text("End (ms)")},singleLine=true,enabled=index<sections.length()-1)
                        TextButton(onClick={runCatching{history.edit {doc->val a=doc.getJSONArray("sections");a.getJSONObject(index).put("name",name);if(index<a.length()-1){val value=editMicros(end);a.getJSONObject(index).put("end_us",value);a.getJSONObject(index+1).put("start_us",value)}};revision++}.onFailure{notify(it.message ?: "Invalid section")}}){Text("Apply")}
                        OutlinedTextField(split,{split=it},Modifier.width(150.dp),label={Text("Split at (ms)")},singleLine=true)
                        TextButton(onClick={runCatching{history.edit {doc->val a=doc.getJSONArray("sections");val current=a.getJSONObject(index);val at=editMicros(split);require(at>current.getLong("start_us") && at<current.getLong("end_us")){"Split must be inside this section"};val next=JSONObject(current.toString()).put("id",java.util.UUID.randomUUID().toString()).put("name","${current.getString("name")} — continuation").put("start_us",at);current.put("end_us",at);val updated=org.json.JSONArray();for(i in 0 until a.length()){updated.put(a.getJSONObject(i));if(i==index)updated.put(next)};doc.put("sections",updated)};revision++}.onFailure{notify(it.message ?: "Invalid split")}}){Text("Split section")}
                    }
                }
            }}}
            return@Column
        }
        LazyColumn(Modifier.weight(1f).padding(top=12.dp),verticalArrangement=Arrangement.spacedBy(8.dp)) {items(notes.length()) {index->
            val note=notes.getJSONObject(index)
            key(revision,index) {
                var onset by remember {mutableStateOf((note.getLong("onset_us")/1000.0).toString())}
                var duration by remember {mutableStateOf((note.getLong("duration_us")/1000.0).toString())}
                val originalPoint=note.getJSONObject("note")
                var noteClass by remember {mutableStateOf(originalPoint.getInt("n_gen").toString())}
                var octave by remember {mutableStateOf(correctionOctave(originalPoint.getInt("n_per"),originalPoint.getInt("n_gen")).toString())}
                Row(horizontalArrangement=Arrangement.spacedBy(8.dp)) {
                    val point=note.getJSONObject("note")
                    val label=remember(point.toString()) {noteLabel(point.getInt("n_per"),point.getInt("n_gen"))}
                    Text(label,Modifier.width(90.dp).padding(top=18.dp))
                    ImportPicker("Note",noteClass,classes,true){noteClass=it}
                    OutlinedTextField(octave,{octave=it},Modifier.width(90.dp),label={Text("Octave")},singleLine=true)
                    OutlinedTextField(onset,{onset=it},Modifier.width(150.dp),label={Text("Start (ms)")},singleLine=true)
                    OutlinedTextField(duration,{duration=it},Modifier.width(150.dp),label={Text("Duration (ms)")},singleLine=true)
                    TextButton(onClick={runCatching {val start=editMicros(onset);val length=editMicros(duration);val replacement=JSONObject(correctionNote(noteClass.toInt(),octave.toInt()));history.transform {source->val edited=JSONObject(source);val events=edited.getJSONArray("notes");events.getJSONObject(index).put("onset_us",start).put("duration_us",length).put("note",JSONObject().put("n_per",replacement.getInt("nPer")).put("n_gen",replacement.getInt("nGen")));edited.put("notes",org.json.JSONArray((0 until events.length()).map{events.getJSONObject(it)}.sortedBy{it.getLong("onset_us")}));reanalyzeSong(edited.toString(),melodyPart)};revision++}.onFailure {notify(it.message ?: "Invalid note edit")}}){Text("Apply")}
                }
            }
        }}
    }
}

private fun editMicros(text:String):Long {
    val value=text.toBigDecimal().multiply(java.math.BigDecimal(1000))
    return value.longValueExact()
}
