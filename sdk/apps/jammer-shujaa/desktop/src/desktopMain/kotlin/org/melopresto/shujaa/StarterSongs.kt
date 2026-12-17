// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.json.JSONObject
import org.melopresto.shujaa.platform.LocalLibrary
import java.nio.file.Files
import java.nio.file.StandardCopyOption

/** Content-addressed import adds new bundled exercises on upgrade without
 * replacing a player's imported or corrected songs. */
object StarterSongs {
    fun names():List<String> {
        val source=checkNotNull(javaClass.getResourceAsStream("/songs/catalog.json")).bufferedReader().use{it.readText()}
        val catalog=JSONObject(source);require(catalog.getInt("version")==1)
        val songs=catalog.getJSONArray("songs");require(songs.length() in 1..64)
        val names=(0 until songs.length()).map{songs.getString(it)}
        require(names.distinct().size==names.size && names.all{it.matches(Regex("[A-Za-z0-9_]+"))})
        return names
    }
    fun install(library:LocalLibrary):List<String> = names().map {name->
        val temporary=Files.createTempFile("shujaa-starter-",".melosong")
        try {
            checkNotNull(javaClass.getResourceAsStream("/songs/$name.melosong")).use{Files.copy(it,temporary,StandardCopyOption.REPLACE_EXISTING)}
            library.importSong(temporary)
        }finally {Files.deleteIfExists(temporary)}
    }
}
