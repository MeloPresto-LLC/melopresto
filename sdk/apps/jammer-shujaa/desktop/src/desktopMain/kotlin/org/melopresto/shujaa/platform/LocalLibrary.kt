// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.platform

import org.json.JSONObject
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.security.MessageDigest
import java.time.Instant
import java.util.UUID

/** Local persistence. Musical documents are accepted only through the injected Kernel validator. */
class LocalLibrary(val root:Path,private val validateSong:(String)->String) {
    data class SongEntry(val hash:String,val title:String,val artist:String)
    data class Profile(val id:String,val name:String,val calibrations:List<String> = emptyList())
    init {listOf("songs","profiles","results","sounds").forEach {Files.createDirectories(root.resolve(it))}}
    data class SoundEntry(val id:String,val name:String)
    fun sounds():List<SoundEntry> = Files.list(root.resolve("sounds")).use {paths->paths.filter {it.fileName.toString().endsWith(".json")}.map {path->
        val json=JSONObject(boundedRead(path,64L*1024*1024).toString(Charsets.UTF_8));SoundEntry(checkedId(json.getString("id")),json.getString("name"))
    }.toList().sortedBy {it.name.lowercase()}}
    fun readSound(id:String):String=JSONObject(boundedRead(root.resolve("sounds").resolve("${checkedId(id)}.json"),64L*1024*1024).toString(Charsets.UTF_8)).getJSONObject("setup").toString()
    @Synchronized fun saveSound(name:String,setup:String):String {
        require(name.isNotBlank() && name.length<=120){"Choose a sound name of 1–120 characters"}
        val id=UUID.randomUUID().toString()
        val bytes=JSONObject().put("id",id).put("name",name.trim()).put("setup",JSONObject(setup)).toString().toByteArray()
        require(bytes.size<=64*1024*1024){"Sound settings exceed 64 MiB"}
        atomicWrite(root.resolve("sounds").resolve("$id.json"),bytes);selectSound(id);return id
    }
    fun selectedSound():String? {
        val path=root.resolve("selected-sound.json");if(!Files.exists(path))return null
        val json=JSONObject(boundedRead(path,1024).toString(Charsets.UTF_8))
        return if(json.isNull("id"))null else readSound(json.getString("id"))
    }
    @Synchronized fun selectSound(id:String?) {id?.let{readSound(it)};atomicWrite(root.resolve("selected-sound.json"),JSONObject().put("id",id ?: JSONObject.NULL).toString().toByteArray())}
    private fun hash(bytes:ByteArray)=MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") {"%02x".format(it)}
    private fun checkedHash(value:String):String {require(value.matches(Regex("[a-f0-9]{64}")));return value}
    private fun checkedId(value:String):String {require(UUID.fromString(value).toString()==value);return value}
    private fun boundedRead(path:Path,limit:Long=32L*1024*1024):ByteArray {
        require(Files.isRegularFile(path) && Files.size(path)<=limit) {"File exceeds the supported size"}
        val bytes=Files.readAllBytes(path)
        require(bytes.size<=limit)
        return bytes
    }
    private fun atomicWrite(path:Path,bytes:ByteArray) {
        val temp=Files.createTempFile(path.parent,".writing-",".tmp")
        try {Files.write(temp,bytes);Files.move(temp,path,StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING)}
        finally {Files.deleteIfExists(temp)}
    }
    @Synchronized fun importSong(source:Path,convert:((String)->String)?=null):String {
        val original=boundedRead(source)
        val text=original.toString(Charsets.UTF_8)
        val canonical=validateSong(convert?.invoke(text) ?: text)
        return persistImport(source,original,canonical,false)
    }
    @Synchronized fun importReviewed(source:Path,original:ByteArray,reviewed:String):String {
        require(original.size<=32*1024*1024) {"Source exceeds import bounds"}
        val canonical=validateSong(reviewed)
        val provenance=JSONObject(canonical).getJSONArray("provenance")
        require((0 until provenance.length()).any {val record=provenance.getJSONObject(it);record.getString("sha256")==hash(original) && record.getString("name")==source.fileName.toString()}) {"Reviewed song does not identify the original source bytes"}
        return persistImport(source,original,canonical,true)
    }
    private fun persistImport(source:Path,original:ByteArray,canonical:String,interchange:Boolean):String {
        val document=JSONObject(canonical)
        val bytes=canonical.toByteArray(Charsets.UTF_8)
        val id=hash(bytes)
        val destination=root.resolve("songs").resolve(id)
        if(Files.exists(destination)) {check(hash(boundedRead(destination.resolve("song.melosong")))==id) {"Stored song is damaged"};return id}
        val backing=document.optJSONArray("backing")
        val assets=linkedMapOf<String,Pair<Path,String>>()
        val parent=source.toAbsolutePath().parent.toRealPath()
        if(backing!=null) for(i in 0 until backing.length()) {
            val item=backing.getJSONObject(i)
            val relative=item.getString("relative_path")
            val path=Path.of(relative)
            require(!path.isAbsolute && path.none {it.toString()==".."} && relative!="song.melosong" && relative!="original.melosong" && relative!="source.json" && path.first().toString()!="original") {"Unsafe backing path"}
            val resolved=parent.resolve(path).toRealPath()
            require(resolved.startsWith(parent)) {"Backing must be inside the song folder"}
            require(Files.isRegularFile(resolved) && Files.size(resolved)<=512L*1024*1024) {"Backing exceeds the supported size"}
            val expected=checkedHash(item.getString("sha256"))
            require(assets[relative]?.second?.let{it==expected} ?: true) {"Conflicting backing checksums: $relative"}
            assets[relative]=resolved to expected
        }
        val staging=Files.createTempDirectory(root.resolve("songs"),".import-")
        try {
            Files.write(staging.resolve("song.melosong"),bytes)
            if(interchange) {
                Files.createDirectory(staging.resolve("original"))
                Files.write(staging.resolve("original/source"),original)
                Files.writeString(staging.resolve("source.json"),JSONObject().put("name",source.fileName.toString()).put("sha256",hash(original)).toString())
            }else Files.write(staging.resolve("original.melosong"),original)
            val buffer=ByteArray(65536)
            assets.forEach {(relative,asset)->
                val path=staging.resolve(relative);Files.createDirectories(path.parent)
                val digest=MessageDigest.getInstance("SHA-256");var total=0L
                Files.newInputStream(asset.first).use {input->Files.newOutputStream(path,java.nio.file.StandardOpenOption.CREATE_NEW,java.nio.file.StandardOpenOption.WRITE).use {output->
                    while(true) {
                        val count=input.read(buffer);if(count<0)break
                        total+=count;require(total<=512L*1024*1024) {"Backing grew beyond the supported size"}
                        digest.update(buffer,0,count);output.write(buffer,0,count)
                    }
                }}
                require(digest.digest().joinToString(""){"%02x".format(it)}==asset.second) {"Backing checksum does not match: $relative"}
            }
            Files.move(staging,destination,StandardCopyOption.ATOMIC_MOVE)
        } finally {
            if(Files.exists(staging))Files.walk(staging).use {paths->paths.sorted(Comparator.reverseOrder()).forEach(Files::deleteIfExists)}
        }
        return id
    }
    fun songs():List<SongEntry> = Files.list(root.resolve("songs")).use {paths->paths.filter {it.fileName.toString().matches(Regex("[a-f0-9]{64}"))}.map {path->
        val document=JSONObject(readSong(path.fileName.toString()))
        SongEntry(path.fileName.toString(),document.optString("title","Untitled"),document.optString("artist",""))
    }.toList().sortedBy {it.title.lowercase()}}
    fun readSong(hash:String)=boundedRead(root.resolve("songs").resolve(checkedHash(hash)).resolve("song.melosong")).toString(Charsets.UTF_8)
    fun original(hash:String):Path {val folder=songFolder(hash);return if(Files.exists(folder.resolve("source.json")))folder.resolve("original/source") else folder.resolve("original.melosong")}
    fun songFolder(hash:String):Path=root.resolve("songs").resolve(checkedHash(hash))
    @Synchronized fun createProfile(name:String):Profile {
        require(name.isNotBlank() && name.length<=80) {"Enter a name of 1–80 characters"}
        val profile=Profile(UUID.randomUUID().toString(),name.trim());saveProfile(profile);return profile
    }
    @Synchronized fun saveProfile(profile:Profile) {
        require(profile.name.isNotBlank() && profile.name.length<=80 && profile.calibrations.size<=32 && profile.calibrations.all{it.length<=16384})
        val json=JSONObject().put("id",checkedId(profile.id)).put("name",profile.name).put("calibrations",org.json.JSONArray(profile.calibrations.map(::JSONObject)))
        atomicWrite(root.resolve("profiles").resolve("${profile.id}.json"),json.toString().toByteArray())
    }
    fun profiles():List<Profile> = Files.list(root.resolve("profiles")).use {paths->paths.filter {it.fileName.toString().endsWith(".json")}.map {path->
        val json=JSONObject(boundedRead(path,524288).toString(Charsets.UTF_8))
        val records=json.optJSONArray("calibrations") ?: org.json.JSONArray()
        Profile(checkedId(json.getString("id")),json.getString("name"),(0 until records.length()).map{records.getJSONObject(it).toString()})
    }.toList().sortedBy {it.name.lowercase()}}
    @Synchronized fun saveRecording(profileId:String,songHash:String,arrangement:String,practice:Boolean,view:String,recording:org.melopresto.shujaa.session.CapturedPerformance):String {
        checkedId(profileId);checkedHash(songHash);require(profiles().any{it.id==profileId})
        val id=UUID.randomUUID().toString()
        val result=JSONObject().put("id",id).put("profile_id",profileId).put("song_sha256",songHash).put("arrangement",arrangement).put("practice",practice).put("created",Instant.now().toString()).put("view",JSONObject(view)).put("replay",recording.replay)
        val temporary=Files.createTempDirectory(root.resolve("results"),".recording-");val draft=temporary.resolve("recording.shujaa")
        try {
            org.melopresto.shujaa.bindings.recordingWriteDraft(draft.toString(),result.toString(),recording.capturePath.toString(),recording.captureCount.toUInt())
            Files.move(draft,root.resolve("results").resolve(id+".shujaa"),StandardCopyOption.ATOMIC_MOVE)
        }finally {Files.deleteIfExists(draft);Files.deleteIfExists(temporary)}
        return id
    }
    fun resultPath(id:String):Path {
        val name=checkedId(id);val folder=root.resolve("results")
        val archive=folder.resolve(name+".shujaa");val legacy=folder.resolve(name+".json")
        require(!(Files.exists(archive) && Files.exists(legacy))){"Recording identity is ambiguous"}
        return if(Files.exists(archive))archive else legacy
    }
    private fun isResult(path:Path)=path.fileName.toString().let{it.endsWith(".json") || it.endsWith(".shujaa")}
    private fun resultHeader(path:Path)=JSONObject(org.melopresto.shujaa.bindings.recordingSummary(path.toString()))
    fun results(profileId:String?=null):List<JSONObject> {
        profileId?.let(::checkedId)
        return Files.list(root.resolve("results")).use {paths->paths.filter(::isResult).map(::resultHeader).toList().filter {profileId==null || it.getString("profile_id")==profileId}.sortedByDescending {Instant.parse(it.getString("created"))}}
    }
    fun readResult(id:String):JSONObject=resultHeader(resultPath(id))
    /** Feed each recording to the Rust journal without retaining capture arrays
     * from all attempts at once. A damaged file does not conceal valid history. */
    fun visitPracticeResults(profileId:String,songHash:String,onResult:(JSONObject)->Unit,onError:(String,String)->Unit) {
        checkedId(profileId);checkedHash(songHash)
        Files.list(root.resolve("results")).use {paths->paths.filter(::isResult).forEach {path->
            try {
                val result=resultHeader(path)
                if(result.getString("profile_id")==profileId && result.getString("song_sha256")==songHash && result.getBoolean("practice")) {
                    checkedId(result.getString("id"));Instant.parse(result.getString("created"));onResult(result)
                }
            }catch(error:Exception){if(error is java.util.concurrent.CancellationException)throw error;onError(path.fileName.toString(),error.message ?: "Recording could not be read")}
        }}
    }
    fun leaderboard(songHash:String,arrangement:String):List<JSONObject> = results().filter {!it.getBoolean("practice") && it.getString("song_sha256")==songHash && it.getString("arrangement")==arrangement && (it.getJSONObject("replay").optJSONObject("capture_metadata")?.optJSONArray("interruptions")?.length() ?: 0)==0}.sortedByDescending {it.getJSONObject("view").getLong("score_milli")}
}

/** Validate edits transactionally; source documents and unrecognized fields remain intact. */
class SongEdits(initial:String,private val validate:(String)->String) {
    var document=validate(initial);private set
    private val undo=ArrayDeque<String>()
    private val redo=ArrayDeque<String>()
    fun edit(change:(JSONObject)->Unit) {
        val updated=JSONObject(document);change(updated)
        transform {updated.toString()}
    }
    fun transform(change:(String)->String) {
        val accepted=validate(change(document))
        undo.addLast(document);while(undo.size>50)undo.removeFirst()
        document=accepted;redo.clear()
    }
    fun undo():Boolean {if(undo.isEmpty())return false;redo.addLast(document);document=undo.removeLast();return true}
    fun redo():Boolean {if(redo.isEmpty())return false;undo.addLast(document);document=redo.removeLast();return true}
}
