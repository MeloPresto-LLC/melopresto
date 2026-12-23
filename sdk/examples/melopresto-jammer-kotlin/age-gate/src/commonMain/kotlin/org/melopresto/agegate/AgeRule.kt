// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

/** A day in the Gregorian calendar; [month] and [day] count from 1. */
data class CalendarDay(val year: Int, val month: Int, val day: Int)

private const val AdultAge = 18

/**
 * Whether a person born in [birthMonth] of [birthYear] is an adult on [today].
 *
 * Only the month of birth is known, so the birthday is taken to be the last day
 * of that month. A person can be told to wait for up to a month too long, and
 * nobody passes before turning 18. A birthday on 29 February falls on 1 March
 * in a year without one.
 */
fun isAdult(birthYear: Int, birthMonth: Int, today: CalendarDay): Boolean {
    require(birthMonth in 1..12) { "Month out of range" }
    val birthday = daysInMonth(birthYear, birthMonth)
    val birthdayReached = today.month > birthMonth || (today.month == birthMonth && today.day >= birthday)
    val age = today.year - birthYear - (if (birthdayReached) 0 else 1)
    return age >= AdultAge
}

private fun daysInMonth(year: Int, month: Int): Int = when (month) {
    2 -> if (year % 4 == 0 && (year % 100 != 0 || year % 400 == 0)) 29 else 28
    4, 6, 9, 11 -> 30
    else -> 31
}

/** What the operating system or app store said about the person's age. */
enum class AgeSignal { Adult, Under18, Declined, Unavailable }

/**
 * Reads an age range shared through Apple's Declared Age Range API for a single
 * age gate of 18. Both bounds are inclusive: a missing [lower] bound means
 * below the lowest gate (with [upper] = 17 for gate 18), and a missing [upper]
 * bound means at or above the highest gate. The system can replace the
 * requested gates with regional ones; a range that spans 18, or has neither
 * bound, settles nothing.
 */
fun ageSignalFromAppleRange(lower: Int?, upper: Int?): AgeSignal = when {
    lower != null && lower >= AdultAge -> AgeSignal.Adult
    upper != null && upper < AdultAge -> AgeSignal.Under18
    else -> AgeSignal.Unavailable
}

/**
 * Reads an age range from the Google Play Age Signals API. Both bounds are
 * inclusive, the top range has no [upper] bound, and an age that is not shared
 * has neither. A range that spans 18 settles nothing.
 */
fun ageSignalFromPlayRange(lower: Int?, upper: Int?): AgeSignal = when {
    lower != null && lower >= AdultAge -> AgeSignal.Adult
    upper != null && upper < AdultAge -> AgeSignal.Under18
    else -> AgeSignal.Unavailable
}
