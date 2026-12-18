// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

/**
 * Which screen axis the Tuning Axis slider's travel runs along. The slider
 * is always parallel to the screen's WIDER axis — horizontal in landscape,
 * vertical in portrait — on both Android and iOS (issue #10's "Tuning Axis
 * slider orientation" requirement).
 */
enum class TuningAxisOrientation { Horizontal, Vertical }

/**
 * The orientation the Tuning Axis slider must take for a pane measuring
 * [widthDp] by [heightDp]: [TuningAxisOrientation.Horizontal] when the pane
 * is at least as wide as it is tall (landscape or square), otherwise
 * [TuningAxisOrientation.Vertical] (portrait). Pure and platform-free, so
 * the same decision holds on Android and iOS from one shared measurement.
 */
fun tuningAxisOrientationFor(widthDp: Float, heightDp: Float): TuningAxisOrientation =
    if (widthDp >= heightDp) TuningAxisOrientation.Horizontal else TuningAxisOrientation.Vertical
