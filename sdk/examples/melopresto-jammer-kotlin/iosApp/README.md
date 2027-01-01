<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# iOS Jammer build

Run `./build_ios.sh simulator` from this directory to generate the sound library, receiver profiles, notices and Xcode project, then build the iOS simulator app with its Singer and Synth Audio Unit extensions; use `./build_ios.sh device` for an unsigned iPhone build. Full Xcode, XcodeGen, the project Gradle dependencies, and the Rust `aarch64-apple-ios` and `aarch64-apple-ios-sim` targets are required. The generated Xcode project and DerivedData are ignored; edit `Project.yml` and source files instead.

The Kotlin Multiplatform framework shares the Jammer menu, button-field UI, touch state and Rust Kernel interface with Android where portable. Swift and Objective-C++ implement Apple's audio unit hosting, Core MIDI and OS lifecycle. The app registers Singer and Synth directly for standalone playback. It shares their Objective-C++ Audio Unit class and Rust instruments with the bundled extensions. Their AUv3 receiver profiles live beside the Android profiles in `sdk/realtime-export/profiles`. The app requires the [physical-iPhone checks](DEVICE_ACCEPTANCE.md) for touch latency, actual audio output, haptics and device MIDI routes before parity can be claimed.

See [iPhone touch and sound timing](LATENCY.md) for measurements, trade-offs and the real-finger test.

## First-run age gate

On first run, `JammerAgeGate.swift` asks for an age range through Apple's [Declared Age Range API](https://developer.apple.com/documentation/declaredagerange) on iOS 26 and later. The [age-gate module](../age-gate/README.md) decides what to show, and `JammerAgeGatePages.swift` draws it with native SwiftUI controls: closing a Compose drop-down could abort the app on iOS. The pages' words repeat the module's `AgeGateScreen.kt`, so change both together. The app target carries the `com.apple.developer.declared-age-range` entitlement, so a signed build needs a provisioning profile whose App ID has the Declared Age Range capability. Interface tests set `MELO_IOS_AGE_GATE_PASSED=1`, which only Debug builds read. `Tests/AgeGateTests.swift` walks the gate itself on a Simulator, and `Tests/AgeGateMonthMenuTests.swift` opens and closes the Month list 40 times in a row and on 40 fresh launches.

## Stage setup

On the Jammer Home screen, **Play** opens the field immediately. **Stage Play** shows preparation steps for Guided Access, Do Not Disturb and Clock alarms before opening the same field. Leaving Stage Play through SHIFT and Ti₀ brings up the restoration steps. The app defers system-edge gestures and keeps the display awake in either mode. See Apple’s instructions for [Guided Access](https://support.apple.com/en-us/111795) and [Do Not Disturb](https://support.apple.com/en-us/105112).

On the button-field of an iPhone Debug build, hold **Volume Up**, **Volume Down**, or both to enter SHIFT. **SHIFT** appears in the upper left. Release the last held button to leave SHIFT. To return to Jammer Home, hold a volume button, tap Ti₀, then release the volume button.

Debug builds use a non-public UIKit interface for volume-button presses and releases; those builds are for private installation. Release builds, including the App Store build, leave that code out. In a Release build, the **Toggle Jammer SHIFT** shortcut turns SHIFT on or off and can be assigned to the Action button; tap Ti₀ while SHIFT is on to return to Jammer Home. iOS can briefly change the output volume. Jammer remembers the level at the first press and requests that level during the hold and after the last release. It discards the saved level if the audio route changes. [Button tests](Tests/Touch_Sound_Smoke.md)

**Exit** is the third button on Jammer Home. On an iPhone with the privately installed Debug build, tapping it returns to the iPhone Home Screen. Distribution builds ask iOS to close the window on devices that support multiple windows. On an iPhone with one window, Exit explains the Home gesture or Home button. Leaving the app suspends audio through the normal app lifecycle. Reopening Jammer returns to its menu.

## Write a MeloPresto staff from the iPhone

Debug and Release include encrypted pairing. Jammer starts disconnected. Choosing Score starts local discovery, even if you selected Score on a previous launch. Standard Core MIDI routes remain available.

1. On your computer in MeloPresto™ Score, select a rest on the target staff, enable metronome real-time note entry and create a pairing invitation.
2. On the iPhone in Jammer Home, under **MIDI destination**, choose **MeloPresto™ Score (native MIDI 2.0)**. If iOS requests local network access, tap **Allow**.
3. On the iPhone, check the pairing code against your computer and use **Paste invitation…**. Once the staff is ready, tap **Play**.
4. On the iPhone, return to Jammer Home and select **None** under **MIDI destination** to disconnect.

After pairing, Jammer matches the selected staff’s reference pitch, M5 generator and period for this connection. Disconnecting restores the previous tuning. Older invitations without staff details assume a new staff. [Native wire format](../../../conformance/realtime-export/wire-format.md)

## Send to a computer over network MIDI

On the iPhone in Jammer Home, under **MIDI destination**, choose **Network Session 1, MIDI 1.0**. Then connect to the iPhone from the computer; on a Mac, use the **MIDI Network Setup** window of Audio MIDI Setup. While this destination is chosen, Jammer accepts an invitation from any computer on the local network, so choose it only on a network you trust. Choosing another destination, or **None**, ends the session. Jammer does not choose it again by itself on the next launch.

## App Store archive

`build_ios.sh simulator` and `build_ios.sh device` default to unsigned Debug builds. Pass `Release` as the second argument for an unsigned Release build. On a distribution-configured Mac, run `MELO_IOS_DEVELOPMENT_TEAM=<verified-team-id> ./build_ios.sh archive /absolute/path/MeloPrestoJammer.xcarchive`. This explicitly archives a Release build for iOS devices and refuses development flags or an existing output path. It does not create provisioning assets, export, or upload the archive. Verify the signed archive, including the embedded instrument extensions, before submission.
