// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.platform
import org.json.JSONObject
import java.awt.Window

/** UI-thread device facts only; no estimate of photon presentation latency. */
fun displayRoute(window:Window):String {
    val configuration=checkNotNull(window.graphicsConfiguration)
    val device=configuration.device;val mode=device.displayMode;val transform=configuration.defaultTransform
    return JSONObject().put("id",device.getIDstring()).put("width",mode.width).put("height",mode.height).put("refresh_rate",mode.refreshRate).put("bit_depth",mode.bitDepth).put("scale_x",transform.scaleX).put("scale_y",transform.scaleY).toString()
}
