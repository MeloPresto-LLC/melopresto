// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import org.json.JSONObject

/** Reader for the Rust SDK manifest. Instrument note support is queried from
 * the native Kernel; this transport adapter has no pitch or note-range tables. */
internal object PreparationRequirements {
    private val fields=setOf("version","song_sha256","title","arrangement","generation","rule_version","settings","layout","required_notes","required_polyphony","required_capabilities","state_revisions","state_map_sha256")
    private val capabilities=setOf("native-midi2","source-capture-clock","structural-note-identity")
    private val supportedCapabilities=capabilities+setOf("authored-state-changes","live-state-gestures")
    private fun integer(value:Any):Long {require(value is Number);return value.toString().toLongOrNull() ?: error("Manifest integer is not exact")}
    private fun text(value:Any):String {require(value is String);return value}
    fun verify(bytes:ByteArray,noteIndex:(Int,Int)->Int,voiceCapacity:Int):String {
        require(bytes.size in 1..32768)
        val value=JSONObject(bytes.decodeToString(throwOnInvalidSequence=true))
        require(value.keys().asSequence().toSet()==fields) {"Unsupported song preparation fields"}
        require(integer(value.get("version"))==1L && integer(value.get("rule_version"))==1L) {"The phone and game require matching versions"}
        for(key in listOf("song_sha256","state_map_sha256"))require(text(value.get(key)).matches(Regex("[a-f0-9]{64}"))) {"Invalid song fingerprint"}
        require(text(value.get("generation")).matches(Regex("[a-fA-F0-9]{8}(-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}")))
        val title=text(value.get("title"));require(title.isNotBlank())
        require(text(value.get("arrangement")).isNotBlank())
        require(text(value.get("layout"))=="whobawi-offset-v1") {"This phone does not support the requested button field"}
        val settings=value.getJSONObject("settings")
        require(settings.keys().asSequence().toSet()==setOf("speed_milli","practice") && settings.get("practice") is Boolean && integer(settings.get("speed_milli")) in 1..65535)
        val required=value.getJSONArray("required_capabilities")
        val requested=(0 until required.length()).map{text(required.get(it))}
        require(requested.toSet().size==requested.size && requested.containsAll(capabilities))
        require(requested.all{it in supportedCapabilities}) {
            when {
                "authored-state-changes" in requested -> "The phone cannot yet follow this song's musical state changes."
                "live-state-gestures" in requested -> "The phone cannot yet perform this song's required state gestures."
                else -> "Update the phone application to support this song."
            }
        }
        require(integer(value.get("required_polyphony")) in 1..voiceCapacity.toLong()) {"This arrangement needs more simultaneous notes than the phone supports"}
        val revisions=value.getJSONArray("state_revisions")
        require(revisions.length()>0)
        var previous=0L
        for(i in 0 until revisions.length()){val revision=integer(revisions.get(i));require(revision>previous);previous=revision}
        val notes=value.getJSONArray("required_notes");require(notes.length()>0)
        val seen=mutableSetOf<Pair<Int,Int>>()
        for(i in 0 until notes.length()) {
            val note=notes.getJSONArray(i);require(note.length()==2)
            val period=integer(note.get(0));val generator=integer(note.get(1))
            require(period in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong() && generator in Int.MIN_VALUE.toLong()..Int.MAX_VALUE.toLong())
            val point=period.toInt() to generator.toInt();require(seen.add(point))
            require(noteIndex(point.first,point.second)>=0) {"The phone cannot reach one of this arrangement's notes"}
        }
        return title
    }
}
