// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.media.midi.MidiDeviceInfo
import android.media.midi.MidiManager
import android.os.BatteryManager
import android.os.Handler
import android.os.Looper
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

/**
 * Live Android USB-connection state for Connect › External MIDI (states
 * A-D), read from `ACTION_USB_STATE`, [MidiManager], and
 * `BatteryManager.BATTERY_PLUGGED_USB` — independent of
 * [ScoreUsbMidiTransport], which only watches for the Score peripheral
 * port once the jammist has chosen USB on the MeloPresto Score section.
 * This watcher runs regardless of that choice, since External MIDI's cable
 * guidance applies whether or not Score is the thing on the other end.
 */
internal class AndroidExternalUsbWatcher(private val context: Context, private val midiManager: MidiManager) {
    var state by mutableStateOf(AndroidExternalUsbState.initial)
        private set

    @Volatile private var usbStateConnected = false
    @Volatile private var usbStateFileTransfer = false
    @Volatile private var batteryPluggedUsb = false

    private val mainThreadExecutor = java.util.concurrent.Executor { command -> Handler(Looper.getMainLooper()).post(command) }

    private val usbStateReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            usbStateConnected = intent.getBooleanExtra("connected", false)
            usbStateFileTransfer = intent.getBooleanExtra("mtp", false) || intent.getBooleanExtra("ptp", false)
            recompute()
        }
    }

    private val batteryReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            val plugged = intent.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0)
            batteryPluggedUsb = (plugged and BatteryManager.BATTERY_PLUGGED_USB) != 0
            recompute()
        }
    }

    private val deviceCallback = object : MidiManager.DeviceCallback() {
        override fun onDeviceAdded(info: MidiDeviceInfo) = recompute()
        override fun onDeviceRemoved(info: MidiDeviceInfo) = recompute()
    }

    fun startWatching() {
        ContextCompat.registerReceiver(context, usbStateReceiver, IntentFilter(UsbStateAction), ContextCompat.RECEIVER_NOT_EXPORTED)
        ContextCompat.registerReceiver(context, batteryReceiver, IntentFilter(Intent.ACTION_BATTERY_CHANGED), ContextCompat.RECEIVER_NOT_EXPORTED)
        midiManager.registerDeviceCallback(MidiManager.TRANSPORT_MIDI_BYTE_STREAM, mainThreadExecutor, deviceCallback)
        recompute()
    }

    fun stopWatching() {
        runCatching { context.unregisterReceiver(usbStateReceiver) }
        runCatching { context.unregisterReceiver(batteryReceiver) }
        midiManager.unregisterDeviceCallback(deviceCallback)
    }

    private fun recompute() {
        val devices = midiManager.getDevicesForTransport(MidiManager.TRANSPORT_MIDI_BYTE_STREAM)
        val peripheralPort = devices.firstOrNull { info ->
            matchesUsbPeripheralPort(
                name = info.properties.getString(MidiDeviceInfo.PROPERTY_NAME),
                product = info.properties.getString(MidiDeviceInfo.PROPERTY_PRODUCT),
            )
        }
        state = when {
            peripheralPort != null -> AndroidExternalUsbState.MidiActive(
                otherPorts = devices.filter { it !== peripheralPort }.map {
                    JammerMenuOption(it.id.toString(), it.properties.getString(MidiDeviceInfo.PROPERTY_NAME) ?: "MIDI device")
                },
            )
            usbStateConnected -> AndroidExternalUsbState.ActionRequired(
                if (usbStateFileTransfer) AndroidUsbFunctionMode.FileTransfer else AndroidUsbFunctionMode.Charging,
            )
            batteryPluggedUsb -> AndroidExternalUsbState.PowerOnlyCable
            else -> AndroidExternalUsbState.Unplugged
        }
    }

    private companion object {
        /** Android's protected `USB_STATE` broadcast; system-sent only, not formally public API but stable since Android 4.x. */
        const val UsbStateAction = "android.hardware.usb.action.USB_STATE"
    }
}

/** Starts/stops [AndroidExternalUsbWatcher] with the composition hosting the Connect tab. */
@Composable
internal fun rememberAndroidExternalUsbState(): AndroidExternalUsbState {
    val context = LocalContext.current
    val watcher = remember(context) {
        context.applicationContext.getSystemService(MidiManager::class.java)
            ?.let { AndroidExternalUsbWatcher(context.applicationContext, it) }
    }
    DisposableEffect(watcher) {
        watcher?.startWatching()
        onDispose { watcher?.stopWatching() }
    }
    return watcher?.state ?: AndroidExternalUsbState.initial
}

/**
 * `null` unless a direct USB-settings intent actually resolves on this
 * device — catching `SecurityException`/`ActivityNotFoundException` so the
 * caller can safely hide the button rather than dump the jammist into
 * generic top-level Settings.
 */
internal fun Context.androidUsbSettingsActionOrNull(): (() -> Unit)? {
    val intent = Intent(UsbSettingsAction).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    val resolved = runCatching { packageManager.resolveActivity(intent, 0) }.getOrNull() != null
    if (!resolved) return null
    return {
        try {
            startActivity(intent)
        } catch (_: SecurityException) {
        } catch (_: android.content.ActivityNotFoundException) {
        }
    }
}

private const val UsbSettingsAction = "android.settings.USB_SETTINGS"
