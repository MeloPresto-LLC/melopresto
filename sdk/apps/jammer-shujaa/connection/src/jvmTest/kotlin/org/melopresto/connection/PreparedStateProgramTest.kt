// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.connection
import org.json.JSONObject
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFails
import kotlin.test.assertFailsWith

class PreparedStateProgramTest {
    private fun identity(step:String,alter:Int,octave:Int,nPer:Int=0,nGen:Int=0)="""{"initial":{"step":"$step","alter":$alter,"octave":$octave},"displacement":{"nPer":$nPer,"nGen":$nGen}}"""
    private fun context(label:String,reference:String)="""{"tonic":[1,-2],"mode":"Do","tuning":{"period_cents":1200.0,"generator_cents":700.0,"reference_tone_hz":293.66,"tone_diamond_x":0.0,"tone_diamond_y":0.0},"label":"$label","reference":$reference}"""
    private fun program(version:Int=3,initial:String=identity("D",0,4,-1,2),second:String=identity("G",-1,4))=
        """{"version":$version,"initial_context":${context("start",initial)},"presets":[${context("one",identity("D",0,4))},${context("two",second)}],"steps":[]}"""
    private fun identities(program:String)=JSONObject(PreparedStateProgram(program).referenceIdentitiesJson)

    @Test fun everyStateHandsThePhoneItsReferencePitch() {
        val stated=identities(program())
        // The start was reached by a key change: D4 and the interval moved since.
        assertEquals("D",stated.getJSONObject("initial").getJSONObject("initial").getString("step"))
        assertEquals(listOf(-1,2),stated.getJSONObject("initial").getJSONObject("displacement").let{listOf(it.getInt("nPer"),it.getInt("nGen"))})
        assertEquals(2,stated.getJSONArray("presets").length())
        val second=stated.getJSONArray("presets").getJSONObject(1).getJSONObject("initial")
        assertEquals(listOf("G",-1,4),listOf(second.getString("step"),second.getInt("alter"),second.getInt("octave")))
        assertEquals(2,PreparedStateProgram(program()).commands.size)
    }
    @Test fun aStateThatDoesNotStateItsReferencePitchIsRefused() {
        assertFailsWith<IllegalArgumentException> {PreparedStateProgram(program(initial="null"))}
        assertFailsWith<IllegalArgumentException> {PreparedStateProgram(program(second="null"))}
        val unstated=JSONObject(program()).apply {getJSONArray("presets").getJSONObject(0).remove("reference")}.toString()
        assertFailsWith<IllegalArgumentException> {PreparedStateProgram(unstated)}
    }
    @Test fun aProgramOfAnotherVersionOrWithAMalformedIdentityIsRefused() {
        for(version in listOf(1,2,4))assertFailsWith<IllegalArgumentException> {PreparedStateProgram(program(version=version))}
        val malformed=listOf(
            """{"step":"D","alter":0,"octave":4}""",                                              // a bare pitch name
            """{"initial":{"step":"D","alter":0},"displacement":{"nPer":0,"nGen":0}}""",          // no octave
            """{"initial":{"step":"Db","alter":0,"octave":4},"displacement":{"nPer":0,"nGen":0}}""",
            """{"initial":{"step":"D","alter":0.5,"octave":4},"displacement":{"nPer":0,"nGen":0}}""",
            """{"initial":{"step":"D","alter":0,"octave":4},"displacement":{"nPer":0}}""",
            """{"initial":{"step":"D","alter":0,"octave":4},"displacement":{"nPer":0,"nGen":0},"hz":440}""",
        )
        for(reference in malformed)assertFails(reference) {PreparedStateProgram(program(second=reference))}
    }
}
