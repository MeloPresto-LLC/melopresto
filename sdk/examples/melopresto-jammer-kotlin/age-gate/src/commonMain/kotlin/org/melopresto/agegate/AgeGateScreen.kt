// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.agegate

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.focusable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.MenuAnchorType
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay

private val MonthNames = listOf(
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)

private const val YearsOffered = 120

/** How long a system that gives no answer can hold up the first screen. */
private const val SignalWaitMillis = 10_000L

/**
 * Every screen of the gate, in the colors of the surrounding theme. [modifier]
 * applies inside the background, for the platform's safe-area insets.
 */
@Composable
fun AgeGateScreen(gate: AgeGate, appName: String, modifier: Modifier = Modifier) {
    Box(
        Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).then(modifier),
        contentAlignment = Alignment.Center,
    ) {
        when (gate.step) {
            AgeGateStep.AwaitingSignal -> {
                LaunchedEffect(gate) {
                    delay(SignalWaitMillis)
                    gate.stopWaiting()
                }
                CircularProgressIndicator(Modifier.semantics { contentDescription = "Loading" })
            }
            AgeGateStep.BirthDate -> BirthDatePage(gate)
            AgeGateStep.StateOfResidence -> StateOfResidencePage(gate)
            AgeGateStep.Terms -> TermsPage(appName, gate::acceptTerms)
            AgeGateStep.Blocked -> Page("$appName is not available for you.") {
                PageText("You can close the app now.")
            }
            AgeGateStep.StateUnavailable -> Page("$appName isn't available in your state yet.") {
                PageText("You can close the app now.")
            }
            AgeGateStep.Passed -> Unit
        }
    }
}

@Composable
private fun BirthDatePage(gate: AgeGate) {
    var month by remember { mutableStateOf<Int?>(null) }
    var year by remember { mutableStateOf<Int?>(null) }
    var state by remember { mutableStateOf<UsState?>(null) }
    val years = remember { gate.today().year.let { latest -> (latest downTo latest - YearsOffered).toList() } }
    val canContinue = month != null && year != null && (!gate.requiresUsState || state != null)
    val title = if (gate.requiresUsState) "Your date of birth and state" else "Your date of birth"
    val instructions = if (gate.requiresUsState) {
        "Choose the month and year you were born and your state of residence. They are not saved or sent anywhere."
    } else {
        "Choose the month and year you were born. They are not saved or sent anywhere."
    }
    Page(title) {
        PageText(instructions)
        OptionPicker("Month", "ageGate.month", month, (1..12).toList(), { MonthNames[it - 1] }) { month = it }
        OptionPicker("Year", "ageGate.year", year, years, Int::toString) { year = it }
        if (gate.requiresUsState) {
            OptionPicker("State of residence", "ageGate.state", state, UsState.entries, UsState::displayName) { state = it }
        }
        GateButton("Continue", enabled = canContinue, tag = "ageGate.continue") {
            gate.submitBirthDate(checkNotNull(year), checkNotNull(month), state)
        }
    }
}

@Composable
private fun StateOfResidencePage(gate: AgeGate) {
    var state by remember { mutableStateOf<UsState?>(null) }
    Page("Your state of residence") {
        PageText("Choose your state of residence. It is not saved or sent anywhere.")
        OptionPicker("State of residence", "ageGate.state", state, UsState.entries, UsState::displayName) { state = it }
        GateButton("Continue", enabled = state != null, tag = "ageGate.continue") {
            gate.submitState(checkNotNull(state))
        }
    }
}

@Composable
private fun TermsPage(appName: String, onAccept: () -> Unit) {
    Page("Terms for adults") {
        PageText(
            "$appName is for adults aged 18 and over, and is not offered to residents of Connecticut. No child accounts are available.",
        )
        PageText(
            "By choosing I accept, you confirm that you are using $appName yourself, are not setting it up for anyone under 18, and are not a Connecticut resident.",
        )
        PageText(
            "If we later learn that you are a Connecticut resident, we will delete your account and its data within 15 days.",
        )
        GateButton("I accept", enabled = true, tag = "ageGate.accept", onClick = onAccept)
    }
}

@Composable
private fun GateButton(label: String, enabled: Boolean, tag: String, onClick: () -> Unit) {
    Button(
        enabled = enabled,
        onClick = onClick,
        colors = ButtonDefaults.buttonColors(
            disabledContainerColor = MaterialTheme.colorScheme.surface,
            disabledContentColor = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.72f),
        ),
        border = if (enabled) null else BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.8f)),
        modifier = Modifier.widthIn(min = 160.dp).heightIn(min = 48.dp).testTag(tag),
    ) {
        Text(label)
    }
}

@Composable
private fun Page(title: String, content: @Composable () -> Unit) {
    Column(
        Modifier.widthIn(max = 520.dp).fillMaxWidth().verticalScroll(rememberScrollState()).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Text(
            title,
            color = MaterialTheme.colorScheme.onBackground,
            fontSize = 28.sp,
            lineHeight = 34.sp,
            modifier = Modifier.semantics { heading() },
        )
        content()
    }
}

@Composable
private fun PageText(text: String) {
    Text(text, color = MaterialTheme.colorScheme.onBackground, fontSize = 16.sp, lineHeight = 22.sp)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun <T> OptionPicker(
    label: String,
    tag: String,
    chosen: T?,
    options: List<T>,
    name: (T) -> String,
    onChoose: (T) -> Unit,
) {
    var expanded by remember { mutableStateOf(false) }
    val interactionSource = remember { MutableInteractionSource() }
    val isFocused by interactionSource.collectIsFocusedAsState()
    val scrollState = rememberScrollState()
    val ink = MaterialTheme.colorScheme.onBackground
    val focusColor = MaterialTheme.colorScheme.primary
    val colors = OutlinedTextFieldDefaults.colors(
        focusedBorderColor = focusColor,
        unfocusedBorderColor = ink,
        focusedLabelColor = focusColor,
        unfocusedLabelColor = ink,
        focusedTrailingIconColor = focusColor,
        unfocusedTrailingIconColor = ink,
    )
    val trackColor = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.14f)
    val thumbColor = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.48f)
    ExposedDropdownMenuBox(expanded, { expanded = it }, Modifier.fillMaxWidth()) {
        Box(
            propagateMinConstraints = true,
            modifier = Modifier
                .menuAnchor(MenuAnchorType.PrimaryNotEditable)
                .fillMaxWidth()
                .focusable(interactionSource = interactionSource)
                .onPreviewKeyEvent { event ->
                    if (event.type == KeyEventType.KeyDown &&
                        (event.key == Key.Spacebar || event.key == Key.Enter || event.key == Key.NumPadEnter || event.key == Key.DirectionDown)
                    ) {
                        expanded = true
                        true
                    } else {
                        false
                    }
                }
                .testTag(tag)
                .semantics(mergeDescendants = true) {
                    role = Role.DropdownList
                    stateDescription = if (expanded) "Expanded" else "Collapsed"
                },
        ) {
            // The menus' own choice style: plain text in an outlined field, with no keyboard.
            val displayText = chosen?.let(name) ?: "Choose"
            OutlinedTextFieldDefaults.DecorationBox(
                value = displayText,
                innerTextField = {
                    Text(
                        displayText,
                        color = if (chosen == null) ink.copy(alpha = 0.88f) else ink,
                        style = LocalTextStyle.current.copy(
                            fontSize = 16.sp,
                            fontStyle = if (chosen == null) FontStyle.Italic else FontStyle.Normal,
                            fontWeight = if (chosen == null) FontWeight.Normal else FontWeight.Medium,
                        ),
                        maxLines = 1,
                    )
                },
                enabled = true,
                singleLine = true,
                visualTransformation = VisualTransformation.None,
                interactionSource = interactionSource,
                label = { Text(label) },
                trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded) },
                colors = colors,
                container = {
                    OutlinedTextFieldDefaults.Container(
                        enabled = true,
                        isError = false,
                        interactionSource = interactionSource,
                        colors = colors,
                        focusedBorderThickness = if (isFocused || expanded) 2.dp else 1.dp,
                        unfocusedBorderThickness = if (expanded) 2.dp else 1.dp,
                    )
                },
            )
        }
        // Capped to stay clear of the bottom safe area on mobile and desktop windows,
        // bisecting a fifth item and drawing a persistent scrollbar to signal scrollability.
        ExposedDropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false },
            scrollState = scrollState,
            containerColor = MaterialTheme.colorScheme.surfaceContainer,
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.8f)),
            modifier = Modifier
                .heightIn(max = 224.dp)
                .drawWithContent {
                    drawContent()
                    if (scrollState.maxValue > 0) {
                        val barWidth = 4.dp.toPx()
                        val endPad = 4.dp.toPx()
                        val verticalPad = 10.dp.toPx()
                        val trackHeight = (size.height - verticalPad * 2f).coerceAtLeast(24f)
                        val left = size.width - barWidth - endPad
                        val corner = CornerRadius(barWidth / 2f, barWidth / 2f)
                        drawRoundRect(
                            color = trackColor,
                            topLeft = Offset(left, verticalPad),
                            size = Size(barWidth, trackHeight),
                            cornerRadius = corner,
                        )
                        val totalContent = trackHeight + scrollState.maxValue.toFloat()
                        val thumbHeight = (trackHeight * (trackHeight / totalContent)).coerceAtLeast(24f)
                        val fraction = (scrollState.value.toFloat() / scrollState.maxValue.toFloat()).coerceIn(0f, 1f)
                        val thumbTop = verticalPad + fraction * (trackHeight - thumbHeight)
                        drawRoundRect(
                            color = thumbColor,
                            topLeft = Offset(left, thumbTop),
                            size = Size(barWidth, thumbHeight),
                            cornerRadius = corner,
                        )
                    }
                },
        ) {
            options.forEach { option ->
                val isSelected = option == chosen
                DropdownMenuItem(
                    text = {
                        Text(
                            name(option),
                            fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                        )
                    },
                    trailingIcon = if (isSelected) {
                        { Text("✓", color = MaterialTheme.colorScheme.onSurface) }
                    } else {
                        null
                    },
                    contentPadding = PaddingValues(start = 12.dp, end = 24.dp),
                    onClick = { expanded = false; onChoose(option) },
                    modifier = Modifier
                        .then(
                            if (isSelected) Modifier.background(MaterialTheme.colorScheme.primary.copy(alpha = 0.14f))
                            else Modifier,
                        )
                        .semantics { selected = isSelected },
                )
            }
        }
    }
}
