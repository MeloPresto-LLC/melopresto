// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import org.json.JSONObject
import org.melopresto.connection.PerformanceSession
import org.melopresto.shujaa.audio.*
import org.melopresto.shujaa.bindings.*
import org.melopresto.shujaa.platform.DesktopServices
import org.melopresto.shujaa.session.*
import java.nio.file.Files
import java.nio.file.Path
import java.util.UUID
import javax.swing.SwingUtilities

@Composable fun CalibrationScreen(services:DesktopServices,plugin:Path,display:()->String,onExit:()->Unit,sound:String?=null,onSave:(String)->Unit) {
    val source=remember {calibrationExercise()}
    val scope=rememberCoroutineScope()
    var phase by remember {mutableIntStateOf(0)}
    var busy by remember {mutableStateOf(false)}
    var run by remember {mutableStateOf<GameRun?>(null)}
    var state by remember {mutableStateOf(PerformanceSession.State.CONNECTING)}
    var message by remember {mutableStateOf("Prepare the phone, then start the four-beat count-in.")}
    var addresses by remember {mutableStateOf(emptyList<String>())}
    var time by remember {mutableLongStateOf(-4_000_000)}
    var finished by remember {mutableStateOf(false)}
    var audioReport by remember {mutableStateOf<String?>(null)}
    var visualReport by remember {mutableStateOf<String?>(null)}
    var route by remember {mutableStateOf<String?>(null)}
    var inputRefinement by remember {mutableStateOf("0")}
    var displayRefinement by remember {mutableStateOf("0")}
    var token by remember {mutableStateOf<Any?>(null)}
    val evidence=remember {services.dataDirectory.resolve("calibration").resolve(UUID.randomUUID().toString())}
    fun ui(action:()->Unit){SwingUtilities.invokeLater(action)}
    val link=remember {DesktopConnection{found->ui{addresses=found}}}
    DisposableEffect(link) {onDispose{token=null;Thread({link.close()},"Calibration connection cleanup").apply{isDaemon=true;start()}}}
    DisposableEffect(run) {val current=run;onDispose{current?.let{Thread({it.close()},"Calibration audio cleanup").apply{isDaemon=true;start()}}}}
    fun prepare() {
        if(busy)return
        val attempt=Any();token=attempt
        val trial=phase;busy=true;finished=false;time=-4_000_000;state=PerformanceSession.State.CONNECTING
        message="Preparing ${if(trial==0)"audible beats" else "visual flashes"}…"
        scope.launch {
            var pending:GameRun?=null;var path:Path?=null
            try {
                withContext(Dispatchers.IO) {
                    Files.createDirectories(evidence);Files.writeString(evidence.resolve("song.melosong"),source)
                    val destination=Files.createTempFile(evidence,"trial-",".f32");path=destination
                    val rendered=Vst3Renderer(services.audioHostLibrary()).render(plugin,songAudioPlan(source,"easy",1000u,trial==0,48000),destination,sound=sound){!isActive}
                    check(rendered.peak>0.000001f){"The selected sound produced no audible count-in"}
                    check(rendered.pluginState!=null){"This plug-in cannot identify its saved sound settings; select a sound with state readback for calibration"}
                    pending=GameRun(source,"easy",1000,true,rendered,link,{next,text->ui{if(token===attempt){state=next;message=text}}},{at,_->ui{if(token===attempt)time=at}},{_,replay->
                        val report=runCatching{
                            val inline=replay.calibrationJson()
                            Files.writeString(evidence.resolve("${if(trial==0)"audio" else "visual"}-${UUID.randomUUID()}.json"),inline)
                            calibrationAnalyze(source,inline)
                        }
                        ui {
                            if(token===attempt) {
                                finished=true
                                report.onSuccess{if(trial==0)audioReport=it else visualReport=it;message="Twelve-beat trial complete. Review the residual error below."}.onFailure{message=it.message ?: "Repeat the trial"}
                            }
                        }
                    },display=display,onCalibration={actual,_->
                        check(JSONObject(actual).getJSONObject("phone_audio").optInt("device_id",0)>0){"This phone's audio fallback cannot identify its active output. You can still play with zero offsets; calibration needs an identifiable audio route."}
                        val previous=route
                        if(previous!=null)check(JSONObject(previous).similar(JSONObject(actual))){"The setup changed between trials. Leave calibration and start again."}
                        ui{if(token===attempt)route=actual}
                    })
                }
                ensureActive();run=pending;pending=null;path=null
                message="On MeloPresto Jammer, choose this Mac. Tap Re₀ once per beat."
            }catch(error:CancellationException){throw error}catch(error:Exception){message=error.message ?: "Calibration preparation failed"}
            finally{withContext(NonCancellable+Dispatchers.IO){try{pending?.close()}finally{path?.let(Files::deleteIfExists)}};busy=false}
        }
    }
    val report=if(phase==0)audioReport else visualReport
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(28.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
            Text("Timing calibration",style=MaterialTheme.typography.headlineLarge)
            OutlinedButton(onClick=onExit){Text("Back to song")}
        }
        Text(if(phase==0)"1 · Tap to sound" else "2 · Tap to flashes",style=MaterialTheme.typography.headlineMedium)
        Text(if(phase==0)"Listen to the Mac. After the four-beat count-in, tap and release Re₀ on the phone once for each of twelve beats. Keep your eyes on the phone." else "Watch the circle. After the four-beat count-in, tap and release Re0 once when it flashes, for twelve flashes. The Mac is silent during this trial.")
        Text("Use the same phone, headphones or speakers, sound, and display you will play with. Tap timing includes your own timing bias; this is not an automatic measurement of physical latency.",style=MaterialTheme.typography.bodyMedium)
        if(busy)LinearProgressIndicator(Modifier.fillMaxWidth())
        Text(message)
        addresses.forEach {Text(it,style=MaterialTheme.typography.bodySmall)}
        Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            Button(enabled=!busy && (run==null || finished || state==PerformanceSession.State.FAILED),onClick={
                token=null;run=null
                if(phase==0){audioReport=null;visualReport=null;route=null}else visualReport=null
                prepare()
            }){Text(if(run==null)"Prepare phone" else "Repeat this trial")}
            Button(enabled=state==PerformanceSession.State.READY && !finished,onClick={run?.start()}){Text("Start count-in")}
            if(phase==0 && audioReport!=null)Button(onClick={token=null;run=null;phase=1;finished=false;state=PerformanceSession.State.CONNECTING;message="Prepare the visual trial using the same setup."}){Text("Continue to flashes")}
        }
        if(state==PerformanceSession.State.PLAYING && !finished) {
            Text(if(time<0)"Count-in · ${(-time+999999)/1000000}" else "${(time/1000000+1).coerceIn(1,12)} / 12",style=MaterialTheme.typography.titleLarge)
            if(phase==1)Canvas(Modifier.fillMaxWidth().height(150.dp)) {
                val flash=time in 0 until 12_000_000 && time%1_000_000<100_000
                drawCircle(if(flash)Color.White else Color(0xFF34454A),radius=55.dp.toPx())
            }
        }
        report?.let {text->val value=JSONObject(text)
            Text("Median tap error: ${value.getLong("offset_us")/1000.0} ms · 90% residual: ${value.getLong("residual_p90_us")/1000.0} ms · missed beats: ${value.getInt("missed_beats")}")
        }
        if(audioReport!=null && visualReport!=null && route!=null) {
            Text("Manual refinement",style=MaterialTheme.typography.titleLarge)
            Text("Positive input refinement treats your taps as earlier. Positive display refinement shows the music earlier. Both start at zero; refine only after trying the measured offsets.")
            Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
                OutlinedTextField(inputRefinement,{inputRefinement=it},Modifier.width(240.dp),label={Text("Input refinement (ms)")},singleLine=true)
                OutlinedTextField(displayRefinement,{displayRefinement=it},Modifier.width(240.dp),label={Text("Display refinement (ms)")},singleLine=true)
            }
            val candidate=runCatching {calibrationRecord(checkNotNull(route),checkNotNull(audioReport),checkNotNull(visualReport),inputRefinement.toBigDecimal().multiply(java.math.BigDecimal(1000)).longValueExact(),displayRefinement.toBigDecimal().multiply(java.math.BigDecimal(1000)).longValueExact())}
            candidate.getOrNull()?.let {record->val offsets=JSONObject(calibrationOffsets(record,checkNotNull(route)))
                Text("Apply input ${offsets.getLong("input_offset_us")/1000.0} ms · display ${offsets.getLong("display_offset_us")/1000.0} ms")
            }
            candidate.exceptionOrNull()?.let{Text(it.message ?: "Enter valid refinements within 500 ms",color=MaterialTheme.colorScheme.error)}
            Button(enabled=candidate.isSuccess,onClick={runCatching{val record=candidate.getOrThrow();Files.writeString(evidence.resolve("record.json"),record);onSave(record)}.onFailure{message=it.message ?: "Calibration could not be saved"}}){Text("Save calibration for this setup")}
        }
    }
}
