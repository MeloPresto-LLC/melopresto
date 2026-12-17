// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection

data class CiReceipt(val outgoing:List<ByteArray>,val enabled:Boolean,val definitionAcknowledged:Boolean=false,val restart:Boolean=false,val diagnostic:String?=null)
data class CaptureTiming(val sourceNs:Long,val receivedHostNs:Long,val peerMinusHostNs:Long,val uncertaintyNs:Long,val estimateAtNs:Long)
sealed interface ReceivedEvent
data class ReceivedNote(val on:Boolean,val voice:Int,val nPer:Int?=null,val nGen:Int?=null,val frequencyHz:Double?=null,val revision:Long?=null,val timing:CaptureTiming?=null):ReceivedEvent
/** The whole periods and generators the Reference Pitch (the pitch Re0
 * sounds) moved by in a key change the jammist made by hand. The phone's
 * tuning report states only the new frequency, which has no spelling; with
 * the interval the game keeps the Reference Pitch's name. */
data class ReferenceInterval(val nPer:Int,val nGen:Int) {
    init {require(nPer in -32768..32767 && nGen in -32768..32767) {"Key-change interval is outside the counted range"}}
    companion object {
        /** One non-negative session number: 0 for no interval, otherwise 1 + two offset 16-bit halves. */
        fun code(interval:ReferenceInterval?):Long=if(interval==null)0 else 1L+(((interval.nPer+32768).toLong() shl 16) or (interval.nGen+32768).toLong())
        fun fromCode(code:Long):ReferenceInterval? {
            require(code in 0L..(1L shl 32)) {"Invalid key-change interval"}
            return if(code==0L)null else ReferenceInterval((((code-1) ushr 16).toInt() and 0xffff)-32768,((code-1).toInt() and 0xffff)-32768)
        }
    }
}
/** A tuning state the jammist committed on the phone, with what produced it:
 * a prepared state ([presetIndex]) or a key change made by hand ([referenceInterval]). */
data class ReceivedState(val snapshot:String,val revision:Long,val effectiveSequence:Long,val timing:CaptureTiming?=null,val presetIndex:Int?=null,val referenceInterval:ReferenceInterval?=null):ReceivedEvent

/** The platform adapter calls generated Rust bindings; no musical calculation
 * or native MIDI serialization is implemented by this session coordinator. */
interface PerformanceNative:AutoCloseable {
    fun begin():ByteArray
    fun receiveCi(bytes:ByteArray):CiReceipt
    fun definition(snapshot:String):ByteArray
    fun prepare(snapshot:String,phone:Boolean,program:String):String
    fun verifyPrepared(requested:String,actual:String)
    fun verifyManifest(manifest:ByteArray):String
    fun verifyProgram(program:String,manifest:ByteArray,snapshot:String):Int
    fun encodeControl(payload:ByteArray):ByteArray
    fun decodeControl(bytes:ByteArray):List<ByteArray>
    fun encodeEvent(event:String):ByteArray
    fun encodeSnapshot(snapshot:String):ByteArray
    fun receiveEvents(bytes:ByteArray):List<ReceivedEvent>
    fun silence()
}

/** All calls belong to one platform worker. Socket, UI and audio callbacks
 * enqueue work; neither audio nor rendering drives the synchronization clock. */
class PerformanceSession(
    private val host:Boolean,
    private val native:PerformanceNative,
    private val now:()->Long,
    private val send:(ByteArray)->Boolean,
    private val onState:(String)->Unit,
    private val onPrepared:(String)->Unit={},
    private val onStart:(Long)->Unit={},
    private val onNote:(ReceivedNote,Long,Long)->Unit={_,_,_->},
    private val onWatermark:(Long)->Unit={},
    private val onStateChange:(ReceivedState,Long,Long)->Unit={_,_,_->error("Live musical state is not enabled for this performance")},
    private val audioRoute:()->String={""},
    private val onRoute:(String)->Unit={},
):AutoCloseable {
    companion object {
        /** A tuning state is produced by exactly one thing the jammist did. */
        fun requireOneCause(presetIndex:Int?,referenceInterval:ReferenceInterval?) {
            check((presetIndex==null)!=(referenceInterval==null)) {"A tuning state names one cause: a prepared state or a key-change interval"}
        }
    }
    enum class State { CONNECTING, NEGOTIATING, PREPARING, SYNCHRONIZING, READY, STARTING, PLAYING, PAUSED, FAILED, CLOSED }
    var state=State.CONNECTING;private set
    val clock=PeerClock()
    private val router=UmpRouter()
    private var snapshot:String?=null
    private var manifest:ByteArray?=null
    private var program:String?=null
    private var presetCount=0
    private var epoch:String?=null
    private var inbox:SessionInbox?=null
    private var outgoingId=0L
    private var definitionSent=false
    private var definitionAccepted=false
    private var enabled=false
    private var lastClock=0L
    private var lastWatermark=0L
    private var deadline=0L
    private var startAt=0L
    private var startRequest=0L
    private val clockRequests=linkedSetOf<Long>()
    private data class Capture(val time:Long,val sequence:Long,val presetIndex:Int?,val referenceInterval:ReferenceInterval?)
    private var pendingCapture:Capture?=null
    private var lastSourceSequence=0L
    private var lastCapture=0L
    private var lastHostWatermark=0L
    private var watermarkReceivedAt=0L
    private var preparedRoute:String?=null
    private var lastRouteCheck=0L
    private fun transition(next:State,text:String) {state=next;onState(text)}
    private fun write(bytes:ByteArray) {check(send(bytes)) {"MIDI send queue full or disconnected"}}
    private fun message(kind:Int,body:ByteArray=byteArrayOf()):Pair<Long,ByteArray> {
        val id=++outgoingId
        return id to native.encodeControl(SessionEnvelope(kind,checkNotNull(epoch),id,body).encode())
    }
    private fun control(kind:Int,body:ByteArray=byteArrayOf()):Long {
        val (id,bytes)=message(kind,body);write(bytes);return id
    }
    private inline fun guarded(action:()->Unit) {
        if(state==State.CLOSED || state==State.FAILED)return
        try {action()}catch(error:Exception){fail(error.message ?: "Session failed")}
    }
    fun connected()=guarded {
        check(state==State.CONNECTING)
        deadline=now()+10_000_000_000
        transition(State.NEGOTIATING,"Negotiating native MIDI 2.0")
        if(host)write(native.begin())
    }
    /** A fresh session object and epoch are required for every prepare/retry. */
    fun selectSong(snapshot:String,epoch:String,manifest:ByteArray,program:String)=guarded {
        check(host && state in listOf(State.CONNECTING,State.NEGOTIATING))
        SessionEnvelope(SessionEnvelope.HELLO,epoch,1,byteArrayOf()) // Validate epoch.
        SessionPreparation(snapshot,manifest,program).encode() // Validate the complete transaction bound.
        native.verifyManifest(manifest)
        presetCount=native.verifyProgram(program,manifest,snapshot)
        this.program=program
        this.manifest=manifest.copyOf()
        this.snapshot=snapshot;this.epoch=epoch;inbox=SessionInbox(epoch)
        maybeDefinition()
    }
    private fun maybeDefinition() {
        if(host && enabled && snapshot!=null && !definitionSent) {
            definitionSent=true;write(native.definition(checkNotNull(snapshot)))
            transition(State.PREPARING,"Agreeing on the song's musical definition")
        }
    }
    fun receive(bytes:ByteArray,receivedNs:Long)=guarded {
        check(state!=State.CONNECTING)
        for(frame in router.receive(bytes))when(frame.route) {
            UmpRoute.CI -> {
                val result=native.receiveCi(frame.bytes)
                check(!result.restart) {"MIDI identifier collision; reconnect"}
                check(result.diagnostic==null) {result.diagnostic ?: "MIDI negotiation rejected"}
                result.outgoing.forEach(::write)
                enabled=result.enabled
                maybeDefinition()
                if(host && result.definitionAcknowledged) {
                    check(definitionSent && !definitionAccepted)
                    definitionAccepted=true
                    control(SessionEnvelope.HELLO)
                    control(SessionEnvelope.PREPARE,SessionPreparation(checkNotNull(snapshot),checkNotNull(manifest),checkNotNull(program)).encode())
                }
            }
            UmpRoute.SESSION -> {
                check(enabled) {"Session control before native profile agreement"}
                native.decodeControl(frame.bytes).forEach {handle(SessionEnvelope.decode(it),receivedNs)}
            }
            UmpRoute.NATIVE -> {
                check(state in listOf(State.READY,State.STARTING,State.PLAYING,State.PAUSED)) {"Note before phone preparation"}
                val notes=native.receiveEvents(frame.bytes)
                check(host || notes.isEmpty()) {"The game cannot play the phone's instrument"}
                notes.forEach {note->
                    val (capture,sequence,presetIndex,referenceInterval)=checkNotNull(pendingCapture) {"Native note has no capture timestamp"}
                    pendingCapture=null
                    check(state==State.PLAYING) {"Native performance note while paused"}
                    val mapped=clock.toHost(capture,receivedNs)
                    check(mapped>=startAt && mapped>=lastHostWatermark) {"Note predates the performance watermark"}
                    check(receivedNs-mapped<=50_000_000) {"Phone input exceeded 50 ms; performance paused"}
                    val estimate=checkNotNull(clock.estimate(receivedNs))
                    val timing=CaptureTiming(capture,receivedNs,estimate.peerMinusHostNs,estimate.uncertaintyNs,estimate.measuredAtNs)
                    when(note) {
                        is ReceivedNote->{check(presetIndex==null){"Preset selection cannot be attached to an ordinary note"};check(referenceInterval==null){"Key-change interval cannot be attached to an ordinary note"};onNote(note.copy(timing=timing),mapped,sequence)}
                        is ReceivedState->{check(note.effectiveSequence==sequence){"Tuning transaction has a different capture sequence"};requireOneCause(presetIndex,referenceInterval);onStateChange(note.copy(timing=timing,presetIndex=presetIndex,referenceInterval=referenceInterval),mapped,sequence)}
                    }
                }
            }
        }
    }
    private fun handle(event:SessionEnvelope,receivedNs:Long) {
        if(event.kind==SessionEnvelope.HELLO) {
            check(!host && epoch==null && event.body.isEmpty()) {"Unexpected session introduction"}
            epoch=event.epoch;inbox=SessionInbox(event.epoch)
        }
        if(!checkNotNull(inbox){"Session introduction missing"}.accept(event))return
        when(event.kind) {
            SessionEnvelope.HELLO -> transition(State.PREPARING,"Preparing the phone instrument")
            SessionEnvelope.PREPARE -> {
                check(!host && state==State.PREPARING)
                val preparation=SessionPreparation.decode(event.body)
                check(preparation.route.isEmpty()) {"The game cannot prescribe the phone's actual audio route"}
                val title=native.verifyManifest(preparation.manifest)
                presetCount=native.verifyProgram(preparation.program,preparation.manifest,preparation.snapshot)
                manifest=preparation.manifest
                program=preparation.program
                val requested=preparation.snapshot
                val actual=native.prepare(requested,true,checkNotNull(program))
                native.verifyPrepared(requested,actual)
                snapshot=actual
                preparedRoute=audioRoute()
                control(SessionEnvelope.PREPARED,SessionPreparation(actual,checkNotNull(manifest),checkNotNull(program),checkNotNull(preparedRoute)).encode())
                transition(State.READY,"$title prepared; waiting for the game")
                onPrepared(actual)
            }
            SessionEnvelope.PREPARED -> {
                check(host && state==State.PREPARING && definitionAccepted)
                val prepared=SessionPreparation.decode(event.body)
                check(prepared.manifest.contentEquals(checkNotNull(manifest))) {"Phone prepared a different song or arrangement"}
                check(prepared.program==program) {"Phone prepared a different state program"}
                onRoute(prepared.route)
                val response=prepared.snapshot
                native.verifyPrepared(checkNotNull(snapshot),response)
                val actual=native.prepare(response,false,checkNotNull(program))
                snapshot=actual;deadline=now()+10_000_000_000
                transition(State.SYNCHRONIZING,"Synchronizing phone clock")
                onPrepared(actual)
            }
            SessionEnvelope.CLOCK_REQUEST -> {
                check(!host && snapshot!=null)
                val values=SessionNumbers.decode(event.body,1)
                control(SessionEnvelope.CLOCK_REPLY,SessionNumbers.encode(values[0],receivedNs,now()))
            }
            SessionEnvelope.CLOCK_REPLY -> {
                check(host)
                val values=SessionNumbers.decode(event.body,3)
                check(clockRequests.remove(values[0])) {"Unexpected clock response"}
                clock.observe(values[0],values[1],values[2],receivedNs)
                if(state==State.SYNCHRONIZING && clock.estimate(receivedNs)?.uncertaintyNs?.let{it<=5_000_000}==true)
                    transition(State.READY,"Phone ready")
            }
            SessionEnvelope.START -> {
                check(!host && state==State.READY)
                startAt=SessionNumbers.decode(event.body,1)[0]
                check(startAt>=now()+50_000_000) {"Count-in arrived too late"}
                control(SessionEnvelope.ACK,SessionNumbers.encode(event.id))
                transition(State.PLAYING,"Playing with Jammer Shujaa")
                onStart(startAt)
            }
            SessionEnvelope.ACK -> {
                check(host && state==State.STARTING)
                check(SessionNumbers.decode(event.body,1)[0]==startRequest && now()<startAt-50_000_000) {"Late or stale start acknowledgement"}
                transition(State.PLAYING,"Playing")
                onStart(startAt)
            }
            SessionEnvelope.PAUSE -> {
                require(event.body.isEmpty())
                native.silence();pendingCapture=null
                transition(State.PAUSED,"Performance paused; prepare to resume")
            }
            SessionEnvelope.NOTE_TIME -> {
                check(host && state==State.PLAYING && pendingCapture==null)
                val values=SessionNumbers.decode(event.body,4)
                check(values[2] in 0L..presetCount.toLong()) {"Invalid captured preset index"}
                check(values[0]>=lastCapture && values[1]>lastSourceSequence) {"Stale phone capture"}
                lastCapture=values[0];lastSourceSequence=values[1];pendingCapture=Capture(values[0],values[1],if(values[2]==0L)null else values[2].toInt()-1,ReferenceInterval.fromCode(values[3]))
            }
            SessionEnvelope.HELD -> {
                // A watermark follows a complete drain of the accepted audio-event
                // queue. Only that frontier, never display time, can expire notes.
                check(host && state==State.PLAYING && pendingCapture==null)
                val values=SessionNumbers.decode(event.body,2)
                check(values[1]==lastSourceSequence && values[0]>=lastCapture) {"Phone capture queue has a gap"}
                val mapped=clock.toHost(values[0],receivedNs)
                check(mapped>=lastHostWatermark) {"Phone watermark moved backwards"}
                lastHostWatermark=mapped;watermarkReceivedAt=receivedNs
                if(mapped>=startAt)onWatermark(mapped)
            }
            else -> throw IllegalArgumentException("Unexpected session control")
        }
    }
    fun start(hostStartNs:Long)=guarded {
        check(host && state==State.READY && hostStartNs>=now()+300_000_000)
        val estimate=checkNotNull(clock.estimate(now()))
        check(estimate.uncertaintyNs<=5_000_000)
        startAt=hostStartNs;deadline=hostStartNs-50_000_000
        transition(State.STARTING,"Waiting for the phone to acknowledge count-in")
        startRequest=control(SessionEnvelope.START,SessionNumbers.encode(hostStartNs+estimate.peerMinusHostNs))
    }
    /** Called after native audio accepted this exact event; never from the callback. */
    fun publish(event:String,capturedNs:Long,sourceSequence:Long)=guarded {
        check(!host)
        if(state!=State.PLAYING || capturedNs<startAt)return
        check(capturedNs>=lastCapture) {"Phone capture time moved backwards by ${lastCapture-capturedNs} ns; reconnect"}
        check(sourceSequence>lastSourceSequence) {"Phone event sequence $sourceSequence did not follow $lastSourceSequence; reconnect"}
        val ump=native.encodeEvent(event)
        val (_,timestamp)=message(SessionEnvelope.NOTE_TIME,SessionNumbers.encode(capturedNs,sourceSequence,0,0))
        write(timestamp+ump)
        lastCapture=capturedNs;lastSourceSequence=sourceSequence
    }
    /** Publishes a tuning state the phone's sound accepted, with what produced
     * it: the prepared state the jammist selected, or the interval of the key
     * change the jammist made by hand. */
    fun publishSnapshot(snapshot:String,capturedNs:Long,sourceSequence:Long,presetIndex:Int?=null,referenceInterval:ReferenceInterval?=null)=guarded {
        check(!host)
        requireOneCause(presetIndex,referenceInterval)
        if(state!=State.PLAYING || capturedNs<startAt)return
        check(capturedNs>=lastCapture) {"Phone capture time moved backwards by ${lastCapture-capturedNs} ns; reconnect"}
        check(sourceSequence>lastSourceSequence) {"Phone event sequence $sourceSequence did not follow $lastSourceSequence; reconnect"}
        check(presetIndex==null || presetIndex in 0 until presetCount) {"Invalid captured preset index"}
        val ump=native.encodeSnapshot(snapshot)
        val (_,timestamp)=message(SessionEnvelope.NOTE_TIME,SessionNumbers.encode(capturedNs,sourceSequence,presetIndex?.let{it.toLong()+1} ?: 0,ReferenceInterval.code(referenceInterval)))
        write(timestamp+ump);lastCapture=capturedNs;lastSourceSequence=sourceSequence
    }
    /** Captured at the producer before draining its queue, not after polling it. */
    fun drainedThrough(capturedNs:Long)=guarded {
        check(!host)
        if(state!=State.PLAYING || capturedNs<startAt || capturedNs<lastCapture || capturedNs-lastWatermark<10_000_000)return
        control(SessionEnvelope.HELD,SessionNumbers.encode(capturedNs,lastSourceSequence));lastWatermark=capturedNs
    }
    fun tick()=guarded {
        val current=now()
        if(!host && preparedRoute!=null && current-lastRouteCheck>=100_000_000) {
            check(audioRoute()==preparedRoute) {"Phone audio route changed; reconnect and calibrate this setup"}
            lastRouteCheck=current
        }
        if(state in listOf(State.NEGOTIATING,State.PREPARING,State.SYNCHRONIZING,State.STARTING))check(current<deadline) {"Phone preparation or acknowledgement timed out"}
        if(host && snapshot!=null && state in listOf(State.SYNCHRONIZING,State.READY,State.STARTING,State.PLAYING) && current-lastClock>=100_000_000) {
            check(clockRequests.size<32) {"Phone clock replies stopped"}
            lastClock=current;clockRequests.add(current)
            control(SessionEnvelope.CLOCK_REQUEST,SessionNumbers.encode(current))
        }
        if(host && state==State.PLAYING) {
            check(clock.estimate(current)?.uncertaintyNs?.let{it<=5_000_000}==true) {"Phone clock exceeded 5 ms uncertainty"}
            if(current>startAt+300_000_000)check(current-watermarkReceivedAt<=250_000_000) {"Phone audio capture stopped; performance paused"}
        }
    }
    fun pause()=guarded {
        if(epoch!=null && enabled)control(SessionEnvelope.PAUSE)
        native.silence();pendingCapture=null
        transition(State.PAUSED,"Performance paused; prepare to resume")
    }
    fun fail(reason:String) {
        if(state==State.CLOSED || state==State.FAILED)return
        runCatching {if(epoch!=null && enabled)control(SessionEnvelope.PAUSE)}
        runCatching {native.silence()}
        pendingCapture=null;router.reset()
        transition(State.FAILED,reason)
    }
    override fun close() {
        if(state==State.CLOSED)return
        runCatching {native.silence()};native.close();router.reset();state=State.CLOSED
    }
}

internal object SessionNumbers {
    // The capture message (NOTE_TIME) carries four numbers: capture time,
    // source sequence, prepared-state index + 1 (0 for none), and the
    // key-change interval code (0 for none).
    fun encode(vararg numbers:Long):ByteArray {
        require(numbers.all{it>=0})
        return ByteArray(numbers.size*8).also {bytes->numbers.forEachIndexed {i,n->for(j in 0..7)bytes[i*8+j]=(n ushr(56-8*j)).toByte()}}
    }
    fun decode(bytes:ByteArray,count:Int):LongArray {
        require(bytes.size==count*8)
        return LongArray(count){i->var n=0L;for(j in 0..7)n=(n shl 8) or (bytes[i*8+j].toLong() and 255);require(n>=0);n}
    }
}
