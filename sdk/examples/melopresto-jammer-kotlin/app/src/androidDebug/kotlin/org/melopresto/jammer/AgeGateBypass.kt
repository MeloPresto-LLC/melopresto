// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import android.content.Intent

private const val AgeGatePassedExtra = "org.melopresto.jammer.DEBUG_AGE_GATE_PASSED"

/** Lets the device checks open Jammer on a fresh install. Nothing is stored. */
internal fun debugAgeGatePassed(intent: Intent?): Boolean =
    intent?.getBooleanExtra(AgeGatePassedExtra, false) == true
