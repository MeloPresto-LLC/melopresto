// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import org.melopresto.shujaa.bindings.calibrationOffsets
import org.melopresto.shujaa.bindings.calibrationRecord
import org.melopresto.shujaa.platform.LocalLibrary

@Composable fun CalibrationRefinement(profile:LocalLibrary.Profile,save:(LocalLibrary.Profile)->Unit) {
    if(profile.calibrations.isEmpty()){Text("No saved timing calibration. Open a song, choose its sound, and select Calibrate timing.");return}
    var index by remember(profile) {mutableStateOf("0")}
    Text("Saved timing calibration",style=MaterialTheme.typography.titleLarge)
    ImportPicker("Setup",index,profile.calibrations.mapIndexed{i,text->i.toString() to "${i+1} · ${JSONObject(text).getJSONObject("route").getJSONObject("mac_audio").optString("uid","Audio output")}"},true){index=it}
    val record=remember(profile,index){JSONObject(profile.calibrations[index.toInt()])}
    var input by remember(record){mutableStateOf((record.getLong("input_refinement_us")/1000.0).toString())}
    var display by remember(record){mutableStateOf((record.getLong("display_refinement_us")/1000.0).toString())}
    Text("Tap residual (90%): sound ${record.getJSONObject("audio").getLong("residual_p90_us")/1000.0} ms · flash ${record.getJSONObject("visual").getLong("residual_p90_us")/1000.0} ms")
    Text("Positive input refinement treats taps as earlier; positive display refinement shows music earlier. A changed setup needs a new tap/flash calibration.")
    Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
        OutlinedTextField(input,{input=it},Modifier.width(240.dp),label={Text("Input refinement (ms)")},singleLine=true)
        OutlinedTextField(display,{display=it},Modifier.width(240.dp),label={Text("Display refinement (ms)")},singleLine=true)
    }
    val candidate=runCatching{calibrationRecord(record.getJSONObject("route").toString(),record.getJSONObject("audio").toString(),record.getJSONObject("visual").toString(),input.toBigDecimal().multiply(java.math.BigDecimal(1000)).longValueExact(),display.toBigDecimal().multiply(java.math.BigDecimal(1000)).longValueExact())}
    candidate.getOrNull()?.let {text->val offsets=JSONObject(calibrationOffsets(text,record.getJSONObject("route").toString()))
        Text("Input ${offsets.getLong("input_offset_us")/1000.0} ms · display ${offsets.getLong("display_offset_us")/1000.0} ms")
    }
    candidate.exceptionOrNull()?.let{Text(it.message ?: "Enter valid offsets",color=MaterialTheme.colorScheme.error)}
    Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
        Button(enabled=candidate.isSuccess,onClick={save(profile.copy(calibrations=profile.calibrations.mapIndexed{i,text->if(i==index.toInt())candidate.getOrThrow() else text}))}){Text("Save refinement")}
        OutlinedButton(onClick={save(profile.copy(calibrations=profile.calibrations.filterIndexed{i,_->i!=index.toInt()}))}){Text("Remove this calibration")}
    }
}
