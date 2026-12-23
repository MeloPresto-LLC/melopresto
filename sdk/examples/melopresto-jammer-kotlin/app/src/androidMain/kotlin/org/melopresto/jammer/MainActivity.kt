// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import android.app.ActivityManager
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.content.Context
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.graphics.Paint
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.os.Vibrator
import android.os.VibratorManager
import android.util.Log
import android.view.Surface
import android.view.KeyEvent
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.systemGestureExclusion
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import java.util.Locale
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.size
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.draw.clipToBounds
import kotlin.math.roundToInt
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.ui.text.input.PasswordVisualTransformation
import kotlinx.coroutines.delay
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.LifecycleOwner
import org.melopresto.jammer.lesson.AppMode
import org.melopresto.jammer.lesson.JammerNavigation
import org.melopresto.jammer.lesson.PlayModePort
import org.melopresto.jammer.lesson.StagePlayPort
import org.melopresto.jammer.uniffi.MeloApiException
import org.melopresto.jammer.uniffi.dtf0NoteForPeriodGenerator
import org.melopresto.jammer.uniffi.whobawiTouchHitsJson
import org.melopresto.jammer.uniffi.whobawiPaneLayoutJson
import org.melopresto.jammer.uniffi.isDiatonic
import org.melopresto.jammer.uniffi.noteNameDisplayLabel
import org.json.JSONArray
import org.json.JSONObject

class MainActivity : ComponentActivity() {
    internal var shiftRockerHandler: ((ShiftRockerKey, Boolean, Long) -> Boolean)? = null
    private var instrumentWindowPolicyEnabled = false
    private var requestedStagePinning = false
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        applyWindowPolicy(instrument = false)
        setContent { JammerTheme { AndroidAgeGate(this) { JammerApp() } } }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) {
            applyWindowPolicy(instrumentWindowPolicyEnabled)
        }
    }

    private fun keyCaptureTime(event:KeyEvent?):Long = event?.let{inputEventClock.capture(it.eventTime)} ?: inputEventClock.now()

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        val shiftKey = keyCode.toShiftRockerKey()
        if (shiftKey != null && shiftRockerHandler?.invoke(shiftKey, true,keyCaptureTime(event)) == true) {
            return true
        }
        return super.onKeyDown(keyCode, event)
    }

    override fun onKeyUp(keyCode: Int, event: KeyEvent?): Boolean {
        val shiftKey = keyCode.toShiftRockerKey()
        if (shiftKey != null && shiftRockerHandler?.invoke(shiftKey, false,keyCaptureTime(event)) == true) {
            return true
        }
        return super.onKeyUp(keyCode, event)
    }

    fun setInstrumentWindowPolicy(enabled: Boolean) {
        instrumentWindowPolicyEnabled = enabled
        applyWindowPolicy(instrument = enabled)
    }

    internal fun setStagePinning(active: Boolean) {
        val activityManager = getSystemService(ActivityManager::class.java) ?: return
        if (active) {
            if (activityManager.lockTaskModeState != ActivityManager.LOCK_TASK_MODE_NONE) return
            requestedStagePinning = runCatching { startLockTask() }.onFailure {
                Log.w("JammerStage", "Couldn't request screen pinning", it)
            }.isSuccess
        } else if (requestedStagePinning) {
            requestedStagePinning = false
            if (activityManager.lockTaskModeState == ActivityManager.LOCK_TASK_MODE_PINNED) {
                runCatching { stopLockTask() }.onFailure {
                    Log.w("JammerStage", "Couldn't release screen pinning", it)
                }
            }
        }
    }

    private fun applyWindowPolicy(instrument: Boolean) {
        if (instrument) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        WindowCompat.setDecorFitsSystemWindows(window, !instrument)
        WindowInsetsControllerCompat(window, window.decorView).apply {
            if (instrument) {
                systemBarsBehavior =
                    WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                hide(WindowInsetsCompat.Type.systemBars())
            } else {
                show(WindowInsetsCompat.Type.systemBars())
            }
        }
    }
}

private fun SharedPreferences.tuningRange() = TuningRangePreference(
    getFloat("tuning_low_cents", Float.NaN),
    getFloat("tuning_high_cents", Float.NaN),
    getBoolean("tuning_custom", false),
    getFloat("tuning_center_fifth_cents", DefaultM5Cents),
)

private fun SharedPreferences.saveTuningRange(range: TuningRangePreference) {
    edit().putFloat("tuning_low_cents", range.low)
        .putFloat("tuning_high_cents", range.high)
        .putBoolean("tuning_custom", range.selected)
        .putFloat("tuning_center_fifth_cents", range.centerFifthCents)
        .apply()
}

@Composable
private fun JammerApp() {
    val context = LocalContext.current
    val activityIntent = (context as? ComponentActivity)?.intent
    val audioEngine = remember(context) { JammerAudioEngine.create(context.applicationContext) }
    // The two output choices (the synthesizer and the MIDI destination) outlive
    // every screen: they are made on the menu and heard on the button-field.
    val outputs = remember(context, audioEngine) {
        audioEngine?.let { JammerOutputs(context.applicationContext, it, activityIntent) }
    }
    // Score's Android USB-MIDI transport shares the same app-wide lifetime as
    // `outputs`: switching from Connect to Play or entering the button-field
    // must never dispose an active USB Score session.
    val scoreUsbTransport = remember(context, audioEngine, outputs) {
        if (BuildConfig.SCORE_PAIRING_ENABLED && audioEngine != null) {
            context.applicationContext.getSystemService(android.media.midi.MidiManager::class.java)?.let { manager ->
                ScoreUsbMidiTransport(
                    midiManager = manager,
                    engine = audioEngine,
                    releaseExternalMidiPeripheralPort = { outputs?.releaseUsbPeripheralPortForScore() == true },
                )
            }
        } else null
    }
    val motionSample = remember { JammerMotionSampleHolder() }
    val motionAxis = remember(audioEngine) {
        audioEngine?.let { engine ->
            val preferences = context.getSharedPreferences("instrument-calibration", Context.MODE_PRIVATE)
            MotionAxisState(
                JammerAudioEngineMotionAxisPort(engine),
                preferences.tuningRange(),
                preferences::saveTuningRange,
            )
        }
    }
    // Blue Axis haptics live entirely here in the UI: the Vibrator is an OS
    // service the kernel must never see. Rust owns the tilt-to-position math,
    // the tuning bend, and the decision that the cue applies; this runs the
    // motor while the kernel says so.
    val blueAxisHaptics = remember(context) {
        JammerBlueAxisHaptics(vibrator = context.blueAxisVibrator())
    }
    var pinStage by remember { mutableStateOf(false) }
    val navigation = remember(context) {
        JammerNavigation(
            playModePort = PlayModePort { active ->
                (context as? MainActivity)?.setInstrumentWindowPolicy(active)
            },
            stagePlayPort = StagePlayPort { active ->
                if (!active || pinStage) (context as? MainActivity)?.setStagePinning(active)
            },
        )
    }
    var appMode by remember { mutableStateOf<AppMode>(navigation.mode) }
    DisposableEffect(navigation) {
        onDispose { navigation.playMode.close() }
    }
    val runAudioSmoke = activityIntent?.getBooleanExtra(AudioSmokeIntentExtra, false) == true
    BackHandler {
        if (navigation.playMode.isActive) {
            navigation.back()
            return@BackHandler
        }
        if (GameFeature.standalone) {
            (context as? ComponentActivity)?.finish()
            return@BackHandler
        }
        navigation.back()
        appMode = navigation.mode
        if (appMode == AppMode.Exit) {
            (context as? ComponentActivity)?.finish()
        }
    }
    LaunchedEffect(audioEngine, runAudioSmoke) {
        if (runAudioSmoke) {
            // The engine makes no synthesizer's sound; the smoke check is that its library loaded,
            // its entry points registered and its output stream started.
            Log.i(AudioSmokeLogTag, "JammerAudioSmoke engine_started=${audioEngine?.start() == true}")
        }
    }
    LaunchedEffect(activityIntent, audioEngine) {
        if (activityIntent != null) {
            maybeStartJammerDebugBridge(activityIntent, audioEngine)
        }
    }
    DisposableEffect(outputs, scoreUsbTransport) {
        outputs?.isUsbPeripheralReservedByScore = { scoreUsbTransport?.isWatching == true }
        onDispose {
            outputs?.isUsbPeripheralReservedByScore = { false }
        }
    }
    DisposableEffect(context, audioEngine, motionSample) {
        val lifecycle = (context as? LifecycleOwner)?.lifecycle
        val sensorManager = context.applicationContext.getSystemService(SensorManager::class.java)
        val rotationSensor = sensorManager?.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR)
            ?: sensorManager?.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR)
        val quaternion = FloatArray(4)
        val sensorListener = object : SensorEventListener {
            override fun onSensorChanged(event: SensorEvent) {
                if (event.sensor.type != Sensor.TYPE_GAME_ROTATION_VECTOR && event.sensor.type != Sensor.TYPE_ROTATION_VECTOR) {
                    return
                }
                SensorManager.getQuaternionFromVector(quaternion, event.values)
                motionSample.updateQuaternion(event.timestamp, quaternion, context.screenQuarterTurns())
                audioEngine?.submitMotionSample(motionSample)
                audioEngine?.realtimeMotionSnapshotJson()?.let {
                    JammerRealtimeOutputRegistry.current()?.updateMotion(it)
                }
                // Vibrate while the kernel says a Blue Note is held with the
                // Blue Axis at a just-intonation landing. Pure UI concern.
                audioEngine?.let { blueAxisHaptics.onCue(it.blueAxisConsonanceCue(), event.timestamp) }
            }

            override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit
        }
        fun invalidateMotionSample() {
            motionSample.invalidate()
            audioEngine?.submitMotionSample(motionSample)
            blueAxisHaptics.stop()
        }
        fun registerMotionSensor() {
            if (sensorManager != null && rotationSensor != null) {
                val registered = sensorManager.registerListener(
                    sensorListener,
                    rotationSensor,
                    SensorManager.SENSOR_DELAY_GAME,
                )
                Log.i(MotionLogTag, "motion sensor type=${rotationSensor.type} registered=$registered")
            } else {
                invalidateMotionSample()
                Log.i(MotionLogTag, "motion sensor unavailable")
            }
        }
        fun unregisterMotionSensor() {
            sensorManager?.unregisterListener(sensorListener)
            invalidateMotionSample()
        }
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_RESUME -> {
                    val started = audioEngine?.start()
                    if (scoreUsbTransport?.isWatching == true) {
                        outputs?.releaseUsbPeripheralPortForScore()
                    }
                    outputs?.resume()
                    if (started == false) outputs?.soundOutputFailed()
                    scoreUsbTransport?.reprobeIfWatching()
                    registerMotionSensor()
                }
                Lifecycle.Event.ON_PAUSE,
                Lifecycle.Event.ON_STOP -> {
                    JammerRealtimeOutputRegistry.current()?.reset("lifecycle-${event.name.lowercase()}")
                    unregisterMotionSensor()
                    // Each receiver is sent the release of what it holds
                    // before the engine that states those releases stops.
                    outputs?.suspend()
                    audioEngine?.stop()
                }
                else -> Unit
            }
        }
        val started = audioEngine?.start()
        outputs?.resume()
        if (started == false) outputs?.soundOutputFailed()
        registerMotionSensor()
        lifecycle?.addObserver(observer)
        onDispose {
            JammerRealtimeOutputRegistry.current()?.reset("sensor-dispose")
            lifecycle?.removeObserver(observer)
            unregisterMotionSensor()
            // Stop the debug bridge before destroying the engine so its worker
            // threads stop issuing native calls against a handle about to be
            // freed; the engine lock makes any straggler fail safely.
            stopJammerDebugBridge()
            scoreUsbTransport?.stopWatching()
            outputs?.close()
            audioEngine?.stop()
            audioEngine?.destroy()
        }
    }
    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(PlateBackgroundColor)
    ) {
        if (GameFeature.standalone) {
            GameFeature.Screen(audioEngine) { (context as? ComponentActivity)?.finish() }
            return@Box
        }
        when (appMode) {
            AppMode.Menu -> JammerMenu(
                motionAxisContent = motionAxis?.let { state ->
                    {
                        MotionAxisControl(
                            state,
                            sliderModifier = Modifier.systemGestureExclusion(),
                            liveTilt = { tuningPreviewTilt(motionSample) },
                        )
                    }
                },
                outputs = outputs,
                audioEngine = audioEngine,
                scoreUsbTransport = scoreUsbTransport,
                onSynthScreen = { navigation.openSynthScreen(); appMode = navigation.mode },
                onPlay = {
                    navigation.openPlay()
                    appMode = navigation.mode
                },
                onStagePlay = {
                    pinStage = false
                    navigation.prepareStagePlay()
                    appMode = navigation.mode
                },
                onExit = {
                    (context as? ComponentActivity)?.finish()
                },
            )
            AppMode.StageSetup, AppMode.StageFinish -> AndroidStagePlayScreen(
                finishing = appMode == AppMode.StageFinish,
                pinStage = pinStage,
                onPinStageChange = { pinStage = it },
                onHome = { navigation.leaveStagePage(); appMode = navigation.mode },
                onStart = { navigation.startStagePlay(); appMode = navigation.mode },
            )
            AppMode.Play -> JammerScaffoldField(audioEngine = audioEngine, onShiftModeChanged = navigation::onShiftModeChanged, onHome = { navigation.returnToMenuFromShift(); appMode = navigation.mode })
            AppMode.SynthScreen -> SynthScreenPage(outputs = outputs, audioEngine = audioEngine, onShiftModeChanged = navigation::onShiftModeChanged, onHome = { navigation.returnToMenuFromShift(); appMode = navigation.mode })
            AppMode.Exit -> Unit
        }
    }
}

private fun Context.screenQuarterTurns(): Int {
    @Suppress("DEPRECATION")
    val rotation = (this as? ComponentActivity)
        ?.windowManager
        ?.defaultDisplay
        ?.rotation
    return when (rotation) {
        Surface.ROTATION_90 -> 1
        Surface.ROTATION_180 -> 2
        Surface.ROTATION_270 -> 3
        else -> 0
    }
}

/** The device vibrator, via VibratorManager on API 31+ (older path below). */
private fun Context.blueAxisVibrator(): Vibrator? =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        getSystemService(VibratorManager::class.java)?.defaultVibrator
    } else {
        @Suppress("DEPRECATION")
        getSystemService(Vibrator::class.java)
    }

@Composable
private fun JammerMenu(
    motionAxisContent: (@Composable () -> Unit)?,
    outputs: JammerOutputs?,
    audioEngine: JammerAudioEngine?,
    scoreUsbTransport: ScoreUsbMidiTransport?,
    onPlay: () -> Unit,
    onStagePlay: () -> Unit,
    onSynthScreen: () -> Unit,
    onExit: () -> Unit,
) {
    val context = LocalContext.current
    var calibration by remember(context, displayCalibrationKey()) { mutableStateOf(InstrumentCalibration.load(context)) }
    var calibrating by remember { mutableStateOf(false) }
    val menu = JammerMenuState(
        fingerWidthMm = calibration.fingerWidthMm,
        mirrored = calibration.mirrored,
        openSourceNotices = JammerAboutNotices.Android,
        appVersion = "Version ${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})",
        scoreUsbPort = if (BuildConfig.SCORE_PAIRING_ENABLED && audioEngine != null) {
            JammerAudioEngineScoreUsbPort(audioEngine)
        } else null,
    )
    JammerMenuContent(
        state = outputs?.let { menu.withMidiChoices(it.midiState) } ?: menu,
        actions = JammerMenuActions(
            play = onPlay,
            stagePlay = onStagePlay,
            exit = onExit,
            fitHand = { calibrating = !calibrating },
            mirror = { mirrored -> calibration = calibration.copy(mirrored = mirrored).also { it.save(context) } },
            chooseSynthesizer = { outputs?.chooseSynth(it) },
            choosePreset = { preset -> outputs?.synthState?.chosen?.let { outputs.chooseSynth(it, preset.toInt()) } },
            openSynthesizerScreen = onSynthScreen,
            scanMidiDevices = { outputs?.scanMidiDevices() },
            chooseMidiDestination = { outputs?.chooseMidiDestination(it) },
            chooseReceivingSynth = { outputs?.chooseMidiReceivingSynth(it.ifEmpty { null }) },
            chooseMidiRoute = { outputs?.chooseMidiRoute(it) },
        ),
        calibrationContent = if (calibrating) {
            {
                FingertipWidthPress(
                    pxPerMm = calibration.pxPerMm,
                    standardWidthMm = UniversalDefaults.fingertipWidthMm,
                    minimumWidthMm = UniversalDefaults.fingertipWidthMinMm,
                    maximumWidthMm = UniversalDefaults.fingertipWidthMaxMm,
                    canMeasure = context.packageManager.hasSystemFeature(PackageManager.FEATURE_TOUCHSCREEN_MULTITOUCH),
                ) { width ->
                    calibration = calibration.copy(fingerWidthMm = width, measured = true).also { it.save(context) }
                    calibrating = false
                }
            }
        } else null,
        synthesizerContent = {
            outputs?.let { JammerSynthesizerChoices(it, onSynthScreen) }
        },
        scoreSectionContent = if (BuildConfig.SCORE_PAIRING_ENABLED && audioEngine != null) {
            {
                ScoreUsbSection(audioEngine, scoreUsbTransport)
            }
        } else null,
        externalMidiLeadingContent = {
            val usbState = rememberAndroidExternalUsbState()
            val openUsbSettings = remember(context) { context.androidUsbSettingsActionOrNull() }
            AndroidExternalMidiSection(
                state = usbState,
                onOpenUsbSettings = openUsbSettings,
                modifier = Modifier.padding(top = 4.dp),
            )
        },
        motionAxisContent = motionAxisContent,
    )
}

/** Sample only while the meter is visible, on the same thread as the sensor listener. */
@Composable
private fun tuningPreviewTilt(sample: JammerMotionSampleHolder): Float? {
    val tilt by produceState<Float?>(null, sample) {
        val preview = TuningTiltPreview()
        while (true) {
            value = preview.read(sample, SystemClock.elapsedRealtimeNanos())
            delay(33)
        }
    }
    return tilt
}

internal enum class ScorePanel { Idle, Discovering, Connected }

internal fun scorePanel(state: String?, pairingRequested: Boolean = false): ScorePanel = when (state) {
    "connecting", "waiting_for_staff", "ready" -> ScorePanel.Connected
    else -> if (pairingRequested) ScorePanel.Discovering else ScorePanel.Idle
}

/**
 * The USB | Wi-Fi segmented control and diagnostics, wired to
 * [ScoreUsbMidiTransport] on Android: choosing USB
 * starts watching for the "USB Peripheral Port" device (releasing Jammer's
 * own External MIDI hold on port 0 first) and opens the live
 * `Destination::UsbMidi` session; choosing Wi-Fi stops watching and shows
 * [ScorePairing] below to open its own socket. Never both at once, matching
 * the zero-silent-fallback contract.
 */
@Composable
private fun ScoreUsbSection(engine: JammerAudioEngine, transport: ScoreUsbMidiTransport?) {
    val context = LocalContext.current
    val port = remember(engine) { JammerAudioEngineScoreUsbPort(engine) }
    val (snapshot, applyUsbEvent) = rememberUsbTransportSnapshot(port)
    ScoreUsbTransportSection(
        snapshot = snapshot,
        deviceLabel = "MeloPresto Score",
        onSelectUsb = {
            applyUsbEvent("""{"event":"SelectUsb"}""")
            transport?.startWatching()
        },
        onSelectWifi = {
            transport?.stopWatching()
            applyUsbEvent("""{"event":"SelectWifi"}""")
        },
        onRetryUsb = {
            applyUsbEvent("""{"event":"RetryUsb"}""")
            transport?.retryAttach()
        },
        onCheckAgain = {
            applyUsbEvent("""{"event":"CheckAgain"}""")
            if (snapshot.selectedTransport == SelectedTransportUi.Usb) {
                transport?.retryAttach()
            }
        },
        onOpenUsbSettings = {
            // Android has no stable, OEM-independent deep link straight to
            // USB Preferences; General Settings is the honest fallback
            // rather than claiming a one-tap jump that may not exist on
            // every device — never offer a button that does nothing.
            runCatching {
                context.startActivity(
                    android.content.Intent(android.provider.Settings.ACTION_SETTINGS)
                        .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK),
                )
            }
        },
        modifier = Modifier.padding(top = 4.dp).testTag("score.usb.section"),
    )
    // Wi-Fi pairing stays hidden while USB is the selected transport: choosing
    // USB already starts the USB-MIDI session, so offering Wi-Fi pairing
    // underneath would invite two transports at once.
    if (snapshot.selectedTransport != SelectedTransportUi.Usb) {
        ScorePairing(engine)
    }
}

/** Secured native Score link. Invitations and codes never enter Logcat. */
@Composable
private fun ScorePairing(engine: JammerAudioEngine) {
    // Reading the local sender status lets a returning player disconnect without browsing again.
    fun status() = engine.scorePairStatus()?.let { JSONObject(it) }
    var report by remember(engine) { mutableStateOf(status()) }
    var pairing by remember(engine) { mutableStateOf(false) }
    val message = report?.optString("message") ?: ScoreLinkStrings.noPhoneAudio
    val disconnect = {
        engine.closeScorePair()
        report = status()
        pairing = false
    }
    when (scorePanel(report?.optString("state"), pairing)) {
        ScorePanel.Idle -> {
            Button(
                onClick = { pairing = true },
                modifier = Modifier.padding(top = 8.dp).heightIn(min = 44.dp),
            ) { Text(ScoreLinkStrings.pairingTitle) }
            if (report?.optString("state") == "error") Text(message, color = JammerPalette.Rosewood)
            return
        }
        ScorePanel.Connected -> {
            LaunchedEffect(engine) {
                while (true) {
                    delay(500)
                    report = status()
                }
            }
            Text(message, color = JammerPalette.Rosewood)
            Button(onClick = disconnect) { Text(ScoreLinkStrings.disconnect) }
            return
        }
        ScorePanel.Discovering -> Unit
    }
    val context = LocalContext.current
    var computers by remember { mutableStateOf(emptyList<ScoreBonjourDiscovery.Computer>()) }
    var discoveryMessage by remember { mutableStateOf(ScoreLinkStrings.discoveryLooking) }
    var selected by remember { mutableStateOf<ScoreBonjourDiscovery.Computer?>(null) }
    var codeConfirmed by remember { mutableStateOf(false) }
    var token by remember { mutableStateOf("") }
    var localError by remember { mutableStateOf<String?>(null) }
    DisposableEffect(context) {
        val browser = ScoreBonjourDiscovery(context.applicationContext) { found, status ->
            computers = found
            discoveryMessage = status
            if (selected !in found) {
                selected = null
                codeConfirmed = false
            }
        }
        onDispose { browser.close() }
    }
    Text(discoveryMessage, color = JammerPalette.Rosewood)
    OutputDropdown(
        label = ScoreLinkStrings.discoveredComputersLabel,
        options = computers,
        selected = selected,
        optionLabel = { it.name },
        emptyLabel = ScoreLinkStrings.chooseComputer,
        enabled = computers.isNotEmpty(),
        onChoose = { computer ->
            selected = computer
            codeConfirmed = false
            localError = null
        },
    )
    selected?.let { computer ->
        val code = computer.pairingCode
        Text(
            if (code == null) ScoreLinkStrings.pairingCodeUnavailable
            else ScoreLinkStrings.computerShowsCode(code),
            color = JammerPalette.Rosewood,
        )
        Button(
            enabled = code != null && !codeConfirmed,
            onClick = { codeConfirmed = true },
        ) { Text(ScoreLinkStrings.confirmCode) }
    }
    OutlinedTextField(
        value = token,
        onValueChange = { if (it.length <= 28000) token = it; localError = null },
        label = { Text(ScoreLinkStrings.invitationLabel) },
        singleLine = true,
        visualTransformation = PasswordVisualTransformation(),
    )
    Row {
        Button(enabled = token.isNotBlank() && (selected == null || codeConfirmed), onClick = {
            val candidate = token.trim()
            token = ""
            val decoded = runCatching {
                android.util.Base64.decode(candidate, android.util.Base64.URL_SAFE or android.util.Base64.NO_WRAP)
                    .toString(Charsets.UTF_8)
            }.getOrNull()
            val expectedCode = selected?.pairingCode
            if (decoded == null) {
                localError = ScoreLinkStrings.invalidInvitation
            } else if (expectedCode != null &&
                runCatching { JSONObject(decoded).optString("pairing_code") }.getOrNull() != expectedCode
            ) {
                localError = ScoreLinkStrings.pairingCodeMismatch
            } else {
                // The invitation carries Score’s bound LAN endpoint. Never substitute an NSD address.
                report = engine.pairScore(decoded)?.let { JSONObject(it) }
                localError = if (report == null) ScoreLinkStrings.noPhoneAudio else null
                pairing = report == null
            }
        }) { Text(ScoreLinkStrings.pair) }
        Button(onClick = disconnect) { Text(ScoreLinkStrings.disconnect) }
    }
    Text(localError ?: message, color = JammerPalette.Rosewood)
}

@Composable
internal fun JammerScaffoldField(
    audioEngine: JammerAudioEngine?,
    calibration: InstrumentCalibration? = null,
    inputEnabled: Boolean = true,
    allowReferenceShift: Boolean = true,
    tuningCommands: List<InstrumentTuningCommand> = emptyList(),
    viewportNGen:Int=0,
    viewportOctave:Int=0,
    onShiftModeChanged: (Boolean) -> Unit = {},
    onHome: () -> Unit,
) {
    var paneSize by remember { mutableStateOf(IntSize.Zero) }
    val density = LocalDensity.current
    val instrumentContext = LocalContext.current
    val calibrationKey = displayCalibrationKey()
    val actualCalibration = calibration ?: remember(instrumentContext, calibrationKey) {InstrumentCalibration.load(instrumentContext)}
    val pxPerMm = actualCalibration.pxPerMm
    val layout = remember(paneSize, actualCalibration,viewportNGen,viewportOctave) {
        buildJammerLayout(paneSize, actualCalibration,viewportNGen,viewportOctave)
    }
    val drawCells = remember(layout) {
        layout.cells.map { cell ->
            JammerFieldDrawCell(
                nPer = cell.nPer,
                nGen = cell.nGen,
                center = cell.center,
                diameterPx = cell.buttonDiameterPx,
                path = cell.buttonPath,
                shadowPath = cell.buttonShadowPath,
                label = cell.label,
                diatonic = cell.isDiatonic,
                note2032 = cell.note2032,
            )
        }
    }
    DebugFieldRowReport(layout, paneSize, { layout.cells.map { it.center.y } }, { layout.cells.firstOrNull()?.buttonDiameterPx })
    val viewportLabel=remember(layout.layoutJson){if(layout.layoutJson.isEmpty())"selected note" else JSONObject(layout.layoutJson).getJSONObject("anchor").getString("label")}
    val noteState = remember { PointerNoteState() }
    val shiftController = remember { ShiftCommandController() }
    var activeNotes by remember { mutableStateOf<Set<Int>>(emptySet()) }
    var shiftActive by remember { mutableStateOf(false) }
    var pendingTuningPreset by remember { mutableStateOf<Int?>(null) }
    // The name of the pitch each note-button sounds, while the jammist chooses
    // a key by name (Shift, then Do0); null at every other time.
    var pitchLabels by remember { mutableStateOf<Map<JammerButton, String>?>(null) }
    // The Volume and touch handlers outlive a recomposition, so they read the
    // layout now on screen through this.
    val currentLayout by rememberUpdatedState(layout)
    val currentOnShiftModeChanged by rememberUpdatedState(onShiftModeChanged)
    DisposableEffect(layout.layoutJson,audioEngine) {
        onDispose {
            // A viewport/size change releases real voices through the normal
            // captured NoteOff path and suppresses held fingers until release.
            val changes=noteState.cancelForLifecycle()
            val captured=inputEventClock.now()
            changes.noteOffs.forEach {note->audioEngine?.noteOff2032(note,captured);JammerRealtimeOutputRegistry.current()?.noteOff2032(note)}
            shiftController.onLifecycleReset();audioEngine?.setShiftActive(false)
            currentOnShiftModeChanged(false)
            activeNotes=emptySet();shiftActive=false;pitchLabels=null
        }
    }
    val currentInputEnabled by rememberUpdatedState(inputEnabled)
    val currentAllowReferenceShift by rememberUpdatedState(allowReferenceShift)
    val currentOnHome by rememberUpdatedState(onHome)
    val context = instrumentContext
    val mainActivity = context as? MainActivity
    fun publishShiftActive() {
        val active = shiftController.isShiftActive
        audioEngine?.setShiftActive(active)
        currentOnShiftModeChanged(active)
        shiftActive = active
        pendingTuningPreset = shiftController.pendingPresetIndex
        // The names are read once, at the Do0 tap, and stay as they are until
        // Volume is released: they name the pitches before the change.
        if (!shiftController.showsPitchNames) {
            pitchLabels = null
        } else if (pitchLabels == null) {
            pitchLabels = audioEngine?.notePitchLabels(currentLayout.cells.map { JammerButton(it.nPer, it.nGen) })
        }
    }
    fun applyShiftEffects(effects: ShiftEffects,capturedNs:Long=inputEventClock.now()) {
        effects.tuningPreset?.let { index ->
            val queued = audioEngine?.selectTuningPreset(index,capturedNs) == true
            Log.i(ShiftLogTag, "prepared state queued=$queued index=$index")
        }
        effects.transposeReference?.let { delta ->
            val queued = audioEngine?.transposeReferenceByLatticeInterval(delta,capturedNs) == true
            Log.i(ShiftLogTag, "transpose queued=$queued nPer=${delta.nPer} nGen=${delta.nGen}")
        }
        if (effects.reconcileAllOff) {
            val noteChanges = noteState.allOff()
            for (note in noteChanges.noteOffs) {
                audioEngine?.noteOff2032(note,capturedNs)
                JammerRealtimeOutputRegistry.current()?.noteOff2032(note)
            }
            activeNotes = emptySet()
            Log.i(ShiftLogTag, "reconcile captured releases=${noteChanges.noteOffs.size}")
        }
        publishShiftActive()
        if (effects.returnHome) {
            audioEngine?.silenceNow()
            JammerRealtimeOutputRegistry.current()?.reset("shift-ti0-home")
            currentOnHome()
        }
    }
    val errorPaint = remember(density) {
        Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = JammerPalette.Bone.toArgb()
            textAlign = Paint.Align.CENTER
            textSize = with(density) { 14.sp.toPx() }
        }
    }
    DisposableEffect(context, noteState, audioEngine, shiftController, mainActivity) {
        val lifecycle = (context as? LifecycleOwner)?.lifecycle
        fun resetForLifecycle() {
            shiftController.onLifecycleReset()
            noteState.cancelForLifecycle()
            audioEngine?.setShiftActive(false)
            currentOnShiftModeChanged(false)
            pitchLabels = null
            audioEngine?.allOff()
            activeNotes = emptySet()
            shiftActive = false
            JammerRealtimeOutputRegistry.current()?.reset("instrument-lifecycle")
        }
        mainActivity?.shiftRockerHandler = handler@{ key, pressed, capturedNs ->
            if (!currentInputEnabled || !currentAllowReferenceShift) return@handler true
            val effects = shiftController.onRockerChanged(key, pressed, noteState)
            Log.i(ShiftLogTag, "rocker key=$key pressed=$pressed active=${shiftController.isShiftActive}")
            applyShiftEffects(effects,capturedNs)
            true
        }
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_PAUSE,
                Lifecycle.Event.ON_STOP -> resetForLifecycle()
                else -> Unit
            }
        }
        lifecycle?.addObserver(observer)
        onDispose {
            mainActivity?.shiftRockerHandler = null
            lifecycle?.removeObserver(observer)
            resetForLifecycle()
        }
    }

    LaunchedEffect(inputEnabled) {
        if (!inputEnabled) {noteState.cancelForLifecycle();shiftController.onLifecycleReset();activeNotes=emptySet();shiftActive=false;pitchLabels=null}
    }
    val touchModifier = if (layout.error == null && layout.layoutJson.isNotEmpty()) {
        Modifier.pointerInput(layout.layoutJson) {
            awaitPointerEventScope {
                while (true) {
                    val event = awaitPointerEvent()
                    var changed = false
                    for (change in event.changes) {
                        // Map the original Android event time into the connection's
                        // monotonic domain; do not timestamp after hit testing.
                        val capturedNs = inputEventClock.capture(change.uptimeMillis)
                        if (!currentInputEnabled) {change.consume();continue}
                        val pointerId = change.id.value
                        val suppressOrdinaryTouch =
                            shiftController.isShiftActive || shiftController.shouldSuppressOrdinaryTouch(pointerId)
                        val noteChanges = if (change.pressed && suppressOrdinaryTouch) {
                            val hitButton = layout.hitButton(change.position)
                                ?.takeIf { fieldContains(paneSize, change.position) }
                            val shiftButton = hitButton
                                ?.let { button -> audioEngine?.shiftDeltaFromDo0(button)?.let { delta ->
                                    ShiftCommandButton(delta, isTi0 = layout.cellForButton(button)?.label == "Ti₀")
                                } }
                            applyShiftEffects(shiftController.onShiftTouch(pointerId, shiftButton))
                            val hasShiftButton = shiftButton != null
                            Log.i(
                                ShiftLogTag,
                                "touch pointer=$pointerId active=${shiftController.isShiftActive} button=$hasShiftButton",
                            )
                            publishShiftActive()
                            NoteChanges()
                        } else if (change.pressed) {
                            noteState.replacePointer(pointerId, if (fieldContains(paneSize, change.position)) layout.hitNotes(change.position) else emptySet())
                        } else {
                            val releasedNotes = noteState.releasePointer(pointerId)
                            applyShiftEffects(shiftController.onPointerReleased(pointerId))
                            publishShiftActive()
                            releasedNotes
                        }
                        if (
                            noteChanges.noteOns.isNotEmpty() ||
                            noteChanges.noteOffs.isNotEmpty() ||
                            noteChanges.allOff
                        ) {
                            for (note in noteChanges.noteOffs) {
                                audioEngine?.noteOff2032(note, capturedNs)
                                JammerRealtimeOutputRegistry.current()?.noteOff2032(note)
                            }
                            if (noteChanges.allOff) {
                                audioEngine?.allOff()
                            }
                            for (note in noteChanges.noteOns) {
                                audioEngine?.noteOn2032(note, 0.9f, capturedNs)
                                JammerRealtimeOutputRegistry.current()?.noteOn2032(note, 0.9f)
                            }
                            changed = true
                        }
                        change.consume()
                    }
                    if (changed) {
                        activeNotes = noteState.activeNotes()
                    }
                }
            }
        }
    } else {
        Modifier
    }
    val pitchNameForCell: ((Int, Int) -> String?)? = remember(pitchLabels) {
        val shown = pitchLabels
        if (shown == null) null else { nPer: Int, nGen: Int -> shown[JammerButton(nPer, nGen)] }
    }

    Column(Modifier.fillMaxSize()) {
    if(tuningCommands.isNotEmpty()) {
        Row(Modifier.fillMaxWidth().height(88.dp).horizontalScroll(rememberScrollState())) {
            tuningCommands.forEach { command ->
                val tuning=remember(command.tuningJson){JSONObject(command.tuningJson)}
                val detail=remember(command.tuningJson){
                    fun number(key:String)=String.format(Locale.ROOT,"%.3f",tuning.getDouble(key)).trimEnd('0').trimEnd('.')
                    "Period ${number("period_cents")} · Generator ${number("generator_cents")} cents\nRe0 ${number("reference_tone_hz")} Hz · Diamond ${number("tone_diamond_x")}, ${number("tone_diamond_y")}"
                }
                Button(enabled=inputEnabled && shiftActive,onClick={applyShiftEffects(shiftController.onPresetSelection(command.index))},modifier=Modifier.padding(horizontal=4.dp).width(300.dp).height(84.dp)
                    .semantics {contentDescription="Shift preset ${command.index+1}: ${command.label}. $detail"}) {
                    val prefix=if(shiftActive && pendingTuningPreset==command.index)"Release Volume: " else "${command.index+1}. "
                    Text("$prefix${command.label}\n$detail",fontSize=11.sp)
                }
            }
        }
    }
    Box(Modifier.weight(1f).fillMaxWidth().clipToBounds()
        .semantics { contentDescription = "MeloPresto button field; ${viewportLabel} at center" }
        .then(touchModifier).onSizeChanged { paneSize = it }) {
    if (layout.error == null) {
        JammerFieldCanvas(
            cells = drawCells,
            activeNotes = activeNotes,
            pitchNameForCell = pitchNameForCell,
            shiftActive = shiftActive,
        )
    } else {
        Canvas(Modifier.fillMaxSize()) {
            drawContext.canvas.nativeCanvas.drawText(layout.error, size.width * 0.5f, size.height * 0.5f, errorPaint)
        }
    }
    // Expose the visible Kernel note locations to accessibility exploration.
    // Touches still use the parent field's original contact and Shift handlers.
    for(cell in layout.cells)if(cell.center.x>=0 && cell.center.x<paneSize.width && cell.center.y>=0 && cell.center.y<paneSize.height) {
        Box(Modifier.offset {IntOffset((cell.center.x-cell.buttonDiameterPx/2).roundToInt(),(cell.center.y-cell.buttonDiameterPx/2).roundToInt())}
            .size(with(density){cell.buttonDiameterPx.toDp()})
            .semantics {contentDescription=NoteButtonLabels.description(cell.label,pitchLabels?.get(JammerButton(cell.nPer,cell.nGen)))})
    }
    }
    }
}

internal data class JammerLayout(
    val cells: List<JammerCell> = emptyList(),
    val layoutJson: String = "",
    val error: String? = null,
    /**
     * How the Kernel's contours are fitted inside the pane. Cells are drawn
     * fitted, so a touch is mapped back to the Kernel's own pane before it is
     * hit tested.
     */
    val fit: FieldFit? = null,
) {
    private fun kernelX(position: Offset): Double = fit?.kernelX(position.x.toDouble()) ?: position.x.toDouble()

    private fun kernelY(position: Offset): Double = fit?.kernelY(position.y.toDouble()) ?: position.y.toDouble()

    fun hitNotes(position: Offset): Set<Int> {
        if (layoutJson.isEmpty()) {
            return emptySet()
        }
        return try {
            val hitsJson = whobawiTouchHitsJson(
                layoutJson = layoutJson,
                x = kernelX(position),
                y = kernelY(position),
            )
            parseHitNotes(JSONArray(hitsJson))
        } catch (_: Throwable) {
            emptySet()
        }
    }

    fun hitButton(position: Offset): JammerButton? {
        if (layoutJson.isEmpty()) {
            return null
        }
        return try {
            val hitsJson = whobawiTouchHitsJson(
                layoutJson = layoutJson,
                x = kernelX(position),
                y = kernelY(position),
            )
            parseHitButtons(JSONArray(hitsJson)).firstOrNull()
        } catch (_: Throwable) {
            null
        }
    }

    fun cellForButton(button: JammerButton): JammerCell? =
        cells.firstOrNull { it.nPer == button.nPer && it.nGen == button.nGen }
}

data class JammerButton(
    val nPer: Int,
    val nGen: Int,
)

private val inputEventClock by lazy {InputEventClock(System::nanoTime,android.os.SystemClock::uptimeMillis)}

internal data class JammerCell(
    val nPer: Int,
    val nGen: Int,
    val center: Offset,
    val buttonDiameterPx: Float,
    val buttonPath: Path,
    val buttonShadowPath: Path,
    val label: String,
    val isDiatonic: Boolean,
    /** The 2032 note number, or null where the 2032 note table holds no note. */
    val note2032: Int?,
)

private const val NotePack = "melo-canonical-solfa"
private const val AudioSmokeIntentExtra = "org.melopresto.jammer.AUDIO_SMOKE"
private const val AudioSmokeLogTag = "JammerAudioSmoke"
private const val ShiftLogTag = "JammerShift"
private const val MotionLogTag = "JammerMotion"
private const val ButtonShadowOffsetX = 1.6f
private const val ButtonShadowOffsetY = 2.3f

private val PlateBackgroundColor = JammerPalette.BrassBright

internal fun buildJammerLayout(paneSize: IntSize, calibration: InstrumentCalibration,viewportNGen:Int,viewportOctave:Int): JammerLayout {
    if (paneSize.width <= 0 || paneSize.height <= 0) {
        return JammerLayout()
    }

    return try {
        val layoutJson = whobawiPaneLayoutJson(
            width = paneSize.width.toDouble(),
            height = paneSize.height.toDouble(),
            pxPerMm = calibration.pxPerMm,
            fingerWidthMm = calibration.fingerWidthMm,
            mirrored = calibration.mirrored,
            anchorNGen=viewportNGen,
            anchorOctave=viewportOctave,
        )
        val pane = JSONObject(layoutJson)
        val source = pane.getJSONArray("cells")
        // The Kernel lays out rows up to and past the pane's edges. Fit the
        // contours inside the pane, as the shared field does, so that the
        // outermost buttons are drawn whole.
        val contours = List(source.length()) { source.getJSONObject(it).getJSONArray("button_vertices").toOffsets() }
        val fit = FieldFit(paneSize, contours)
        val activeButtonDiameterPx = pane.getDouble("active_diameter_px").toFloat() * fit.scale
        val cells = parseCells(source, contours, fit, activeButtonDiameterPx)
        JammerLayout(cells = cells, layoutJson = layoutJson, fit = fit)
    } catch (error: Throwable) {
        // A Kernel refusal shows its message alone, without the binding's
        // field names (`MeloApiException.Api.text`).
        JammerLayout(error = (error as? MeloApiException.Api)?.text ?: error.message ?: "Rust layout unavailable")
    }
}

internal fun activeButtonDiameterPx(requestJson: JSONObject, pxPerMm: Double): Float =
    (requestJson.getJSONObject("field").getDouble("active_diameter_mm") * pxPerMm).toFloat()

private fun parseHitNotes(hitsJson: JSONArray): Set<Int> {
    val notes = mutableSetOf<Int>()
    for (index in 0 until hitsJson.length()) {
        val latticePoint = hitsJson.getJSONObject(index).latticeButton()
        val note = dtf0NoteForPeriodGenerator(
            nPer = latticePoint.nPer,
            nGen = latticePoint.nGen,
        )
        if (note != null) {
            notes += note.toInt()
        }
    }
    return notes
}

private fun parseHitButtons(hitsJson: JSONArray): List<JammerButton> {
    val buttons = ArrayList<JammerButton>(hitsJson.length())
    for (index in 0 until hitsJson.length()) {
        buttons += hitsJson.getJSONObject(index).latticeButton()
    }
    return buttons
}

private fun JSONObject.latticeButton(): JammerButton {
    val latticePoint = getJSONObject("lattice_point")
    return JammerButton(
        nPer = latticePoint.getInt("nPer"),
        nGen = latticePoint.getInt("nGen"),
    )
}

private fun parseCells(
    cellsJson: JSONArray,
    contours: List<List<Offset>>,
    fit: FieldFit,
    activeButtonDiameterPx: Float,
): List<JammerCell> {
    val cells = ArrayList<JammerCell>(cellsJson.length())
    for (index in 0 until cellsJson.length()) {
        val cellJson = cellsJson.getJSONObject(index)
        val latticePoint = cellJson.getJSONObject("lattice_point")
        val nPer = latticePoint.getInt("nPer")
        val nGen = latticePoint.getInt("nGen")
        val center = fit.display(cellJson.getJSONObject("center").toOffset())
        val vertices = contours[index].map(fit::display)
        val label = noteNameDisplayLabel(nPer, nGen, NotePack)
        cells += JammerCell(
            nPer = nPer,
            nGen = nGen,
            center = center,
            buttonDiameterPx = activeButtonDiameterPx,
            buttonPath = vertices.toPath(),
            buttonShadowPath = vertices.toPath().apply {
                translate(Offset(ButtonShadowOffsetX, ButtonShadowOffsetY))
            },
            label = label,
            isDiatonic = isDiatonic(nGen),
            note2032 = dtf0NoteForPeriodGenerator(nPer, nGen)?.toInt(),
        )
    }
    return cells
}

private fun JSONArray.toOffsets(): List<Offset> = List(length()) { getJSONObject(it).toOffset() }

private fun List<Offset>.toPath(): Path {
    val path = Path()
    for ((index, point) in withIndex()) {
        if (index == 0) {
            path.moveTo(point.x, point.y)
        } else {
            path.lineTo(point.x, point.y)
        }
    }
    path.close()
    return path
}

private fun JSONObject.toOffset(): Offset = Offset(
    x = getDouble("x").toFloat(),
    y = getDouble("y").toFloat(),
)

private fun Int.toShiftRockerKey(): ShiftRockerKey? = when (this) {
    KeyEvent.KEYCODE_VOLUME_UP -> ShiftRockerKey.VolumeUp
    KeyEvent.KEYCODE_VOLUME_DOWN -> ShiftRockerKey.VolumeDown
    else -> null
}
