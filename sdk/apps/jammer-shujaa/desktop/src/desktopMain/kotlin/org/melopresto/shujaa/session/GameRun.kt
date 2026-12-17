// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.session

import org.json.JSONArray
import org.json.JSONObject
import org.melopresto.connection.*
import org.melopresto.shujaa.audio.*
import org.melopresto.shujaa.bindings.GameSession
import org.melopresto.shujaa.bindings.songManifest
import org.melopresto.shujaa.bindings.practiceFeedback
import org.melopresto.shujaa.bindings.verifySeekPreparation
import org.melopresto.shujaa.bindings.initialPerformedState
import org.melopresto.shujaa.bindings.songStateProgram
import org.melopresto.shujaa.bindings.performedPresetState
import org.melopresto.shujaa.bindings.performedKeyChangeState
import org.melopresto.shujaa.bindings.calibrationOffsets
import java.util.UUID
import java.util.concurrent.atomic.AtomicBoolean

/** One prepared playback generation. The session and audio callbacks enqueue
 * immutable events; this worker alone advances the Rust adjudicator. */
class GameRun(
    private val songJson:String,
    private val arrangement:String,
    private val speed:Int,
    private val practice:Boolean,
    private val audio:RenderedAudio,
    private val link:DesktopConnection,
    private val status:(PerformanceSession.State,String)->Unit,
    private val progress:(Long,String)->Unit,
    private val completed:(String,CapturedPerformance)->Unit,
    private val practiceReceipt:String?=null,
    private val waitForNote:Boolean=false,
    private val seekOrigin:String?=null,
    private val sourceSongJson:String=songJson,
    private val display:()->String,
    private val calibrations:List<String> = emptyList(),
    private val onCalibration:(String,String)->Unit={_,_->},
):AutoCloseable {
    private val closed=AtomicBoolean(false)
    private val generation=UUID.randomUUID().toString()
    private var currentGeneration=generation
    private var startPending=false
    private var pauseRequested=false
    private var paused=false
    private var resuming=false
    private var resumeFrame:Long?=null
    private var lastDeviceFrame=0L
    private var pauseReceipt:JSONObject?=null
    private var pausedSourceUs=0L
    private val interruptions=JSONArray()
    private val song=JSONObject(songJson)
    private val duration=song.getLong("duration_us")*1000/speed
    private val settings=JSONObject().put("speed_milli",speed).put("practice",practice).toString()
    private val manifest=songManifest(songJson,arrangement,settings,generation)
    private var initialPerformed:String?=null
    private var offsetUs=0L
    private var displayOffsetUs=0L
    private var route:String?=null
    private var appliedCalibration:String?=null
    private var lastRouteCheck=0L
    private var performed:String?=null
    private var game=GameSession(songJson,arrangement,settings)
    // Device discovery/opening can be slow on a cold route. Complete it during
    // preparation, before advertising READY or promising a synchronized start.
    private var playback:AudioPlayback?=null
    private var clock:AudioClockMap?=null
    private var startNs=0L
    private var sequence=0L
    private var lastUi=0L
    private var lastView=game.liveViewJson()
    private var ended=false
    private val captures=CaptureSpool(checkNotNull(audio.path.parent))
    private val sourceTransitions=JSONArray()
    private var waitPlan:JSONObject?=null
    private var releasedGate=0
    private var observedClockSamples=0L
    private val ignoredVoices=mutableSetOf<Int>()
    private data class Pending(val hostNs:Long,val event:ReceivedEvent?,val sourceSequence:Long=0)
    private val pending=ArrayDeque<Pending>()
    private val worker=SessionWorker(::tick,::failure)
    private var connection:DesktopConnection.Binding?=null
    init {
        try {
        seekOrigin?.let{verifySeekPreparation(sourceSongJson,it,checkNotNull(practiceReceipt),manifest)}
        openPlayback()
        bindPhone(generation)
        }catch(error:Throwable){worker.close();playback?.close();game.close();captures.close();throw error}
    }
    private fun openPlayback() {
        if(waitForNote)waitPlan=JSONObject(game.configureWait(audio.sampleRate.toLong(),audio.countInFrames,offsetUs))
        val gates=JSONArray();waitPlan?.getJSONArray("gates")?.let{list->repeat(list.length()){gates.put(list.getJSONObject(it).getLong("source_frame"))}}
        playback=AudioPlayback(audio,gates.toString())
    }
    private fun receiveRoute(phone:String) {
        val actual=JSONObject(phone).put("plugin_id",audio.pluginId).put("mac_audio",JSONObject(checkNotNull(playback).route())).put("display",JSONObject(display())).put("plugin_latency_frames",audio.pluginLatencyFrames).put("plugin_state_sha256",java.security.MessageDigest.getInstance("SHA-256").digest(audio.pluginState ?: byteArrayOf()).joinToString(""){"%02x".format(it)}).toString()
        calibrationOffsets(null,actual)
        route?.let{check(JSONObject(it).similar(JSONObject(actual))){"Setup changed during the performance; prepare and calibrate again"};return}
        route=actual
        appliedCalibration=if(audio.pluginState==null)null else calibrations.firstOrNull{runCatching{calibrationOffsets(it,actual)}.isSuccess}
        val offsets=JSONObject(calibrationOffsets(appliedCalibration,actual));offsetUs=offsets.getLong("input_offset_us");displayOffsetUs=offsets.getLong("display_offset_us")
        if(waitForNote && offsetUs!=0L){playback?.close();openPlayback();check(JSONObject(checkNotNull(playback).route()).similar(JSONObject(actual).getJSONObject("mac_audio"))){"Audio route changed while configuring calibrated waits"}}
        val message=if(appliedCalibration!=null)"Calibration applied · input ${offsetUs/1000.0} ms · display ${displayOffsetUs/1000.0} ms" else if(calibrations.isEmpty())"This setup is uncalibrated · input 0 ms · display 0 ms" else "Saved calibration does not match this setup · offsets reset to 0 ms"
        onCalibration(actual,message)
    }
    private fun bindPhone(boundGeneration:String) {
        currentGeneration=boundGeneration
        val preparedManifest=songManifest(songJson,arrangement,settings,boundGeneration)
        val requested=performed?.let{JSONObject(it).getJSONObject("snapshot").toString()} ?: org.melopresto.shujaa.bindings.songStateSnapshot(songJson,0u)
        connection=link.bind(requested,preparedManifest.encodeToByteArray(),songStateProgram(songJson,performed),{state,text->
            worker.submit {
                if(ended || currentGeneration!=boundGeneration)return@submit
                if(state==PerformanceSession.State.FAILED){ended=true;stopAudio()}
                if(state==PerformanceSession.State.PAUSED && paused)return@submit
                if(state==PerformanceSession.State.PAUSED && !paused && !ended){failure("Phone stopped before the pause frontier was confirmed");return@submit}
                status(state,text)
                if(state==PerformanceSession.State.READY && resuming)start()
            }
        },{actual->worker.submit {
            if(ended || currentGeneration!=boundGeneration)return@submit
            if(initialPerformed==null){val initial=initialPerformedState(songJson,actual);lastView=game.stateChange(-100000,initial,false);initialPerformed=initial;performed=initial}
            else performed=JSONObject(checkNotNull(performed)).put("snapshot",JSONObject(actual)).toString()
        }}, {at->worker.submit {
            check(!ended && currentGeneration==boundGeneration && playback!=null) {"Start belongs to an unavailable playback generation"}
            if(resuming) {
                val receipt=checkNotNull(pauseReceipt)
                val frame=checkNotNull(playback).resume(at);resumeFrame=frame
                receipt.put("resume_device_frame",frame).put("playback_generation",boundGeneration).put("preparation_manifest",JSONObject(preparedManifest)).put("prepared_state",JSONObject(checkNotNull(performed)))
                interruptions.put(receipt);pauseReceipt=null
                lastView=game.resume();paused=false;resuming=false
            } else {
                check(startNs==0L)
                startNs=at;clock=AudioClockMap(audio.sampleRate,audio.countInFrames,offsetUs).also {it.observe(at,0)}
                checkNotNull(playback).start(at)
            }
        }},{note,at,source->worker.submit{if(currentGeneration==boundGeneration)enqueue(Pending(at,note,source))}},{at->worker.submit{if(currentGeneration==boundGeneration)enqueue(Pending(at,null))}},{state,at,source->worker.submit{if(currentGeneration==boundGeneration)enqueue(Pending(at,state,source))}},onRoute={actual->worker.submit{if(!ended && currentGeneration==boundGeneration)receiveRoute(actual)}})
    }
    val port:Int get()=link.port
    fun start(){worker.submit{if(!ended && !startPending){startPending=true;connection?.start(System.nanoTime()+750_000_000+if(resuming)audio.countInFrames*1_000_000_000/audio.sampleRate else 0)}}}
    fun pause(){worker.submit{if(!ended && startNs!=0L && !pauseRequested && !paused && (resumeFrame?.let{lastDeviceFrame>=it} ?: true)){checkNotNull(playback).pauseBefore(maxOf(0,audio.countInFrames+Math.floorDiv((duration+offsetUs)*audio.sampleRate+999_999,1_000_000)));pauseRequested=true;status(PerformanceSession.State.PLAYING,"Pausing after the phone input frontier…")}}}
    fun resume(){worker.submit{if(!ended && paused && !resuming){resuming=true;startPending=false;bindPhone(UUID.randomUUID().toString())}}}
    fun navigationContext(callback:(String)->Unit){worker.submit {
        if(ended || !paused || resuming)return@submit
        val from=practiceReceipt?.let{JSONObject(it).getJSONObject("request")}
        val range=seekOrigin?.let{JSONObject(it).getJSONObject("context").getJSONObject("range")} ?: from ?: JSONObject().put("version",1).put("arrangement",arrangement).put("start_us",0).put("end_us",song.getLong("duration_us")).put("part_id",JSONObject.NULL)
        callback(JSONObject().put("range",range).put("from_request",from ?: JSONObject.NULL).put("from_source_us",pausedSourceUs+(from?.getLong("start_us") ?: 0)).put("from_manifest",JSONObject(songManifest(songJson,arrangement,settings,currentGeneration))).toString())
    }}
    private fun enqueue(event:Pending){if(!ended && !paused){check(pending.size<512){"Input backlog exceeded session bounds"};pending.addLast(event)}}
    private fun tick() {
        if(closed.get())return
        val device=playback ?: return
        if(!ended && route!=null && System.nanoTime()-lastRouteCheck>=100_000_000) {
            val saved=JSONObject(checkNotNull(route));check(saved.getJSONObject("display").similar(JSONObject(display()))){"Display changed; prepare and calibrate this setup again"}
            check(saved.getJSONObject("mac_audio").similar(JSONObject(device.route()))){"Audio route changed; prepare and calibrate this setup again"};lastRouteCheck=System.nanoTime()
        }
        if(ended) {
            // Let the rendered decay finish, then release the Rust device.
            // This is lifecycle control, not an audio pump.
            val sample=runCatching{device.clockSample()}.getOrNull()
            val mapping=clock
            if(sample!=null && mapping!=null)collectTransitions(device,mapping)
            if(sample==null || mapping==null || mapping.sourceFrame(sample.second.toDouble())>=audio.frames)stopAudio()
            return
        }
        val mapping=clock ?: return
        val (host,frame)=device.clockSample() ?: return
        collectTransitions(device,mapping)
        if(host<=startNs)return
        mapping.observe(host,frame)
        observedClockSamples++;lastDeviceFrame=frame
        val frozen=if(pauseRequested)device.frozen().let{if(it=="null")null else JSONObject(it)}else null
        while(pending.isNotEmpty()) {
            val event=pending.first()
            val proof=mapping.mapWithAnchors(event.hostNs) ?: break
            val at=proof.performanceUs
            pending.removeFirst()
            if(event.event==null) {
                if(frozen!=null && proof.before.frame>=frozen.getLong("device_frame") && at<duration) {
                    val freezeAt=maxOf(-100_000,(frozen.getLong("source_frame")-audio.countInFrames)*1_000_000/audio.sampleRate-offsetUs)
                    lastView=game.suspend(freezeAt)
                    pausedSourceUs=((frozen.getLong("source_frame")-audio.countInFrames)*1_000_000/audio.sampleRate*speed/1000).coerceIn(0,song.getLong("duration_us"))
                    pauseReceipt=JSONObject().put("capture_index",captures.count).put("at_us",freezeAt).put("pause_device_frame",frozen.getLong("device_frame")).put("capture_frontier_frame",proof.before.frame)
                    paused=true;pauseRequested=false;startPending=false
                    pending.clear();ignoredVoices.clear();connection?.close();connection=null
                    status(PerformanceSession.State.PAUSED,"Paused. Resume with a fresh count-in; re-press any held notes. This interrupted attempt is excluded from timing records.")
                    break
                }
                if(at>=-100_000)lastView=game.advance(minOf(at,duration))
            } else {
                val received=event.event
                val timing=checkNotNull(when(received){is ReceivedNote->received.timing;is ReceivedState->received.timing}){"Phone capture is missing its clock receipt"}
                val capture=JSONObject().put("source_sequence",event.sourceSequence).put("source_ns",timing.sourceNs).put("received_host_ns",timing.receivedHostNs).put("peer_minus_host_ns",timing.peerMinusHostNs).put("uncertainty_ns",timing.uncertaintyNs).put("estimate_at_ns",timing.estimateAtNs).put("host_ns",event.hostNs).put("performance_us",at).put("before_anchor",proof.before.hostNs).put("after_anchor",proof.after.hostNs)
                if(received is ReceivedState) {
                    // A prepared state carries its own Reference Pitch; a key change made by hand moves the Reference Pitch by the interval the phone reports.
                    val actual=received.presetIndex?.let{performedPresetState(songJson,it.toUShort(),received.snapshot)}
                        ?: checkNotNull(received.referenceInterval){"Phone state names neither a prepared state nor a key-change interval"}.let{performedKeyChangeState(checkNotNull(performed),received.snapshot,it.nPer,it.nGen)}
                    captures.append(capture.put("state",JSONObject(actual)).put("gesture",true),proof.before.hostNs,proof.before.frame,proof.after.hostNs,proof.after.frame)
                    if(at<=duration)lastView=game.stateChange(maxOf(-100000,at),actual,true)
                    performed=actual
                } else {
                val note=received as ReceivedNote
                captures.append(capture.put("on",note.on).put("voice",note.voice).put("n_per",note.nPer).put("n_gen",note.nGen).put("state_revision",note.revision),proof.before.hostNs,proof.before.frame,proof.after.hostNs,proof.after.frame)
                if(at< -100_000) {if(note.on)ignoredVoices.add(note.voice) else ignoredVoices.remove(note.voice);continue}
                if(!note.on && ignoredVoices.remove(note.voice))continue
                if(at>duration)continue
                val input=JSONObject().put("kind",if(note.on)"note_on" else "note_off").put("sequence",++sequence).put("voice",note.voice).put("at_us",at)
                if(note.on)input.put("n_per",note.nPer).put("n_gen",note.nGen).put("state_revision",note.revision)
                lastView=game.inputJson(input.toString())
                if(note.on) {
                    val gateCount=waitPlan?.getJSONArray("gates")?.length() ?: 0
                    while(releasedGate<gateCount && game.waitReady(releasedGate.toUInt())) {device.releaseGate(releasedGate);releasedGate++}
                }
                }
            }
            if(JSONObject(lastView).getBoolean("completed")) {
                ended=true;connection?.pause()
                val metadata=JSONObject().put("version",5).put("initial_performed_state",JSONObject(checkNotNull(initialPerformed))).put("interruptions",interruptions).put("preparation_manifest",JSONObject(manifest)).put("playback_generation",generation).put("sample_rate",audio.sampleRate).put("count_in_frames",audio.countInFrames).put("input_offset_us",offsetUs).put("plugin_latency_frames",audio.pluginLatencyFrames).put("profile_transactions",audio.profileTransactions).put("pitch_update_count",audio.pitchUpdates).put("clock_samples_observed",observedClockSamples).put("source_transitions",sourceTransitions)
                metadata.put("version",6).put("plugin_id",audio.pluginId).put("route",JSONObject(checkNotNull(route))).put("calibration",appliedCalibration?.let(::JSONObject) ?: JSONObject.NULL).put("display_offset_us",displayOffsetUs).put("plugin_state_sha256",JSONObject(checkNotNull(route)).getString("plugin_state_sha256"))
                waitPlan?.let{metadata.put("wait_plan",it)}
                audio.pluginState?.let{bytes->metadata.put("plugin_state_sha256",java.security.MessageDigest.getInstance("SHA-256").digest(bytes).joinToString(""){"%02x".format(it)})}
                val replay=JSONObject().put("game",JSONObject(game.replayJson())).put("capture_metadata",metadata)
                practiceReceipt?.let {check(practice);replay.put("practice_receipt",JSONObject(it))}
                seekOrigin?.let{replay.put("seek_origin",JSONObject(it))}
                if(practice)replay.put("practice_feedback",JSONObject(practiceFeedback(songJson,game.replayJson(),waitForNote)))
                try {captures.finish(replay).use {completed(game.viewJson(),it)}}
                catch(error:Exception){stopAudio();status(PerformanceSession.State.FAILED,"Recording could not be saved: "+error.message)}
                break
            }
        }
        if(host-lastUi>=16_000_000) {lastUi=host;progress((mapping.presentationUs(frame)+displayOffsetUs)*speed/1000,JSONObject(lastView).put("performed_state_matches",game.performedStateMatches() ?: JSONObject.NULL).put("waiting_for_note",mapping.isWaiting(frame)).put("resume_countdown_us",resumeFrame?.let{maxOf(0,(it-frame)*1_000_000/audio.sampleRate)} ?: 0).toString())}
    }
    private fun collectTransitions(device:AudioPlayback,mapping:AudioClockMap) {
        val points=JSONArray(device.takeTransitions())
        repeat(points.length()) {index->val point=points.getJSONObject(index);mapping.observeSource(AudioClockMap.SourceTransition(point.getLong("device_frame"),point.getLong("source_frame"),point.getBoolean("running")));sourceTransitions.put(point)}
    }
    private fun stopAudio(){playback?.close();playback=null;clock=null;pending.clear()}
    private fun failure(text:String){worker.submit{if(!ended){ended=true;connection?.pause();stopAudio();status(PerformanceSession.State.FAILED,text)}}}
    override fun close() {
        if(!closed.compareAndSet(false,true))return
        try {connection?.close()}finally{connection=null;worker.close();stopAudio();game.close();captures.close();java.nio.file.Files.deleteIfExists(audio.path)}
    }
}
