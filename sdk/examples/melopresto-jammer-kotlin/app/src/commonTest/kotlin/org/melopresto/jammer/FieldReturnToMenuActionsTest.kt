// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class FieldReturnToMenuActionsTest {
    @Test
    fun offersReturnToMenuWhenShiftIsNotActive() {
        var invoked = false
        val actions = fieldReturnToMenuActions(shiftActive = false) { invoked = true }
        assertEquals(1, actions.size)
        assertEquals("Return to menu", actions.single().label)
        assertTrue(actions.single().action())
        assertTrue(invoked)
    }

    @Test
    fun keepsTheShiftWordingAndBehaviourWhenShiftIsActive() {
        var invoked = false
        val actions = fieldReturnToMenuActions(shiftActive = true) { invoked = true }
        assertEquals(1, actions.size)
        assertEquals("Return to menu from Shift", actions.single().label)
        assertTrue(actions.single().action())
        assertTrue(invoked)
    }
}
