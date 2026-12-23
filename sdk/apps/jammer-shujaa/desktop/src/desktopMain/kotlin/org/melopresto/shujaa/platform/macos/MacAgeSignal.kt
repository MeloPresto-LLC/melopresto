// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.platform.macos

import androidx.compose.ui.awt.ComposeWindow
import com.sun.jna.Callback
import com.sun.jna.Library
import com.sun.jna.Native
import com.sun.jna.Pointer
import java.awt.Window
import java.nio.file.Files
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.delay
import org.melopresto.agegate.AgeSignal
import org.melopresto.agegate.ageSignalFromAppleRange

/** The C interface of desktop/macos/AgeRange.swift. */
internal interface AgeRangeHelper:Library {
    fun interface Answer:Callback {fun invoke(outcome:Int,lower:Int,upper:Int)}
    fun melo_request_age_range(window:Pointer?,answer:Answer)
}

/**
 * Asks Apple's Declared Age Range API through the bundled Swift helper. A helper
 * that is missing or does not load, like every answer other than a shared range
 * or a refusal, counts as no signal. The range is neither kept nor logged.
 */
internal class MacAgeSignal(private val load:()->AgeRangeHelper=::bundledHelper) {
    /** Held here because native code alone does not keep a callback alive. */
    private var answer:AgeRangeHelper.Answer?=null

    suspend fun read(window:Window):AgeSignal {
        // macOS attaches its question to the window, which must be on screen first.
        while(!window.isShowing)delay(50)
        return read((window as? ComposeWindow)?.windowHandle ?: 0)
    }

    suspend fun read(windowHandle:Long):AgeSignal {
        val signal=CompletableDeferred<AgeSignal>()
        val receive=AgeRangeHelper.Answer {outcome,lower,upper->signal.complete(when(outcome) {
            0->ageSignalFromAppleRange(lower.takeIf {it>=0},upper.takeIf {it>=0})
            1->AgeSignal.Declined
            else->AgeSignal.Unavailable
        })}
        answer=receive
        // Throwable, because a library that does not load is an Error.
        try {load().melo_request_age_range(Pointer.createConstant(windowHandle),receive)}
        catch(_:Throwable) {signal.complete(AgeSignal.Unavailable)}
        return signal.await().also {answer=null}
    }
}

private fun bundledHelper():AgeRangeHelper {
    val name=System.mapLibraryName("melo_age_range")
    val source=checkNotNull(MacAgeSignal::class.java.getResourceAsStream("/native/${System.getProperty("os.arch")}/$name")) {"The packaged age-range helper is missing"}
    val folder=Files.createTempDirectory("shujaa-age-range-")
    val library=folder.resolve(name)
    source.use {Files.copy(it,library)}
    folder.toFile().deleteOnExit();library.toFile().deleteOnExit()
    return Native.load(library.toString(),AgeRangeHelper::class.java)
}
