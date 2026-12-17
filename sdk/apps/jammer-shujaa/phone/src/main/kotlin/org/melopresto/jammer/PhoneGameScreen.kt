// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.jammer
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.graphics.Color
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.LifecycleOwner
import org.melopresto.connection.StateCommand

@Composable
internal fun PhoneGameScreen(audio:JammerAudioEngine?,onBack:()->Unit) {
    val context=LocalContext.current
    var endpoints by remember {mutableStateOf(emptyList<PhoneMidiLink.Endpoint>())}
    var commands by remember {mutableStateOf(emptyList<StateCommand>())}
    var status by remember {mutableStateOf("Choose your Mac")}
    var playable by remember {mutableStateOf(false)}
    var address by remember {mutableStateOf("")}
    var port by remember {mutableStateOf("")}
    var calibration by remember(context, displayCalibrationKey()) {mutableStateOf(InstrumentCalibration.load(context))}
    var calibrating by remember {mutableStateOf(false)}
    var connected by remember {mutableStateOf(false)}
    var viewportNGen by remember {mutableIntStateOf(0)}
    var viewportOctave by remember {mutableIntStateOf(0)}
    val controller=remember(context,audio) {audio?.let {PhoneGameController(context,it,{endpoints=it},{text,ready->status=text;playable=ready},{commands=it})}}
    DisposableEffect(controller,context) {
        val lifecycle=(context as? LifecycleOwner)?.lifecycle
        val observer=LifecycleEventObserver {_,event->if(event==Lifecycle.Event.ON_PAUSE)controller?.pause()}
        lifecycle?.addObserver(observer)
        onDispose {lifecycle?.removeObserver(observer);controller?.close()}
    }
    MaterialTheme(colorScheme=darkColorScheme(primary=Color(0xFFB7D779),background=Color(0xFF101C21),surface=Color(0xFF101C21))) {
    Surface(Modifier.fillMaxSize()) {
    Column(Modifier.fillMaxSize().systemBarsPadding()) {
        Row(Modifier.fillMaxWidth().padding(8.dp),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            Button(onClick=onBack){Text("Back")}
            // Connection messages must never move the instrument under a finger.
            Column(Modifier.weight(1f)) {
                Text("Jammer Shujaa",style=MaterialTheme.typography.titleLarge,maxLines=1,overflow=TextOverflow.Ellipsis)
                Text(if(audio==null)"Native audio unavailable" else status,minLines=3,maxLines=3,overflow=TextOverflow.Ellipsis)
            }
            if(connected)Button(onClick={controller?.pause();connected=false}) {Text("Reconnect")}
        }
        if(!connected) {
            Column(Modifier.padding(16.dp).verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(10.dp)) {
                if (calibrating) FingertipWidthPress(
                    pxPerMm = calibration.pxPerMm,
                    standardWidthMm = UniversalDefaults.fingertipWidthMm,
                    minimumWidthMm = UniversalDefaults.fingertipWidthMinMm,
                    maximumWidthMm = UniversalDefaults.fingertipWidthMaxMm,
                    canMeasure = true,
                ) {
                    calibration = calibration.copy(fingerWidthMm = it, measured = true).also { value -> value.save(context) }
                    calibrating = false
                }
                else {
                OutlinedButton(onClick={calibrating=true}) {Text("Fit to your hand (finger ${"%.1f".format(calibration.fingerWidthMm)} mm)")}
                Text("Connect this phone and your Mac to the same network.")
                endpoints.forEach {endpoint->Button(onClick={controller?.connect(endpoint.address,endpoint.port);connected=true},enabled=controller!=null){Text(endpoint.name)}}
                OutlinedTextField(address,{address=it},label={Text("Mac address")},singleLine=true)
                OutlinedTextField(port,{port=it},label={Text("Port shown by the game")},singleLine=true)
                Button(onClick={controller?.connect(address,port.toInt());connected=true},enabled=controller!=null && address.isNotBlank() && port.toIntOrNull() in 1..65535){Text("Connect")}
                }
            }
        } else Column(Modifier.weight(1f)) {
            Text("Hold Volume · tap a preset, or Do₀ then target · release Volume",style=MaterialTheme.typography.labelSmall,modifier=Modifier.padding(horizontal=12.dp))
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceEvenly) {
                val current=ViewAnchor(viewportNGen,viewportOctave)
                val shifts=remember(current) {viewShifts(current).map {(label,target)->Triple(label,target,viewAnchorExists(target))}}
                for((label,target,available) in shifts) {
                    TextButton(modifier=Modifier.weight(1f),contentPadding=PaddingValues(0.dp),enabled=available,onClick={viewportNGen=target.nGen;viewportOctave=target.octave}){Text(label)}
                }
            }
            Box(Modifier.weight(1f)) {JammerScaffoldField(audioEngine=audio,calibration=calibration,inputEnabled=playable,allowReferenceShift=true,tuningCommands=commands.map { InstrumentTuningCommand(it.index,it.label,it.tuningJson) },viewportNGen=viewportNGen,viewportOctave=viewportOctave,onHome=onBack)}
        }
    }
    }
    }
}
