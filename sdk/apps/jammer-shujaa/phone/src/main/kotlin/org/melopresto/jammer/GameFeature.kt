// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.jammer

import androidx.compose.runtime.Composable

internal object GameFeature {
    const val available = true
    const val standalone = true
    const val title = "Jammer Shujaa"

    @Composable
    fun Screen(audio: JammerAudioEngine?, onBack: () -> Unit) = PhoneGameScreen(audio, onBack)
}
