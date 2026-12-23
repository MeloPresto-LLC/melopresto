// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import org.melopresto.agegate.AgeGate
import org.melopresto.agegate.AgeGateRecord
import org.melopresto.agegate.AgeGateScreen
import org.melopresto.agegate.AgeGateStep
import org.melopresto.agegate.AgeGateStore
import org.melopresto.agegate.AgeSignal
import org.melopresto.agegate.isUnitedStatesRegion

/** Composes the game only once the first-run age gate has been passed. */
@Composable internal fun AgeGated(
    store:AgeGateStore,
    readSignal:suspend ()->AgeSignal,
    requiresUsState:Boolean=isUnitedStatesRegion(),
    content:@Composable ()->Unit,
) {
    val gate=remember {AgeGate(store,readsAgeSignal=true,requiresUsState=requiresUsState)}
    if(gate.step==AgeGateStep.Passed) {content();return}
    LaunchedEffect(gate) {if(gate.step==AgeGateStep.AwaitingSignal)gate.receiveSignal(readSignal())}
    AgeGateScreen(gate,"Jammer Shujaa")
}

/** One word in a local file. A file that cannot be written leaves the outcome in force until the app closes. */
internal class FileAgeGateStore(private val file:Path):AgeGateStore {
    override fun read():AgeGateRecord? = AgeGateRecord.fromKey(runCatching {Files.readString(file).trim()}.getOrNull())
    override fun write(record:AgeGateRecord) {
        runCatching {
            Files.createDirectories(file.parent)
            val temporary=Files.createTempFile(file.parent,".age-gate-",".tmp")
            try {Files.writeString(temporary,record.key);Files.move(temporary,file,StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING)}
            finally {Files.deleteIfExists(temporary)}
        }
    }
}
