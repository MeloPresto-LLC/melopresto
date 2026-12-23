// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class CloudDataPolicyTest {
    @Test
    fun allowsConsentingAdultsInTheUnitedStates() =
        assertTrue(mayCollectCloudData(ageGatePassed = true, consentGiven = true, region = "US"))

    @Test
    fun refusesEveryOtherRegion() {
        for (region in listOf("CA", "GB", "DE", "TW", "CN", "PR", "UM", "", null)) {
            assertFalse(mayCollectCloudData(ageGatePassed = true, consentGiven = true, region = region), "$region")
        }
    }

    @Test
    fun refusesWithoutTheGateOrConsent() {
        assertFalse(mayCollectCloudData(ageGatePassed = false, consentGiven = true, region = "US"))
        assertFalse(mayCollectCloudData(ageGatePassed = true, consentGiven = false, region = "US"))
    }
}
