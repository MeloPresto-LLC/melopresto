// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import org.json.JSONObject
import org.melopresto.connection.PerformanceSession
import org.melopresto.shujaa.audio.*
import org.melopresto.shujaa.bindings.*
import org.melopresto.shujaa.platform.*
import org.melopresto.shujaa.session.GameRun
import org.melopresto.shujaa.session.DesktopConnection
import java.nio.file.Files
import javax.swing.SwingUtilities

@Composable fun GameScreen(songJson:String,arrangement:String,services:DesktopServices,profile:LocalLibrary.Profile,library:LocalLibrary,historyRevision:Int,onExit:()->Unit,onComplete:(String)->Unit,initialPracticeRequest:String?=null,songFolder:java.nio.file.Path,display:()->String) {
    val song=remember(songJson){JSONObject(songJson)}
    val scope=rememberCoroutineScope()
    val plugins=remember {services.instrumentPlugins()}
    val loadedSound=remember {runCatching{library.selectedSound()}}
    var sound by remember {mutableStateOf(loadedSound.getOrNull() ?: (plugins.firstOrNull{it.fileName.toString().contains("MeloPresto Synth")} ?: plugins.firstOrNull())?.let(Vst3Renderer::defaultSound))}
    val plugin=remember(sound){sound?.let{java.nio.file.Path.of(JSONObject(it).getJSONObject("instrument").getString("path"))}}
    var editingSound by remember{mutableStateOf(false)}
    if(editingSound){SoundScreen(sound ?: Vst3Renderer.defaultSound(java.nio.file.Path.of("")),services,library,{editingSound=false}){sound=it;editingSound=false};return}
    var calibrating by remember {mutableStateOf(false)}
    var savedCalibrations by remember(profile) {mutableStateOf(profile.calibrations)}
    var calibrationMessage by remember {mutableStateOf("")}
    if(calibrating) {
        CalibrationScreen(services,checkNotNull(plugin),display,{calibrating=false},sound=sound) {record->
            val route=JSONObject(record).getJSONObject("route")
            val records=(savedCalibrations.filterNot{JSONObject(it).getJSONObject("route").similar(route)}+record).takeLast(32)
            library.saveProfile(profile.copy(calibrations=records));savedCalibrations=records;calibrating=false
        }
        return
    }
    var speed by remember {mutableFloatStateOf(1f)}
    var practice by remember {mutableStateOf(initialPracticeRequest!=null)}
    var practiceRequest by remember(songJson,arrangement) {mutableStateOf(initialPracticeRequest ?: JSONObject().put("version",1).put("arrangement",arrangement).put("start_us",0).put("end_us",song.getLong("duration_us")).put("part_id",JSONObject.NULL).toString())}
    var seekContext by remember{mutableStateOf<String?>(null)}
    var seekOriginForRun by remember{mutableStateOf<String?>(null)}
    var uiGeneration by remember{mutableStateOf<Any?>(null)}
    var preparedSongJson by remember(songJson) {mutableStateOf(songJson)}
    val displaySong=remember(preparedSongJson){JSONObject(preparedSongJson)}
    var feedback by remember {mutableStateOf<JSONObject?>(null)}
    var activeArrangement by remember {mutableStateOf(arrangement)}
    var repeatInterval by remember {mutableStateOf(false)}
    var adaptive by remember {mutableStateOf(false)}
    var waitForNote by remember {mutableStateOf(false)}
    var adaptiveProgress by remember {mutableStateOf<String?>(null)}
    var adaptiveDecision by remember {mutableStateOf<JSONObject?>(null)}
    var autoStartWhenReady by remember {mutableStateOf(false)}
    var journal by remember {mutableStateOf<JSONObject?>(null)}
    var journalBusy by remember {mutableStateOf(true)}
    var journalIssues by remember {mutableStateOf(emptyList<String>())}
    var showHistory by remember {mutableStateOf(false)}
    var reviewModel by remember {mutableStateOf<JSONObject?>(null)}
    var lastRecordingId by remember {mutableStateOf<String?>(null)}
    var reuseSavedProgress by remember {mutableStateOf(true)}
    val adaptivePlan=remember(songJson,practiceRequest) {
        val selection=JSONObject(practiceRequest)
        val part=selection.optString("part_id").takeUnless{it.isEmpty() || it=="null"}
        val catalog=JSONObject(practiceCatalog(songJson,part))
        val sections=catalog.getJSONArray("sections")
        val section=(0 until sections.length()).map{sections.getJSONObject(it)}.firstOrNull{it.getLong("start_us")==selection.getLong("start_us") && it.getLong("end_us")==selection.getLong("end_us")}
        val issue=if(section==null)"Choose one complete authored section for adaptive Practice." else section.optString("issue").takeUnless{it.isEmpty() || it=="null"}
        issue to catalog.getJSONObject("policy")
    }
    val adaptiveIssue=adaptivePlan.first
    val adaptivePolicy=adaptivePlan.second
    LaunchedEffect(adaptiveIssue) {if(adaptiveIssue!=null)adaptive=false}
    var guide by remember {mutableStateOf(false)}
    var state by remember {mutableStateOf(PerformanceSession.State.CONNECTING)}
    var message by remember {mutableStateOf(loadedSound.exceptionOrNull()?.let{"Saved sound could not be loaded: ${it.message}"} ?: "Choose a sound, then prepare your phone.")}
    var busy by remember {mutableStateOf(false)}
    var run by remember {mutableStateOf<GameRun?>(null)}
    var addresses by remember {mutableStateOf(emptyList<String>())}
    var time by remember {mutableLongStateOf(0)}
    var view by remember {mutableStateOf<JSONObject?>(null)}
    var complete by remember {mutableStateOf(false)}
    val frameTrace=remember(run){if(run==null)null else ReleaseFrameTrace.create(song.getString("title"),activeArrangement)}
    DisposableEffect(frameTrace){onDispose{frameTrace?.close()}}
    LaunchedEffect(complete){if(complete)frameTrace?.close()}
    LaunchedEffect(songJson,profile.id,historyRevision) {
        journalBusy=true
        try {
            val loaded=withContext(Dispatchers.IO) {
                val native=PracticeJournal(songJson,profile.id);val issues=mutableListOf<String>()
                try {
                    val hash=JSONObject(native.viewJson()).getString("source_sha256")
                    library.visitPracticeResults(profile.id,hash,{result->
                        ensureActive()
                        native.addFile(result.getString("id"),result.getString("profile_id"),java.time.Instant.parse(result.getString("created")).toEpochMilli(),library.resultPath(result.getString("id")).toString())
                    },{_,reason->issues+=reason})
                    JSONObject(native.viewJson()) to issues.toList()
                }finally{native.close()}
            }
            journal=loaded.first;journalIssues=loaded.second
        }catch(error:CancellationException){throw error}catch(error:Exception){journalIssues=listOf(error.message ?: "Practice history could not be verified")}
        finally{journalBusy=false}
    }
    LaunchedEffect(adaptive,practiceRequest,journal,reuseSavedProgress,run,busy) {
        if(adaptive && run==null && !busy && adaptiveProgress==null && reuseSavedProgress) {
            savedPracticeResume(journal,practiceRequest)?.let {saved->
                practiceRequest=saved.getJSONObject("request").toString();adaptiveProgress=saved.getJSONObject("progress").toString()
                message="Resuming verified Practice progress from your previous session."
            }
        }
    }
    fun openReview(id:String) {
        scope.launch {
            try {reviewModel=withContext(Dispatchers.IO){JSONObject(practiceNoteReviewFile(songJson,library.resultPath(id).toString()))}}
            catch(error:CancellationException){throw error}catch(error:Exception){message="This recording could not be verified for review: ${error.message}"}
        }
    }
    fun retrySection(request:String) {
        seekOriginForRun=null;uiGeneration=null
        autoStartWhenReady=false;repeatInterval=false;run=null;complete=false;time=0;view=null
        practice=true;practiceRequest=request;adaptive=false;adaptiveProgress=null;lastRecordingId=null;feedback=null;adaptiveDecision=null
        reviewModel=null;showHistory=false;message="Section selected for Practice."
    }
    val timelineResult=remember(preparedSongJson){runCatching {StateTimeline(songStateTimeline(preparedSongJson))}}
    val timeline=timelineResult.getOrElse {StaffUnavailable(it.message ?: "The musical state cannot be displayed",onExit);return}
    val currentCue=timeline.current(time)
    val upcomingCue=timeline.next(currentCue)
    val rendererResult=remember(preparedSongJson,activeArrangement,currentCue.index){runCatching {StaffRenderer(songScene(preparedSongJson,activeArrangement,currentCue.index))}}
    val renderer=rendererResult.getOrElse {StaffUnavailable(it.message ?: "The staff geometry is unavailable",onExit);return}
    fun onUi(action:()->Unit){SwingUtilities.invokeLater(action)}
    val link=remember {DesktopConnection{found->onUi{addresses=found}}}
    DisposableEffect(link) {onDispose {Thread({link.close()},"Shujaa connection cleanup").apply{isDaemon=true;start()}}}
    DisposableEffect(renderer) {onDispose{renderer.close()}}
    DisposableEffect(run) {val current=run;onDispose {current?.let{Thread({it.close()},"Shujaa session cleanup").apply{isDaemon=true;start()}}}}
    fun prepareAttempt(automatic:Boolean=false) {
                    if(busy || journalBusy)return
                    val callbackToken=Any();uiGeneration=callbackToken
                    autoStartWhenReady=automatic
                    busy=true;state=PerformanceSession.State.CONNECTING;message="Preparing count-in and accompaniment…"
                    scope.launch {
                        var preparedPath:java.nio.file.Path?=null
                        var preparedRun:GameRun?=null
                        try {
                            val selected=checkNotNull(plugin)
                            val practiceForRun=practice
                            val adaptiveForRun=practice && adaptive && !waitForNote
                            val waitForRun=practice && waitForNote
                            val progressForRun=adaptiveProgress
                            val requestForRun=practiceRequest
                            val seekForRun=seekOriginForRun
                            val runArrangement=if(practice)JSONObject(requestForRun).getString("arrangement") else arrangement
                            val speedMilli=if(practice)seekForRun?.let{JSONObject(it).getJSONObject("context").getJSONObject("from_manifest").getJSONObject("settings").getInt("speed_milli")} ?: (speed*1000).toInt() else 1000
                            val prepared=withContext(Dispatchers.IO){if(practice)JSONObject(preparePractice(songJson,requestForRun)) else null}
                            val runSong=prepared?.getString("song_json") ?: songJson
                            val rendered=withContext(Dispatchers.IO){
                                validateGameLevel(runSong,runArrangement)
                                val cache=services.dataDirectory.resolve("audio");Files.createDirectories(cache)
                                val destination=Files.createTempFile(cache,"prepared-",".f32").also{preparedPath=it}
                                Vst3Renderer(services.audioHostLibrary()).render(selected,songAudioPlan(runSong,runArrangement,speedMilli.toUShort(),guide,48000),destination,songFolder,sound){!isActive}
                            }
                            check(rendered.peak>0.000001f){"The instrument produced silence. Select a playable plug-in or configure its sound before starting."}
                            complete=false;feedback=null;adaptiveDecision=null;lastRecordingId=null;preparedSongJson=runSong;activeArrangement=runArrangement
                            withContext(Dispatchers.IO){preparedRun=GameRun(runSong,runArrangement,speedMilli,practiceForRun,rendered,link,{next,text->onUi{if(uiGeneration===callbackToken){state=next;message=text}}},{at,json->onUi{if(uiGeneration===callbackToken){time=at;view=JSONObject(json)}}},{json,replay->
                                val saved=replay.replay
                                val decision=runCatching {if(adaptiveForRun)JSONObject(adaptivePracticeNext(songJson,requestForRun,saved.getJSONObject("game").toString(),progressForRun)) else null}
                                decision.getOrNull()?.let{saved.put("practice_adaptation",it)}
                                val savedId=library.saveRecording(profile.id,songFolder.fileName.toString(),runArrangement,practiceForRun,json,replay)
                                onUi {
                                    if(uiGeneration!==callbackToken)return@onUi
                                    view=JSONObject(json);complete=true;feedback=saved.optJSONObject("practice_feedback");adaptiveDecision=decision.getOrNull();lastRecordingId=savedId
                                    message=(if(practiceForRun)"Practice attempt complete" else "Performance complete")+if((saved.getJSONObject("capture_metadata").optJSONArray("interruptions")?.length() ?: 0)>0)" · interrupted timing; excluded from timing records" else ""
                                    decision.exceptionOrNull()?.let{repeatInterval=false;message="Practice complete; adaptation stopped: ${it.message}"}
                                    onComplete(savedId)
                                }
                            },prepared?.getJSONObject("receipt")?.toString(),waitForRun,seekForRun,songJson,display,savedCalibrations,{_,text->onUi{if(uiGeneration===callbackToken)calibrationMessage=text}})}
                            ensureActive();run=preparedRun;preparedRun=null;preparedPath=null
                            message="Open Jammer Shujaa on your phone and choose this Mac."
                        }catch(error:CancellationException){throw error}catch(error:Exception){message=error.message ?: "Preparation failed"}finally{
                            withContext(NonCancellable+Dispatchers.IO){try{preparedRun?.close()}finally{preparedPath?.let(Files::deleteIfExists)}}
                            busy=false
                        }
                    }
    }
    LaunchedEffect(state,run,autoStartWhenReady,repeatInterval) {
        if(state==PerformanceSession.State.READY && run!=null && autoStartWhenReady) {
            autoStartWhenReady=false
            run?.start()
        }
    }
    LaunchedEffect(complete,repeatInterval,journalBusy) {
        if(complete && repeatInterval && practice && !journalBusy) {
            delay(1500)
            if(adaptive) {
                val decision=adaptiveDecision
                if(decision==null) {repeatInterval=false;message="Review the section levels before continuing adaptive Practice.";return@LaunchedEffect}
                practiceRequest=decision.getJSONObject("next_request").toString()
                adaptiveProgress=decision.getJSONObject("after").toString()
            }
            run=null;complete=false;time=0;view=null
            prepareAttempt(true)
        }
    }
    if(seekContext==null)Column(Modifier.fillMaxSize().padding(24.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
            Column {Text(song.getString("title"),style=MaterialTheme.typography.headlineMedium);Text("${profile.name} · $activeArrangement")}
            OutlinedButton(onClick=onExit){Text("Song library")}
        }
        if(run==null) {
            Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                OutlinedButton(onClick={editingSound=true},enabled=!busy){Text("Sound and effects")}
                FilterChip(practice,{practice=!practice;seekOriginForRun=null},label={Text("Practice")},enabled=!busy)
                FilterChip(guide,{guide=!guide},label={Text("Hear target notes")},enabled=!busy)
                OutlinedButton(enabled=plugin!=null && !busy,onClick={calibrating=true}){Text("Calibrate timing")}
                Button(enabled=plugin!=null && !busy && !journalBusy,onClick={
                    prepareAttempt()
                }){Text("Prepare phone")}
            }
            if(practice)Row {Text("Speed ${(speed*100).toInt()}%",Modifier.width(110.dp));Slider(speed,{speed=it;seekOriginForRun=null},valueRange=0.5f..1f,steps=9,enabled=!busy,modifier=Modifier.width(300.dp))}
            if(song.optJSONArray("backing")?.length()?.let{it>0}==true)Text("Hear target notes controls separate target stems. Mixed recordings keep their recorded parts.",style=MaterialTheme.typography.bodySmall)
            if(practice) {
                OutlinedButton(enabled=!busy,onClick={scope.launch{try{withContext(Dispatchers.IO){services.openGestureTutorial()}}catch(e:CancellationException){throw e}catch(e:Exception){message=e.message ?: "The gesture video could not be opened"}}}){Text("Watch key-change gesture")}
                Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                    FilterChip(repeatInterval,{repeatInterval=!repeatInterval},label={Text("Repeat interval")},enabled=!busy)
                    FilterChip(adaptive,{adaptive=!adaptive;adaptiveProgress=null},label={Text("Adaptive level")},enabled=!busy && adaptiveIssue==null && !waitForNote)
                    FilterChip(waitForNote,{waitForNote=!waitForNote;if(waitForNote){adaptive=false;adaptiveProgress=null}},label={Text("Wait for notes")},enabled=!busy)
                    OutlinedButton(onClick={showHistory=true},enabled=!journalBusy && !busy){Text("Practice history")}
                    if(adaptive)Text("Advance after ${adaptivePolicy.getInt("consecutive_attempts")} attempts at ${adaptivePolicy.getInt("promote_permille")/10}%; step down below ${adaptivePolicy.getInt("demote_permille")/10}%.")
                }
                adaptiveIssue?.let {Text(it,style=MaterialTheme.typography.bodySmall)}
                if(waitForNote)Text("Playback waits until every required note has been hit. Timing is assisted; adaptive timing mastery is unavailable.",style=MaterialTheme.typography.bodySmall)
                if(adaptive && adaptiveProgress!=null)TextButton(enabled=!busy,onClick={reuseSavedProgress=false;adaptiveProgress=null;message="The selected level will begin a fresh series; your history is preserved."}){Text("Start selected level fresh")}
                PracticeControls(songJson,practiceRequest,!busy,{practiceRequest=it;adaptiveProgress=null;seekOriginForRun=null},{message=it})
            }
        } else Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            Button(enabled=state==PerformanceSession.State.READY && !complete,onClick={run?.start()}){Text("Start count-in")}
            OutlinedButton(enabled=state==PerformanceSession.State.PLAYING && !complete && (view?.optLong("resume_countdown_us") ?: 0L)==0L,onClick={run?.pause()}){Text("Pause")}
            OutlinedButton(enabled=state==PerformanceSession.State.PAUSED && !complete,onClick={run?.resume()}){Text("Resume")}
            OutlinedButton(enabled=state==PerformanceSession.State.PAUSED && !complete,onClick={run?.navigationContext{context->onUi{seekContext=context}}}){Text("Seek")}
            OutlinedButton(onClick={uiGeneration=null;if(complete && adaptive)adaptiveDecision?.let{practiceRequest=it.getJSONObject("next_request").toString();adaptiveProgress=it.getJSONObject("after").toString()};autoStartWhenReady=false;run=null;complete=false;time=0;view=null;message="Prepare a fresh count-in to retry on the paired phone."}){Text("Retry / reconnect")}
            if(repeatInterval)OutlinedButton(onClick={repeatInterval=false;autoStartWhenReady=false}){Text("Stop repeating")}
            Column {Text("Phone connection");Text(addresses.joinToString("  ").ifEmpty{"Port ${run?.port}"},style=MaterialTheme.typography.bodySmall)}
            Spacer(Modifier.weight(1f))
            view?.let {Text(if(practice)"Practice · ${it.optInt("streak")} streak" else "${it.optLong("score_milli")/1000} points · ${it.optInt("streak")} streak · ${it.optInt("stars")} stars")}
        }
        if(calibrationMessage.isNotBlank())Text(calibrationMessage,style=MaterialTheme.typography.bodySmall)
        Text(if(waitForNote && state==PerformanceSession.State.PLAYING && view?.optBoolean("waiting_for_note")==true && !complete && (view?.optLong("resume_countdown_us") ?: 0L)==0L)"Waiting for the required notes…" else message)
        if(view?.has("performed_state_matches")==true && view?.optBoolean("performed_state_matches")==false)Text("Instrument state differs from the score. Restore the required key and tuning before the next notes.",color=MaterialTheme.colorScheme.error)
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(24.dp)) {
            Column(Modifier.weight(1f)) {Text("Now · ${currentCue.description}",style=MaterialTheme.typography.bodySmall);Text(currentCue.tuningDescription,style=MaterialTheme.typography.labelSmall)}
            upcomingCue?.let {cue->Column(Modifier.weight(1f)) {Text("In ${"%.1f".format(java.util.Locale.ROOT,(cue.atUs-time).coerceAtLeast(0)/1_000_000.0)} s · ${cue.description}",style=MaterialTheme.typography.bodySmall);Text("${if(cue.requireGesture)"Shift required · " else "Automatic · "}${cue.tuningDescription}",style=MaterialTheme.typography.labelSmall)}}
        }
        feedback?.let {report->
            Text("${if(report.optBoolean("timing_assisted"))"Assisted timing" else "Timing"} ${report.getInt("timing_permille")/10.0}% · Hold duration ${report.getInt("hold_permille")/10.0}% · ${report.getInt("wrong_notes")} extra notes")
            val review=report.getJSONArray("review_event_ids")
            if(review.length()>0)Text("${review.length()} notes need review for timing or hold duration.")
        }
        if(complete && lastRecordingId!=null)TextButton(onClick={openReview(checkNotNull(lastRecordingId))}){Text("Review missed notes and early releases")}
        if(journalBusy && run==null)Text("Loading verified Practice history…",style=MaterialTheme.typography.bodySmall)
        if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        val targetIds=remember(displaySong,activeArrangement) {
            val ids=displaySong.getJSONArray("arrangements").let{list->(0 until list.length()).map{list.getJSONObject(it)}.first{it.getString("id")==activeArrangement}.getJSONArray("event_ids")}
            val selected=(0 until ids.length()).map{ids.getString(it)}.toSet()
            displaySong.getJSONArray("notes").let{notes->(0 until notes.length()).map{notes.getJSONObject(it).getString("id")}.filter{it in selected}}
        }
        val grades=remember(view,targetIds) {
            val visible=view?.optJSONObject("target_grades")
            if(visible!=null)visible.keys().asSequence().associateWith{visible.getString(it)}
            else view?.optJSONArray("target_states")?.let{states->targetIds.mapIndexed{index,id->id to states.getString(index)}.toMap()} ?: emptyMap()
        }
        Canvas(Modifier.fillMaxWidth().weight(1f)) {if(size.width/density>=320 && size.height/density>=160)drawIntoCanvas{canvas->frameTrace?.frame(state==PerformanceSession.State.PLAYING && !complete && time>=0,size.width/density,size.height/density,density);val native=canvas.nativeCanvas;native.save();native.scale(density,density);try{renderer.render(native,size.width/density,size.height/density,time,grades)}finally{native.restore()}}}
        if((view?.optLong("resume_countdown_us") ?: 0)>0)Text("Resume count-in · ${kotlin.math.ceil(view!!.getLong("resume_countdown_us")/1_000_000.0).toInt()} seconds",style=MaterialTheme.typography.titleLarge)
        if(time<0)Text("Count-in · ${kotlin.math.ceil(-time/1_000_000.0).toInt()} seconds",style=MaterialTheme.typography.titleLarge)
    }
    seekContext?.let{context->SeekScreen(songJson,context,{seekContext=null},{prepared->
        val origin=prepared.getJSONObject("origin")
        seekContext=null;uiGeneration=null;run=null;complete=false;time=0;view=null;feedback=null;lastRecordingId=null
        practice=true;practiceRequest=origin.getJSONObject("request").toString();seekOriginForRun=origin.toString()
        speed=origin.getJSONObject("context").getJSONObject("from_manifest").getJSONObject("settings").getInt("speed_milli")/1000f
        repeatInterval=false;adaptive=false;adaptiveProgress=null;adaptiveDecision=null
        prepareAttempt(true)
    })}
    if(showHistory)PracticeHistoryDialog(journal,journalIssues,{showHistory=false},{id->
        showHistory=false;openReview(id)
    },{request->retrySection(request)})
    reviewModel?.let {model->NoteReviewDialog(model,{reviewModel=null},::retrySection)}
}

@Composable private fun StaffUnavailable(reason:String,onExit:()->Unit) {
    Column(Modifier.fillMaxSize().padding(24.dp),verticalArrangement=Arrangement.spacedBy(16.dp)) {
        Text("This song's staff state is unsupported",style=MaterialTheme.typography.titleLarge)
        Text(reason)
        Button(onClick=onExit){Text("Song library")}
    }
}
