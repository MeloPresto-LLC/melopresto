// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.platform

import java.lang.ref.WeakReference
import java.util.WeakHashMap
import javax.jmdns.impl.DNSTaskStarter
import javax.jmdns.impl.JmDNSImpl

/** JmDNS 3.6.2 eagerly constructs a starter before putIfAbsent. Concurrent
 * first callers can discard a starter while its non-daemon timers stay alive.
 * Its supported factory delegate lets this application serialize construction.
 * Weak keys AND values avoid retaining closed discovery instances through the
 * starter's back-reference. The upstream factory owns the live strong reference.
 */
internal object DiscoveryTimers {
    private val starters=WeakHashMap<JmDNSImpl,WeakReference<DNSTaskStarter>>()
    init {DNSTaskStarter.Factory.setClassDelegate(::starter)}
    fun install() = Unit
    @Synchronized fun cancelOwned(dns:JmDNSImpl) {
        // close() can lose its cancellation tie-break to recovery. Cancel the
        // exact owned starter without invoking getStarter (which can recreate it).
        starters[dns]?.get()?.let {it.cancelTimer();it.cancelStateTimer()}
    }
    @Synchronized fun starter(dns:JmDNSImpl):DNSTaskStarter {
        starters[dns]?.get()?.let {return it}
        val value=DNSTaskStarter.DNSTaskStarterImpl(dns)
        if(dns.isCanceling || dns.isCanceled || dns.isClosing || dns.isClosed) {
            value.cancelTimer();value.cancelStateTimer()
        }
        starters[dns]=WeakReference(value)
        return value
    }
}
