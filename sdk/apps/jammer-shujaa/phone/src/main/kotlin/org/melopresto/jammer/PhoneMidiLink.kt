// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.jammer

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Handler
import android.os.Looper
import org.melopresto.connection.NetworkMidiEndpoint
import java.util.UUID

/** Android discovery adapter; native UMP and session policy are supplied separately. */
class PhoneMidiLink(
    context:Context,
    private val onEndpoints:(List<Endpoint>)->Unit,
    private val onState:(String)->Unit,
    onUmp:(ByteArray,Long)->Unit,
):AutoCloseable {
    data class Endpoint(val key:String,val name:String,val address:String,val port:Int,val instance:String)
    private val main=Handler(Looper.getMainLooper())
    private val nsd=context.getSystemService(NsdManager::class.java)
    private val preferences=context.getSharedPreferences("shujaa-midi",Context.MODE_PRIVATE)
    val instance=preferences.getString("instance",null) ?: UUID.randomUUID().toString().also {preferences.edit().putString("instance",it).apply()}
    private val endpoints=linkedMapOf<String,Endpoint>()
    private val resolving=ArrayDeque<NsdServiceInfo>()
    private var activeResolution=false
    private var discovering=false
    @Volatile private var closed=false
    private val midi=NetworkMidiEndpoint("Jammer Shujaa",instance,false,onUmp=onUmp,onState={state->if(!closed)onState(state)})
    private fun publish() {onEndpoints(endpoints.values.sortedBy {it.name}.toList())}
    private val listener=object:NsdManager.DiscoveryListener {
        override fun onDiscoveryStarted(type:String) {main.post {discovering=true}}
        override fun onDiscoveryStopped(type:String) {main.post {discovering=false}}
        override fun onStartDiscoveryFailed(type:String,error:Int) {main.post {discovering=false;if(!closed)onState("Automatic discovery unavailable; enter the Mac address")}}
        override fun onStopDiscoveryFailed(type:String,error:Int) {main.post {discovering=false}}
        override fun onServiceFound(info:NsdServiceInfo) {main.post {if(!closed && info.serviceType.startsWith("_midi2._udp")){resolving.addLast(info);resolveNext()}}}
        override fun onServiceLost(info:NsdServiceInfo) {main.post {endpoints.remove(info.serviceName);if(!closed)publish()}}
    }
    init {main.post {if(!closed)runCatching {nsd.discoverServices("_midi2._udp.",NsdManager.PROTOCOL_DNS_SD,listener)}.onFailure {onState("Automatic discovery unavailable; enter the Mac address")}}}
    private fun resolveNext() {
        if(closed || activeResolution || resolving.isEmpty())return
        activeResolution=true
        val next=resolving.removeFirst()
        @Suppress("DEPRECATION")
        nsd.resolveService(next,object:NsdManager.ResolveListener {
            override fun onResolveFailed(info:NsdServiceInfo,error:Int) {main.post {activeResolution=false;resolveNext()}}
            override fun onServiceResolved(info:NsdServiceInfo) {main.post {
                activeResolution=false
                if(!closed) {
                    val name=info.attributes["UMPEndpointName"]?.toString(Charsets.UTF_8)
                    val product=info.attributes["ProductInstanceId"]?.toString(Charsets.US_ASCII)
                    @Suppress("DEPRECATION") val address=info.host?.hostAddress
                    if(name!=null && product!=null && address!=null && info.port in 1..65535) {endpoints[info.serviceName]=Endpoint(info.serviceName,name,address,info.port,product);publish()}
                    resolveNext()
                }
            }}
        })
    }
    fun connect(address:String,port:Int) {check(!closed);midi.connect(address.trim(),port)}
    fun sessionSender():(ByteArray)->Boolean {val sender=midi.sessionSender();return {bytes->!closed && sender(bytes)}}
    fun disconnect() {if(!closed)midi.disconnect()}
    override fun close() {
        if(closed)return
        closed=true
        main.post {if(discovering)runCatching {nsd.stopServiceDiscovery(listener)};resolving.clear();endpoints.clear()}
        midi.close()
    }
}
