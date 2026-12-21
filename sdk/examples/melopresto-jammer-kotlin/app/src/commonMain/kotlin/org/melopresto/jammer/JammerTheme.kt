// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.jammer

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

/** Brand colours from melopresto-site/design-system/project/tokens.json. */
internal object JammerPalette {
    val Rosewood = Color(0xFF4A2220)
    val Brass = Color(0xFFA8813A)
    val BrassBright = Color(0xFFC9A44C)
    val BrassActive = Color(0xFFE2C36B)
    val Bone = Color(0xFFF6EFE2)

    /** Border/glyph ink for a USB diagnostic with a fix the jammist can act on now. */
    val ActionInk = Color(0xFF8F3410)

    /** Border/glyph ink for a USB link Jammer will not silently replace with Wi-Fi. */
    val BlockedInk = Color(0xFF8E2430)

    /** Border/ring ink for "no transport selected" (`USB_TRANSPORT_UX_SPEC.md` §3.3). */
    val Muted = Color(0xFF6E665E)
}

private val JammerColors = lightColorScheme(
    primary = JammerPalette.Rosewood,
    onPrimary = JammerPalette.Bone,
    primaryContainer = JammerPalette.Bone,
    onPrimaryContainer = JammerPalette.Rosewood,
    secondary = JammerPalette.Rosewood,
    onSecondary = JammerPalette.Bone,
    secondaryContainer = JammerPalette.BrassBright,
    onSecondaryContainer = JammerPalette.Rosewood,
    tertiary = JammerPalette.Brass,
    onTertiary = JammerPalette.Rosewood,
    background = JammerPalette.BrassBright,
    onBackground = JammerPalette.Rosewood,
    surface = JammerPalette.Bone,
    onSurface = JammerPalette.Rosewood,
    surfaceVariant = JammerPalette.Bone,
    surfaceContainer = JammerPalette.Bone,
    surfaceContainerLow = JammerPalette.Bone,
    surfaceContainerLowest = JammerPalette.Bone,
    surfaceContainerHigh = JammerPalette.Bone,
    surfaceContainerHighest = JammerPalette.Bone,
    onSurfaceVariant = JammerPalette.Rosewood,
    surfaceTint = JammerPalette.Bone,
    outline = JammerPalette.Rosewood,
    outlineVariant = JammerPalette.Rosewood,
    inverseSurface = JammerPalette.Rosewood,
    inverseOnSurface = JammerPalette.Bone,
    inversePrimary = JammerPalette.BrassBright,
)

@Composable
internal fun JammerTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = JammerColors, content = content)
}
