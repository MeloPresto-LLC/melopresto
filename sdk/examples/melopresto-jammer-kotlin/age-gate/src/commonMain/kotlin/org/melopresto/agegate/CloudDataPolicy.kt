// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

/**
 * The one decision on whether data may leave the device for cloud collection.
 * Every collector must call this before it sends anything, and must keep its
 * data on the device, or not collect it, when the answer is false.
 *
 * [region] is the two-letter code of the device's region setting; see
 * [deviceRegion]. An unknown region counts as outside the United States.
 */
fun mayCollectCloudData(
    ageGatePassed: Boolean,
    consentGiven: Boolean,
    region: String? = deviceRegion(),
): Boolean = ageGatePassed && consentGiven && isUnitedStatesRegion(region)
