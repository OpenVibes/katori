@file:OptIn(ExperimentalFoundationApi::class)

package com.openvibes.katori.ui

import androidx.compose.animation.animateContentSize
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.tween
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.openvibes.katori.data.FoodPortion
import com.openvibes.katori.data.Item
import com.openvibes.katori.data.Meal
import com.openvibes.katori.logic.Words
import kotlinx.coroutines.delay
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.IOException

/** A food of a meal. Tap opens it in place: one more tap on − or + and "3 roti" is right. */
@Composable
fun ItemRow(model: Model, m: Meal, i: Item, open: Boolean, able: Boolean, onOpen: () -> Unit, show: (Meal) -> Unit) {
    val draft = model.corrections.drafts[i.id]
    val count = if (draft != null) draft.count else i.count
    val grams = draft?.grams ?: i.grams
    val still = LocalStill.current
    val seen = remember { BringIntoViewRequester() }
    LaunchedEffect(open) {
        if (open) {
            delay(if (still) 0 else 170)          // after it has grown
            seen.bringIntoView()
        }
    }
    Panel(Modifier.bringIntoViewRequester(seen).then(if (open) Modifier.border(1.dp, Skin.beet, PanelCorner) else Modifier).animateContentSize(if (still) snap() else tween(150)), inset = 0.dp) {
        Row(
            Modifier.fillMaxWidth().clickable(enabled = model.writes, onClickLabel = if (open) "Close" else "Correct it", onClick = onOpen).semantics { stateDescription = if (open) "open" else "" }.defaultMinSize(minHeight = 60.dp).padding(horizontal = 14.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(Modifier.width(22.dp)) { SureDot(i.confidence) }
            Column(Modifier.weight(1f)) {
                Text(i.name, style = Type.strong)
                Hint(Words.size(count, i.unit, grams))
            }
            Column(Modifier.alpha(if (draft != null) 0.4f else 1f).padding(start = 10.dp), horizontalAlignment = Alignment.End) {
                if (i.food == null) Hint("nutrients unknown") else {
                    Text(Words.kcal(i.nutrients["kcal"], if ("kcal" in i.unknown) 1 else 0), style = Type.strong)
                    Hint(Words.protein(i.nutrients["protein_g"], if ("protein_g" in i.unknown) 1 else 0))
                }
            }
        }
        if (model.writes && (open || i.food == null)) Editor(model, m, i, open, count, grams, able, show)
    }
}

@Composable
private fun Editor(model: Model, m: Meal, i: Item, open: Boolean, count: Double?, grams: Double, able: Boolean, show: (Meal) -> Unit) {
    var swapping by remember { mutableStateOf(false) }
    var units by remember { mutableStateOf(false) }
    var all by remember { mutableStateOf(false) }
    var making by remember { mutableStateOf(false) }
    fun change(food: String, name: String) = model.direct { api ->
        val done = api.correct(m.id, i.id, buildJsonObject { put("food", food) })
        show(done.value.meal)
        model.changed(done.value.meal, "Now it is $name.", done.change)
    }

    Line()
    Column(Modifier.padding(horizontal = 14.dp, vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (i.food == null) Buttons {
            Btn("Find it", { swapping = true }, look = Look.Primary, enabled = able)
            Btn("Make it a food", { making = true }, enabled = able)
        }
        if (open) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (i.unit != null && i.unit != "g" && count != null) Stepper(i, count, able) { model.corrections.count(m, i, it, show) }
                Btn(if (i.unit == null || i.unit == "g") "Choose a unit" else Words.unit(i.unit, count), { units = true }, enabled = able, icon = Icons.Down)
            }
            Weight(model, m, i, count, grams, able, show)
            Buttons {
                if (i.food != null) Btn("Swap", { swapping = true }, enabled = able, icon = Icons.Swap)
                if (i.food != null) Btn("All nutrients", { all = true })
                Btn("Delete", {
                    model.direct { api ->
                        val done = api.deleteItem(m.id, i.id)
                        show(done.value)
                        model.changed(done.value, "Deleted ${i.name}.", done.change)
                    }
                }, look = Look.Danger, enabled = able, icon = Icons.Trash)
            }
        }
    }
    if (swapping) FoodSearch(model, "Swap ${i.name}", i.name, { swapping = false }) { swapping = false; change(it.id, it.name) }
    if (making) FoodForm(model, name = i.name, onClose = { making = false }) { making = false; change(it.id, it.name) }
    if (all) NutrientSheet("${i.name}, ${Words.num(i.grams)} g", i.nutrients, i.unknown.associateWith { 1 }) { all = false }
    if (units) UnitSheet(model, i, { units = false }) { unit ->
        model.direct { api ->
            val done = api.correct(m.id, i.id, buildJsonObject { put("unit", unit); if (unit == "g") put("grams", i.grams) })
            show(done.value.meal)
            model.changed(done.value.meal, "Changed.", done.change)
        }
    }
}

@Composable
private fun Stepper(i: Item, count: Double, able: Boolean, onCount: (Double) -> Unit) {
    val step = Words.step(i.unit)
    Row(Modifier.clip(Corner).border(1.dp, Skin.strong, Corner), verticalAlignment = Alignment.CenterVertically) {
        IconBtn(Icons.Minus, "One less ${i.name}", { onCount(count - step) }, enabled = able && count - step > 0)
        Text(
            Words.num(count), style = Type.number, textAlign = TextAlign.Center,
            modifier = Modifier.defaultMinSize(minWidth = 44.dp).semantics { liveRegion = LiveRegionMode.Polite; contentDescription = "${Words.num(count)} ${i.unit?.let { Words.unit(it, count) }.orEmpty()}" },
        )
        IconBtn(Icons.Add, "One more ${i.name}", { onCount(count + step) }, enabled = able && count + step <= 100)
    }
}

/** The weight counts when the field is left or "Done" is pressed, so half-typed numbers teach nothing. */
@Composable
private fun Weight(model: Model, m: Meal, i: Item, count: Double?, grams: Double, able: Boolean, show: (Meal) -> Unit) {
    var text by remember(i.id) { mutableStateOf(Words.num(grams)) }
    var editing by remember { mutableStateOf(false) }
    LaunchedEffect(grams) { if (!editing) text = Words.num(grams) }
    fun save() {
        val new = text.number()
        when {
            new == null || new !in 1.0..5000.0 -> { if (text.isNotBlank()) model.say("From 1 to 5000 grams."); text = Words.num(grams) }
            new != grams -> model.corrections.grams(m, i, new, show)
        }
    }
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Weight", style = Type.label, color = Skin.quiet)
        Field(
            text, { text = it }, "Weight of ${i.name}", Modifier.width(128.dp).onFocusChanged { if (editing && !it.hasFocus) save(); editing = it.hasFocus }, unit = "g",
            keyboard = KeyboardType.Decimal, action = ImeAction.Done, enabled = able, showLabel = false, onDone = ::save,
        )
        if (i.unit != null && i.unit != "g" && count != null && count > 0) Hint("${Words.num(Math.round((text.number() ?: grams) / count * 10) / 10.0)} g each", Modifier.weight(1f))
    }
}

/** The food's own sizes first, then the others. */
@Composable
private fun UnitSheet(model: Model, i: Item, onClose: () -> Unit, onPick: (String) -> Unit) {
    var known by remember { mutableStateOf(model.book.value.foods.firstOrNull { it.id == i.food }?.portions.orEmpty()) }
    LaunchedEffect(i.food) {
        if (i.food != null && known.isEmpty()) try {
            known = model.app.api()?.food(i.food)?.portions.orEmpty()
        } catch (_: IOException) {
            // Then without the weights.
        }
    }
    val all = (known + Words.units.map { FoodPortion(it, 0.0) }).distinctBy { it.unit }
    Sheet("${i.name}: in what?", onClose) {
        Column {
            all.forEach { p ->
                Entry(p.unit, value = if (p.grams > 0) "${Words.num(p.grams)} g" + (if (p.mine) ", yours" else "") else null, onClick = { onClose(); onPick(p.unit) })
            }
        }
    }
}
