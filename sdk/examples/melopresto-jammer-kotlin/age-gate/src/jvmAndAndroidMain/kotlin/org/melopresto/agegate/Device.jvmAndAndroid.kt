// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

import java.time.LocalDate
import java.util.Locale

actual fun currentDay(): CalendarDay =
    LocalDate.now().let { CalendarDay(it.year, it.monthValue, it.dayOfMonth) }

actual fun deviceRegion(): String? =
    Locale.getDefault(Locale.Category.FORMAT).country.takeIf(String::isNotEmpty)
