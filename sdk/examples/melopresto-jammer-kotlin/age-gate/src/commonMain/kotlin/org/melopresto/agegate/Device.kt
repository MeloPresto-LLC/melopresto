// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

/** Today in the Gregorian calendar, whichever calendar the device displays. */
expect fun currentDay(): CalendarDay

/** The two-letter code of the device's region setting; no location is read. */
expect fun deviceRegion(): String?
