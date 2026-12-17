// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection

enum class UmpRoute { CI, NATIVE, SESSION }
data class RoutedUmp(val route:UmpRoute,val bytes:ByteArray)

/** A single SysEx8 stream, demultiplexed by the registered application family.
 * Full messages are bounded and validated before either decoder receives them. */
class UmpRouter {
    private val fragments=mutableListOf<ByteArray>()
    private var family:UmpRoute?=null
    private var size=0
    fun reset() {fragments.clear();family=null;size=0}
    fun receive(bytes:ByteArray):List<RoutedUmp> = try {
        NetworkMidi.validateUmp(bytes)
        val output=mutableListOf<RoutedUmp>()
        var offset=0
        while(offset<bytes.size) {
            val type=(bytes[offset].toInt() ushr 4) and 15
            require(type in 3..5) {"Unsupported UMP message type"}
            val length=if(type==5)16 else 8
            val packet=bytes.copyOfRange(offset,offset+length);offset+=length
            when(type) {
                3 -> output.add(RoutedUmp(UmpRoute.CI,packet))
                4 -> output.add(RoutedUmp(UmpRoute.NATIVE,packet))
                5 -> {
                    val status=(packet[1].toInt() ushr 4) and 15
                    val count=packet[1].toInt() and 15
                    require(packet[0].toInt()==0x50 && packet[2].toInt()==0 && status in 0..3 && count in 2..14) {"Unsupported SysEx8 group, stream or fragment"}
                    if(status<=1) {
                        require(family==null && count>=5) {"Interrupted SysEx8 message"}
                        family=when(packet[6].toInt() and 255) {0x4a->UmpRoute.NATIVE;0x53->UmpRoute.SESSION;else->throw IllegalArgumentException("Unknown SysEx8 family")}
                    } else require(family!=null) {"SysEx8 continuation without start"}
                    require(size+length<=65536) {"SysEx8 message exceeds session limit"}
                    fragments.add(packet);size+=length
                    if(status==0 || status==3) {
                        val complete=ByteArray(size);var at=0
                        fragments.forEach {it.copyInto(complete,at);at+=it.size}
                        output.add(RoutedUmp(checkNotNull(family),complete));reset()
                    }
                }
            }
        }
        output
    } catch(error:IllegalArgumentException) {reset();throw error}
}
