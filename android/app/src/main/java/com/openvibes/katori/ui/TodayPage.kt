@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)

package com.openvibes.katori.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDefaults
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.Text
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Day
import com.openvibes.katori.logic.Hero
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.launch
import java.io.IOException
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

/** One day: what is left, the meals, what would help, and water. */
@Composable
fun TodayPage(model: Model, b: Bundle) {
    val today = model.today()
    val date = model.day ?: today
    val kept = b.day(date.toString())
    // Days older than the phone's 14 come from the server while it can be reached.
    var fetched by remember(date) { mutableStateOf<Day?>(null) }
    var trouble by remember(date) { mutableStateOf<String?>(null) }
    LaunchedEffect(date, b.seq, kept == null) {
        if (kept == null && b.now.isNotEmpty()) try {
            fetched = model.app.api()?.day(date.toString())
            trouble = null
        } catch (e: IOException) {
            trouble = e.message
        }
    }
    val d = kept ?: fetched
    val list = rememberLazyListState()
    val scope = rememberCoroutineScope()
    var sheet by remember { mutableStateOf(false) }
    val estimates = d?.meals.orEmpty().count { it.estimate && it.items.isNotEmpty() }

    PageList(list) {
        item("day") {
            DayLine(model, date, today, estimates) {
                val first = d?.meals.orEmpty().indexOfFirst { it.estimate && it.items.isNotEmpty() }
                if (first >= 0) scope.launch { list.animateScrollToItem(first + BEFORE_MEALS) }
            }
        }
        item("state") { StateLine(model) }
        if (d == null) {
            if (trouble == null) item { Loading() } else item { Panel { Text("This day isn't on the phone. $trouble", style = Type.body, color = Skin.quiet) } }
            return@PageList
        }
        item("left") { LeftPanel(model, d) { sheet = true } }
        if (d.meals.isEmpty()) item("empty") {
            Column(Modifier.fillMaxWidth().padding(vertical = 28.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(if (date == today) "Nothing yet today." else "Nothing logged on this day.", style = Type.body, color = Skin.quiet)
                if (date == today && model.writes) Btn("Take a photo", model::home, look = Look.Primary, icon = Icons.Camera)
            }
        }
        items(d.meals, key = { it.waiting ?: it.id }) { MealCard(model, it, b) }
        if (model.writes && (d.gap != null || d.suggestions.isNotEmpty())) item("gap") { GapPanel(model, d) }
        item("water") { WaterPanel(model, d, date == today) }
    }
    if (sheet && d != null) NutrientSheet("${Times.dayName(date, today)} · All nutrients", d.totals, d.unknown, d.targets, d.meals, model.zone) { sheet = false }
}

/** Rows of the list above the first meal. */
private const val BEFORE_MEALS = 3

@Composable
private fun DayLine(model: Model, date: LocalDate, today: LocalDate, estimates: Int, onEstimates: () -> Unit) {
    var picking by remember { mutableStateOf(false) }
    FlowRow(Modifier.fillMaxWidth().padding(top = 6.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalArrangement = Arrangement.Center) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconBtn(Icons.Left, "Day before", { model.day = date.minusDays(1) }, framed = true)
            Row(
                Modifier.clip(Corner).clickable(role = Role.Button, onClickLabel = "Choose a day") { picking = true }.defaultMinSize(minHeight = 48.dp).padding(horizontal = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(Times.dayName(date, today), style = Type.title.copy(fontSize = Type.number.fontSize * 1.1f), modifier = Modifier.semantics { heading() })
                Icon(Icons.Calendar, null, Modifier.padding(start = 8.dp).size(17.dp), tint = Skin.quiet)
            }
            IconBtn(Icons.Right, "Day after", { model.day = date.plusDays(1).takeIf { it < today } }, enabled = date < today, framed = true)
        }
        if (estimates > 0) Box(
            Modifier.clip(Corner).clickable(role = Role.Button, onClickLabel = "Show the first", onClick = onEstimates).defaultMinSize(minHeight = 48.dp).padding(vertical = 2.dp), contentAlignment = Alignment.Center,
        ) { Text(if (estimates == 1) "1 estimate" else "$estimates estimates", style = Type.label, color = Skin.quiet, modifier = Modifier.dashed(Skin.strong, 8.dp).padding(horizontal = 12.dp, vertical = 11.dp)) }
    }
    if (picking) {
        val state = rememberDatePickerState(
            initialSelectedDateMillis = date.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli(),
            selectableDates = object : SelectableDates {
                override fun isSelectableDate(utcTimeMillis: Long) = !Instant.ofEpochMilli(utcTimeMillis).atZone(ZoneOffset.UTC).toLocalDate().isAfter(today)
                override fun isSelectableYear(year: Int) = year <= today.year
            },
        )
        DatePickerDialog({ picking = false }, confirmButton = {
            Btn("Show", {
                picking = false
                state.selectedDateMillis?.let { model.day = Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate().takeIf { d -> d != today } }
            }, look = Look.Primary)
        }, dismissButton = { Btn("Cancel", { picking = false }, look = Look.Quiet) }, colors = DatePickerDefaults.colors(containerColor = Skin.raised)) {
            DatePicker(state, title = null, showModeToggle = false, colors = DatePickerDefaults.colors(containerColor = Skin.raised))
        }
    }
}

/** "41 g protein left", and the four bowls. */
@Composable
private fun LeftPanel(model: Model, d: Day, onAll: () -> Unit) {
    val hero = Hero.of(d)
    if (hero == null) {
        Panel(gap = 10.dp) {
            Text(if (model.writes) "Tell Katori your weight and height to see what's left." else "No targets are set in this diary yet.", style = Type.strong)
            if (d.meals.any { it.items.isNotEmpty() }) Hint("Eaten: " + Words.energy(d.totals, d.unknown, rounded = true))
            if (model.writes) Btn("Set targets", { model.open(Page.Profile) }, look = Look.Primary)
        }
        return
    }
    Panel(inset = 0.dp) {
        FlowRow(Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 14.dp, bottom = 10.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(hero.big, style = Type.hero, modifier = Modifier.align(Alignment.Bottom).padding(end = 12.dp).semantics { heading() })
            if (hero.small.isNotEmpty()) Text(hero.small, style = Type.body, color = Skin.quiet, modifier = Modifier.align(Alignment.Bottom).padding(bottom = 4.dp))
        }
        if (hero.note.isNotEmpty()) Hint(hero.note, Modifier.padding(start = 16.dp, end = 16.dp, bottom = 10.dp))
        Line()
        Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClickLabel = "Show all nutrients", onClick = onAll).padding(horizontal = 6.dp, vertical = 14.dp)) {
            Words.main.forEach { n ->
                val (under, over) = Hero.ring(d, n.key)
                Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                    Ring(d.totals[n.key], d.target(n.key)?.value, if (n.key == "protein_g") Skin.beet else Skin.text, 50.dp)
                    Text(n.label, style = Type.small.copy(fontWeight = Type.strong.fontWeight), textAlign = TextAlign.Center, modifier = Modifier.padding(top = 7.dp))
                    Text(under, style = Type.narrow, color = Skin.quiet, textAlign = TextAlign.Center)
                    if (over != null) Text(over, style = Type.narrow, color = if (d.target(n.key)?.limit == true) Skin.warn else Skin.quiet, textAlign = TextAlign.Center)
                }
            }
        }
    }
}

/** Grey shapes of what comes, instead of a spinner. */
@Composable
private fun Loading() = Column(Modifier.semantics { contentDescription = "Loading" }, verticalArrangement = Arrangement.spacedBy(12.dp)) {
    Panel(gap = 16.dp) {
        Blank(Modifier.width(190.dp).height(32.dp))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceAround) { repeat(4) { Blank(Modifier.size(50.dp).clip(CircleShape)) } }
    }
    repeat(2) { Panel(gap = 10.dp) { Blank(Modifier.fillMaxWidth().height(170.dp)); Blank(Modifier.width(140.dp).height(14.dp)); Blank(Modifier.width(220.dp).height(14.dp)) } }
}
