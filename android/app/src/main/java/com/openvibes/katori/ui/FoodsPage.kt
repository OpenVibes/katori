package com.openvibes.katori.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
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
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.Bundle
import com.openvibes.katori.data.Food
import com.openvibes.katori.data.KatoriJson
import com.openvibes.katori.data.Portion
import com.openvibes.katori.data.Portions
import com.openvibes.katori.logic.Plates
import com.openvibes.katori.logic.Times
import com.openvibes.katori.logic.Words
import java.io.IOException

/** My portions, my foods and favourites, and a search over all tables. */
@Composable
fun FoodsPage(model: Model, b: Bundle) {
    var words by rememberSaveable { mutableStateOf("") }
    var making by rememberSaveable { mutableStateOf(false) }
    var portion by remember { mutableStateOf<Portion?>(null) }
    val reach by model.app.reachable.collectAsState()
    fun read(text: String) = runCatching { KatoriJson.decodeFromString<Portions>(text).portions }.getOrDefault(emptyList())
    var portions by remember { mutableStateOf(model.app.book.kept("portions")?.let(::read).orEmpty()) }
    LaunchedEffect(b.seq) {
        try {
            val text = model.app.api()?.portions() ?: return@LaunchedEffect
            portions = read(text)
            model.app.book.keep("portions", text)
        } catch (_: IOException) {
            // The ones from before stay.
        }
    }
    val search = if (words.isBlank()) null else rememberSearch(model, words)

    PageList {
        item { Header("Foods") { if (model.writes) Btn("New food", { making = true }, look = Look.Primary, icon = Icons.Add, enabled = reach) } }
        item { StateLine(model) }
        item { Field(words, { words = it }, "Search foods", hint = "Search foods", showLabel = false, icon = Icons.Search, action = ImeAction.Search, trailing = if (words.isEmpty()) null else ({ IconBtn(Icons.Close, "Clear", { words = "" }) })) }
        if (search != null) {
            if (search.error.isNotEmpty()) item { Text(search.error, style = Type.body, color = Skin.bad) }
            val found = search.foods.orEmpty()
            if (found.isNotEmpty()) item { Rows(found) { f -> Entry(f.name, Words.usual(f.tap) + if (f.kind == "mine") " · mine" else "", value = Words.hint(f, f.tap.grams).replace(" · ", "\n"), onClick = { model.open(Page.OfFood(f.id)) }) } }
            else if (search.foods != null && search.error.isEmpty()) item {
                Text("No food called '${words.trim()}'.", style = Type.body, color = Skin.quiet)
                if (model.writes) Btn("Make it a food", { making = true }, Modifier.padding(top = 6.dp), enabled = reach)
            }
            return@PageList
        }
        item { Title("My portions", Modifier.padding(top = 4.dp)) }
        item {
            if (portions.isEmpty()) Nothing("Correct a weight once and it shows up here.") else Rows(portions) { p ->
                Entry("${p.name}, ${p.unit}: ${Words.num(p.grams)} g", enabled = reach, onClick = if (model.writes) ({ portion = p }) else null) {
                    if (model.writes) Btn("Forget", { model.direct { val done = it.forgetPortion(p.id); model.say("Forgotten.", *model.undo(done.change).toTypedArray()) } }, look = Look.Quiet, enabled = reach, edge = 8.dp)
                }
            }
        }
        val mine = b.foods.filter { it.kind == "mine" }
        item { Title("My foods", Modifier.padding(top = 4.dp)) }
        item {
            if (mine.isEmpty()) Nothing("Add a food from its label, or make your own version of a dish.") else Rows(mine) { f ->
                Entry(f.name, f.basis.ifEmpty { "From a label" }, value = Words.hint(f, 100.0).replace(" · ", "\n"), onClick = { model.open(Page.OfFood(f.id)) })
            }
        }
        item { Title("Favourites", Modifier.padding(top = 4.dp)) }
        item {
            if (b.favourites.isEmpty()) Nothing("Save a meal as a favourite from its menu, and it is one tap away.") else Rows(b.favourites) { f ->
                Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp)) {
                    Text(f.name, style = Type.strong)
                    Hint(Words.kcal(f.kcal) + " · " + Words.protein(f.protein))
                    if (model.writes) Buttons(Modifier.padding(top = 4.dp)) {
                        Btn("Log now", { model.make(Plates.favourite(f.id, f.name, model.app.now(), model.zone, Times.slot(model.now().toLocalTime()))) }, look = Look.Primary)
                        Btn("Delete", { model.direct { val done = it.deleteFavourite(f.id); model.say("Deleted “${f.name}”.", *model.undo(done.change).toTypedArray()) } }, look = Look.Danger, enabled = reach)
                    }
                }
            }
        }
    }
    if (making) FoodForm(model, name = words.trim(), onClose = { making = false }) { making = false; model.open(Page.OfFood(it.id)) }
    portion?.let { p -> PortionPrompt(model, p.food, p.name, p.unit, p.grams) { portion = null } }
}

@Composable
private fun Nothing(text: String) = Panel { Text(text, style = Type.body, color = Skin.quiet) }

@Composable
private fun PortionPrompt(model: Model, food: String, name: String, unit: String, grams: Double?, onClose: () -> Unit) =
    Prompt("$name, one $unit", "Weight", grams?.let(Words::num).orEmpty(), unit = "g", onClose = onClose) { text ->
        val g = text.number()?.takeIf { it in 1.0..2000.0 } ?: throw Say("From 1 to 2000 grams.")
        val done = (model.app.api() ?: throw Say("Sign in first.")).setPortion(food, unit, g)
        model.say("From now on your ${name.lowercase()} is ${Words.num(g)} g.", *model.undo(done.change).toTypedArray())
        model.direct {}
    }

/** A food: what is in it, where the numbers come from, and how much one of it weighs. */
@Composable
fun FoodPage(model: Model, id: String) {
    val b by model.book.collectAsState()
    var f by remember { mutableStateOf<Food?>(b.foods.firstOrNull { it.id == id }) }
    var trouble by remember { mutableStateOf<String?>(null) }
    var version by remember { mutableStateOf(false) }
    var units by remember { mutableStateOf(false) }
    var unit by remember { mutableStateOf<String?>(null) }
    var deleting by remember { mutableStateOf(false) }
    val reach by model.app.reachable.collectAsState()
    LaunchedEffect(id, b.seq) {
        try {
            f = model.app.api()?.food(id) ?: f
        } catch (e: IOException) {
            trouble = e.message
        }
    }
    PageList {
        item { Header(f?.name ?: "Food", model::back) }
        val food = f
        if (food == null) {
            item { Text(trouble ?: "Loading…", style = Type.body, color = Skin.quiet) }
            return@PageList
        }
        item {
            val also = if (food.aliases.isEmpty()) null else "also: ${food.aliases.joinToString(", ")}"
            Hint(listOfNotNull(food.diet.ifEmpty { null }, food.state.ifEmpty { null }, food.group.ifEmpty { null }, also).joinToString(" · "))
        }
        if (model.writes) item {
            Buttons {
                Btn("Make my version", { version = true }, look = Look.Primary, enabled = reach)
                if (food.kind == "mine") Btn("Delete", { deleting = true }, look = Look.Danger, enabled = reach)
            }
        }
        item { Nutrition(food) }
        item { Hint(listOf(food.source, food.basis).filter { it.isNotEmpty() }.joinToString(": ")) }
        item { Title("Portions", Modifier.padding(top = 4.dp)) }
        item {
            Panel(inset = 0.dp) {
                food.portions.forEach { p -> Entry(p.unit, if (p.mine) "yours" else "from the table", value = "${Words.num(p.grams)} g", enabled = reach, onClick = if (model.writes) ({ unit = p.unit }) else null); Line() }
                if (model.writes) Entry("Set another portion", icon = Icons.Add, enabled = reach, onClick = { units = true })
            }
        }
    }
    val food = f ?: return
    if (!model.writes) return
    if (version) VersionForm(model, food, { version = false }) { version = false; model.open(Page.OfFood(it.id)) }
    if (units) MenuSheet("One of what?", { units = false }, Words.units.filter { it != "g" }.map { u -> MenuItem(u) { unit = u } })
    unit?.let { u -> PortionPrompt(model, food.id, food.name, u, food.portions.firstOrNull { it.unit == u }?.grams) { unit = null } }
    if (deleting) Confirm("Delete ${food.name}?", "Meals that used it keep their numbers.", "Delete", danger = true, onClose = { deleting = false }) {
        model.direct { val done = it.deleteFood(food.id); model.say("Deleted “${food.name}”.", *model.undo(done.change).toTypedArray()) }
        model.back()
    }
}

@Composable
private fun Nutrition(food: Food) = Panel(inset = 0.dp) {
    val u = food.tap
    @Composable
    fun row(name: String, mine: String, per: String, head: Boolean = false) = Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 11.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(name, style = if (head) Type.small else Type.body, color = if (head) Skin.quiet else Skin.text, modifier = Modifier.weight(1.1f))
        Text(mine, style = if (head) Type.small else Type.body, color = Skin.quiet, textAlign = TextAlign.End, modifier = Modifier.weight(1.2f))
        Text(per, style = if (head) Type.small else Type.strong, color = if (head) Skin.quiet else Skin.text, textAlign = TextAlign.End, modifier = Modifier.weight(1f))
    }
    row("", if (u.grams == 100.0) "" else Words.usual(u), "100 g", head = true)
    Words.nutrients.forEach { n ->
        val v = food.per100[n.key]
        val missing = if (n.key in food.partial) 1 else 0
        Line()
        row(n.label, if (u.grams == 100.0) "" else Words.known(n.key, v?.let { Math.round(it * u.grams / 10) / 10.0 }, missing), Words.known(n.key, v, missing))
    }
}
