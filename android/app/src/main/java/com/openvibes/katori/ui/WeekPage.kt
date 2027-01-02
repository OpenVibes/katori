@file:OptIn(ExperimentalLayoutApi::class)

package com.openvibes.katori.ui

import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.selection.selectable
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.KatoriJson
import com.openvibes.katori.data.Op
import com.openvibes.katori.data.ProfileAnswer
import com.openvibes.katori.data.Range
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import java.io.IOException
import java.time.LocalDate

/** The average day, protein by day, and weight. The last week and month seen stay readable offline. */
@Composable
fun WeekPage(model: Model, b: Bundle) {
    var month by rememberSaveable { mutableStateOf(false) }
    val today = model.today()
    var end by remember(month) { mutableStateOf(today) }
    val span = if (month) 30L else 7L
    val from = end.minusDays(span - 1)
    val name = if (month) "month" else "week"
    fun kept(): Range? = model.app.book.kept(name)?.let { runCatching { KatoriJson.decodeFromString<Range>(it) }.getOrNull() }
    var r by remember(month) { mutableStateOf(if (end == today) kept() else null) }
    var trouble by remember { mutableStateOf<String?>(null) }
    var key by rememberSaveable { mutableStateOf("protein_g") }
    LaunchedEffect(from, end, b.seq) {
        try {
            val text = model.app.api()?.range(from.toString(), end.toString()) ?: return@LaunchedEffect
            r = KatoriJson.decodeFromString<Range>(text)
            trouble = null
            if (end == today) model.app.book.keep(name, text)
        } catch (e: IOException) {
            trouble = e.message
            if (r?.to != end.toString()) r = null
        }
    }

    PageList {
        item {
            FlowRow(Modifier.fillMaxWidth().padding(top = 6.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                Choice(listOf(false to "Week", true to "Month"), month) { month = it }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    IconBtn(Icons.Left, "Earlier", { end = end.minusDays(span) }, framed = true)
                    Text("${Times.shortDate(from)} – ${Times.shortDate(end)}", style = Type.strong, modifier = Modifier.padding(horizontal = 6.dp))
                    IconBtn(Icons.Right, "Later", { end = minOf(end.plusDays(span), today) }, enabled = end < today, framed = true)
                }
            }
        }
        item { StateLine(model) }
        val got = r
        when {
            got == null && trouble != null -> item { Panel { Text("This needs your server. $trouble", style = Type.body, color = Skin.quiet) } }
            got == null -> item { Panel(gap = 12.dp) { Blank(Modifier.fillMaxWidth(0.5f).height(24.dp)); Blank(Modifier.fillMaxWidth().height(200.dp)) } }
            else -> {
                if (got.counted == 0) item { Panel { Text("Log a few meals and your averages show up here.", style = Type.body, color = Skin.quiet) } }
                else item { Averages(got, key, { key = it }) { day -> model.day = day.takeIf { it < today }; model.tab = Tab.Today } }
                if (got.streak > 0) item { Panel { Text("${got.streak} ${if (got.streak == 1) "day" else "days"} in a row with enough protein", style = Type.strong); Hint("At least 90 % of the target") } }
                item { WeightPanel(model, b, got) }
                if (got.topFoods.isNotEmpty()) {
                    item { Title("Eaten most", Modifier.padding(top = 6.dp)) }
                    item { Rows(got.topFoods.take(5)) { f -> Entry(f.name, value = if (f.times == 1) "once" else "${f.times} times", onClick = { model.open(Page.OfFood(f.food)) }) } }
                }
            }
        }
    }
}

@Composable
private fun Averages(r: Range, key: String, onKey: (String) -> Unit, onDay: (LocalDate) -> Unit) = Panel(gap = 10.dp) {
    Column {
        Title("Average a day")
        Hint("from ${r.counted} ${if (r.counted == 1) "day" else "days"} with meals" + if (r.todayLeftOut) ". Today isn't counted yet." else "")
    }
    listOf("protein_g" to "kcal", "carbs_g" to "fat_g").forEach { (left, right) ->
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            listOf(left, right).forEach { k ->
                val n = Words.nutrient(k)
                val on = k == key
                Column(Modifier.weight(1f).clip(Corner).border(1.dp, if (on) Skin.beet else Skin.line, Corner).selectable(on, role = Role.RadioButton) { onKey(k) }.semantics(mergeDescendants = true) {}.padding(horizontal = 12.dp, vertical = 9.dp)) {
                    Hint(n.label)
                    Text(Words.known(k, r.averages[k], r.unknown[k] ?: 0), style = Type.number)
                    r.targets.firstOrNull { it.nutrient == k }?.let { Hint("target ${Words.amount(k, it.value)}") }
                }
            }
        }
    }
    val target = r.targets.firstOrNull { it.nutrient == key }?.value
    var said by remember(key, r.from) { mutableStateOf<Pair<LocalDate, String>?>(null) }
    BarChart(r.days, key, target, if (key == "protein_g") Skin.beet else Skin.text, said?.first) { d ->
        val date = LocalDate.parse(d.day)
        val value = when { !d.logged -> "nothing logged"; else -> Words.amount(key, d.value(key)) + if (d.estimates > 0) ", with ${if (d.estimates == 1) "1 estimate" else "${d.estimates} estimates"}" else "" }
        said = date to "${Times.dayName(date, LocalDate.MIN)}: $value"
    }
    val s = said
    if (s == null) Hint((if (target != null) "Dashed line: today's target. " else "") + "A dashed top means estimates. Tap a day.")
    else Row(Modifier.fillMaxWidth().clip(Corner).clickable(onClickLabel = "Open this day") { onDay(s.first) }.padding(vertical = 13.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(s.second, style = Type.strong, modifier = Modifier.weight(1f))
        Text("Open", style = Type.strong, color = Skin.beet)
    }
}

@Composable
private fun WeightPanel(model: Model, b: Bundle, r: Range) {
    var adding by remember { mutableStateOf(false) }
    val out by model.app.book.outgoing.collectAsState()
    val waiting = out.lastOrNull { it.kind == Op.WEIGHT && !it.cancelled && it.refused == null && r.weights.none { w -> w.clientId == it.id } }
    val last = r.weights.maxByOrNull { Times.instant(it.at)?.epochSecond ?: 0 }
    Panel(gap = 8.dp) {
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Column(Modifier.align(Alignment.CenterVertically)) {
                Title("Weight")
                Hint(if (last == null) "No weight in this time." else Words.kilos(last.kg) + (last.average?.let { " · 7-day average ${Words.kilos(it)}" } ?: ""))
                if (waiting != null) Hint("${waiting.title}, waiting to send", color = Skin.warn)
            }
            if (model.writes) Btn("Add weight", { adding = true }, look = Look.Primary, icon = Icons.Add)
        }
        if (r.weights.isNotEmpty()) WeightChart(r.weights)
    }
    if (adding && model.writes) Prompt("Add weight", "Weight", Words.num(last?.kg ?: b.profile.weightKg ?: 70.0), "Save", "kg", onClose = { adding = false }) { text ->
        val kg = text.number()?.takeIf { it in 20.0..400.0 } ?: throw Say("From 20 to 400 kg.")
        val op = Plates.weight(kg, model.app.now(), model.zone)
        model.make(op)
        // Once it has arrived the server has new targets; say them.
        model.direct {
            try {
                model.app.syncNow()
            } catch (_: IOException) {
                return@direct          // it waits, and that was said already
            }
            val p = KatoriJson.decodeFromString<ProfileAnswer>(it.profile())
            val kcal = p.targets.firstOrNull { t -> t.nutrient == "kcal" }
            val protein = p.targets.firstOrNull { t -> t.nutrient == "protein_g" }
            if (kcal != null && protein != null && model.app.book.find(op.id)?.sent != false) model.say("Targets updated: ${Words.amount("kcal", kcal.value)}, ${Words.amount("protein_g", protein.value)} protein.", "Undo" to { model.take(op.id) })
        }
    }
}
