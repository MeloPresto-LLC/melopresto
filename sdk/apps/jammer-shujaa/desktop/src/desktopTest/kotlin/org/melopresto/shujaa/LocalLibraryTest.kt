// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.melopresto.shujaa.platform.*
import org.json.JSONObject
import java.nio.file.Files
import kotlin.test.*

class LocalLibraryTest {
    private fun writeLegacyResult(library:LocalLibrary,profile:String,song:String,arrangement:String,practice:Boolean,view:String,replay:String):String {
        val id=java.util.UUID.randomUUID().toString()
        val value=JSONObject().put("id",id).put("profile_id",profile).put("song_sha256",song).put("arrangement",arrangement).put("practice",practice).put("created",java.time.Instant.now().toString()).put("view",JSONObject(view)).put("replay",JSONObject(replay))
        Files.writeString(library.root.resolve("results").resolve(id+".json"),value.toString())
        return id
    }
    @Test fun namedSoundRestoresOpaqueStateParametersEffectOrderAndSelection() {
        val root=Files.createTempDirectory("shujaa-sound-settings");val library=LocalLibrary(root){it}
        val setup="""{"version":1,"instrument":{"path":"/Synth.vst3","state":[0,255,128],"parameters":[{"id":4294967295,"value":0.25}]},"effects":[{"path":"/Gain.vst3"},{"path":"/Delay.vst3"}]}"""
        val id=library.saveSound("Quiet accompaniment",setup)
        val reopened=LocalLibrary(root){it}
        assertEquals("Quiet accompaniment",reopened.sounds().single().name)
        assertTrue(JSONObject(setup).similar(JSONObject(reopened.readSound(id))))
        assertTrue(JSONObject(setup).similar(JSONObject(checkNotNull(reopened.selectedSound()))))
        assertFailsWith<IllegalArgumentException>{reopened.saveSound(" ",setup)}
        assertFailsWith<IllegalArgumentException>{reopened.readSound("../outside")}
        assertEquals(1,reopened.sounds().size)
        reopened.selectSound(null);assertNull(reopened.selectedSound())
    }
    @Test fun journalReadsOneProfileAndSongAfterReopeningAndReportsDamagedFiles() {
        val root=Files.createTempDirectory("shujaa-journal-test");val library=LocalLibrary(root){it}
        val first=library.createProfile("First");val other=library.createProfile("Other")
        val id=writeLegacyResult(library,first.id,"a".repeat(64),"easy",true,"{}","{}")
        writeLegacyResult(library,other.id,"a".repeat(64),"easy",true,"{}","{}")
        writeLegacyResult(library,first.id,"b".repeat(64),"easy",true,"{}","{}")
        writeLegacyResult(library,first.id,"a".repeat(64),"easy",false,"{}","{}")
        Files.writeString(root.resolve("results/damaged.json"),"{")
        val reopened=LocalLibrary(root){it};val accepted=mutableListOf<String>();val errors=mutableListOf<String>()
        reopened.visitPracticeResults(first.id,"a".repeat(64),{accepted+=it.getString("id")},{name,_->errors+=name})
        assertEquals(listOf(id),accepted);assertEquals(listOf("damaged.json"),errors)
        assertEquals(first.id,reopened.readResult(id).getString("profile_id"))
    }
    @Test fun keepsOriginalAndCanonicalSongAndIsIdempotent() {
        val root=Files.createTempDirectory("shujaa-library-test")
        val source=root.resolve("source.melosong")
        Files.writeString(source,"{\"title\":\"First\"}")
        val library=LocalLibrary(root.resolve("library")) {JSONObject(it).put("validated",true).toString()}
        val first=library.importSong(source)
        assertEquals(first,library.importSong(source))
        assertTrue(JSONObject(library.readSong(first)).getBoolean("validated"))
        assertEquals("{\"title\":\"First\"}",Files.readString(library.original(first)))
        assertEquals(1,library.songs().size)
    }
    @Test fun reviewedBinaryImportPreservesExactBytesAndRequiresTheirProvenance() {
        val root=Files.createTempDirectory("shujaa-reviewed-binary")
        val source=root.resolve("original.mid")
        val bytes=byteArrayOf(0,127,-1,-128,10)
        Files.write(source,bytes)
        val digest=java.security.MessageDigest.getInstance("SHA-256").digest(bytes).joinToString(""){"%02x".format(it)}
        val library=LocalLibrary(root.resolve("library")){it}
        val canonical=JSONObject().put("title","Reviewed").put("provenance",org.json.JSONArray().put(JSONObject().put("name","original.mid").put("sha256",digest))).toString()
        val id=library.importReviewed(source,bytes,canonical)
        assertContentEquals(bytes,Files.readAllBytes(library.original(id)))
        assertEquals(id,library.importReviewed(source,bytes,canonical))
        assertFailsWith<IllegalArgumentException>{library.importReviewed(source,byteArrayOf(1),canonical)}
        assertEquals(1,library.songs().size)
    }
    @Test fun rejectsUnsafeAssetsAndFailedValidationDoesNotPublish() {
        val root=Files.createTempDirectory("shujaa-invalid-test")
        val source=root.resolve("source.melosong")
        Files.writeString(source,"{\"backing\":[{\"relative_path\":\"../secret\",\"sha256\":\"bad\"}]}")
        val library=LocalLibrary(root.resolve("library")) {it}
        assertFailsWith<IllegalArgumentException> {library.importSong(source)}
        assertTrue(library.songs().isEmpty())
    }
    @Test fun profileAndResultRoundTripAndPracticeIsNotLeaderboard() {
        val root=Files.createTempDirectory("shujaa-profile-test")
        val library=LocalLibrary(root) {it}
        val profile=library.createProfile("Player one")
        writeLegacyResult(library,profile.id,"a".repeat(64),"hard",false,"{\"score_milli\":1000}","{}")
        writeLegacyResult(library,profile.id,"a".repeat(64),"hard",true,"{\"score_milli\":0}","{}")
        val reopened=LocalLibrary(root) {it}
        assertEquals("Player one",reopened.profiles().single().name)
        assertEquals(2,reopened.results(profile.id).size)
        assertEquals(1,reopened.leaderboard("a".repeat(64),"hard").size)
    }
    @Test fun correctionsValidateBeforeCommitAndUndoRedoPreserveDocument() {
        val history=SongEdits("{\"title\":\"Original\"}") {text -> val obj=JSONObject(text);require(obj.getString("title").isNotBlank());obj.toString()}
        history.edit {it.put("title","Corrected")}
        assertFailsWith<IllegalArgumentException> {history.edit {it.put("title","")}}
        assertEquals("Corrected",JSONObject(history.document).getString("title"))
        assertTrue(history.undo())
        assertEquals("Original",JSONObject(history.document).getString("title"))
        assertTrue(history.redo())
        assertEquals("Corrected",JSONObject(history.document).getString("title"))
    }
}
