<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# First-run age gate

Jammer is for adults and has no accounts for children, and is not offered to residents of Connecticut. This Kotlin Multiplatform module holds the age decision, the United States state-of-residence check, its screens and the cloud-data policy for MeloPresto Jammer on Android and iOS, and for Jammer Shujaa on Android and the Mac. MeloPresto Jammer on iOS uses this module's decisions but draws the pages itself, in `iosApp/Sources/JammerAgeGatePages.swift`. Both Gradle builds include it. Each app supplies its own storage and age signal, and shows nothing of its own until the gate is passed.

## What happens on first run

1. **Age signal.** Android asks the [Google Play Age Signals API](https://developer.android.com/google/play/age-signals/overview) and iOS asks Apple's [Declared Age Range API](https://developer.apple.com/documentation/declaredagerange). The Mac app asks the same Apple API on macOS 26 and later, through [a small Swift library](../../../apps/jammer-shujaa/RELEASE.md#age-gate-and-apples-age-range). A range under 18 blocks. Outside the United States, an adult range passes. In the United States (based on the device's region setting; no GPS or location permission is read), an adult range leads to the neutral state-of-residence picker and terms.
2. **Birth month and year (and state of residence in the United States).** When the signal is declined, missing, inconclusive, fails or takes longer than ten seconds, a neutral screen asks for the month and year of birth — plus the state of residence for United States devices. Nothing is chosen in advance and the screen does not mention an age limit or an unavailable state. A signal that arrives while the person is still on this screen decides after all.
3. **Unavailable state.** Choosing Connecticut stops signup in the current session with a neutral message (`"<App> isn't available in your state yet."`) and stores nothing.
4. **Terms.** A person who passes the age and state checks accepts the terms for adults — confirming they are 18 or older and not a Connecticut resident, with notice that if MeloPresto later learns they are a Connecticut resident their account and data will be deleted within 15 days — then enters the app.
5. **Blocked.** Anyone under 18 sees a final screen with no way to try again.

## Age rule

Only the month of birth is known, so the birthday is taken to be the last day of that month. Someone born in June 2008 passes from 30 June 2026. Someone born in February of a leap year passes from 1 March when the later year has no 29 February. The device's clock supplies the date.

## What is kept

The device keeps one word, `passed` or `locked-out`. The signal, the birth month and year, and the chosen state of residence are never stored, logged or sent. An under-18 lockout lasts until the app's local data is removed. Choosing Connecticut writes nothing to storage.

## Cloud data

The apps collect no cloud data. `mayCollectCloudData` is the one decision that any future collector must call before it sends anything. It allows collection only when the person passed the age gate, gave consent, and the device's region setting is the United States. It reads no location.

## Tests

Run `./gradlew :age-gate:jvmTest` from the parent directory.

On an Android debug build, the intent extra `org.melopresto.jammer.DEBUG_AGE_GATE_PASSED` opens the app for the device checks. Release builds do not contain it.
