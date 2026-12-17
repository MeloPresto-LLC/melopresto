// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.session

import org.json.JSONArray
import org.json.JSONObject
import java.nio.file.Files
import java.nio.file.Path
import java.io.BufferedOutputStream
import org.melopresto.shujaa.bindings.recordingLimits

/** One worker appends original proof. No capture history is retained in JVM
 * objects. Completion callbacks consume the file before this owner closes it. */
class CaptureSpool(directory:Path):AutoCloseable {
    private val limits=JSONObject(recordingLimits())
    private val path=Files.createTempFile(directory,"capture-",".jsonl")
    private val output=BufferedOutputStream(Files.newOutputStream(path),65536)
    private var transferred=false
    private var bytes=0L
    var count=0;private set
    fun append(capture:JSONObject,beforeHost:Long,beforeFrame:Long,afterHost:Long,afterFrame:Long) {
        check(!transferred)
        val row=JSONObject().put("capture",capture).put("anchors",JSONArray().put(JSONArray().put(beforeHost).put(beforeFrame)).put(JSONArray().put(afterHost).put(afterFrame)))
        val encoded=(row.toString()+"\n").encodeToByteArray()
        require(encoded.size<=limits.getInt("row_bytes") && count<limits.getInt("captures") && bytes+encoded.size<=limits.getLong("total_bytes")){"Recording exceeds its supported capture bounds"}
        output.write(encoded);bytes+=encoded.size;count++
    }
    fun finish(replay:JSONObject):CapturedPerformance {
        check(!transferred);output.close();transferred=true
        return CapturedPerformance(replay,path,count)
    }
    override fun close() {output.close();if(!transferred)Files.deleteIfExists(path)}
}

class CapturedPerformance(val replay:JSONObject,val capturePath:Path,val captureCount:Int):AutoCloseable {
    /** Calibration has twelve taps; this explicitly bounded conversion retains
     * its original small JSON trial format and existing estimator contract. */
    fun calibrationJson():String {
        require(captureCount<=128){"Too many inputs for a twelve-beat calibration trial"}
        val copy=JSONObject(replay.toString());val captures=JSONArray();val anchors=linkedMapOf<Long,Long>()
        Files.newBufferedReader(capturePath).useLines {lines->lines.forEach {line->
            val row=JSONObject(line);captures.put(row.getJSONObject("capture"))
            val pairs=row.getJSONArray("anchors");repeat(pairs.length()){i->val pair=pairs.getJSONArray(i);val at=pair.getLong(0);val frame=pair.getLong(1);val prior=anchors.put(at,frame);check(prior==null || prior==frame){"Audio anchor changed"}}
        }}
        check(captures.length()==captureCount)
        copy.getJSONObject("capture_metadata").put("captures",captures).put("anchors",JSONArray().also {all->anchors.forEach{(at,frame)->all.put(JSONArray().put(at).put(frame))}})
        return copy.toString()
    }
    override fun close(){Files.deleteIfExists(capturePath)}
}
