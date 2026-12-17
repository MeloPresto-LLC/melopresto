// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/** Bounded platform actor. Work never executes in the socket or audio callback. */
class SessionWorker(private val tick:()->Unit,private val failed:(String)->Unit):AutoCloseable {
    private val queue=ArrayBlockingQueue<()->Unit>(512)
    private val running=AtomicBoolean(true)
    private val overflow=AtomicBoolean(false)
    private val thread=Thread({
        while(running.get())try {
            if(overflow.getAndSet(false)) {queue.clear();failed("Session worker queue overflow; reconnect")}
            queue.poll(5,TimeUnit.MILLISECONDS)?.invoke()
            tick()
        }catch(_:InterruptedException){ }catch(error:Exception){failed(error.message ?: "Session worker failed")}
    },"MeloPresto performance session").apply {isDaemon=true;start()}
    fun submit(action:()->Unit):Boolean {
        if(!running.get())return false
        if(queue.offer(action))return true
        overflow.set(true);return false
    }
    override fun close() {
        if(!running.getAndSet(false))return
        thread.interrupt()
        if(Thread.currentThread()!=thread)thread.join(1000)
        queue.clear()
    }
}
