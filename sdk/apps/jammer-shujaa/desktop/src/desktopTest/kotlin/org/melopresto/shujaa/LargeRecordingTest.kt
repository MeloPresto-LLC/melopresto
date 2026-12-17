// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import org.json.JSONObject
import org.melopresto.shujaa.platform.LocalLibrary
import java.nio.file.Files
import java.util.UUID
import kotlin.test.*

class LargeRecordingTest {
    @Test fun streamedArchiveSavesAndListsOneHundredThousandCapturesWithSmallHeap() {
        val root=Files.createTempDirectory("shujaa-streamed-result")
        val library=LocalLibrary(root){it};val profile=library.createProfile("Streamed recording")
        val replay=JSONObject().put("game",JSONObject().put("arrangement","easy")).put("capture_metadata",JSONObject().put("version",6).put("interruptions",org.json.JSONArray()))
        val id=org.melopresto.shujaa.session.CaptureSpool(root).use {spool->
            repeat(100_000) {index->
                val host=100_000_000_000_000L+index*50_000_000L
                val capture=JSONObject().put("source_sequence",index+1).put("source_ns",host).put("received_host_ns",host+2_000_000).put("peer_minus_host_ns",0).put("uncertainty_ns",1_000_000).put("estimate_at_ns",host-100_000_000).put("host_ns",host).put("performance_us",index*50_000L).put("before_anchor",host).put("after_anchor",host).put("on",index%2==0).put("voice",1).put("n_per",0).put("n_gen",0).put("state_revision",1)
                spool.append(capture,host,index*2400L,host,index*2400L)
            }
            spool.finish(replay).use {recording->
                val bytes=Files.size(recording.capturePath)
                assertTrue(bytes>32L*1024*1024)
                println("STREAMED_RECORDING captures=100000 source_bytes="+bytes+" max_jvm_heap="+Runtime.getRuntime().maxMemory())
                library.saveRecording(profile.id,"a".repeat(64),"easy",false,"{\"completed\":true,\"score_milli\":0}",recording)
            }
        }
        val reopened=LocalLibrary(root){it}
        assertEquals(id,reopened.readResult(id).getString("id"))
        assertEquals(1,reopened.results(profile.id).size)
        java.util.zip.ZipFile(reopened.resultPath(id).toFile()).use {zip->
            val manifest=JSONObject(zip.getInputStream(zip.getEntry("manifest.json")).bufferedReader().use{it.readText()})
            assertEquals(100_000,manifest.getInt("capture_count"))
            var rows=0
            zip.getInputStream(zip.getEntry("captures.jsonl")).bufferedReader().useLines {lines->lines.forEach{line->
                val row=JSONObject(line);assertEquals(rows+1,row.getJSONObject("capture").getInt("source_sequence"));rows++
            }}
            assertEquals(100_000,rows)
        }
        Files.walk(root).use{paths->paths.sorted(Comparator.reverseOrder()).forEach(Files::deleteIfExists)}
    }
    @Test fun captureSizedPerformanceCanBeReadAfterReopening() {
        val root=Files.createTempDirectory("shujaa-long-result")
        val library=LocalLibrary(root){it};val profile=library.createProfile("Long recording")
        val id=UUID.randomUUID().toString();val path=root.resolve("results/$id.json")
        // Persistence fixture, not a claim of valid musical adjudication.
        // Stream realistic capture fields so fixture creation does not itself
        // retain the event history that this regression is intended to expose.
        val capture=JSONObject("""{"source_sequence":1,"source_ns":100000000000000,"received_host_ns":100000002000000,"peer_minus_host_ns":0,"uncertainty_ns":1000000,"estimate_at_ns":99999900000000,"host_ns":100000000000000,"performance_us":1000000,"before_anchor":99999995000000,"after_anchor":100000005000000,"on":true,"voice":1,"n_per":0,"n_gen":0,"state_revision":1}""").toString()
        Files.newBufferedWriter(path).use {out->
            out.write("""{"id":"$id","profile_id":"${profile.id}","song_sha256":"${"a".repeat(64)}","arrangement":"easy","practice":false,"created":"2026-09-10T00:00:00Z","view":{"completed":true},"replay":{"capture_metadata":{"captures":[""")
            repeat(100_000){if(it>0)out.write(",");out.write(capture)}
            out.write("]}}}")
        }
        assertTrue(Files.size(path)>32L*1024*1024)
        val reopened=LocalLibrary(root){it}
        assertEquals(id,reopened.readResult(id).getString("id"))
        Files.walk(root).use{paths->paths.sorted(Comparator.reverseOrder()).forEach(Files::deleteIfExists)}
    }
}
