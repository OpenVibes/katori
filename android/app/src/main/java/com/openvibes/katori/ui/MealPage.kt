@file:OptIn(ExperimentalLayoutApi::class)

package com.openvibes.katori.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.rememberTransformableState
import androidx.compose.foundation.gestures.transformable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Meal
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import kotlinx.serialization.json.put
import java.io.IOException

/** One meal, and everything that can be corrected on it. */
@Composable
fun MealPage(model: Model, page: Page.OfMeal, b: Bundle) {
    val kept = b.meal(page.id)
    var fetched by remember { mutableStateOf<Meal?>(null) }
    var gone by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(kept == null, b.seq) {
        if (kept == null) try {
            fetched = model.app.api()?.meal(page.id)?.takeIf { it.deletedAt == null }
            if (fetched == null) gone = "This meal was deleted."
        } catch (e: IOException) {
            if (fetched == null) gone = e.message
        }
    }
    val m = kept ?: fetched
    val show: (Meal) -> Unit = { fetched = it }
    val reach by model.app.reachable.collectAsState()
    val writes = model.writes
    val able = reach && !model.expired && writes
    var open by rememberSaveable { mutableStateOf<Long?>(null) }
    var adding by rememberSaveable { mutableStateOf(page.typing) }
    var menu by remember { mutableStateOf(false) }
    var large by rememberSaveable { mutableStateOf(false) }
    var picking by remember { mutableStateOf(false) }
    var all by remember { mutableStateOf(false) }
    var again by remember { mutableStateOf(false) }
    var naming by remember { mutableStateOf(false) }

    Column(Modifier.fillMaxSize()) {
        Box(Modifier.weight(1f)) {
            PageList {
                item("head") {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Btn(m?.let { Times.date(it.day) }?.let { Times.dayName(it, model.today()) } ?: "Back", model::back, look = Look.Quiet, icon = Icons.Left, edge = 6.dp)
                        Box(Modifier.weight(1f))
                        if (m != null && writes) IconBtn(Icons.More, "More about this meal", { menu = true }, framed = true)
                    }
                }
                item("state") { StateLine(model) }
                if (m == null) {
                    item { Text(gone ?: "Loading…", style = Type.body, color = Skin.quiet) }
                    return@PageList
                }
                if (m.photo != null) item("photo") {
                    Photo(model, m.photo.id, "card", "Photo of the meal", Modifier.fillMaxWidth().aspectRatio(4f / 3f).clip(PhotoCorner).clickable(role = Role.Button, onClickLabel = "See it large") { large = true })
                }
                item("title") {
                    FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Row(
                            Modifier.align(Alignment.CenterVertically).clip(Corner).clickable(enabled = able, role = Role.Button, onClickLabel = "Change meal or time") { picking = true }.defaultMinSize(minHeight = 48.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) { Text(Words.mealTime(m, model.zone, model.today()), style = Type.heading) }
                        Box(Modifier.align(Alignment.CenterVertically)) { if (!m.analysing) StatusTag(m) }
                    }
                    if (m.words.isNotEmpty()) Hint("You said: ${m.words}")
                }
                if (m.analysing) item("progress") {
                    Panel(gap = 6.dp) {
                        Text(progress(model, m), style = Type.strong)
                        if (writes) Btn("Type it instead", { adding = true }, enabled = able)
                    }
                }
                if (m.failed && writes) item("failed") { Panel(gap = 6.dp) { Failed(model, m, b) { adding = true } } }
                if (m.items.isNotEmpty()) item("totals") { Totals(m) { all = true } }
                if (writes && !able && !model.expired) item("offline") { Hint("Connect to change this meal.") }
                if (m.items.isNotEmpty()) item("foods") { Title("Foods", Modifier.padding(top = 4.dp)) }
                items(m.items, key = { it.id }) { i ->
                    ItemRow(model, m, i, open == i.id, able, { open = if (open == i.id) null else i.id }, show)
                }
                item("end") {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (m.note.isNotEmpty()) Hint("${m.analysis.by.ifEmpty { "Katori" }}: “${m.note}”")
                        if (writes) Btn("Add a food", { adding = true }, enabled = able, icon = Icons.Add)
                    }
                }
            }
        }
        if (m != null && writes && m.estimate && m.items.isNotEmpty()) Column(Modifier.background(Skin.panel)) {
            Line()
            Btn("Looks right", { model.confirm(m) }, Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp).navigationBarsPadding(), Look.Primary, enabled = able, icon = Icons.Check)
        }
    }
    if (m == null || !writes) {
        if (large && m?.photo != null) Large(model, m.photo.id) { large = false }
        return
    }

    if (menu) MenuSheet(m.title.ifEmpty { Words.slot(m.slot) }, { menu = false }, listOf(
        MenuItem("Analyse again", Icons.History, enabled = able && (m.photo != null || m.words.isNotEmpty() || m.barcode != null)) { if (m.items.any { it.checked }) again = true else model.analyse(m) },
        MenuItem("Log this again", Icons.Add, "Today, now", enabled = m.items.isNotEmpty()) { model.repeat(m) },
        MenuItem("Save as favourite", Icons.Star, enabled = able && m.items.isNotEmpty()) { naming = true },
        MenuItem("Delete", Icons.Trash, enabled = able, danger = true) { model.deleteMeal(m); model.back() },
    ))
    if (again) Confirm("Analyse again?", "This replaces your changes.", "Analyse again", no = "Keep them", onClose = { again = false }) { model.analyse(m) }
    if (naming) Prompt("Save as favourite", "Name", m.title, number = false, onClose = { naming = false }) { name ->
        val done = (model.app.api() ?: throw Say("Sign in first.")).addFavourite(m.id, name.trim().ifEmpty { throw Say("Give it a name.") })
        model.say("Saved “${done.value.name}”.", *model.undo(done.change).toTypedArray())
        model.direct {}
    }
    if (picking) Times.wall(m.eatenAt, model.zone)?.let { at ->
        WhenSheet(m.slot, at, model.now(), { picking = false }) { slot, new ->
            model.direct { api ->
                val done = api.setMeal(m.id) { put("slot", slot); if (new != at) put("eaten_at", Times.stamp(new.atZone(model.zone).toInstant(), model.zone)) }
                show(done.value)
                model.changed(done.value, "Changed.", done.change)
            }
        }
    }
    if (all) NutrientSheet("${m.title} · All nutrients", m.totals, m.unknown) { all = false }
    if (adding) FoodSearch(model, "Add a food", "", { adding = false }) { food ->
        adding = false
        model.direct { api ->
            val done = api.addItem(m.id, food.id, food.tap)
            show(done.value)
            model.changed(done.value, "Added ${food.name}.", done.change)
        }
    }
    if (large && m.photo != null) Large(model, m.photo.id) { large = false }
}

@Composable
private fun Totals(m: Meal, onAll: () -> Unit) {
    Panel(inset = 0.dp) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 6.dp, vertical = 12.dp)) {
            Words.main.forEach { n ->
                val v = m.totals[n.key]
                val missing = m.unknown[n.key] ?: 0
                Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                    Hint(n.label)
                    if (missing > 0 && v != null) Hint("at least")
                    Text(if (v == null) "unknown" else if (n.whole) Words.whole(v) else Words.num(v) + " g", style = if (v == null) Type.body else Type.number, color = if (n.key == "protein_g") Skin.beet else Skin.text)
                }
            }
        }
        Line()
        val more = Words.nutrients.drop(4).filter { (m.unknown[it.key] ?: 0) > 0 }
        Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onAll).defaultMinSize(minHeight = 48.dp).padding(horizontal = 16.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("All nutrients", style = Type.label, modifier = Modifier.weight(1f))
            if (more.isNotEmpty()) Hint(more.take(2).joinToString(", ") { it.inline } + (if (more.size > 2) " and more" else "") + " not fully known")
        }
    }
}

/** The photo over the whole screen; two fingers make it larger. */
@Composable
private fun Large(model: Model, photo: Long, onClose: () -> Unit) {
    BackHandler(onBack = onClose)
    var zoom by remember { mutableFloatStateOf(1f) }
    var at by remember { mutableStateOf(Offset.Zero) }
    val state = rememberTransformableState { z, pan, _ ->
        zoom = (zoom * z).coerceIn(1f, 5f)
        at = if (zoom == 1f) Offset.Zero else at + pan
    }
    Box(Modifier.fillMaxSize().background(Color.Black).transformable(state)) {
        Photo(model, photo, "full", "Photo of the meal", Modifier.fillMaxSize().graphicsLayer { scaleX = zoom; scaleY = zoom; translationX = at.x; translationY = at.y }, ContentScale.Fit)
        IconBtn(Icons.Close, "Close", onClose, Modifier.align(Alignment.TopEnd).statusBarsPadding().padding(8.dp).background(Color(0xD9131718), Corner), tint = Color(0xFFEEF2F1))
    }
}
