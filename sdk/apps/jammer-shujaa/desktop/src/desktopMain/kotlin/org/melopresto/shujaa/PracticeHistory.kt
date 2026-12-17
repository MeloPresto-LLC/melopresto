// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

internal fun savedPracticeResume(journal:JSONObject?,requestJson:String):JSONObject? {
    val request=JSONObject(requestJson);val sections=journal?.optJSONArray("sections") ?: return null
    fun part(value:JSONObject)=if(value.isNull("part_id"))null else value.getString("part_id")
    return (0 until sections.length()).map{sections.getJSONObject(it)}.firstOrNull {section->
        val selection=section.getJSONObject("request")
        selection.getLong("start_us")==request.getLong("start_us") && selection.getLong("end_us")==request.getLong("end_us") && part(selection)==part(request)
    }?.optJSONObject("resume")
}
private fun feedbackText(feedback:JSONObject):String = "${if(feedback.getBoolean("timing_assisted"))"Assisted timing" else "Timing"} ${feedback.getInt("timing_permille")/10.0}% · Holds ${feedback.getInt("hold_permille")/10.0}% · ${feedback.getInt("wrong_notes")} extra notes"
private fun intervalText(request:JSONObject)="${request.getLong("start_us")/1_000_000.0}–${request.getLong("end_us")/1_000_000.0} seconds"

@Composable internal fun PracticeHistoryDialog(journal:JSONObject?,issues:List<String>,close:()->Unit,review:(String)->Unit,practice:(String)->Unit) {
    val sections=journal?.optJSONArray("sections")
    val attempts=journal?.optJSONArray("attempts")
    val date=remember {DateTimeFormatter.ofPattern("d MMM yyyy, HH:mm",Locale.ENGLISH).withZone(ZoneId.systemDefault())}
    AlertDialog(onDismissRequest=close,confirmButton={TextButton(onClick=close){Text("Close")}},title={Text("Practice history")},modifier=Modifier.widthIn(min=600.dp,max=800.dp),text={
        LazyColumn(Modifier.heightIn(max=520.dp),verticalArrangement=Arrangement.spacedBy(14.dp)) {
            if(issues.isNotEmpty())item {Text(if(issues.size==1)"One saved recording could not be verified. It remains saved and is excluded from learning progress." else "${issues.size} saved recordings could not be verified. They remain saved and are excluded from learning progress.")}
            if(attempts==null || attempts.length()==0)item {Text("No verified Practice attempts for this player and song yet.")}
            if(sections!=null)items(sections.length()) {index->
                val section=sections.getJSONObject(index);val request=section.getJSONObject("request")
                Column(verticalArrangement=Arrangement.spacedBy(5.dp)) {
                    Text("${section.getString("name")} · ${section.getString("part_name")}",style=MaterialTheme.typography.titleMedium)
                    Text("${intervalText(request)} · Attempts: ${section.getInt("attempt_count")} · Mastered: ${section.getInt("mastered_attempts")}")
                    Text("Last: ${feedbackText(section.getJSONObject("latest_feedback"))}")
                    if(section.isNull("best_timing_permille"))Text("No unassisted attempts yet.")
                    else Text("Best timing ${section.getInt("best_timing_permille")/10.0}% · Best holds ${section.getInt("best_hold_permille")/10.0}%")
                    val warnings=section.getJSONArray("issues");repeat(warnings.length()){Text(warnings.getString(it))}
                    OutlinedButton(onClick={practice(request.toString())}){Text("Practice section")}
                    HorizontalDivider()
                }
            }
            if(attempts!=null && attempts.length()>0)item {Text("Recorded attempts",style=MaterialTheme.typography.titleMedium)}
            if(attempts!=null)items(attempts.length()) {index->
                val attempt=attempts.getJSONObject(index);val request=attempt.getJSONObject("request")
                Column {
                    Text(date.format(Instant.ofEpochMilli(attempt.getLong("created_ms"))))
                    Text("${intervalText(request)} · ${feedbackText(attempt.getJSONObject("feedback"))}")
                    TextButton(onClick={review(attempt.getString("id"))}){Text("Review notes")}
                }
            }
        }
    })
}

@Composable internal fun NoteReviewDialog(model:JSONObject,close:()->Unit,practice:(String)->Unit) {
    val notes=model.getJSONArray("notes")
    AlertDialog(onDismissRequest=close,confirmButton={TextButton(onClick=close){Text("Close")}},title={Text("Notes to review")},modifier=Modifier.widthIn(min=600.dp,max=800.dp),text={
        LazyColumn(Modifier.heightIn(max=520.dp),verticalArrangement=Arrangement.spacedBy(12.dp)) {
            if(notes.length()==0)item {Text("No missed notes, timing errors, or early releases to review in this recording.")}
            items(notes.length()) {index->
                val note=notes.getJSONObject(index)
                Column(verticalArrangement=Arrangement.spacedBy(4.dp)) {
                    Text("${note.getString("label")} · ${note.getString("part_name")}",style=MaterialTheme.typography.titleMedium)
                    Text("${note.getString("section_name")} · ${note.getLong("source_onset_us")/1_000_000.0} seconds")
                    Text("${note.getString("reason")} · Held ${note.getInt("hold_permille")/10.0}%")
                    OutlinedButton(onClick={practice(note.getJSONObject("retry").toString())}){Text("Practice this section")}
                    HorizontalDivider()
                }
            }
        }
    })
}
