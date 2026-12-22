// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import androidx.compose.foundation.BorderStroke
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRowDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import kotlin.math.roundToInt
import kotlinx.coroutines.delay

/** One platform-discovered choice. Musical policy is decided by Rust. */
data class JammerMenuOption(val id: String, val label: String)

internal fun fingerWidthLabel(fingerWidthMm: Double): String {
    val rounded = (fingerWidthMm * 10.0).roundToInt() / 10.0
    return "Finger width: $rounded mm"
}

internal object JammerAboutNotices {
    const val Android =
        "MeloPresto™ Jammer uses AndroidX, Jetpack Compose, and Kotlin and kotlinx libraries from the Android Open Source Project and JetBrains and their contributors (Apache-2.0); Java Native Access (Apache-2.0); and the AAP and cmidi2 libraries (MIT). Individual upstream notices remain in force."

    const val Ios =
        "MeloPresto™ Jammer uses Compose Multiplatform, Kotlin, kotlinx, and Skiko libraries from JetBrains and their contributors (Apache-2.0); Skia (BSD-3-Clause); and open-source Rust crates under permissive licenses (Apache-2.0, MIT, MPL-2.0, BSD-3-Clause, and ISC). Individual upstream notices remain in force."

    const val SoundAttribution =
        "MeloPresto Singer uses MeloSinger voice samples recorded by digifishmusic, published on Freesound, and used under a Creative Commons Attribution 4.0 license. No endorsement by the performer or uploader is implied."
}

internal object MidiTabStrings {
    const val heading = "External MIDI"
    const val synthNote = "Built-in and installed synthesizers are in Play → Synthesizer."
    const val scoreNote = "Looking for MeloPresto™ Score? Pair Jammer with Score on the Play tab."
    const val openPlayTab = "Open Play tab"
    const val scan = "Scan for MIDI devices"
    const val bluetoothMidi = "Bluetooth MIDI…"
    const val noDestination = "No MIDI destination is chosen."
    const val androidEmptyHint =
        "Connect a USB MIDI interface or open an app that provides a virtual MIDI port, then scan again."
    const val iosEmptyHint =
        "Connect a USB-C or Lightning MIDI interface, join a Wi-Fi Network MIDI session, open an app with a virtual MIDI port, or pair a Bluetooth MIDI device."

    fun visibleStatus(hasDestination: Boolean, status: String): String? =
        status.takeUnless { it.isBlank() || (!hasDestination && it == noDestination) }
}

@Composable
internal fun MidiStatus(hasDestination: Boolean, status: String) {
    MidiTabStrings.visibleStatus(hasDestination, status)?.let {
        Text(it, color = JammerPalette.Rosewood, fontSize = 14.sp, modifier = Modifier.padding(top = 4.dp).testTag("midi.status"))
    }
}

/** Score's native Network MIDI 2.0 listener defaults to port 5504. */
internal fun scoreNetworkAddress(input: String): String {
    val host = input.trim()
    return when {
        host.isEmpty() -> ""
        host.startsWith("[") && host.endsWith("]") -> "$host:5504"
        host.startsWith("[") -> host
        host.count { it == ':' } > 1 -> "[$host]:5504"
        ':' !in host -> "$host:5504"
        else -> host
    }
}

/** Display state for the menu shared by Android and iOS. */
data class JammerMenuState(
    val fingerWidthMm: Double,
    val mirrored: Boolean,
    val synthesizers: List<JammerMenuOption> = emptyList(),
    val selectedSynthesizer: String? = null,
    val synthesizerStatus: String = "",
    val synthesizerNotice: String? = null,
    val synthesizerHasScreen: Boolean = false,
    val presets: List<JammerMenuOption> = emptyList(),
    val selectedPreset: String? = null,
    val presetsLoading: Boolean = false,
    val midiDestinations: List<JammerMenuOption> = emptyList(),
    val selectedMidiDestination: String? = null,
    val receivingSynths: List<JammerMenuOption> = emptyList(),
    val selectedReceivingSynth: String? = null,
    val midiRoutes: List<JammerMenuOption> = emptyList(),
    val selectedMidiRoute: String? = null,
    val midiStatus: String = MidiTabStrings.noDestination,
    val midiNotice: String? = null,
    val midiEmptyHint: String? = MidiTabStrings.androidEmptyHint,
    val scoreDestinationId: String? = null,
    val scoreAddress: String? = null,
    val scoreUsesInvitation: Boolean = false,
    val scoreComputers: List<JammerMenuOption> = emptyList(),
    val selectedScoreComputer: String? = null,
    val scorePairingCode: String? = null,
    val scoreDiscoveryStatus: String? = null,
    val openSourceNotices: String = JammerAboutNotices.Android,
    val appVersion: String? = null,
    /** The USB-vs-Wi-Fi transport port; null hides the pill and segmented control entirely. */
    val scoreUsbPort: JammerScoreUsbPort? = null,
    val scoreUsbDeviceLabel: String = "MeloPresto Score",
)

/** Actions stay with the platform launcher and its audio/MIDI adapters. */
data class JammerMenuActions(
    val play: () -> Unit,
    val stagePlay: () -> Unit,
    val exit: () -> Unit,
    val fitHand: () -> Unit,
    val mirror: (Boolean) -> Unit,
    val chooseSynthesizer: (String) -> Unit,
    val choosePreset: (String) -> Unit,
    val openSynthesizerScreen: () -> Unit,
    val scanMidiDevices: () -> Unit,
    val chooseMidiDestination: (String?) -> Unit,
    val chooseReceivingSynth: (String) -> Unit,
    val chooseMidiRoute: (String) -> Unit,
    val connectScore: (String) -> Unit = {},
    val openScoreInvitationPaste: () -> Unit = {},
    val chooseScoreComputer: (String) -> Unit = {},
    val openBluetoothMidi: (() -> Unit)? = null,
    /** Selecting a segment starts that transport immediately (§2.2); no separate Connect button. */
    val selectUsbTransport: () -> Unit = {},
    val selectWifiTransport: () -> Unit = {},
    val openUsbSettings: (() -> Unit)? = null,
)

/** The menu's four top tabs (issue #11). `Play` is always the default on launch. */
private enum class JammerMenuTab(val label: String) {
    Play("Play"),
    Motion("Motion"),
    Midi("MIDI"),
    About("About"),
}

/**
 * Polls [port] for its transport snapshot every 500 ms, applying [port]'s
 * own return value immediately after [applyEvent] so a tap never waits for
 * the next poll to show its result. Each call site (menu header, Play-tab
 * section) gets its own independent poll: the one source of truth is the
 * Rust `TransportMachine` the port reads, not any state shared between them.
 */
@Composable
internal fun rememberUsbTransportSnapshot(port: JammerScoreUsbPort?): Pair<TransportSnapshotUi, (String) -> Unit> {
    var snapshot by remember(port) { mutableStateOf(TransportSnapshotUi.initial) }
    LaunchedEffect(port) {
        if (port == null) return@LaunchedEffect
        while (true) {
            snapshot = parseTransportSnapshot(port.transportSnapshotJson())
            delay(500)
        }
    }
    val applyEvent: (String) -> Unit = { eventJson ->
        port?.let { snapshot = parseTransportSnapshot(it.applyTransportEvent(eventJson)) }
    }
    return snapshot to applyEvent
}

private val SecondaryButtonBorder = BorderStroke(1.5.dp, JammerPalette.Rosewood)

@Composable
private fun SecondaryMenuButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    contentPadding: PaddingValues = ButtonDefaults.ContentPadding,
    content: @Composable androidx.compose.foundation.layout.RowScope.() -> Unit,
) {
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        border = if (enabled) SecondaryButtonBorder else BorderStroke(1.dp, JammerPalette.Rosewood.copy(alpha = 0.45f)),
        modifier = modifier.heightIn(min = 44.dp),
        contentPadding = contentPadding,
        content = content,
    )
}

/** The shared menu controls, driven by each platform's discovered outputs. */
@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
fun JammerMenuContent(
    state: JammerMenuState,
    actions: JammerMenuActions,
    calibrationContent: (@Composable () -> Unit)? = null,
    synthesizerContent: (@Composable () -> Unit)? = null,
    motionAxisContent: (@Composable () -> Unit)? = null,
    useSystemSafeAreaInsets: Boolean = true,
) {
    var selectedTab by remember { mutableStateOf(JammerMenuTab.Play) }
    val (headerUsbSnapshot, _) = rememberUsbTransportSnapshot(state.scoreUsbPort)
    Column(
        Modifier.fillMaxSize()
            .background(JammerPalette.BrassBright)
            .windowInsetsPadding(if (useSystemSafeAreaInsets) WindowInsets.safeDrawing else WindowInsets.ime),
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth().padding(start = 20.dp, top = 20.dp, end = 20.dp),
        ) {
            Text(
                "MeloPresto™ Jammer",
                color = JammerPalette.Rosewood,
                fontSize = 28.sp,
                modifier = Modifier.weight(1f).semantics { heading() },
            )
            if (state.scoreUsbPort != null) {
                ScoreTransportPill(
                    snapshot = headerUsbSnapshot,
                    deviceLabel = state.scoreUsbDeviceLabel,
                    modifier = Modifier
                        .heightIn(min = 44.dp)
                        .clickable(role = Role.Button) { selectedTab = JammerMenuTab.Play }
                        .testTag("menu.score.pill"),
                )
            }
        }
        PrimaryTabRow(
            selectedTabIndex = selectedTab.ordinal,
            containerColor = JammerPalette.BrassBright,
            contentColor = JammerPalette.Rosewood,
            indicator = {
                TabRowDefaults.SecondaryIndicator(
                    modifier = Modifier.tabIndicatorOffset(selectedTab.ordinal, matchContentSize = false),
                    height = 8.dp,
                    color = JammerPalette.Rosewood,
                )
            },
            divider = { HorizontalDivider(color = JammerPalette.Rosewood.copy(alpha = 0.25f)) },
            // Keep the tabs above touch targets that Compose expands past the scroll bounds.
            modifier = Modifier.zIndex(1f).padding(top = 12.dp).testTag("menu.tabs"),
        ) {
            JammerMenuTab.entries.forEach { tab ->
                val selected = selectedTab == tab
                Tab(
                    selected = selected,
                    onClick = { selectedTab = tab },
                    text = { Text(tab.label, fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal) },
                    modifier = Modifier.testTag("menu.tab.${tab.name.lowercase()}"),
                )
            }
        }
        val tabScroll = key(selectedTab) { rememberScrollState() }
        Column(
            Modifier.fillMaxWidth()
                .weight(1f)
                .clipToBounds()
                .verticalScroll(tabScroll)
                .padding(20.dp),
        ) {
            when (selectedTab) {
                JammerMenuTab.Play -> {
                    FlowRow(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Button(onClick = actions.play, modifier = Modifier.heightIn(min = 44.dp)) { Text("Play") }
                        SecondaryMenuButton(onClick = actions.stagePlay) { Text("Stage Play") }
                        SecondaryMenuButton(onClick = actions.exit) { Text("Exit") }
                    }
                    if (synthesizerContent != null) synthesizerContent()
                    else DefaultSynthesizerAndScoreChoices(state, actions)
                    // Hand-layout controls for the musical button-field itself
                    // live here, not on Motion, which assigns the Roll axis
                    // (issue #19).
                    Text(
                        "Button-field layout",
                        color = JammerPalette.Rosewood,
                        fontSize = 18.sp,
                        modifier = Modifier.padding(top = 20.dp).semantics { heading() },
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 8.dp)
                            .toggleable(value = state.mirrored, onValueChange = actions.mirror, role = Role.Switch)
                            .heightIn(min = 48.dp),
                    ) {
                        Text(
                            "Mirror the button field",
                            color = JammerPalette.Rosewood,
                            modifier = Modifier.weight(1f).padding(end = 12.dp),
                        )
                        Switch(
                            checked = state.mirrored,
                            onCheckedChange = null,
                            colors = SwitchDefaults.colors(
                                checkedThumbColor = JammerPalette.Bone,
                                checkedTrackColor = JammerPalette.Rosewood,
                                uncheckedThumbColor = JammerPalette.Rosewood,
                                uncheckedTrackColor = JammerPalette.Brass,
                                uncheckedBorderColor = JammerPalette.Rosewood,
                            ),
                        )
                    }
                    SecondaryMenuButton(
                        onClick = actions.fitHand,
                        modifier = Modifier
                            .padding(top = 8.dp)
                            .semantics { stateDescription = if (calibrationContent != null) "Expanded" else "Collapsed" },
                    ) {
                        Text("Fit to your hand")
                        ExposedDropdownMenuDefaults.TrailingIcon(expanded = calibrationContent != null)
                    }
                    Text(
                        fingerWidthLabel(state.fingerWidthMm),
                        color = JammerPalette.Rosewood,
                        fontSize = 14.sp,
                        modifier = Modifier.padding(top = 4.dp),
                    )
                    calibrationContent?.invoke()
                }
                JammerMenuTab.Motion -> {
                    motionAxisContent?.invoke()
                }
                JammerMenuTab.Midi -> MidiChoices(state, actions, onOpenPlayTab = { selectedTab = JammerMenuTab.Play })
                JammerMenuTab.About -> AboutChoices(state)
            }
        }
    }
}

/**
 * The default Play-tab synthesizer and Score connection controls, built from
 * [JammerMenuState] directly. Used when the platform launcher supplies no
 * [JammerMenuContent.synthesizerContent] of its own (iOS today).
 */
@Composable
private fun DefaultSynthesizerAndScoreChoices(state: JammerMenuState, actions: JammerMenuActions) {
    val (usbSnapshot, applyUsbEvent) = rememberUsbTransportSnapshot(state.scoreUsbPort)
    Column(Modifier.fillMaxWidth().padding(top = 14.dp)) {
        MenuChoice(
            label = "Synthesizer",
            options = state.synthesizers,
            selectedId = state.selectedSynthesizer,
            emptyLabel = "None",
            onChoose = actions.chooseSynthesizer,
        )
        if (state.synthesizerHasScreen) {
            SecondaryMenuButton(onClick = actions.openSynthesizerScreen, modifier = Modifier.padding(top = 8.dp)) {
                Text("Synthesizer screen")
            }
        }
        if (state.presetsLoading) {
            Text("Loading presets…", color = JammerPalette.Rosewood, fontSize = 14.sp, modifier = Modifier.padding(top = 8.dp))
        } else if (state.presets.isNotEmpty()) {
            MenuChoice(
                label = "Presets",
                options = state.presets,
                selectedId = state.selectedPreset,
                emptyLabel = "Synthesizer default",
                onChoose = actions.choosePreset,
                modifier = Modifier.padding(top = 8.dp),
            )
        }
        if (state.synthesizerStatus.isNotEmpty()) {
            Text(state.synthesizerStatus, color = JammerPalette.Rosewood, fontSize = 14.sp, modifier = Modifier.padding(top = 6.dp))
        }
        state.synthesizerNotice?.let {
            Text(it, color = JammerPalette.Rosewood, fontSize = 14.sp, modifier = Modifier.padding(top = 4.dp))
        }
        state.scoreDestinationId?.let { id ->
            val selected = state.selectedMidiDestination == id
            SecondaryMenuButton(
                onClick = { actions.chooseMidiDestination(if (selected) null else id) },
                modifier = Modifier.padding(top = 10.dp),
            ) {
                Text(if (selected) ScoreLinkStrings.disconnect else ScoreLinkStrings.pairingTitle)
            }
            if (selected) {
                MidiStatus(true, state.midiStatus)
                state.midiNotice?.let { Text(it, color = JammerPalette.Rosewood, fontSize = 14.sp) }
            }
        }
        state.scoreUsbPort?.let {
            Text(
                ScoreLinkStrings.pairingTitle,
                color = JammerPalette.Rosewood,
                fontSize = 18.sp,
                modifier = Modifier.padding(top = 16.dp).semantics { heading() },
            )
            ScoreUsbTransportSection(
                snapshot = usbSnapshot,
                deviceLabel = state.scoreUsbDeviceLabel,
                onSelectUsb = { applyUsbEvent("""{"event":"SelectUsb"}"""); actions.selectUsbTransport() },
                onSelectWifi = { applyUsbEvent("""{"event":"SelectWifi"}"""); actions.selectWifiTransport() },
                onRetryUsb = { applyUsbEvent("""{"event":"RetryUsb"}"""); actions.selectUsbTransport() },
                onCheckAgain = { applyUsbEvent("""{"event":"CheckAgain"}""") },
                onOpenUsbSettings = actions.openUsbSettings,
                modifier = Modifier.padding(top = 8.dp).testTag("score.usb.section"),
            )
        }
        // Wi-Fi keeps its existing discovery / pairing-code / invitation flow
        // unchanged (§2.2); it only hides while USB is the selected transport,
        // since choosing a segment already starts that transport (no separate
        // Connect button is shown for two transports at once).
        if (state.scoreAddress != null && (state.scoreUsbPort == null || usbSnapshot.selectedTransport != SelectedTransportUi.Usb)) {
            if (state.scoreComputers.isNotEmpty()) {
                MenuChoice(
                    label = ScoreLinkStrings.discoveredComputersLabel,
                    options = state.scoreComputers,
                    selectedId = state.selectedScoreComputer,
                    emptyLabel = ScoreLinkStrings.chooseComputer,
                    onChoose = actions.chooseScoreComputer,
                    modifier = Modifier.padding(top = 8.dp),
                )
            }
            state.scoreDiscoveryStatus?.let {
                Text(it, color = JammerPalette.Rosewood, fontSize = 14.sp, modifier = Modifier.padding(top = 4.dp))
            }
            state.scorePairingCode?.let { code ->
                Text(ScoreLinkStrings.computerShowsCode(code), color = JammerPalette.Rosewood, fontSize = 14.sp, modifier = Modifier.padding(top = 4.dp))
                SecondaryMenuButton(onClick = actions.openScoreInvitationPaste, modifier = Modifier.padding(top = 4.dp).testTag("score.pair.confirm")) {
                    Text(ScoreLinkStrings.confirmCode)
                }
            }
            if (state.scoreUsesInvitation) {
                SecondaryMenuButton(
                    onClick = actions.openScoreInvitationPaste,
                    modifier = Modifier.padding(top = 4.dp).testTag("score.paste.open"),
                ) { Text(ScoreLinkStrings.pasteInvitation) }
            }
            var address by remember(state.scoreAddress) { mutableStateOf(state.scoreAddress) }
            val focus = LocalFocusManager.current
            val submitScore: () -> Unit = {
                if (address.isNotBlank()) {
                    focus.clearFocus()
                    val target = if (state.scoreUsesInvitation) address else scoreNetworkAddress(address)
                    if (state.scoreUsesInvitation) address = ""
                    actions.connectScore(target)
                }
            }
            OutlinedTextField(
                value = address,
                onValueChange = { address = it },
                label = { Text(if (state.scoreUsesInvitation) ScoreLinkStrings.invitationLabel else ScoreLinkStrings.manualAddressLabel) },
                supportingText = {
                    Text(if (state.scoreUsesInvitation) ScoreLinkStrings.invitationHelp
                         else ScoreLinkStrings.manualAddressHelp)
                },
                visualTransformation = if (state.scoreUsesInvitation) PasswordVisualTransformation()
                                       else VisualTransformation.None,
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { submitScore() }),
                modifier = Modifier.fillMaxWidth().padding(top = 8.dp).testTag("score.address"),
            )
            Button(
                onClick = submitScore,
                enabled = address.isNotBlank(),
                modifier = Modifier.padding(top = 4.dp).heightIn(min = 44.dp).testTag("score.connect"),
            ) { Text(ScoreLinkStrings.connect) }
            Text(
                ScoreLinkStrings.playTuningNote,
                color = JammerPalette.Rosewood,
                fontSize = 14.sp,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
    }
}

/** A saved Score connection and the None action are not discovered ports. */
internal class MidiDiscovery(state: JammerMenuState, manualScan: Boolean = false) {
    private val ports = state.midiDestinations.filter { it.id.isNotEmpty() && it.id != state.scoreDestinationId }
    val options = if (ports.isEmpty()) emptyList() else listOf(JammerMenuOption("", "None")) + ports
    val selected = ports.firstOrNull { it.id == state.selectedMidiDestination }?.id
    val status = when (ports.size) {
        0 -> if (manualScan) "Scan complete. No external MIDI devices found." else "No external MIDI devices found."
        1 -> "1 MIDI destination found."
        else -> "${ports.size} MIDI destinations found."
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun MidiChoices(
    state: JammerMenuState,
    actions: JammerMenuActions,
    onOpenPlayTab: () -> Unit,
) {
    var manualScans by remember { mutableStateOf(0) }
    var scanning by remember { mutableStateOf(false) }
    val discovery = MidiDiscovery(state, manualScan = manualScans > 0)
    LaunchedEffect(Unit) { actions.scanMidiDevices() }
    LaunchedEffect(manualScans) {
        if (manualScans > 0) {
            scanning = true
            delay(350)
            scanning = false
        }
    }
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(
            MidiTabStrings.heading,
            color = JammerPalette.Rosewood,
            fontSize = 18.sp,
            modifier = Modifier.semantics { heading() },
        )
        val actionPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp)
        FlowRow(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            SecondaryMenuButton(
                onClick = {
                    actions.scanMidiDevices()
                    manualScans++
                },
                modifier = Modifier.testTag("midi.scan"),
                contentPadding = actionPadding,
            ) {
                Text(MidiTabStrings.scan)
            }
            actions.openBluetoothMidi?.let { openBluetooth ->
                SecondaryMenuButton(
                    onClick = openBluetooth,
                    modifier = Modifier.testTag("midi.bluetooth"),
                    contentPadding = actionPadding,
                ) {
                    Text(MidiTabStrings.bluetoothMidi)
                }
            }
        }
        Text(
            if (scanning) "Scanning for external MIDI devices…" else discovery.status,
            color = JammerPalette.Rosewood,
            minLines = 2,
            modifier = Modifier.testTag("midi.discovery").semantics { liveRegion = LiveRegionMode.Polite },
        )
        if (discovery.options.isEmpty()) {
            state.midiEmptyHint?.takeIf { it.isNotBlank() }?.let { hint ->
                Text(hint, color = JammerPalette.Rosewood, fontSize = 14.sp)
            }
            Text(MidiTabStrings.synthNote, color = JammerPalette.Rosewood, fontSize = 14.sp)
            if (state.scoreDestinationId != null) {
                Text(MidiTabStrings.scoreNote, color = JammerPalette.Rosewood, fontSize = 14.sp)
            }
            SecondaryMenuButton(
                onClick = onOpenPlayTab,
                modifier = Modifier.testTag("midi.openPlay"),
            ) {
                Text(MidiTabStrings.openPlayTab)
            }
            return@Column
        }
        MenuChoice(
            label = "MIDI destination",
            options = discovery.options,
            selectedId = discovery.selected.orEmpty(),
            emptyLabel = "None",
            onChoose = { actions.chooseMidiDestination(it.ifEmpty { null }) },
        )
        if (discovery.selected != null) {
            if (state.receivingSynths.isNotEmpty()) {
                MenuChoice(
                    label = "Receiving synth",
                    options = state.receivingSynths,
                    selectedId = state.selectedReceivingSynth,
                    emptyLabel = "Choose a receiving synth",
                    onChoose = actions.chooseReceivingSynth,
                )
            }
            MenuChoice(
                label = "Route",
                options = state.midiRoutes,
                selectedId = state.selectedMidiRoute,
                emptyLabel = "Choose a route",
                enabled = state.midiRoutes.isNotEmpty(),
                onChoose = actions.chooseMidiRoute,
            )
        }
        if (state.scoreAddress != null) return@Column
        MidiStatus(hasDestination = discovery.selected != null, status = state.midiStatus)
        state.midiNotice?.let {
            Text(it, color = JammerPalette.Rosewood, fontSize = 14.sp, modifier = Modifier.padding(top = 4.dp))
        }
    }
}

/** Legal links, version, and platform-accurate third-party notices. */
@Composable
private fun AboutChoices(state: JammerMenuState) {
    val uriHandler = LocalUriHandler.current
    Column(Modifier.fillMaxWidth()) {
        state.appVersion?.takeIf { it.isNotBlank() }?.let { version ->
            Text(
                version,
                color = JammerPalette.Rosewood,
                fontSize = 14.sp,
                modifier = Modifier.padding(bottom = 8.dp).testTag("about.version"),
            )
        }
        Box(
            contentAlignment = Alignment.CenterStart,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
                .clickable(role = Role.Button) { uriHandler.openUri("https://www.melopresto.com/privacy/") }
                .semantics { stateDescription = "Opens in browser" }
                .testTag("about.privacy"),
        ) {
            Text(
                "Privacy Policy",
                color = JammerPalette.Rosewood,
                fontSize = 16.sp,
                textDecoration = TextDecoration.Underline,
            )
        }
        Box(
            contentAlignment = Alignment.CenterStart,
            modifier = Modifier
                .padding(top = 4.dp)
                .fillMaxWidth()
                .heightIn(min = 48.dp)
                .clickable(role = Role.Button) { uriHandler.openUri("https://www.melopresto.com/terms/") }
                .semantics { stateDescription = "Opens in browser" }
                .testTag("about.terms"),
        ) {
            Text(
                "Terms of Service",
                color = JammerPalette.Rosewood,
                fontSize = 16.sp,
                textDecoration = TextDecoration.Underline,
            )
        }
        Text(
            "Open-source notices",
            color = JammerPalette.Rosewood,
            fontSize = 18.sp,
            modifier = Modifier.padding(top = 16.dp).semantics { heading() },
        )
        Text(
            state.openSourceNotices,
            color = JammerPalette.Rosewood,
            fontSize = 14.sp,
            modifier = Modifier.padding(top = 4.dp).testTag("about.notices"),
        )
        Text(
            "Sound attribution",
            color = JammerPalette.Rosewood,
            fontSize = 18.sp,
            modifier = Modifier.padding(top = 20.dp).semantics { heading() },
        )
        Text(
            JammerAboutNotices.SoundAttribution,
            color = JammerPalette.Rosewood,
            fontSize = 14.sp,
            modifier = Modifier.padding(top = 4.dp).testTag("about.sound"),
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun MenuChoice(
    label: String,
    options: List<JammerMenuOption>,
    selectedId: String?,
    emptyLabel: String,
    onChoose: (String) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    var requested by remember(options, enabled) { mutableStateOf(false) }
    val expanded = requested && enabled && options.isNotEmpty()
    ExposedDropdownMenuBox(
        expanded = expanded,
        onExpandedChange = { requested = it && enabled && options.isNotEmpty() },
        modifier = modifier.fillMaxWidth(),
    ) {
        OutlinedTextField(
            value = options.firstOrNull { it.id == selectedId }?.label ?: emptyLabel,
            onValueChange = {},
            readOnly = true,
            enabled = enabled,
            label = { Text(label) },
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = JammerPalette.Rosewood,
                unfocusedBorderColor = JammerPalette.Rosewood,
                disabledBorderColor = JammerPalette.Rosewood.copy(alpha = 0.45f),
                disabledTextColor = JammerPalette.Rosewood,
                disabledLabelColor = JammerPalette.Rosewood,
            ),
            trailingIcon = if (enabled) {
                { ExposedDropdownMenuDefaults.TrailingIcon(expanded) }
            } else null,
            modifier = Modifier
                .menuAnchor()
                .fillMaxWidth()
                .semantics {
                    role = Role.DropdownList
                    stateDescription = when {
                        !enabled -> "Unavailable"
                        expanded -> "Expanded"
                        else -> "Collapsed"
                    }
                },
        )
        ExposedDropdownMenu(
            expanded = expanded,
            onDismissRequest = { requested = false },
            modifier = Modifier.heightIn(max = 320.dp),
        ) {
            options.forEach { option ->
                val isSelected = option.id == selectedId
                DropdownMenuItem(
                    text = {
                        Text(
                            option.label,
                            fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                        )
                    },
                    trailingIcon = if (isSelected) {
                        { Text("✓", Modifier.clearAndSetSemantics {}, color = JammerPalette.Rosewood, fontWeight = FontWeight.Bold) }
                    } else null,
                    onClick = {
                        requested = false
                        onChoose(option.id)
                    },
                    modifier = Modifier
                        .background(if (isSelected) JammerPalette.BrassBright.copy(alpha = 0.35f) else Color.Transparent)
                        .semantics { selected = isSelected },
                )
            }
        }
    }
}
