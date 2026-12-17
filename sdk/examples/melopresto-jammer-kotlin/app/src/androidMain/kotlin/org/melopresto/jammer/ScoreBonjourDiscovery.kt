// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

package org.melopresto.jammer

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Handler
import android.os.Looper
import java.util.LinkedHashMap

/**
 * Discovers the Score service advertised by the user's computer. The TXT
 * record is intentionally treated as untrusted display data: the TLS
 * invitation remains the authority for the pinned peer identity.
 */
internal class ScoreBonjourDiscovery(
    context: Context,
    private val onUpdate: (List<Computer>, String) -> Unit,
) : AutoCloseable {
    data class Computer(
        val id: String,
        val name: String,
        val host: String,
        val port: Int,
        val protocolVersion: Int?,
        val pairingCode: String?,
    )

    private val handler = Handler(Looper.getMainLooper())
    private val nsd = context.getSystemService(NsdManager::class.java)
    private val computers = LinkedHashMap<String, Computer>()
    private val pending = ArrayDeque<NsdServiceInfo>()
    private var resolving = false
    private var discovering = false
    private var closed = false

    private val listener = object : NsdManager.DiscoveryListener {
        override fun onDiscoveryStarted(serviceType: String) {
            handler.post {
                publish(ScoreLinkStrings.discoveryLooking)
            }
        }

        override fun onDiscoveryStopped(serviceType: String) {
            handler.post {
                discovering = false
                publish(ScoreLinkStrings.discoveryStopped)
            }
        }

        override fun onStartDiscoveryFailed(serviceType: String, errorCode: Int) {
            handler.post {
                discovering = false
                publish(ScoreLinkStrings.discoveryUnavailable)
            }
        }

        override fun onStopDiscoveryFailed(serviceType: String, errorCode: Int) = Unit

        override fun onServiceFound(info: NsdServiceInfo) {
            handler.post {
                if (!closed && info.serviceType.startsWith(SERVICE_TYPE)) {
                    pending.addLast(info)
                    resolveNext()
                }
            }
        }

        override fun onServiceLost(info: NsdServiceInfo) {
            handler.post {
                if (!closed) {
                    computers.remove(info.serviceName)
                    publish(if (computers.isEmpty()) ScoreLinkStrings.discoveryNone else ScoreLinkStrings.discoveryFound)
                }
            }
        }
    }

    init {
        handler.post {
            if (closed) return@post
            runCatching {
                nsd.discoverServices(SERVICE_TYPE, NsdManager.PROTOCOL_DNS_SD, listener)
                discovering = true
            }.onFailure {
                publish(ScoreLinkStrings.discoveryUnavailable)
            }
        }
    }

    private fun resolveNext() {
        if (closed || resolving || pending.isEmpty()) return
        resolving = true
        val candidate = pending.removeFirst()
        @Suppress("DEPRECATION")
        nsd.resolveService(candidate, object : NsdManager.ResolveListener {
            override fun onResolveFailed(serviceInfo: NsdServiceInfo, errorCode: Int) {
                handler.post {
                    resolving = false
                    resolveNext()
                }
            }

            override fun onServiceResolved(serviceInfo: NsdServiceInfo) {
                handler.post {
                    resolving = false
                    if (!closed) {
                        @Suppress("DEPRECATION")
                        val host = serviceInfo.host?.hostAddress
                        val port = serviceInfo.port
                        if (host != null && port in 1..65535) {
                            val attrs = serviceInfo.attributes
                            val pv = attrs["pv"]?.toString(Charsets.US_ASCII)?.toIntOrNull()
                            val code = attrs["pc"]?.toString(Charsets.US_ASCII)?.takeIf { it.matches(Regex("\\d{6}")) }
                            computers[serviceInfo.serviceName] = Computer(
                                id = serviceInfo.serviceName,
                                name = attrs["n"]?.toString(Charsets.UTF_8)?.ifBlank { serviceInfo.serviceName }
                                    ?: serviceInfo.serviceName,
                                host = host,
                                port = port,
                                protocolVersion = pv,
                                pairingCode = code,
                            )
                            publish(ScoreLinkStrings.discoveryFound)
                        }
                    }
                    resolveNext()
                }
            }
        })
    }

    private fun publish(status: String) {
        if (closed) return
        val values = computers.values.filter { it.protocolVersion == null || it.protocolVersion == 1 }
        val versionProblem = computers.values.firstOrNull { it.protocolVersion != null && it.protocolVersion != 1 }
        onUpdate(values.toList(), if (versionProblem != null) ScoreLinkStrings.tooOldComputer else status)
    }

    override fun close() {
        if (closed) return
        closed = true
        handler.post {
            if (discovering) runCatching { nsd.stopServiceDiscovery(listener) }
            pending.clear()
            computers.clear()
        }
    }

    private companion object {
        const val SERVICE_TYPE = "_melopresto-score._tcp."
    }
}
