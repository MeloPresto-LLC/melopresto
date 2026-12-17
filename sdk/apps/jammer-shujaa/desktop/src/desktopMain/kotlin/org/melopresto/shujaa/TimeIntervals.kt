// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

/** Read-only presentation index. Inclusive intervals retain old sustains and
 * simultaneous identities; results retain the source's painting order. */
internal class TimeIntervals<T>(values:List<T>,start:(T)->Long,end:(T)->Long) {
    private data class Entry<T>(val value:T,val ordinal:Int,val start:Long,val end:Long)
    private val entries=values.mapIndexed {i,v->Entry(v,i,start(v),end(v))}.sortedWith(compareBy({it.start},{it.ordinal}))
    private val maximum=LongArray(maxOf(1,entries.size*4)){Long.MIN_VALUE}
    init {if(entries.isNotEmpty())build(1,0,entries.size)}
    private fun build(node:Int,from:Int,to:Int):Long {
        val value=if(to-from==1)entries[from].end else {
            val middle=(from+to)/2
            maxOf(build(node*2,from,middle),build(node*2+1,middle,to))
        }
        maximum[node]=value;return value
    }
    fun overlapping(from:Long,to:Long):List<T> {
        require(from<=to)
        val found=mutableListOf<Entry<T>>()
        fun visit(node:Int,low:Int,high:Int) {
            if(maximum[node]<from || entries[low].start>to)return
            if(high-low==1){found.add(entries[low]);return}
            val middle=(low+high)/2;visit(node*2,low,middle);visit(node*2+1,middle,high)
        }
        if(entries.isNotEmpty())visit(1,0,entries.size)
        return found.sortedBy{it.ordinal}.map{it.value}
    }
}
