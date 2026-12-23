// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import android.content.Intent

/** Release builds always show the age gate. */
internal fun debugAgeGatePassed(intent: Intent?): Boolean = false
