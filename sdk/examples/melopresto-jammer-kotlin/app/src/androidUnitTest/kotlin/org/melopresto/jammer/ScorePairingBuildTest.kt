// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class ScorePairingBuildTest {
    @Test
    fun everyVariantOffersScorePairing() {
        assertTrue(BuildConfig.SCORE_PAIRING_ENABLED)
    }

    @Test
    fun discoveryRequiresAnExplicitPairingRequest() {
        for (state in listOf(null, "closed", "error")) {
            assertEquals(ScorePanel.Idle, scorePanel(state))
            assertEquals(ScorePanel.Discovering, scorePanel(state, pairingRequested = true))
        }
        for (state in listOf("connecting", "waiting_for_staff", "ready")) {
            assertEquals(ScorePanel.Connected, scorePanel(state))
            assertEquals(ScorePanel.Connected, scorePanel(state, pairingRequested = true))
        }
    }
}
