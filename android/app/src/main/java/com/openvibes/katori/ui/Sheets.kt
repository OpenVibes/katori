@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)

package com.openvibes.katori.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TimeInput
import androidx.compose.material3.TimePickerDefaults
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.material3.rememberTimePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.launch
import java.io.IOException
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime

/** What comes up from below. It scrolls, and makes room for the keyboard. */
@Composable
fun Sheet(title: String?, onClose: () -> Unit, scroll: Boolean = true, content: @Composable ColumnScope.() -> Unit) {
    ModalBottomSheet(onClose, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true), containerColor = Skin.panel, contentColor = Skin.text, shape = RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp)) {
        Column(
            Modifier.fillMaxWidth().then(if (scroll) Modifier.verticalScroll(rememberScrollState()) else Modifier).padding(horizontal = 16.dp).padding(bottom = 16.dp).imePadding().navigationBarsPadding(),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            if (title != null) Title(title)
            content()
        }
    }
}

/** Asks before something that can't be taken back. */
@Composable
fun Confirm(title: String, text: String, yes: String, danger: Boolean = false, no: String = "Cancel", onClose: () -> Unit, onYes: () -> Unit) {
    AlertDialog(
        onDismissRequest = onClose, containerColor = Skin.raised, shape = PanelCorner,
        title = { Title(title) }, text = { Text(text, style = Type.body, color = Skin.quiet) },
        confirmButton = { Btn(yes, { onClose(); onYes() }, look = if (danger) Look.Danger else Look.Primary) },
        dismissButton = { Btn(no, onClose, look = Look.Quiet) },
    )
}

/** One field and a button. [save] throws with the sentence to show when it can't. */
@Composable
fun Prompt(
    title: String, label: String, start: String, yes: String = "Save", unit: String? = null, number: Boolean = true, about: String? = null,
    more: Pair<String, suspend () -> Unit>? = null, onClose: () -> Unit, save: suspend (String) -> Unit,
) {
    var text by rememberSaveable { mutableStateOf(start) }
    var error by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    fun run(work: suspend () -> Unit) {
        if (busy) return
        busy = true
        scope.launch {
            try {
                work()
                onClose()
            } catch (e: IOException) {
                error = e.message.orEmpty()
            } finally {
                busy = false
            }
        }
    }
    Sheet(title, onClose) {
        if (about != null) Text(about, style = Type.body, color = Skin.quiet)
        Field(text, { text = it; error = "" }, label, unit = unit, keyboard = if (number) KeyboardType.Decimal else KeyboardType.Text, action = ImeAction.Done, onDone = { run { save(text) } })
        if (error.isNotEmpty()) Text(error, style = Type.body, color = Skin.bad)
        Btn(yes, { run { save(text) } }, Modifier.fillMaxWidth(), Look.Primary, enabled = !busy)
        if (more != null) Btn(more.first, { run(more.second) }, Modifier.fillMaxWidth(), Look.Quiet)
    }
}

/** A sentence for the person, thrown by a form. */
class Say(message: String) : IOException(message)

/** Which meal it was, and when. Never in the future. */
@Composable
fun WhenSheet(slot: String, at: LocalDateTime, now: LocalDateTime, onClose: () -> Unit, onSave: (slot: String, at: LocalDateTime) -> Unit) {
    var pick by rememberSaveable { mutableStateOf(slot) }
    var day by remember { mutableStateOf(at.toLocalDate()) }
    val clock = rememberTimePickerState(at.hour, at.minute, is24Hour = true)
    var error by remember { mutableStateOf("") }
    Sheet("Which meal, and when", onClose) {
        Choice(Words.slots, pick) { pick = it }
        DayStep(day, now.toLocalDate()) { day = it }
        TimeInput(clock, Modifier.align(Alignment.CenterHorizontally), colors = TimePickerDefaults.colors(
            timeSelectorSelectedContainerColor = Skin.ground, timeSelectorSelectedContentColor = Skin.text, timeSelectorUnselectedContainerColor = Skin.ground, timeSelectorUnselectedContentColor = Skin.text,
        ))
        if (error.isNotEmpty()) Text(error, style = Type.body, color = Skin.bad)
        Btn("Save", {
            val chosen = LocalDateTime.of(day, LocalTime.of(clock.hour, clock.minute))
            // The same minute as before keeps its seconds.
            val exact = if (chosen == at.withSecond(0).withNano(0)) at else chosen
            if (exact.isAfter(now)) error = "That is still to come." else { onSave(pick, exact); onClose() }
        }, Modifier.fillMaxWidth(), Look.Primary)
    }
}

@Composable
fun DayStep(day: LocalDate, today: LocalDate, onDay: (LocalDate) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        IconBtn(Icons.Left, "Day before", { onDay(day.minusDays(1)) }, framed = true)
        Text(Times.dayName(day, today), style = Type.strong, modifier = Modifier.padding(horizontal = 14.dp))
        IconBtn(Icons.Right, "Day after", { onDay(day.plusDays(1)) }, enabled = day < today, framed = true)
    }
}

/** The options of a "⋯" menu, as rows from below: easier to hit than a small menu. */
@Composable
fun MenuSheet(title: String, onClose: () -> Unit, options: List<MenuItem>) = Sheet(title, onClose) {
    Column {
        options.forEach { o ->
            Entry(o.label, o.detail, o.icon, tint = if (o.danger) Skin.bad else Skin.quiet, enabled = o.enabled, onClick = { onClose(); o.run() })
        }
    }
}

class MenuItem(val label: String, val icon: androidx.compose.ui.graphics.vector.ImageVector? = null, val detail: String? = null, val enabled: Boolean = true, val danger: Boolean = false, val run: () -> Unit)

/** Buttons beside each other that wrap when there is no room. */
@Composable
fun Buttons(modifier: Modifier = Modifier, content: @Composable () -> Unit) = FlowRow(modifier, horizontalArrangement = Arrangement.spacedBy(8.dp)) { content() }
