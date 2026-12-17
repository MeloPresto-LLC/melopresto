// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.session
import org.melopresto.connection.*
import org.melopresto.shujaa.bindings.*
import java.security.SecureRandom

fun desktopNative(initiator:Boolean=true):PerformanceNative {
    val ci=MidiCiNegotiation.development(SecureRandom().nextInt(0x0fffff00).toUInt(),initiator)
    val port=NativeMidiPort(null,true)
    val decoder=SessionSysex8Decoder()
    return JsonPerformanceNative(NativeBridgeFunctions(ci::begin,ci::receiveJson,ci::sendDefinitionJson,ci::verifySnapshotJson,port::prepareSnapshot,::sessionSysex8Encode,decoder::receive,port::encodeEvent,port::receiveUmp,{decoder.close();port.close();ci.close()},ci::verifyPreparedJson,::dtf0NoteForPeriodGenerator,{port.voiceCapacity().toInt()},port::updateSnapshot))
}
