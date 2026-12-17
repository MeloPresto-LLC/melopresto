// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import kotlin.test.Test
import kotlin.test.assertEquals

class ScoreNetworkAddressTest {
    @Test
    fun enterComputerHostnameOrAddressWithOptionalPort() {
        assertEquals("score.example.test:5504", scoreNetworkAddress(" score.example.test "))
        assertEquals("192.0.2.4:5508", scoreNetworkAddress("192.0.2.4:5508"))
        assertEquals("[2001:db8::1]:5504", scoreNetworkAddress("2001:db8::1"))
        assertEquals("[2001:db8::1]:5504", scoreNetworkAddress("[2001:db8::1]"))
        assertEquals("[2001:db8::1]:5508", scoreNetworkAddress("[2001:db8::1]:5508"))
        assertEquals("", scoreNetworkAddress(" "))
    }
}
