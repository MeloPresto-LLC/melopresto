// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import org.melopresto.shujaa.platform.LocalLibrary
import org.json.JSONObject
import org.json.JSONArray
import java.nio.file.Files
import java.nio.file.Path
import java.security.MessageDigest
import kotlin.test.*

class BackingImportTest {
    private fun digest(path:Path):String {
        val hash=MessageDigest.getInstance("SHA-256");val buffer=ByteArray(65536)
        Files.newInputStream(path).use {input->while(true){val n=input.read(buffer);if(n<0)break;hash.update(buffer,0,n)}}
        return hash.digest().joinToString(""){"%02x".format(it)}
    }
    @Test fun importsMultipleRecordingsWithinSixtyFourMiBHeapAndCleansFailedImports() {
        val root=Files.createTempDirectory("shujaa-bounded-import")
        try {
            val assets=JSONArray();val buffer=ByteArray(65536){(it%113).toByte()}
            for(name in listOf("first.wav","second.wav")) {
                val path=root.resolve(name)
                Files.newOutputStream(path).use {output->repeat(768){output.write(buffer)}}
                assets.put(JSONObject().put("relative_path",name).put("sha256",digest(path)))
            }
            val song=JSONObject().put("title","Bounded import control").put("backing",assets)
            val source=root.resolve("source.melosong");Files.writeString(source,song.toString())
            val library=LocalLibrary(root.resolve("library")){it};val id=library.importSong(source)
            for(index in 0 until assets.length()) {
                val asset=assets.getJSONObject(index)
                assertEquals(asset.getString("sha256"),digest(library.songFolder(id).resolve(asset.getString("relative_path"))))
            }
            song.put("title","Damaged import");assets.getJSONObject(1).put("sha256","0".repeat(64));Files.writeString(source,song.toString())
            assertFailsWith<IllegalArgumentException>{library.importSong(source)}
            Files.list(root.resolve("library/songs")).use{assertEquals(1,it.count(),"A bad final asset must not publish a song or leave staging files")}
        }finally{Files.walk(root).use{paths->paths.sorted(Comparator.reverseOrder()).forEach(Files::deleteIfExists)}}
    }
}
