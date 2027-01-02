package com.openvibes.katori.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Day
import com.openvibes.katori.data.GapOption
import com.openvibes.katori.data.Meal
import com.openvibes.katori.data.Op
import com.openvibes.katori.data.Usual
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.delay

/** What is happening to a meal, kept up to date by the clock. */
@Composable
fun progress(model: Model, m: Meal): String {
    var text by remember(m) { mutableStateOf(Words.progress(m, model.app.now(), model.zone)) }
    LaunchedEffect(m) {
        while (true) {
            delay(5_000)
            text = Words.progress(m, model.app.now(), model.zone)
        }
    }
    return text
}

@Composable
fun MealCard(model: Model, m: Meal, b: Bundle) {
    Panel(inset = 0.dp) {
        Column(Modifier.fillMaxWidth().clickable(onClickLabel = "Open") { if (m.waiting != null) model.open(Page.Waiting) else model.open(Page.OfMeal(m.id)) }.padding(10.dp)) {
            val shape = Modifier.fillMaxWidth().aspectRatio(4f / 3f).clip(PhotoCorner)
            val op = m.waiting?.let { id -> model.app.book.find(id) }
            when {
                op?.photo != null -> OutPhoto(model, op, shape)
                m.photo != null -> Photo(model, m.photo.id, "card", null, shape)
            }
            Row(Modifier.fillMaxWidth().padding(start = 4.dp, end = 4.dp, top = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                Hint("${Words.slot(m.slot)} · ${Times.clock(m.eatenAt, model.zone)}", Modifier.weight(1f))
                // While it is being looked at, the line below says what happens.
                if (!m.analysing) StatusTag(m)
            }
            Column(Modifier.padding(horizontal = 4.dp, vertical = 4.dp)) {
                val foods = Words.plate(m)
                if (foods.isNotEmpty()) Text(foods, style = if (m.photo == null && op?.photo == null) Type.heading else Type.strong)
                when {
                    m.waiting != null -> if (m.note.isNotEmpty()) Text(m.note, style = Type.body, color = Skin.bad)
                    m.analysing -> Text(progress(model, m), style = Type.body, color = Skin.quiet)
                    m.items.isNotEmpty() -> Text(Words.energy(m.totals, m.unknown, rounded = true), style = Type.body, color = Skin.quiet)
                    m.estimate -> Text("No foods on this meal.", style = Type.body, color = Skin.quiet)
                }
            }
        }
        if (m.failed && model.writes) Column(Modifier.padding(start = 14.dp, end = 14.dp, bottom = 10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) { Failed(model, m, b) { model.open(Page.OfMeal(m.id, typing = true)) } }
    }
}

/** Why it didn't work, and what can be done about it (the table in docs/PRODUCT.md). */
@Composable
fun Failed(model: Model, m: Meal, b: Bundle, onType: () -> Unit) {
    val works = b.settings.works
    val onlyHere = b.settings.analysis == "local"
    val agent = !onlyHere && (works.agentHook || works.alerts)
    val reach by model.app.reachable.collectAsState()
    var label by remember { mutableStateOf(false) }
    Text(Words.reason(m.analysis.reason), style = Type.body, color = Skin.bad)
    Buttons {
        val type: @Composable (Look) -> Unit = { Btn("Type it", onType, look = it, enabled = reach) }
        val again: @Composable (Look, String?) -> Unit = { look, path -> Btn("Try again", { model.analyse(m, path) }, look = look, enabled = reach) }
        val delete: @Composable () -> Unit = { Btn("Delete", { model.deleteMeal(m) }, look = Look.Danger, enabled = reach) }
        when (m.analysis.reason) {
            "no_answer" -> {
                if (works.local) Btn("Use the model on my server", { model.analyse(m, "local") }, look = Look.Primary, enabled = reach)
                if (!onlyHere) Btn("Ask again", { model.analyse(m, "agent") }, look = if (works.local) Look.Plain else Look.Primary, enabled = reach)
                type(Look.Plain)
            }
            "local_unavailable", "local_failed" -> {
                again(Look.Primary, "local")
                if (agent) Btn("Ask an agent", { model.analyse(m, "agent") }, enabled = reach)
                type(Look.Plain)
            }
            "barcode_unknown" -> {
                Btn("Add it from the label", { label = true }, look = Look.Primary, enabled = reach)
                type(Look.Plain)
                delete()
            }
            "barcode_unreachable" -> { again(Look.Primary, null); delete() }
            else -> { type(Look.Primary); again(Look.Plain, null); delete() }
        }
    }
    if (label) FoodForm(model, code = m.barcode.orEmpty(), onClose = { label = false }) {
        label = false
        model.analyse(m)          // the packet is known now, by its digits
    }
}

/** What would reach the protein target, and what an agent suggests. */
@Composable
fun GapPanel(model: Model, d: Day) {
    val reach by model.app.reachable.collectAsState()
    var adding by remember { mutableStateOf<GapOption?>(null) }
    Panel(inset = 0.dp) {
        d.gap?.takeIf { it.options.isNotEmpty() }?.let { gap ->
            Column(Modifier.padding(start = 16.dp, end = 16.dp, top = 14.dp, bottom = 6.dp)) {
                Title("To reach your protein")
                if (gap.atMost) Hint("At most ${Words.whole(gap.left)} g left")
            }
            gap.options.forEach { o ->
                Column(Modifier.fillMaxWidth().clickable(onClickLabel = "Add") { adding = o }.defaultMinSize(minHeight = 56.dp).padding(horizontal = 16.dp, vertical = 8.dp), verticalArrangement = Arrangement.Center) {
                    Text(Words.option(o), style = Type.strong)
                    Hint(Words.protein(o.protein, rounded = true) + " · " + Words.kcal(o.kcal))
                }
            }
        }
        d.suggestions.forEachIndexed { i, s ->
            if (i > 0 || d.gap != null) Line()
            Column(Modifier.padding(start = 16.dp, end = 8.dp, top = 8.dp, bottom = 10.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("${s.by}: ${s.text}", style = Type.body, modifier = Modifier.weight(1f))
                    Btn("Dismiss", { model.direct { api -> val done = api.dismiss(s.id); model.say("Dismissed.", *model.undo(done.change).toTypedArray()) } }, look = Look.Quiet, enabled = reach, edge = 8.dp)
                }
                Buttons { s.foods.forEach { f -> Chip("${f.name} · ${Words.whole(f.grams)} g") { adding = GapOption(f.food, f.name, grams = f.grams, protein = f.protein, kcal = f.kcal) } } }
            }
        }
    }
    adding?.let { o ->
        Prompt("Add to today?", "Weight", Words.num(o.grams), "Add", "g", about = "${o.name} · ${Words.protein(o.protein, rounded = true)} · ${Words.kcal(o.kcal)}", onClose = { adding = null }) { text ->
            val grams = text.number()?.takeIf { it in 1.0..5000.0 } ?: throw Say("From 1 to 5000 grams.")
            val u = if (grams == o.grams && o.count != null) Usual(o.count, o.unit, grams) else Usual(grams = grams)
            model.make(Plates.food(o.food, o.name, u, model.app.now(), model.zone, Times.slot(model.now().toLocalTime())))
        }
    }
}

@Composable
fun WaterPanel(model: Model, d: Day, today: Boolean) {
    var more by remember { mutableStateOf(false) }
    var other by remember { mutableStateOf(false) }
    fun pour(ml: Int) = model.make(Plates.water(ml, model.app.now(), model.zone))
    Panel(inset = 14.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("${d.water.drunk} ml drunk", style = Type.heading)
                // Food water is the server's sum; while a glass is on its way the two don't fit together yet.
                val waiting = model.app.book.ops.any { it.kind == Op.WATER }
                if (!waiting) d.totals["water_g"]?.let { Hint("${Words.whole(it)} ml with what is in food") }
            }
            if (today && model.writes) {
                Btn("+ Glass", { pour(250) }, onHold = { more = true }, holdLabel = "Other amounts", icon = Icons.Water)
                IconBtn(Icons.Down, "Other amounts of water", { more = true })
            }
        }
    }
    if (more) MenuSheet("Water", { more = false }, listOf(
        MenuItem("Glass, 250 ml", Icons.Water) { pour(250) }, MenuItem("Small, 150 ml", Icons.Water) { pour(150) }, MenuItem("Bottle, 500 ml", Icons.Water) { pour(500) }, MenuItem("Other…") { other = true },
    ))
    if (other) Prompt("Add water", "Amount", "300", "Add", "ml", onClose = { other = false }) { text ->
        pour(text.number()?.toInt()?.takeIf { it in 10..3000 } ?: throw Say("From 10 to 3000 ml."))
    }
}
